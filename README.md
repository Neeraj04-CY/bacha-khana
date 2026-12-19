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
   - 🏠 ranks shelters that accept cooked food **and can be reached in time**, and explains which ones it ruled out
   - 🛵 picks the nearest free volunteer who can carry that many plates
   - 📄 fills in a **surplus-food donation record** modelled on the fields kept under FSSAI's *Recovery and Distribution of Surplus Food Regulations, 2019* (donor, distribution organisation, date, items, quantity, batch number)
3. **A human approves.** Nothing is sent until the caterer or volunteer lead taps **Approve**. Approval **locks the volunteer**, so two pickups can never claim the same person.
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
- **Guardrails:** the agent can only use shelter and volunteer IDs returned by the tools (an invented ID is rejected and the agent has to retry), it stops on unsafe food, and a human approves every pickup.

## Where AWS fits

- **Strands Agents (AWS open-source agent SDK)** is the core of the project: the agent loop, tool calling and the step trace shown in the UI all run on Strands.
- **Amazon Bedrock-ready:** set `BK_PROVIDER=bedrock` and the same agent runs on Amazon Bedrock (Claude Haiku) with no other code change (`backend/agent.py → build_model()`).
- The approval lock is a check-and-set on the donation record — the same pattern a **DynamoDB conditional write** would enforce in a deployed version.

**Honest note:** our new AWS account was suspended during the hackathon, so this submission runs locally with Strands Agents and the Gemini API as the model provider. Running locally with AWS open-source tools is allowed by the Winter Hacks rules.

## Data — what is real and what isn't

| Part | Status |
|---|---|
| Reading the message, choosing tools, reasoning | Real, live LLM calls |
| Distances, travel time, safe window, capacity, FSSAI record, approval lock | Real logic |
| Shelters and volunteers | **Sample data** for a Nashik pilot (`backend/seed/`) |
| Area coordinates | Approximate centre points of Nashik areas |
| Clock in the demo | Set with `DEMO_NOW` so the demo looks like a wedding night |

In production, the shelter and volunteer lists would come from partner chapters (for example Robin Hood Army or Feeding India). Adding a city means adding its shelters and areas.

## Run it

Requirements: Python 3.12+ and a Gemini API key (free from Google AI Studio).

```powershell
cd backend
python -m venv .venv
.venv\Scripts\activate          # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
$env:GEMINI_API_KEY="your-key"  # macOS/Linux: export GEMINI_API_KEY=your-key
$env:DEMO_NOW="22:40"           # optional: pretend it's 10:40 PM
uvicorn api:app --port 8000
```

Open **http://localhost:8000** for the app, or **http://localhost:8000/docs** to try every endpoint.
`python run_tests.py` runs the 10 messy test messages in `backend/test_messages.txt` through the agent.

## Project structure

```
backend/
  agent.py        Strands agent: system prompt, model choice, step trace
  tools.py        the 5 tools (location, safe window, shelters, volunteer, dispatch + FSSAI record)
  store.py        donations store + approval lock
  progress.py     live step log for the UI
  api.py          FastAPI endpoints + serves the web app
  seed/           sample shelters and volunteers (Nashik pilot)
  run_tests.py    runs test_messages.txt through the agent
frontend/
  index.html      the web app (single file, Leaflet map)
```

## AI tools we used

- **Claude (Anthropic)** — coding assistant for the backend, the web app and this README.
- **Google Gemini API** — the model the agent runs on at runtime.

## What we'd build next

- Real partner data: shelter needs and volunteer availability from Robin Hood Army / Feeding India chapters
- WhatsApp Business integration so caterers can message the agent directly
- Deploy on AWS: Lambda + DynamoDB conditional writes + Amplify, with Bedrock as the model

## Credits and licences

- Map: [Leaflet](https://leafletjs.com) (BSD-2-Clause) with map data © [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors (ODbL)
- Wedding food-waste figures: Feeding India, as reported by [Food Tank](https://foodtank.com/?p=27150) and [Down To Earth](https://www.downtoearth.org.in/news/now-there-s-a-way-to-offset-food-wasted-at-weddings-62466)
- FSSAI regulation: [Food Safety and Standards (Recovery and Distribution of Surplus Food) Regulations, 2019](https://www.fssai.gov.in/upload/uploadfiles/files/Press_Release_Gazette_Notification_Surplus_Food_06_08_2019.pdf)

## Team

Neeraj Patil ([@Neeraj04-CY](https://github.com/Neeraj04-CY)) · _teammate name here_
