"""Tools the Bacha Khana agent can call.

The agent (the LLM) decides WHICH tools to call and in what order.
The tools do the exact maths (distance, time, capacity) so the model never guesses numbers.
"""
import math
import os
import uuid
from datetime import datetime, timedelta

from strands import tool

import progress
import store

# Food is treated as safe to redistribute for at most this many minutes from "now".
# Conservative project policy (cooked food should not sit out for long), not a legal limit.
SAFE_MINUTES = 120
CITY_SPEED_KMPH = 20   # night-time city travel estimate
HANDOVER_MINUTES = 10  # loading + handing over at the shelter

# Approximate centre points of Nashik areas. Fix any of these from Google Maps if needed.
AREAS = {
    "gangapur road": (20.0130, 73.7600),
    "college road": (20.0040, 73.7650),
    "nashik road": (19.9500, 73.8380),
    "cbs": (19.9990, 73.7800),
    "panchavati": (20.0100, 73.7920),
    "satpur": (19.9960, 73.7300),
    "indira nagar": (19.9730, 73.7780),
    "cidco": (19.9720, 73.7630),
    "deolali": (19.9440, 73.8330),
    "dwarka": (19.9930, 73.7960),
    "pathardi phata": (19.9460, 73.7600),
    "trimbak road": (20.0050, 73.7450),
    "ambad": (19.9600, 73.7400),
    "mumbai naka": (19.9870, 73.7740),
    "sharanpur road": (20.0000, 73.7700),
}


def now_ist():
    """Current time in IST. Set DEMO_NOW=22:40 (for example) to fake the clock for a demo."""
    now = datetime.now(store.IST)
    demo = os.environ.get("DEMO_NOW")
    if demo:
        hour, minute = (int(x) for x in demo.split(":"))
        now = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
    return now


def km_between(lat1, lng1, lat2, lng2):
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def _parse_time(text):
    """Accepts '23:30', '11:30 PM', '11.30pm'. Returns (hour, minute)."""
    t = text.strip().upper().replace(".", ":").replace(" ", "")
    is_pm, is_am = t.endswith("PM"), t.endswith("AM")
    t = t.replace("PM", "").replace("AM", "")
    hour, minute = (int(x) for x in t.split(":")) if ":" in t else (int(t), 0)
    if is_pm and hour < 12:
        hour += 12
    if is_am and hour == 12:
        hour = 0
    return hour, minute


@tool
def locate_pickup(area: str) -> dict:
    """Find map coordinates for the pickup place in Nashik.

    Args:
        area: The area or venue text from the caterer's message, e.g. "Gangapur Road lawns".
    """
    text = area.lower()
    for name, (lat, lng) in AREAS.items():
        if name in text:
            progress.log("📍", f"Pickup located: {name.title()}")
            return {"found": True, "area": name.title(), "lat": lat, "lng": lng}
    progress.log("❓", f"'{area}' not on the map - choosing the closest known area")
    return {
        "found": False,
        "message": "Area not recognised. Pick the closest known area and say so.",
        "known_areas": [a.title() for a in AREAS],
    }


