"""The Bacha Khana dispatcher agent (Strands Agents)."""
import logging
import os
import time

from strands import Agent

import fallback
import progress
import store
from tools import ALL_TOOLS

MODEL_ID = os.environ.get("BK_MODEL", "gemini-3.5-flash,gemini-2.5-flash,gemini-2.5-flash-lite")
RETRIES_PER_MODEL = 2   # transient errors (503, overloaded): retry with backoff
log = logging.getLogger("bacha_khana")

SYSTEM_PROMPT = """You are Bacha Khana, the night dispatcher for leftover wedding food in Nashik, India.
A caterer sends a messy message (Hinglish, Marathi, English, typos) about cooked food left over after a wedding.

Work in this order:
1. Read the message: dishes, number of plates (servings), pickup place, the time it is available until,
   and whether ANY dish is non-veg (chicken, mutton, fish, egg, meat; plain "biryani" with no "veg" counts as non-veg).
   Rotis/puris/naan are items, not plates. At a wedding at night, "11:30" means 23:30 and "12" means 00:00.
2. Call locate_pickup with the pickup place. If not found, call it again with the closest known area and say so.
3. Call safe_window with the time. If status is EXPIRED, STOP: say the food must not be redistributed, and do not create a dispatch.
4. Call rank_shelters (with contains_non_veg), then pick_volunteer.
5. Call create_dispatch once with the best shelter and volunteer. The route, timing and any split across a
   second shelter are planned in code. If it returns an error about the volunteer or shelter, fix it using the
   alternatives from the earlier tools and call create_dispatch again.

Rules:
- Only use shelters and volunteers returned by the tools. Never invent names, IDs or numbers.
- If the number of plates or the pickup time is missing, do not guess: do not dispatch, and reply with one short question for the caterer.
- Final reply: 4 short lines - Food, Safe until, Where it goes (and why), Volunteer.
"""


def provider():
    return os.environ.get("BK_PROVIDER", "gemini").lower()


def model_chain():
    """Models to try, in order. BK_MODEL can list several, comma-separated, e.g.
    "gemini-3.5-flash,gemini-2.5-flash,gemini-2.5-flash-lite". Each Gemini model has its own
    free-tier daily quota, so when one runs out the next one takes over."""
    if provider() == "bedrock":
        return [os.environ.get("BK_BEDROCK_MODEL", "us.anthropic.claude-haiku-4-5-20251001-v1:0")]
    return [m.strip() for m in MODEL_ID.split(",") if m.strip()]


def build_model(model_id=None):
    """Gemini by default. Set BK_PROVIDER=bedrock to run the same agent on Amazon Bedrock."""
    model_id = model_id or model_chain()[0]
    if provider() == "bedrock":
        from strands.models import BedrockModel  # needs an AWS account with Bedrock model access

        return BedrockModel(
            model_id=model_id,
            region_name=os.environ.get("AWS_REGION", "us-east-1"),
            temperature=0.1,
        )

    from strands.models.gemini import GeminiModel

    return GeminiModel(
        client_args={"api_key": os.environ["GEMINI_API_KEY"]},
        model_id=model_id,
        params={"temperature": 0.1},
    )


def build_agent(model_id=None):
    return Agent(model=build_model(model_id), system_prompt=SYSTEM_PROMPT, tools=ALL_TOOLS, callback_handler=None)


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


def _kind(error):
    """Classify a model error: 'quota' (move to the next model), 'transient' (retry), or 'fatal'."""
    text = str(error).upper()
    if any(k in text for k in ("PER DAY", "PERDAY", "QUOTA", "BILLING", "API KEY NOT VALID", "API_KEY_INVALID", "PERMISSION_DENIED", "KEYERROR", "GEMINI_API_KEY", "CREDENTIALS")):
        return "quota"
    if any(k in text for k in ("429", "RESOURCE_EXHAUSTED", "503", "UNAVAILABLE", "OVERLOADED", "500 INTERNAL", "DEADLINE", "TIMEOUT")):
        return "transient"
    return "fatal"


