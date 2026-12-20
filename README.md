# Bacha Khana — the 11 PM dispatcher for leftover wedding food

**Winter Hacks 2026 · Bharat Builds Tour (WeMakeDevs × AWS Builder Center)**
Built with **Strands Agents**, the AWS open-source agent SDK.

> Every wedding night in India, cooked food is thrown away within two hours of a shelter that needs it.
> Bacha Khana turns one messy message from the caterer into a safe, approved pickup — before the food spoils.

---

## The problem

Winter is peak wedding season in India (roughly November to February). According to the NGO Feeding India, **10–20% of the food served at Indian weddings is wasted**.

Groups like Robin Hood Army and Feeding India already collect wedding leftovers — but through **forms filled in before the wedding**. Nothing handles the moment that actually happens: it's 11 PM, the guests have left, the caterer has 120 plates of dal makhani, and the food has about two hours before it is no longer safe to serve. Nobody knows which shelter needs it tonight, who can carry it, or whether there's still time.

**Who it's for:** the caterer at 11 PM (and the volunteer lead who coordinates pickups).

## What it does

1. **The caterer sends one message, the way they really write it** — Hinglish, Marathi, typos:
   `120 plate dal makhani, paneer aur 300 roti bache hai, Gangapur Road lawns, 11:30 tak le jao`
2. **A Strands agent works it out, step by step** (shown live in the UI):
   - 📍 finds the pickup location
   - ⏱️ works out the **safe window**: the earlier of the caterer's time and a conservative 120-minute limit for cooked food. If the food is already past it, the agent **refuses to dispatch**.
   - 🏠 ranks shelters that accept cooked food, respect **veg-only kitchens** (chicken biryani never goes to a veg-only annachhatra) **and can be reached in time**, balancing how many plates each can use against distance, and explains which ones it ruled out
   - 🛵 picks the nearest free volunteer who can carry that many plates
   - 🚚 plans the **exact route in code**: volunteer → venue → shelter, with arrival times and minutes to spare. If one shelter can't use every plate, it **splits the food across a second shelter** on the same trip; if the volunteer can't make it in time, the agent is told to try another one
   - 📄 fills in a **surplus-food donation record** with fields aligned with FSSAI's surplus-food guidance (*Recovery and Distribution of Surplus Food Regulations, 2019*): donor, distribution organisation, date, items, quantity, batch number. It is a record-keeping aid, not a legal compliance certificate.
3. **A human approves.** Nothing is sent until the dispatcher slides **Approve and dispatch**. Approval **locks the volunteer**, so two pickups can never claim the same person.
4. The volunteer gets the pickup on WhatsApp, the food is delivered, and the **meals-saved** counter goes up.

If the message is missing the number of plates or the time, the agent **asks one question instead of guessing**.

## How it works

```mermaid
flowchart LR
    C[Caterer message<br/>Hinglish / Marathi] --> UI[Web app]
    UI -->|POST /dispatch| API[FastAPI]
    API --> A[Strands Agent<br/>dispatcher]
    A -->|reasons + calls tools| T1[locate_pickup]
    A --> T2[safe_window]
    A --> T3[rank_shelters]
    A --> T4[pick_volunteer]
    A --> T5[create_dispatch<br/>+ FSSAI record]
    T5 --> S[(Donations store)]
    UI -->|polls /progress| API
    UI -->|Approve| L{Volunteer lock<br/>check-and-set}
    L --> S
```

- **The model reasons, the tools calculate.** The LLM reads the message and decides which tool to call next; distances, travel times, the safe window and capacity checks are exact Python, so the model never invents numbers.
- **Guardrails:** the agent can only use shelter and volunteer IDs returned by the tools (an invented ID is rejected and the agent has to retry), non-veg food is blocked from veg-only shelters in code, it stops on unsafe food, and a human approves every pickup.
- **Never a dead end:** a busy model is retried with exponential backoff; a model whose quota is used up hands over to the next model in `BK_MODEL` (each Gemini model has its own free quota); if every model fails, a **rule-based backup planner** (`backend/fallback.py`) reads the message with plain rules and calls the **same five tools**, so the plan has the same checks. The UI says which one planned it. Raw provider errors are logged on the server only; the dispatcher sees a short message and a **Try again** button.
- **Under the hood:** the console's *Run details* drawer shows the framework, the model (or backup) that ran, every tool call with its inputs, the step timings and token use. `GET /health` shows the same setup.
- **Tested:** `backend/tests/` has 27 automated tests: the safe window, ranking, veg-only rules, route splitting, the approval lock, rejected IDs, the backup parser on messy Hinglish/Marathi messages, and the fallback when the model quota is used up (`python -m pytest -q`, no AI calls needed).

## Where AWS fits

- **Strands Agents (AWS open-source agent SDK)** is the core of the project: the agent loop, tool calling and the step trace shown in the UI all run on Strands.
- **Amazon Bedrock:** when AWS credentials are set, the agent's model is **Amazon Nova 2 Lite on Amazon Bedrock** (`us.amazon.nova-2-lite-v1:0`, us-east-1), called through Strands' `BedrockModel`. Gemini models come next in the chain, and the rule-based backup is last (`backend/agent.py → model_chain()`). `python check_bedrock.py` checks the Bedrock connection in one call.
- The approval lock is a check-and-set on the donation record — the same pattern a **DynamoDB conditional write** would enforce in a deployed version.

