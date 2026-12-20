"""Tests for the exact logic behind the agent (no AI calls, runs in a second).

Run:  pip install pytest   then   python -m pytest -q
"""
import store
import tools

GANGAPUR = tools.AREAS["gangapur road"]
NASHIK_ROAD = tools.AREAS["nashik road"]


def dispatch(**overrides):
    args = dict(
        caterer_name="Test Caterers", pickup_area="Gangapur Road", pickup_lat=GANGAPUR[0], pickup_lng=GANGAPUR[1],
        items=["Dal - 120 plates"], plates=120, contains_non_veg=False, deadline_24h="23:30", minutes_left=50,
        shelter_id="S3", volunteer_id="V2", reasoning="test",
    )
    args.update(overrides)
    return tools.create_dispatch(**args)


# ---- safe window ----

def test_safe_window_uses_caterers_time_when_earlier():
    w = tools.safe_window("23:30")
    assert w["deadline"] == "23:30" and w["minutes_left"] == 50 and w["status"] == "URGENT"


def test_safe_window_caps_at_two_hours():
    w = tools.safe_window("02:00")  # after midnight, but 2-hour limit from 22:40 is 00:40
    assert w["deadline"] == "00:40" and w["minutes_left"] == 120


def test_past_time_is_expired():
    assert tools.safe_window("21:00")["status"] == "EXPIRED"


def test_bad_time_is_an_error_not_a_crash():
    assert "error" in tools.safe_window("late night")


# ---- shelters ----

def test_dry_food_store_is_never_offered_cooked_food():
    r = tools.rank_shelters(*GANGAPUR, plates=50, minutes_left=110, contains_non_veg=False)
    assert "S6" not in {o["shelter_id"] for o in r["top_options"]}


def test_veg_only_shelters_skipped_for_non_veg():
    r = tools.rank_shelters(*tools.AREAS["panchavati"], plates=80, minutes_left=110, contains_non_veg=True)
    ids = {o["shelter_id"] for o in r["top_options"]}
    assert "S7" not in ids and "S4" not in ids
    assert any("veg-only" in s["reason"] for s in r["skipped"])


def test_unreachable_shelters_are_ruled_out():
    r = tools.rank_shelters(*GANGAPUR, plates=50, minutes_left=20, contains_non_veg=False)
    assert all(o["travel_min"] < 20 for o in r["top_options"])


# ---- dispatch, routing, guardrails ----

def test_dispatch_creates_pending_record_with_fssai_fields():
    out = dispatch()
    rec = store.get_donation(out["donation_id"])
    assert rec["status"] == "PENDING"
    for field in ("donor_name", "distribution_organisation", "donation_date", "food_items", "batch_number"):
        assert rec["fssai_record"][field]
    assert rec["route"]["spare_min"] >= 0


def test_invented_ids_are_rejected():
    assert "error" in dispatch(shelter_id="S99")
    assert store.list_donations() == []


def test_non_veg_never_reaches_veg_only_shelter():
    assert "error" in dispatch(shelter_id="S7", contains_non_veg=True)


def test_big_surplus_is_split_across_two_shelters():
    out = dispatch(pickup_area="Nashik Road", pickup_lat=NASHIK_ROAD[0], pickup_lng=NASHIK_ROAD[1],
                   plates=200, shelter_id="S5", volunteer_id="V3", deadline_24h="00:30", minutes_left=110)
    drops = store.get_donation(out["donation_id"])["route"]["drops"]
    assert len(drops) == 2
    assert sum(d["plates"] for d in drops) <= 200
    assert all(d["plates"] <= d["shelter"]["people_tonight"] for d in drops)


def test_volunteer_too_far_is_rejected():
    # Amit is at Nashik Road; Gangapur Road food with 15 minutes left can't make it.
    assert "error" in dispatch(volunteer_id="V3", deadline_24h="22:55", minutes_left=15)


# ---- human approval lock ----

def test_approval_locks_the_volunteer():
    first = dispatch()["donation_id"]
    second = dispatch(plates=40)["donation_id"]  # same volunteer, proposed before approval
    ok, _ = store.claim(first, "lead")
    assert ok
    ok, reason = store.claim(second, "lead")
    assert not ok and "already on pickup" in reason


def test_cannot_approve_twice():
    d = dispatch()["donation_id"]
    assert store.claim(d, "lead")[0]
    assert store.claim(d, "lead") == (False, "Already APPROVED")


def test_busy_volunteer_not_offered_again():
    d = dispatch()["donation_id"]
    store.claim(d, "lead")
    best = tools.pick_volunteer(*GANGAPUR, plates=120)["best"]
    assert best["volunteer_id"] != "V2"


def test_delivery_frees_the_volunteer():
    d = dispatch()["donation_id"]
    store.claim(d, "lead")
    store.set_status(d, "DELIVERED")
    assert "V2" not in store.busy_volunteer_ids()


def test_nearby_shelter_beats_a_slightly_bigger_far_one():
    r = tools.rank_shelters(*NASHIK_ROAD, plates=200, minutes_left=110, contains_non_veg=False)
    assert r["top_options"][0]["shelter_id"] == "S5"  # 0.4 km away, not Satpur 12 km away
