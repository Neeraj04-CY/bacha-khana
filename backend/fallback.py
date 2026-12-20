"""Rule-based backup planner.

If the AI model is unavailable (rate limit, outage, no key), Bacha Khana still has to work at
11 PM. This module reads the caterer's message with plain rules and then calls the SAME tools the
Strands agent uses, in the same order. All the maths (distance, safe window, capacity, route,
split) is already plain code in tools.py, so the plan is identical in quality; only the reading
of the message and the wording of the explanation are simpler.
"""
import re
from datetime import timedelta

import progress
import store
import tools

DEVANAGARI_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")

AREA_ALIASES = {
    "gangapur": "gangapur road", "गंगापूर": "gangapur road",
    "college rd": "college road", "कॉलेज रोड": "college road",
    "नाशिक रोड": "nashik road", "nasik road": "nashik road",
    "panchvati": "panchavati", "पंचवटी": "panchavati",
    "सातपूर": "satpur", "indiranagar": "indira nagar", "इंदिरा नगर": "indira nagar", "इंदिरानगर": "indira nagar",
    "सिडको": "cidco", "देवळाली": "deolali", "द्वारका": "dwarka", "pathardi": "pathardi phata",
    "trimbak": "trimbak road", "अंबड": "ambad", "mumbai naka": "mumbai naka", "sharanpur": "sharanpur road",
    "cbs": "cbs", "central bus stand": "cbs",
}

DISHES = [
    ("dal makhani", "Dal makhani"), ("dal khichdi", "Dal khichdi"), ("khichdi", "Khichdi"), ("dal", "Dal"),
    ("paneer butter masala", "Paneer butter masala"), ("paneer", "Paneer"),
    ("chicken biryani", "Chicken biryani"), ("mutton biryani", "Mutton biryani"), ("veg biryani", "Veg biryani"), ("biryani", "Biryani"),
    ("pulao", "Pulao"), ("पुलाव", "Pulao"), ("jeera rice", "Jeera rice"), ("rice", "Rice"), ("भात", "Rice"),
    ("kadhi", "Kadhi"), ("raita", "Raita"), ("roti", "Roti"), ("chapati", "Chapati"), ("naan", "Naan"), ("puri", "Puri"),
    ("chole bhature", "Chole bhature"), ("chole", "Chole"), ("bhaji-poli", "Bhaji and poli"), ("puran poli", "Puran poli"),
    ("bhaji", "Bhaji"), ("poli", "Poli"), ("gulab jamun", "Gulab jamun"), ("jalebi", "Jalebi"), ("जिलेबी", "Jalebi"),
    ("gajar halwa", "Gajar halwa"), ("halwa", "Halwa"), ("shrikhand", "Shrikhand"), ("sabzi", "Sabzi"),
    ("chicken", "Chicken"), ("mutton", "Mutton"), ("fish", "Fish"), ("egg", "Egg curry"),
]
NON_VEG = ["chicken", "mutton", "fish", "egg", "anda", "meat", "keema", "prawn", "चिकन", "मटण", "मासे", "अंडी", "अंडा"]

PLATES_RE = re.compile(r"(\d{1,4})\s*(?:plates?|plts?|platters|servings|thali|ताट|लोकांचे|लोग)", re.I)
TIME_WORDS = r"(?:pm|am|baje|bje|vajta|vajeparyant|वाजता|वाजेपर्यंत|tak|tk|पर्यंत|paryant|baj)"
TIME_AFTER_RE = re.compile(r"(?<![\d:.])(\d{1,2})(?:[:.](\d{2}))?\s*" + TIME_WORDS, re.I)
TIME_BEFORE_RE = re.compile(r"(?:till|until|upto|up to|by|before)\s*(\d{1,2})(?:[:.](\d{2}))?\s*(am|pm)?", re.I)
TIME_COLON_RE = re.compile(r"(?<!\d)(\d{1,2})[:.](\d{2})(?!\d)")


def _night_hour(hour, ampm=None):
    """At a wedding at night, '11' means 23:00 and '12' means midnight."""
    if ampm:
        ampm = ampm.lower()
        if ampm == "pm" and hour < 12:
            return hour + 12
        if ampm == "am" and hour == 12:
            return 0
        return hour
    if hour == 12:
        return 0
    if 6 <= hour <= 11:
        return hour + 12
    return hour


def parse_message(text):
    """Pull plates, time, area, dishes and the non-veg flag out of a messy message."""
    t = text.translate(DEVANAGARI_DIGITS)
    low = t.lower()

    plates_m = PLATES_RE.search(t)
    plates = int(plates_m.group(1)) if plates_m else None
    blocked = {plates_m.span(1)} if plates_m else set()

    until = None
    for rx in (TIME_AFTER_RE, TIME_BEFORE_RE, TIME_COLON_RE):
        for m in rx.finditer(t):
            if m.span(1) in blocked:
                continue
            hour, minute = int(m.group(1)), int(m.group(2) or 0)
            ampm = None
            tail = t[m.end(2) if m.group(2) else m.end(1):m.end()].lower()
            if "pm" in tail:
                ampm = "pm"
            elif "am" in tail and "baje" not in tail:
                ampm = "am"
            if rx is TIME_BEFORE_RE and m.group(3):
                ampm = m.group(3)
            if hour > 23 or minute > 59:
                continue
            hour = _night_hour(hour, ampm) if hour <= 12 else hour
            until = f"{hour:02d}:{minute:02d}"
            break
        if until:
            break

    area = None
    for key in tools.AREAS:
        if key in low:
            area = key
            break
    if area is None:
        for alias, key in AREA_ALIASES.items():
            if alias in low or alias in t:
                area = key
                break

    def has(word):
        if word.isascii():
            return re.search(r"(?<![a-z])" + re.escape(word) + r"(?![a-z])", low) is not None
        return word in t

    items, seen = [], set()
    for key, label in DISHES:
        if has(key) and not any(key in s for s in seen):
            items.append(label)
            seen.add(key)
    non_veg = any(has(k) for k in NON_VEG)
    if "biryani" in low and "veg biryani" not in low:
        non_veg = True

    return {"plates": plates, "until": until, "area": area, "items": items, "non_veg": non_veg}


