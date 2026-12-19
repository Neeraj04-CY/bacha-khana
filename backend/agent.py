"""The Bacha Khana dispatcher agent (Strands Agents + Gemini)."""
import os

from strands import Agent
from strands.models.gemini import GeminiModel

import progress
import store
from tools import ALL_TOOLS

MODEL_ID = os.environ.get("BK_MODEL", "gemini-3.5-flash")

SYSTEM_PROMPT = """You are Bacha Khana, the night dispatcher for leftover wedding food in Nashik, India.
A caterer sends a messy message (Hinglish, Marathi, English, typos) about cooked food left over after a wedding.

Work in this order:
1. Read the message: dishes, number of plates (servings), pickup place, and the time it is available until.
   Rotis/puris are items, not plates. At a wedding at night, "11:30" means 23:30 and "12" means 00:00.
2. Call locate_pickup with the pickup place. If it is not found, choose the closest known area and say so.
3. Call safe_window with the time. If status is EXPIRED, STOP: say the food must not be redistributed, and do not create a dispatch.
4. Call rank_shelters, then pick_volunteer.
5. Call create_dispatch exactly once with the best shelter and volunteer, plus a short reasoning.

Rules:
- Only use shelters and volunteers returned by the tools. Never invent names, IDs or numbers.
- If the number of plates or the pickup time is missing, do not guess: do not dispatch, and reply with one short question for the caterer.
- Final reply: 4 short lines - Food, Safe until, Shelter (and why), Volunteer.
"""


def build_model():
    """Gemini by default. Set BK_PROVIDER=bedrock to run the same agent on Amazon Bedrock."""
    if os.environ.get("BK_PROVIDER") == "bedrock":
        from strands.models import BedrockModel  # needs an active AWS account with Bedrock access

        return BedrockModel(
            model_id=os.environ.get("BK_BEDROCK_MODEL", "us.anthropic.claude-haiku-4-5-20251001-v1:0"),
            region_name=os.environ.get("AWS_REGION", "us-east-1"),
            temperature=0.1,
        )
    return GeminiModel(
        client_args={"api_key": os.environ["GEMINI_API_KEY"]},
        model_id=MODEL_ID,
        params={"temperature": 0.1},
    )


def build_agent():
    model = build_model()
    return Agent(model=model, system_prompt=SYSTEM_PROMPT, tools=ALL_TOOLS, callback_handler=None)


def extract_trace(messages):
    """Turn the agent's conversation into a simple list of steps for the 'agent thinking' panel."""
    trace = []
    for msg in messages:
        for block in msg.get("content", []):
            if "toolUse" in block:
                use = block["toolUse"]
                trace.append({"type": "tool_call", "tool": use.get("name"), "input": use.get("input")})
            elif "toolResult" in block:
                result = block["toolResult"]
                outputs = [c.get("json", c.get("text")) for c in result.get("content", [])]
                trace.append({"type": "tool_result", "status": result.get("status"), "output": outputs})
    return trace


def run_dispatch(message, caterer_name="Caterer", run_id=None):
    if run_id:
        progress.start(run_id)
    progress.log("🧠", "Reading the caterer's message...")
    try:
        before = {r["id"] for r in store.list_donations()}
        agent = build_agent()
        result = agent(f"Caterer name: {caterer_name}\nMessage: {message}")
        new = [r for r in store.list_donations() if r["id"] not in before]
        if new:
            progress.log("✅", "Proposal ready - waiting for a human to approve")
        else:
            progress.log("💬", "No pickup created - see the agent's reply")
    finally:
        if run_id:
            progress.finish(run_id)
    return {
        "summary": str(result).strip(),
        "trace": extract_trace(agent.messages),
        "donation": new[0] if new else None,
    }


if __name__ == "__main__":
    import json

    sample = "120 plate dal makhani, paneer aur 300 roti bache hai, Gangapur Road lawns, 11:30 tak le jao"
    out = run_dispatch(sample, caterer_name="Shree Caterers")
    print("\n=== SUMMARY ===\n" + out["summary"])
    print("\n=== STEPS ===")
    for step in out["trace"]:
        if step["type"] == "tool_call":
            print(f"-> {step['tool']}({json.dumps(step['input'], ensure_ascii=False)})")
    print("\n=== DONATION RECORD ===")
    print(json.dumps(out["donation"], indent=2, ensure_ascii=False))
