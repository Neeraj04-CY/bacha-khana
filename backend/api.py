"""Bacha Khana API + website.

Run:   uvicorn api:app --port 8000
Open:  http://localhost:8000        (the website)
       http://localhost:8000/docs   (try every endpoint)
"""
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel

import progress
import store
from agent import run_dispatch
from tools import now_ist

FRONTEND = Path(__file__).resolve().parent.parent / "frontend" / "index.html"

app = FastAPI(title="Bacha Khana API")
app.add_middleware(
    CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"]
)


class DispatchIn(BaseModel):
    message: str
    caterer_name: str = "Caterer"
    run_id: str | None = None


class ApproveIn(BaseModel):
    approver: str = "Caterer"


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
    except Exception as e:  # show model/API errors in the UI instead of a blank 500
        raise HTTPException(status_code=502, detail=f"Agent failed: {e}")


@app.get("/progress/{run_id}")
def get_progress(run_id: str):
    """Live steps for a running dispatch (the website polls this)."""
    return progress.get(run_id)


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
def reset():
    """Clear all donations - run this right before recording the demo."""
    store.reset_donations()
    return {"ok": True}


@app.get("/stats")
def stats():
    delivered_records = [r for r in store.list_donations() if r["status"] == "DELIVERED"]
    return {
        "meals_saved": sum(r["plates"] for r in delivered_records),
        "pickups_delivered": len(delivered_records),
    }


@app.get("/shelters")
def shelters():
    return store.SHELTERS


@app.get("/volunteers")
def volunteers():
    return store.VOLUNTEERS
