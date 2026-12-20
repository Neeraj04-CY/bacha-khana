"""Bacha Khana API + website.

Run:   uvicorn api:app --port 8000
Open:  http://localhost:8000        (the website)
       http://localhost:8000/docs   (try every endpoint)
"""
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

import logging

import fallback
import progress
import store
from agent import run_dispatch
from tools import now_ist

FRONTEND = Path(__file__).resolve().parent.parent / "frontend" / "index.html"

log = logging.getLogger("bacha_khana")
logging.basicConfig(level=logging.INFO)

app = FastAPI(title="Bacha Khana API")
app.add_middleware(
    CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"]
)


class DispatchIn(BaseModel):
    message: str = Field(min_length=3, max_length=1000)
    caterer_name: str = Field(default="Caterer", max_length=80)
    run_id: str | None = Field(default=None, max_length=64)


class ApproveIn(BaseModel):
    approver: str = Field(default="Caterer", max_length=80)


@app.get("/", include_in_schema=False)
def website():
    if not FRONTEND.exists():
        raise HTTPException(404, f"Website file not found at {FRONTEND}")
    return FileResponse(FRONTEND)


@app.post("/dispatch")
def dispatch(body: DispatchIn):
    """Send the caterer's message to the agent. Returns summary, agent steps and the PENDING donation."""
    try:
        return run_dispatch(body.message, body.caterer_name, body.run_id)
    except Exception:  # log the raw error here; the dispatcher only sees a short, friendly message
        log.exception("Dispatch failed")
        raise HTTPException(status_code=502, detail="The planner couldn't finish this one. Nothing was sent. Try again.")


@app.get("/progress/{run_id}")
def get_progress(run_id: str):
    """Live steps for a running dispatch (the website polls this)."""
    return progress.get(run_id)


@app.get("/health")
def health():
    """Quick check that the server, model settings and data are in place."""
    import os
    from agent import model_chain, provider as model_provider

    provider = model_provider()
    return {
        "ok": True,
        "agent_framework": "Strands Agents",
        "model_provider": provider,
        "models": model_chain(),
        "aws_region": os.environ.get("AWS_REGION", "us-east-1"),
        "fallback": "rule-based backup planner" if os.environ.get("BK_FALLBACK", "on").lower() != "off" else "off",
        "api_key_set": bool(os.environ.get("GEMINI_API_KEY")) or provider == "bedrock",
        "demo_clock": os.environ.get("DEMO_NOW"),
        "shelters": len(store.SHELTERS),
        "volunteers": len(store.VOLUNTEERS),
        "donations": len(store.list_donations()),
    }


@app.get("/clock")
def clock():
    """The time the agent uses (respects DEMO_NOW)."""
    return {"now": now_ist().strftime("%H:%M")}


@app.get("/donations")
def donations():
    return store.list_donations()


@app.get("/donations/{donation_id}")
def donation(donation_id: str):
    record = store.get_donation(donation_id)
    if record is None:
        raise HTTPException(404, "Donation not found")
    return record


@app.post("/donations/{donation_id}/approve")
def approve(donation_id: str, body: ApproveIn):
    """Human-in-the-loop: nobody is sent until a person approves. Locks the volunteer."""
    ok, result = store.claim(donation_id, body.approver)
    if not ok:
        raise HTTPException(status_code=409, detail=result)
    return result


@app.post("/donations/{donation_id}/delivered")
def delivered(donation_id: str):
    record = store.set_status(donation_id, "DELIVERED")
    if record is None:
        raise HTTPException(404, "Donation not found")
    return record


@app.post("/donations/{donation_id}/reject")
def reject(donation_id: str):
    record = store.set_status(donation_id, "REJECTED")
    if record is None:
        raise HTTPException(404, "Donation not found")
    return record


@app.post("/reset")
def reset(samples: bool = True):
    """Clear all pickups and restore three delivered sample pickups from earlier tonight.
    Use /reset?samples=false for a completely empty board."""
    store.reset_donations()
    if samples:
        fallback.seed_history()
    return {"ok": True, "pickups": len(store.list_donations())}


@app.get("/stats")
def stats():
    records = store.list_donations()
    delivered_records = [r for r in records if r["status"] == "DELIVERED"]
    return {
        "meals_saved": sum(r["plates"] for r in delivered_records),
        "pickups_delivered": len(delivered_records),
        "shelters_reached": len({d["shelter"]["id"] for r in delivered_records for d in r.get("route", {}).get("drops", [])}),
        "pending": sum(1 for r in records if r["status"] == "PENDING"),
        "on_the_way": sum(1 for r in records if r["status"] == "APPROVED"),
    }


@app.get("/shelters")
def shelters():
    return store.SHELTERS


@app.get("/volunteers")
def volunteers():
    return store.VOLUNTEERS
