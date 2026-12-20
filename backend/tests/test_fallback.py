"""The rule-based backup planner and the never-dead-end behaviour of run_dispatch."""
import agent
import fallback
import store

SAMPLES = {
    "120 plate dal makhani, paneer aur 300 roti bache hai, Gangapur Road lawns, 11:30 tak le jao": (120, "23:30", "gangapur road", False),
    "आमच्याकडे 60 plate पुलाव आणि जिलेबी उरली आहे, Indira Nagar hall, 12 पर्यंत घेऊन जा": (60, "00:00", "indira nagar", False),
    "200 plates veg pulao n kadhi, Nashik Road station ke paas Rajmahal lawns, raat 12:30 tak": (200, "00:30", "nashik road", False),
    "80 plate chicken biryani aur raita bacha hai, Panchavati hall, 11:45 tak": (80, "23:45", "panchavati", True),
    "40 plt chole bhature bche h satpur MIDC hall 11.45 tk": (40, "23:45", "satpur", False),
    "150 plate paneer butter masala, naan, gajar halwa - Panchavati, available till 23:15": (150, "23:15", "panchavati", False),
    "CIDCO mangal karyalay madhe 90 plate bhaji-poli urli ahe, 11 vajta paryant ya": (90, "23:00", "cidco", False),
}


def test_parser_reads_messy_messages():
    for text, (plates, until, area, non_veg) in SAMPLES.items():
        p = fallback.parse_message(text)
        assert (p["plates"], p["until"], p["area"], p["non_veg"]) == (plates, until, area, non_veg), text


def test_parser_plain_biryani_is_non_veg():
    assert fallback.parse_message("80 plate biryani, college road, 11 baje tak")["non_veg"] is True
    assert fallback.parse_message("80 plate veg biryani, college road, 11 baje tak")["non_veg"] is False


def test_backup_plans_a_split():
    summary, donation, calls = fallback.plan("200 plates veg pulao n kadhi, Nashik Road, raat 12:30 tak", "Rajmahal Caterers")
    assert donation and donation["status"] == "PENDING"
    assert len(donation["route"]["drops"]) == 2
    assert [c["tool"] for c in calls] == ["locate_pickup", "safe_window", "rank_shelters", "pick_volunteer", "create_dispatch"]


def test_backup_refuses_expired_food():
    summary, donation, _ = fallback.plan("100 plate pulao bacha hai, panchavati, 9 baje tak tha")
    assert donation is None and "must not be redistributed" in summary


def test_backup_asks_when_details_missing():
    summary, donation, calls = fallback.plan("bhai bahut khana bacha hai college road pe, jaldi aao")
    assert donation is None and calls == [] and "how many plates" in summary


def test_backup_never_sends_non_veg_to_veg_only():
    _, donation, _ = fallback.plan("80 plate chicken biryani aur raita bacha hai, Panchavati hall, 11:45 tak", "Al-Noor")
    veg_only = {s["id"] for s in store.SHELTERS if s.get("veg_only")}
    assert donation and all(d["shelter"]["id"] not in veg_only for d in donation["route"]["drops"])


def test_run_dispatch_falls_back_when_model_quota_is_used_up(monkeypatch):
    def broken(model_id=None):
        raise RuntimeError("429 RESOURCE_EXHAUSTED: Quota exceeded for metric generate_content_free_tier_requests per day")

    monkeypatch.setenv("GEMINI_API_KEY", "test")
    monkeypatch.setattr(agent, "build_agent", broken)
    monkeypatch.setattr(agent.time, "sleep", lambda s: None)
    out = agent.run_dispatch("120 plate dal makhani, Gangapur Road lawns, 11:30 tak", "Shree Caterers")
    assert out["engine"]["mode"] == "rules"
    assert out["donation"] and out["donation"]["engine"]["mode"] == "rules"
    assert "quota" in out["engine"]["reason"]
    assert "RESOURCE_EXHAUSTED" not in out["summary"]


def test_seed_history_adds_delivered_samples():
    fallback.seed_history()
    rows = store.list_donations()
    assert len(rows) == 3 and all(r["status"] == "DELIVERED" and r["sample"] for r in rows)
    assert len({r["id"] for r in rows}) == 3
    assert store.busy_volunteer_ids() == set()


def test_model_chain_puts_bedrock_first_when_aws_keys_are_set(monkeypatch):
    monkeypatch.delenv("BK_PROVIDER", raising=False)
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "x")
    monkeypatch.setenv("GEMINI_API_KEY", "y")
    chain = agent.model_chain()
    assert chain[0].startswith("bedrock:") and any(c.startswith("gemini:") for c in chain)


def test_model_chain_is_empty_without_keys_so_backup_runs(monkeypatch):
    for k in ("BK_PROVIDER", "AWS_ACCESS_KEY_ID", "AWS_PROFILE", "GEMINI_API_KEY"):
        monkeypatch.delenv(k, raising=False)
    assert agent.model_chain() == []
    out = agent.run_dispatch("120 plate dal makhani, Gangapur Road lawns, 11:30 tak", "Shree Caterers")
    assert out["engine"]["mode"] == "rules" and out["donation"]
