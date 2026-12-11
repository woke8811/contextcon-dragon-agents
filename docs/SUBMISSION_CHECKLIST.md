# Submission checklist — ContextCon: Remember Everything

**Deadline: Jan 17, 2027 11:59 PM PT = Jan 18, 2027 15:59 CST.**
Judging Jan 18–24, 2027; winners announced Feb 2027.
Official page: https://www.hackerearth.com/community/challenges/hackathon/contextcon-remember-everything/

## Already done by the agent ✅

- [x] App built and tested locally (9/9 tests pass, server + CLI verified)
- [x] README with design, memory explanation, run instructions
- [x] Demo video script + shot list (`docs/DEMO_SCRIPT.md`)
- [x] Public GitHub repo: https://github.com/woke8811/contextcon-dragon-agents
- [x] Rules checked: Meko use is required and is the core of the entry;
      free tier needs **no credit card**; solo entry allowed; no rule that
      the project must be created during the hackathon period

## User must do themselves 🧑‍💻

### 1. HackerEarth account + registration (5 min)
- [ ] Create / log in to a HackerEarth account
- [ ] Open the ContextCon page and click **Register** (solo team of 1 is fine)

### 2. Free Meko account — optional but strongly recommended (10 min)
- [ ] Sign up at https://cloud.mekodata.ai (free, **no credit card**)
- [ ] Create a datapack named `dragonquant-agents`
- [ ] Settings → API Keys → create a key, keep it private
- [ ] Run once with it to verify + capture the Meko portal on video:
      `MEKO_API_KEY="mko_tkn_..." MEKO_DATAPACK_ID="<id>" python3 app.py demo`
- [ ] Full steps: `docs/MEKO_SETUP.md`
- [ ] If you skip this, the app still runs on the local memory mirror — say
      so in the submission (the README already documents the swap)

### 3. Record the demo video, under 5 minutes (30–60 min)
- [ ] Follow `docs/DEMO_SCRIPT.md` (7 shots, ~4:15 target)
- [ ] `python3 app.py seed` first so recall is visible immediately
- [ ] Check no API key is visible on screen
- [ ] Upload to YouTube (unlisted OK) or Loom; copy the link

### 4. Presentation (15–30 min)
- [ ] Make a short slide deck (5–8 slides): problem → shared-memory design →
      the three agents → the Day 1 / Day 2 recall demo → Meko usage →
      what you'd build next. PDF or Google Slides link both fine.
- [ ] Suggested title slide: "DragonQuant Agents — one memory, three agents"

### 5. Working demo link
- [ ] The app runs locally with zero dependencies; for a public link, deploy
      it somewhere free (e.g. Render / Railway / Hugging Face Spaces — any
      host that runs `python3 app.py serve`), OR record the local run in the
      video and link the repo + a Loom walkthrough as the demo.
- [ ] Note: a public demo link is listed as required, so deploy if you can;
      the repo README explains the one-command local run as fallback.

### 6. Submit on HackerEarth (10 min)
- [ ] On the ContextCon page click **Submit Now**, select theme
      **05 — Financial Planning: The Planner That Remembers**
- [ ] Fill in: demo video link, presentation link, demo link, repo URL
      (https://github.com/woke8811/contextcon-dragon-agents), setup
      instructions (point at the README)
- [ ] Optional but recommended: add the architecture / Meko-usage notes from
      the README (Meko is 30% of the score)
- [ ] Click **Publish Now** before the deadline. You can update the
      submission any time before submissions close.

### 7. Optional extras (if time allows)
- [ ] Join the ContextCon Discord (linked on the HackerEarth page) — good
      for questions and visibility for the $1,000 People's Choice award
- [ ] Test the live Meko path end-to-end once more the day before submitting
- [ ] If finalists are announced, prepare a live demo (finalists demo live
      online on a date to be announced)
