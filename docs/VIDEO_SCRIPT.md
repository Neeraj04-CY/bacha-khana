# Demo video script — under 3:00

**Before recording**
1. Start the server with the wedding-night clock:
   `$env:DEMO_NOW="22:40"` then `uvicorn api:app --port 8000`
2. Open http://localhost:8000, click **Reset demo data** (bottom of the page).
3. Browser zoom 90–100%, close other tabs, turn off notifications.
4. Run one message once before recording so the model is warm.
5. Record the screen with OBS or Xbox Game Bar (Win + G). Narrate live, or record narration after.

The agent takes 30–60 seconds per message. **Keep recording through it, then cut the waiting in editing** — the live steps appearing one by one are the best part, so keep 2–3 seconds of each step.

---

### 0:00–0:20 · The problem (show the empty app)
> "It's 11 PM at a Nashik wedding. The guests have left, and the caterer has 120 plates of dal makhani that will be thrown away. Feeding India says 10 to 20 percent of wedding food is wasted, and winter is peak wedding season. Shelters nearby need that food tonight, but nobody can coordinate it in the next two hours."

### 0:20–0:35 · The input
Click **Hinglish · Gangapur Road**.
> "Bacha Khana is the 11 PM dispatcher. The caterer just sends a message the way they actually write it — Hinglish, typos, no form."

Click **Send to dispatcher agent**.

### 0:35–1:20 · The agent at work (the money shot)
Let the steps appear (cut the waits).
> "This is a Strands agent — the AWS open-source agent SDK. It decides which tool to call next. It finds the pickup... works out the food is only safe until 11:30, so 50 minutes... checks every shelter, and rules out the one that only takes dry rations... and picks Sneha, who's 200 metres away with a car. The maths — distances, time, capacity — is exact code, so the model never makes up numbers."

### 1:20–1:50 · Proposal + human approval
Point at the countdown, the route card and the map.
> "Here's the proposal: Annapurna Kitchen can use all 120 plates, the route's on the map, and the countdown shows how long the food stays safe. Nothing moves until a human approves."

Click **Approve & send volunteer**.
> "Approving locks Sneha to this pickup, so two pickups can never claim the same volunteer."

Show the **Send to volunteer on WhatsApp** button, then click **Mark delivered** — the meals-saved counter goes up.

### 1:50–2:10 · FSSAI record
Scroll to the record card.
> "It also fills in the surplus-food donation record — the fields kept under FSSAI's 2019 surplus-food regulations: donor, distribution organisation, items, quantity, batch number. Caterers never do this paperwork at 11 PM. Now it's automatic."

### 2:10–2:35 · Guardrails (pre-recorded, cut in fast)
Click **Too late (unsafe)** → Send. Show the red step.
> "And it knows when to say no. This food was only safe until 9 PM, so the agent refuses to send it anywhere."

Optional: **Marathi · Indira Nagar** → show it understood Marathi.

### 2:35–2:55 · Where AWS fits + close
Show `backend/agent.py` in VS Code for 3 seconds (the Strands Agent and tools list).
> "Built on Strands Agents, and it runs on Amazon Bedrock by changing one setting. Shelter data is a sample Nashik pilot; next we'd plug in Robin Hood Army and Feeding India chapters. Bacha Khana — so the food gets eaten, not thrown away."

---

**After uploading:** set the YouTube video to *Unlisted*, open the link in an incognito window to check it plays, and make sure it's under 3:00.