**Honest note:** our AWS accounts were unavailable during the hackathon (one suspended, one closed), so Bedrock was not run for the demo. The app runs locally (allowed by the Winter Hacks rules): the model chain is Bedrock when AWS keys are set, then Gemini, then the rule-based backup. In the demo video the Gemini free quota was used up, so the rule-based backup planned the pickups. The UI and *Run details* always show which one planned each pickup.

## Data — what is real and what isn't

| Part | Status |
|---|---|
| Reading the message, choosing tools, reasoning | Live LLM calls when a model is available; otherwise the rule-based backup (labelled in the UI, and used in the demo video) |
| Distances, travel time, safe window, capacity, FSSAI record, approval lock | Real logic |
| Shelters and volunteers | **Sample data** for a Nashik pilot (`backend/seed/`) |
| Area coordinates | Approximate centre points of Nashik areas |
| Clock in the demo | Set with `DEMO_NOW` so the demo looks like a wedding night |
| Earlier pickups after **Reset demo data** | Three **sample** delivered pickups, labelled "Sample" in the table |

In production, the shelter and volunteer lists would come from partner chapters (for example Robin Hood Army or Feeding India). Adding a city means adding its shelters and areas.

## Run it

Requirements: Python 3.12+ and either AWS credentials with Amazon Bedrock access (recommended) or a Gemini API key. With neither, the rule-based backup still plans every pickup.

```powershell
cd backend
python -m venv .venv
.venv\Scripts\activate          # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
$env:GEMINI_API_KEY="your-key"  # macOS/Linux: export GEMINI_API_KEY=your-key
$env:DEMO_NOW="22:40"           # optional: pretend it's 10:40 PM
# Amazon Bedrock (recommended): AWS keys of an IAM user with Bedrock access, region us-east-1
$env:AWS_ACCESS_KEY_ID="..."; $env:AWS_SECRET_ACCESS_KEY="..."; $env:AWS_REGION="us-east-1"
python check_bedrock.py         # should print: OK: Bedrock is working
# optional backup models / settings
$env:BK_MODEL="gemini-3.5-flash,gemini-2.5-flash,gemini-2.5-flash-lite"
$env:BK_BEDROCK_MODEL="us.amazon.nova-2-lite-v1:0"   # or global.amazon.nova-2-lite-v1:0
uvicorn api:app --port 8000
```

Open **http://localhost:8000** for the app, or **http://localhost:8000/docs** to try every endpoint.
`python run_tests.py` runs the 11 messy test messages in `backend/test_messages.txt` through the real agent.
`pip install pytest` then `python -m pytest -q` runs the logic tests (no AI calls).
`POST /reset` clears the board and restores three sample pickups (`/reset?samples=false` for an empty board).
Set `BK_FALLBACK=off` to turn the rule-based backup off.

## Project structure

```
backend/
  agent.py        Strands agent: system prompt, model chain (Bedrock, Gemini), retries, step trace
  check_bedrock.py  one-call check that Amazon Bedrock works
  fallback.py     rule-based backup planner (same tools) + sample pickups for the demo
  tools.py        the 5 tools (location, safe window, shelters, volunteer, dispatch + FSSAI record)
  store.py        donations store + approval lock
  progress.py     live step log for the UI
  api.py          FastAPI endpoints + serves the web app
  seed/           sample shelters and volunteers (Nashik pilot)
  run_tests.py    runs test_messages.txt through the agent
  tests/          automated tests: tools, approval lock, backup planner, quota fallback
frontend/
  index.html      the dispatch console (single file, Leaflet map, no build step)
```

## AI tools we used

- **Claude (Anthropic)** — coding assistant for the backend, the web app and this README.
- **Amazon Nova 2 Lite on Amazon Bedrock** and **Google Gemini API**: the models the agent runs on at runtime.

## What we'd build next

- Real partner data: shelter needs and volunteer availability from Robin Hood Army / Feeding India chapters
- WhatsApp Business integration so caterers can message the agent directly
- Deploy on AWS: Lambda + DynamoDB conditional writes for the volunteer lock + Amplify, with Bedrock as the model
- SNS or WhatsApp notification to the volunteer on approval

## Credits and licences

- Map: [Leaflet](https://leafletjs.com) (BSD-2-Clause) with map data © [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors (ODbL)
- Font: Inter (Rasmus Andersson), via Google Fonts (SIL Open Font License)
- Thali logo and illustrations: drawn in SVG for this project
- Wedding food-waste figures: Feeding India, as reported by [Food Tank](https://foodtank.com/?p=27150) and [Down To Earth](https://www.downtoearth.org.in/news/now-there-s-a-way-to-offset-food-wasted-at-weddings-62466)
- FSSAI regulation: [Food Safety and Standards (Recovery and Distribution of Surplus Food) Regulations, 2019](https://www.fssai.gov.in/upload/uploadfiles/files/Press_Release_Gazette_Notification_Surplus_Food_06_08_2019.pdf)

## Team Cold Zero

Neeraj Patil ([@Neeraj04-CY](https://github.com/Neeraj04-CY)) and Gauri Bagad
