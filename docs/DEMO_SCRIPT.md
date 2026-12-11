# Demo video script — DragonQuant Agents (target 4:00–4:30, hard limit 5:00)

**Format:** screen recording with voiceover. No face cam needed. Record the
terminal + browser at 1080p. Run `python3 app.py seed` before recording so
preferences + two prior sessions already exist.

## Shot list

| # | Time | Shot | Voiceover (say roughly this) |
|---|---|---|---|
| 1 | 0:00–0:25 | Title card (repo README header) / browser on the app | "Every AI agent starts from zero each session. DragonQuant Agents fixes that: three stock-research agents — Researcher, Risk, and Portfolio — share one memory through Yugabyte's Meko, so what one learns, all of them remember. This is my ContextCon entry for the Financial Planning brief." |
| 2 | 0:25–1:00 | Terminal: `python3 app.py demo` — Session 1 output scrolling | "Session one: the Researcher picks momentum stocks, Risk flags the volatile ones, Portfolio sizes positions. Each agent writes what it decided into shared memory — and nothing is passed directly between agents." |
| 3 | 1:00–1:45 | Same terminal: Session 2 output, pause on "What the team remembered" | "Session two, a new day, a fresh process. Same agents — but look: the briefing quotes yesterday's findings, yesterday's risk flags, yesterday's allocation. Nobody re-told them. They recalled it from the shared memory." |
| 4 | 1:45–2:30 | Browser: dashboard, scroll the "What the team remembered" + memory explorer | "The dashboard shows the proof: every memory, which agent wrote it, which session it came from. And the user can teach the team — 'avoid Energy, max 20% per position' — once, and every future briefing obeys it." |
| 5 | 2:30–3:10 | Browser: POST a new preference "avoid the Energy sector" (or show the seeded one), then run a briefing; SOLR disappears from picks | "Watch: with Energy avoided, the Energy pick drops out of the next briefing and a Healthcare name takes its place. The preference was never in the prompt — it was recalled." |
| 6 | 3:10–3:55 | Terminal: `grep -n "memory_add\|memory_search\|context_search" app/memory.py` + Meko portal (or the MEKO_SETUP doc) showing the endpoint and free tier | "Under the hood it's one interface mirroring Meko's MCP tools — memory_add, memory_search, context_search, conversations. With a free Meko API key the same agents write to Meko Cloud at mcp.mekodata.ai — no credit card, free tier. Without it, a local mirror with the identical API runs offline." |
| 7 | 3:55–4:25 | Browser: GitHub repo page; terminal: `python3 -m unittest discover -s tests` → 9 tests OK | "Everything is in the public repo: the three agents, the memory layer, the synthetic dataset — no paid market data — and nine tests, including one that asserts session two recalls session one. Thanks — DragonQuant Agents, built for ContextCon." |

## Recording checklist

- [ ] `python3 app.py seed` run once before recording (prefs + 2 prior sessions)
- [ ] Terminal font ≥ 16pt, browser zoom 110–125%
- [ ] `rm data/memory_store.json` before the seed if you want a clean take
- [ ] Keep it under 5:00 — cut shot 6 short before cutting anything else
- [ ] No API keys visible on screen at any point (the Meko key is only ever
      an env var; the portal shot should not show the full key)
- [ ] Export as MP4, upload to YouTube (unlisted is fine) or Loom, and paste
      the link into the HackerEarth submission form
