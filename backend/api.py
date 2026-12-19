"""Bacha Khana API. Run:  uvicorn api:app --reload --port 8000
Then open http://localhost:8000/docs to try every endpoint in the browser.
"""
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

import store
from agent import run_dispatch

app = FastAPI(title="Bacha Khana API")
app.add_middleware(
    CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"]
)


class DispatchIn(BaseModel):
    message: str
    caterer_name: str = "Caterer"


class ApproveIn(BaseModel):
    approver: str = "Caterer"


@app.post("/dispatch")
def dispatch(body: DispatchIn):
    """Send the caterer's message to the agent. Returns summary, agent steps and the PENDING donation."""
    try:
        return run_dispatch(body.message, body.caterer_name)
    except Exception as e:  # show model/API errors in the UI instead of a blank 500
        raise HTTPException(status_code=502, detail=f"Agent failed: {e}")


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