@tool
def safe_window(available_until_24h: str) -> dict:
    """Work out how long the food stays safe to redistribute.

    The deadline is the EARLIER of: the time the caterer gave, and 120 minutes from now.

    Args:
        available_until_24h: The caterer's time in 24-hour HH:MM. At a wedding at night,
            "11:30" means "23:30" and "12" means "00:00".
    """
    now = now_ist()
    try:
        hour, minute = _parse_time(available_until_24h)
    except ValueError:
        return {"error": f"Could not read time '{available_until_24h}'. Use HH:MM."}
    until = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if until < now and (now - until) > timedelta(hours=6):
        until += timedelta(days=1)  # e.g. now 23:00, caterer says 00:30 -> tomorrow
    safety_limit = now + timedelta(minutes=SAFE_MINUTES)
    deadline = min(until, safety_limit)
    minutes_left = int((deadline - now).total_seconds() // 60)
    status = "EXPIRED" if minutes_left <= 0 else ("URGENT" if minutes_left < 60 else "OK")
    if status == "EXPIRED":
        progress.log("⛔", f"Food was only safe until {deadline:%H:%M} - it must NOT be redistributed")
    else:
        progress.log("⏱️", f"Safe until {deadline:%H:%M} - {minutes_left} min left ({status})")
    return {
        "now": now.strftime("%H:%M"),
        "deadline": deadline.strftime("%H:%M"),
        "minutes_left": max(minutes_left, 0),
        "limited_by": "caterer's time" if until <= safety_limit else "120-minute food safety window",
        "status": status,
    }


@tool
def rank_shelters(pickup_lat: float, pickup_lng: float, plates: int, minutes_left: int) -> dict:
    """Rank shelters that can receive this cooked food before it becomes unsafe.

    Only shelters that accept cooked food AND can be reached in time are ranked.
    Ranking: shelters that can use the most plates first, then the nearest.

    Args:
        pickup_lat: Pickup latitude from locate_pickup.
        pickup_lng: Pickup longitude from locate_pickup.
        plates: Number of plates (servings) of food.
        minutes_left: minutes_left from safe_window.
    """
    reachable, skipped = [], []
    for s in store.SHELTERS:
        if not s.get("accepts_cooked", True):
            skipped.append({"name": s["name"], "reason": "does not accept cooked food"})
            continue
        km = km_between(pickup_lat, pickup_lng, s["lat"], s["lng"])
        travel = round(km / CITY_SPEED_KMPH * 60) + HANDOVER_MINUTES
        if travel >= minutes_left:
            skipped.append({"name": s["name"], "reason": f"needs {travel} min, only {minutes_left} left"})
            continue
        reachable.append({
            "shelter_id": s["id"],
            "name": s["name"],
            "area": s["area"],
            "km": round(km, 1),
            "travel_min": travel,
            "people_tonight": s["people_tonight"],
            "plates_it_can_use": min(plates, s["people_tonight"]),
        })
    reachable.sort(key=lambda r: (-r["plates_it_can_use"], r["km"]))
    progress.log("🏠", f"Checked {len(store.SHELTERS)} shelters: {len(reachable)} reachable in time, {len(skipped)} ruled out")
    for s in skipped[:2]:
        progress.log("✖️", f"Ruled out {s['name']}: {s['reason']}")
    return {"top_options": reachable[:3], "skipped": skipped}


@tool
def pick_volunteer(pickup_lat: float, pickup_lng: float, plates: int) -> dict:
    """Find the nearest available volunteer who can carry the food.

    Volunteers already on an approved pickup are excluded.

    Args:
        pickup_lat: Pickup latitude.
        pickup_lng: Pickup longitude.
        plates: Number of plates to carry.
    """
    busy = store.busy_volunteer_ids()
    options = []
    for v in store.VOLUNTEERS:
        if not v.get("available", True) or v["id"] in busy:
            continue
        km = km_between(pickup_lat, pickup_lng, v["lat"], v["lng"])
        options.append({
            "volunteer_id": v["id"],
            "name": v["name"],
            "vehicle": v["vehicle"],
            "km_to_pickup": round(km, 1),
            "max_plates": v["max_plates"],
            "can_carry_all": v["max_plates"] >= plates,
        })
    if not options:
        progress.log("⚠️", "No volunteer is free right now")
        return {"error": "No volunteer is free right now."}
    options.sort(key=lambda o: (not o["can_carry_all"], o["km_to_pickup"]))
    b = options[0]
    progress.log("🛵", f"Nearest free volunteer: {b['name']} ({b['vehicle']}, {b['km_to_pickup']} km away, carries {b['max_plates']} plates)")
    return {"best": options[0], "alternatives": options[1:3]}


@tool
def create_dispatch(
    caterer_name: str,
    pickup_area: str,
    pickup_lat: float,
    pickup_lng: float,
    items: list[str],
    plates: int,
    deadline_24h: str,
    minutes_left: int,
    shelter_id: str,
    volunteer_id: str,
    reasoning: str,
) -> dict:
    """Create the pickup proposal and its FSSAI surplus-food record. Call this ONCE, as the last step.

    The proposal starts as PENDING. A human must approve it before anyone is sent.

    Args:
        caterer_name: Name of the caterer (the food donor).
        pickup_area: Pickup area name from locate_pickup.
        pickup_lat: Pickup latitude.
        pickup_lng: Pickup longitude.
        items: Dishes with quantities, e.g. ["Dal makhani - 120 plates", "Roti - 300 pieces"].
        plates: Number of plates (servings).
        deadline_24h: Safe deadline from safe_window, HH:MM.
        minutes_left: minutes_left from safe_window.
        shelter_id: shelter_id chosen from rank_shelters.
        volunteer_id: volunteer_id chosen from pick_volunteer.
        reasoning: 2-3 sentences on why this shelter and volunteer.
    """
    shelter = store.shelter_by_id(shelter_id)
    volunteer = store.volunteer_by_id(volunteer_id)
    if shelter is None or volunteer is None:
        progress.log("🛑", "Blocked an unknown shelter/volunteer ID - asking the agent to use real ones")
        return {"error": "Unknown shelter_id or volunteer_id. Use only IDs returned by the tools."}

    now = now_ist()
    donation_id = "BK-" + uuid.uuid4().hex[:6].upper()
    record = {
        "id": donation_id,
        "status": "PENDING",
        "created_at": store.now_iso(),
        "caterer_name": caterer_name,
        "pickup": {"area": pickup_area, "lat": pickup_lat, "lng": pickup_lng},
        "items": items,
        "plates": plates,
        "safe_until": deadline_24h,
        "minutes_left_at_creation": minutes_left,
        "shelter": {k: shelter[k] for k in ("id", "name", "area", "lat", "lng", "people_tonight")},
        "volunteer": {k: volunteer[k] for k in ("id", "name", "vehicle", "lat", "lng", "email")},
        "reasoning": reasoning,
        # Fields modelled on the donation record kept under FSSAI's
        # Recovery and Distribution of Surplus Food Regulations, 2019.
        "fssai_record": {
            "donor_name": caterer_name,
            "donor_address": f"{pickup_area}, Nashik",
            "distribution_organisation": shelter["name"],
            "donation_date": now.strftime("%d-%m-%Y"),
            "food_items": items,
            "quantity_plates": plates,
            "batch_number": f"BK{now:%Y%m%d}-{donation_id[3:]}",
            "safe_until": deadline_24h,
            "transported_by": f"{volunteer['name']} ({volunteer['vehicle']})",
        },
    }
    store.save_donation(record)
    progress.log("📄", f"FSSAI donation record {record['fssai_record']['batch_number']} filled in")
    return {"created": True, "donation_id": donation_id, "status": "PENDING"}


ALL_TOOLS = [locate_pickup, safe_window, rank_shelters, pick_volunteer, create_dispatch]
