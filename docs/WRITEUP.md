# Submission writeup (paste into the Winter Hacks form)

**Project:** Bacha Khana — the 11 PM dispatcher for leftover wedding food

**The problem**
Winter is India's peak wedding season, and according to Feeding India 10–20% of wedding food is wasted. NGOs collect leftovers through forms filled in before the wedding, but nothing handles the real moment: at 11 PM a caterer has 120 plates left and about two hours before the food is no longer safe. Nobody knows which shelter needs it tonight or who can carry it.

**What we built**
A Strands agent that reads the caterer's message exactly as written (Hinglish, Marathi, typos) and turns it into a safe pickup. It locates the pickup, works out the safe window (and refuses if the food is already unsafe), ranks shelters that accept cooked food, respect veg-only kitchens and can be reached in time, picks the nearest free volunteer, plans the exact route with arrival times (splitting a big surplus across two shelters on one trip), and fills in a surplus-food donation record with fields aligned with FSSAI's 2019 surplus-food guidance. The maths is code, not the model. If the model is rate-limited or down, it retries, moves to the next model, and finally falls back to a rule-based planner that calls the same tools, so the dispatcher never hits a dead end. 27 automated tests cover the logic and the fallback. A human approves every pickup, and approval locks the volunteer so two pickups can't claim the same person. The dispatch console walks the user through four steps (paste message, agent plans, you approve, pickup and delivery), shows every tool call live with timings, a freshness countdown, the route on a map, the donation record, and a Run details drawer with the model, tool inputs and token use. Shelter and volunteer data is a sample Nashik pilot.

**Where AWS fits**
The agent is built on Strands Agents, the AWS open-source agent SDK: the agent loop, the five tools and the step trace all run on Strands. The code is ready for Amazon Bedrock: with AWS credentials set, the agent's model is Amazon Nova 2 Lite through Strands' BedrockModel. Our AWS accounts were unavailable during the event (one suspended, one closed), so the demo runs locally, which the rules allow. The model chain is Bedrock, then Gemini, then a rule-based backup that runs the same tools, and the UI shows which one planned each pickup. In the demo video the Gemini free quota was used up, so the backup planned the pickups: the product kept working, which is the point of the design.

**AI tools used:** Claude (coding assistant), Google Gemini API (runtime model; Amazon Bedrock supported in code).

**Repo:** https://github.com/Neeraj04-CY/bacha-khana
**Video:** (paste YouTube link — check it opens while signed out)
