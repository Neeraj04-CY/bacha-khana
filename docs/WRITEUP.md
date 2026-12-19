# Submission writeup (paste into the Winter Hacks form)

**Project:** Bacha Khana — the 11 PM dispatcher for leftover wedding food

**The problem**
Winter is India's peak wedding season, and according to Feeding India 10–20% of wedding food is wasted. NGOs collect leftovers through forms filled in before the wedding, but nothing handles the real moment: at 11 PM a caterer has 120 plates left and about two hours before the food is no longer safe. Nobody knows which shelter needs it tonight or who can carry it.

**What we built**
A Strands agent that reads the caterer's message exactly as written (Hinglish, Marathi, typos) and turns it into a safe pickup. It locates the pickup, works out the safe window (and refuses if the food is already unsafe), ranks shelters that accept cooked food and can be reached in time, picks the nearest free volunteer with enough capacity, and fills in a surplus-food donation record modelled on FSSAI's 2019 surplus-food regulations. A human approves every pickup, and approval locks the volunteer so two pickups can't claim the same person. The web app shows each agent step live, a countdown to the safe deadline, the route on a map, and meals saved. Shelter and volunteer data is a sample Nashik pilot.

**Where AWS fits**
The agent is built on Strands Agents, the AWS open-source agent SDK: the agent loop, the five tools and the step trace all run on Strands. The same agent runs on Amazon Bedrock by setting one environment variable (BK_PROVIDER=bedrock). Our new AWS account was suspended during the event, so the submitted build runs locally with Strands and the Gemini API as the model, which the rules allow.

**AI tools used:** Claude (coding assistant), Google Gemini API (runtime model).

**Repo:** https://github.com/Neeraj04-CY/bacha-khana
**Video:** (paste YouTube link — check it opens while signed out)
