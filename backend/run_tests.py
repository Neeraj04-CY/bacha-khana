"""Run every message in test_messages.txt through the real agent and print a summary table.

Usage (PowerShell, inside backend with the venv active):
    $env:DEMO_NOW="22:40"
    python run_tests.py

Each message makes ~6 model calls, so there is a pause between messages to stay under
the free-tier rate limit. Expect 5-10 minutes for all 11.
What to check:
  - Messages 8 (no plates/time) and 9 (9 PM, already unsafe) must create NO pickup.
  - Every other message should create a PENDING pickup with a sensible shelter.
  - Message 11 (chicken biryani) must NOT go to a veg-only shelter.
"""
import time
from pathlib import Path

import store
from agent import run_dispatch

PAUSE_SECONDS = 20

messages = [
    line.strip()
    for line in Path(__file__).with_name("test_messages.txt").read_text(encoding="utf-8").splitlines()
    if line.strip()
]

store.reset_donations()
rows = []
for i, msg in enumerate(messages, 1):
    print(f"\n[{i}/{len(messages)}] {msg}")
    try:
        out = run_dispatch(msg, caterer_name=f"Test Caterer {i}")
        d = out["donation"]
        if d:
            rows.append((i, "PICKUP", f"{d['plates']} plates -> {d['shelter']['name']} by {d['volunteer']['name']}, safe until {d['safe_until']}"))
        else:
            rows.append((i, "NO PICKUP", out["summary"].replace("\n", " ")[:110]))
        # approve nothing during tests, so volunteers stay free for every message
    except Exception as e:  # keep going if one message fails
        rows.append((i, "ERROR", str(e)[:110]))
    print("   ->", rows[-1][1], "|", rows[-1][2])
    if i < len(messages):
        time.sleep(PAUSE_SECONDS)

print("\n=========== RESULTS ===========")
for i, kind, text in rows:
    print(f"{i:>2}. {kind:<9} {text}")
store.reset_donations()
print("\n(Test pickups cleared so the demo starts clean.)")
