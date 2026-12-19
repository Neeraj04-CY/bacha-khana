"""Bacha Khana data store.

Seed data (shelters, volunteers) comes from JSON files in seed/.
Donations are saved to data/donations.json.

claim() is the "lock": a volunteer can only be on one approved pickup at a time,
and a donation can only be approved once. (On AWS this would be a DynamoDB
conditional write; locally it is a threading lock around a check-and-set.)
"""
import json
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path

BASE = Path(__file__).parent
SEED_DIR = BASE / "seed"
DATA_DIR = BASE / "data"
DATA_DIR.mkdir(exist_ok=True)
DONATIONS_FILE = DATA_DIR / "donations.json"

IST = timezone(timedelta(hours=5, minutes=30))
_lock = threading.Lock()


def _load(path):
    return json.loads(path.read_text(encoding="utf-8"))


SHELTERS = _load(SEED_DIR / "shelters.json")
VOLUNTEERS = _load(SEED_DIR / "volunteers.json")


def shelter_by_id(shelter_id):
    return next((s for s in SHELTERS if s["id"] == shelter_id), None)


def volunteer_by_id(volunteer_id):
    return next((v for v in VOLUNTEERS if v["id"] == volunteer_id), None)


def _read():
    if DONATIONS_FILE.exists():
        return _load(DONATIONS_FILE)
    return {}


def _write(donations):
    DONATIONS_FILE.write_text(
        json.dumps(donations, indent=2, ensure_ascii=False), encoding="utf-8"
    )


def now_iso():
    return datetime.now(IST).isoformat(timespec="seconds")


def save_donation(record):
    with _lock:
        donations = _read()
        donations[record["id"]] = record
        _write(donations)
    return record


def list_donations():
    return sorted(_read().values(), key=lambda r: r["created_at"], reverse=True)


def get_donation(donation_id):
    return _read().get(donation_id)


def busy_volunteer_ids():
    """Volunteers already on an approved pickup that is not delivered yet."""
    return {
        r["volunteer"]["id"]
        for r in _read().values()
        if r["status"] == "APPROVED"
    }


def claim(donation_id, approver):
    """Approve a pending donation and lock its volunteer. Returns (ok, record_or_reason)."""
    with _lock:
        donations = _read()
        record = donations.get(donation_id)
        if record is None:
            return False, "Donation not found"
        if record["status"] != "PENDING":
            return False, f"Already {record['status']}"
        volunteer_id = record["volunteer"]["id"]
        for other in donations.values():
            if other["status"] == "APPROVED" and other["volunteer"]["id"] == volunteer_id:
                return False, f"{record['volunteer']['name']} is already on pickup {other['id']}"
        record["status"] = "APPROVED"
        record["approved_by"] = approver
        record["approved_at"] = now_iso()
        _write(donations)
        return True, record


def set_status(donation_id, status):
    with _lock:
        donations = _read()
        record = donations.get(donation_id)
        if record is None:
            return None
        record["status"] = status
        record[f"{status.lower()}_at"] = now_iso()
        _write(donations)
        return record


def reset_donations():
    """Clear all donations (used before recording the demo)."""
    with _lock:
        _write({})