FRIENDLY = {
    "quota": "the AI model's free quota is used up",
    "transient": "the AI model is busy",
    "fatal": "the AI model returned an error",
}


def _usage(result):
    try:
        u = result.metrics.accumulated_usage
        return {"input_tokens": u.get("inputTokens"), "output_tokens": u.get("outputTokens"), "cycles": result.metrics.cycle_count}
    except Exception:
        return None


def run_dispatch(message, caterer_name="Caterer", run_id=None):
    """Plan a pickup. Tries the Strands agent on each configured model; if every model fails,
    falls back to the rule-based planner so the dispatcher is never left with a dead end.
    Raw provider errors are logged on the server only."""
    if run_id:
        progress.start(run_id)
    progress.log("🧠", "Reading the caterer's message...")
    started = time.time()
    before = {r["id"] for r in store.list_donations()}
    engine = {"framework": "Strands Agents", "provider": provider(), "attempts": []}
    summary, trace, donation, usage = "", [], None, None
    try:
        done = False
        for model_id in model_chain():
            for attempt in range(1, RETRIES_PER_MODEL + 1):
                agent = None
                try:
                    if provider() != "bedrock" and not os.environ.get("GEMINI_API_KEY"):
                        raise RuntimeError("GEMINI_API_KEY is not set")
                    agent = build_agent(model_id)
                    result = agent(f"Caterer name: {caterer_name}\nMessage: {message}")
                    summary, trace, usage = str(result).strip(), extract_trace(agent.messages), _usage(result)
                    engine.update(mode="agent", model=model_id)
                    engine["attempts"].append({"model": model_id, "ok": True})
                    done = True
                    break
                except Exception as e:
                    kind = _kind(e)
                    log.warning("Model %s failed (%s): %s", model_id, kind, e)
                    engine["attempts"].append({"model": model_id, "ok": False, "reason": FRIENDLY[kind]})
                    created = [r for r in store.list_donations() if r["id"] not in before]
                    if created:  # the agent already made the plan; keep it
                        summary = "Plan created. (The model stopped before writing its summary.)"
                        trace = extract_trace(agent.messages) if agent else []
                        engine.update(mode="agent", model=model_id)
                        done = True
                        break
                    if kind == "transient" and attempt < RETRIES_PER_MODEL:
                        wait = 3 * 2 ** (attempt - 1)
                        progress.log("⏳", f"The AI model is busy - retrying in {wait} seconds")
                        time.sleep(wait)
                        continue
                    if len(model_chain()) > 1 and model_id != model_chain()[-1]:
                        progress.log("🔁", f"{model_id} is unavailable ({FRIENDLY[kind]}) - trying the next model")
                    break
            if done:
                break
        if not done:
            reason = engine["attempts"][-1]["reason"] if engine["attempts"] else "no model configured"
            if os.environ.get("BK_FALLBACK", "on").lower() == "off":
                raise RuntimeError(reason)
            summary, _, calls = fallback.plan(message, caterer_name, reason)
            trace = [{"type": "tool_call", "tool": c["tool"], "input": c["input"]} for c in calls]
            engine.update(mode="rules", model="rule-based backup planner", reason=reason)
        new = [r for r in store.list_donations() if r["id"] not in before]
        donation = new[0] if new else None
        if donation:
            donation["engine"] = {k: engine.get(k) for k in ("mode", "model", "provider")}
            store.save_donation(donation)
            progress.log("✅", "Proposal ready - waiting for a person to approve")
        else:
            progress.log("💬", "No pickup created - see the reply")
    finally:
        if run_id:
            progress.finish(run_id)
    return {
        "summary": summary,
        "trace": trace,
        "donation": donation,
        "seconds": round(time.time() - started, 1),
        "engine": engine,
        "usage": usage,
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
    print(f"\n({out['seconds']} s)")