def _call(fn, **kwargs):
    """Call a Strands @tool function directly (the decorator keeps the original callable)."""
    inner = getattr(fn, "_tool_func", None) or getattr(fn, "original_function", None)
    return (inner or fn)(**kwargs)


def plan(message, caterer_name="Caterer", reason="the AI model is unavailable"):
    """Run the tool chain with rule-based parsing. Returns (summary, donation or None, tool_calls)."""
    progress.log("🛟", f"Switched to the rule-based backup planner ({reason}). Same tools, same checks.")
    p = parse_message(message)
    calls = []

    def run(name, fn, **kw):
        out = _call(fn, **kw)
        calls.append({"tool": name, "input": kw})
        return out

    missing = [label for label, key in (("how many plates", "plates"), ("until what time", "until"), ("where to pick it up", "area")) if not p[key]]
    if missing:
        question = "Thanks! Please tell us " + ", ".join(missing[:-1]) + (" and " if len(missing) > 1 else "") + missing[-1] + "."
        progress.log("❓", "Some details are missing, so no pickup was planned: " + ", ".join(missing))
        return f"Need more details before dispatching.\nQuestion for the caterer: {question}", None, calls

    loc = run("locate_pickup", tools.locate_pickup, area=p["area"])
    window = run("safe_window", tools.safe_window, available_until_24h=p["until"])
    if window.get("status") == "EXPIRED":
        return (f"Food: {', '.join(p['items']) or 'cooked food'} ({p['plates']} plates)\n"
                f"Safe until: {window['deadline']}, already passed\n"
                "This food must not be redistributed. Nobody was sent."), None, calls

    ranked = run("rank_shelters", tools.rank_shelters, pickup_lat=loc["lat"], pickup_lng=loc["lng"],
                 plates=p["plates"], minutes_left=window["minutes_left"], contains_non_veg=p["non_veg"])
    shelters = ranked.get("top_options", [])
    if not shelters:
        progress.log("⚠️", "No shelter can take this food in time")
        return "No shelter can receive this food before it stops being safe. Nobody was sent.", None, calls

    vol = run("pick_volunteer", tools.pick_volunteer, pickup_lat=loc["lat"], pickup_lng=loc["lng"], plates=p["plates"])
    if "error" in vol:
        return "No volunteer is free right now. Try again in a few minutes.", None, calls
    volunteers = [vol["best"]] + vol.get("alternatives", [])

    items = p["items"] or ["Cooked food"]
    for s in shelters:
        for v in volunteers:
            reasoning = (f"{s['name']} can use {s['plates_it_can_use']} plates tonight and is {s['km']} km from the pickup. "
                         f"{v['name']} is the nearest free volunteer ({v['vehicle']}, {v['km_to_pickup']} km away).")
            out = run("create_dispatch", tools.create_dispatch, caterer_name=caterer_name, pickup_area=loc["area"],
                      pickup_lat=loc["lat"], pickup_lng=loc["lng"], items=items, plates=p["plates"],
                      contains_non_veg=p["non_veg"], deadline_24h=window["deadline"], minutes_left=window["minutes_left"],
                      shelter_id=s["shelter_id"], volunteer_id=v["volunteer_id"], reasoning=reasoning)
            if out.get("created"):
                donation = store.get_donation(out["donation_id"])
                drops = donation["route"]["drops"]
                summary = (f"Food: {', '.join(p['items']) or 'cooked food'} ({p['plates']} plates)\n"
                           f"Safe until: {window['deadline']}\n"
                           f"Goes to: {' and '.join(d['shelter']['name'] for d in drops)}\n"
                           f"Volunteer: {v['name']} ({v['vehicle']})")
                return summary, donation, calls
    return "No shelter and volunteer pair can make it in time. Nobody was sent.", None, calls


SAMPLE_HISTORY = [
    # (caterer, message, minutes before "now")
    ("Mehta Caterers", "90 plate veg pulao aur dal, College Road hall, 11:30 tak", 95),
    ("Shubh Mangal Lawns", "45 plate puran poli aur bhaji, Satpur, 11:45 tak", 70),
    ("Annapurna Caterers", "60 plate chole aur rice, Panchavati, 12 baje tak", 40),
]


def seed_history():
    """Fill the store with three delivered sample pickups from earlier tonight (marked as samples)."""
    for caterer, message, mins_ago in SAMPLE_HISTORY:
        _, donation, _ = _quiet_plan(message, caterer)
        if not donation:
            continue
        created = tools.now_ist() - timedelta(minutes=mins_ago)
        donation.update({
            "status": "DELIVERED",
            "sample": True,
            "created_at": created.isoformat(timespec="seconds"),
            "approved_at": (created + timedelta(minutes=2)).isoformat(timespec="seconds"),
            "delivered_at": (created + timedelta(minutes=35)).isoformat(timespec="seconds"),
            "approved_by": "Night dispatcher",
            "engine": {"mode": "sample", "label": "Sample data"},
        })
        store.save_donation(donation)


def _quiet_plan(message, caterer):
    """plan() without writing to any live progress log."""
    saved = progress._current["id"]
    progress._current["id"] = None
    try:
        return plan(message, caterer)
    finally:
        progress._current["id"] = saved
