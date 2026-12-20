# Demo video script (under 3:00)

**Before recording**
1. Start the server with the wedding-night clock:
   `$env:DEMO_NOW="22:40"` then `uvicorn api:app --port 8000`
2. Open http://localhost:8000 and click **Reset demo data** (footer). The board now shows 3 sample pickups from earlier tonight.
3. Browser zoom 90%, close other tabs, turn off notifications.
4. Run **one** sample message before recording so the model is warm. Each run uses a few model requests, so don't burn the free quota on practice runs.
5. Record with OBS or Xbox Game Bar (Win + G).

If the AI model's quota runs out mid-recording, the console still works: the rule-based backup plans it and the trace says so. For the main shot, show a real **Amazon Bedrock** run: the trace shows the badges *Strands Agents* and *Amazon Bedrock*.

---

### 0:00-0:20 · The problem (hero)
> "It's 11 PM at a Nashik wedding. The guests have left and the caterer has 120 plates of dal makhani. Feeding India says 10 to 20 percent of wedding food is wasted, and winter is peak wedding season. A shelter nearby needs it tonight, but nobody can coordinate it in the next two hours."

### 0:20-0:40 · How it works
Scroll to **How it works**. Point at the five steps and the three notes.
> "Bacha Khana is a dispatch console. A caterer's WhatsApp message goes in, a Strands agent plans the pickup by calling five tools, and a person approves before anyone moves. The AI reads the messy message; plain code does every number: distance, the two-hour safe window, capacity."

### 0:40-1:25 · The agent at work
In the **Dispatch console**, point at the four-step bar. Click the sample **Hinglish, Gangapur Road**, then **Plan the pickup**.
> "The caterer writes the way they actually write: Hinglish, typos, no form."

Let the trace fill (cut the waiting). The tool chips turn green one by one.
> "This is a Strands agent, the AWS open-source agent SDK. It finds the pickup, works out the food is safe until 11:30, checks every shelter and rules out the dry-ration store, then picks the nearest free volunteer."

### 1:25-1:55 · Approve
Point at the plan: plates, freshness bar ("1h ... left"), the route timeline, Why this plan.
> "The plan: the volunteer reaches the venue, the food reaches the shelter with time to spare. Nothing moves until I approve."

**Slide to approve and dispatch.** The DISPATCHED stamp lands, the route lights up, the donation record shows RECORDED.
> "Approving locks the volunteer, so two pickups can never claim the same person. And the surplus-food donation record, aligned with FSSAI's guidance, is filled in automatically."

Show **Send pickup on WhatsApp**, then **Mark delivered**. The meals-saved number goes up.

### 1:55-2:25 · Real-world rules (cut in fast)
- **200 plates, needs a split** → two shelters on one trip.
  > "Too much for one shelter, so it splits the food across two."
- **Chicken biryani** → the veg-only kitchen is ruled out in the trace.
  > "Non-veg food never goes to a veg-only kitchen."
- **Too late to serve** → "No pickup: this food is no longer safe to serve."
  > "And it says no when the food is past its safe time."

### 2:25-2:50 · Under the hood + close
Click **Run details**: framework, model, every tool call with inputs, timings, tokens.
> "Everything the agent did is visible. If the model is rate-limited, it retries, tries the next model, then falls back to a rule-based planner that runs the same tools, so the dispatcher never hits a dead end. It's built on Strands Agents, and the model runs on Amazon Bedrock: Amazon Nova. Bacha Khana: so the food gets eaten, not thrown away."

---

**After uploading:** set the YouTube video to *Unlisted*, open the link in an incognito window to check it plays, and keep it under 3:00.
