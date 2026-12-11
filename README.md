# DragonQuant Agents 🐉

**A multi-agent stock research team that shares ONE memory — built for
[ContextCon: Remember Everything](https://www.hackerearth.com/community/challenges/hackathon/contextcon-remember-everything/) (Yugabyte × HackerEarth, $10,000 prize pool).**

Theme: **05 — Financial Planning: The Planner That Remembers.**

Three agents — a **Researcher**, a **Risk Agent**, and a **Portfolio Agent** —
produce a daily stock briefing together. They never talk to each other
directly. Everything they learn goes into one shared memory (Meko, over a
single MCP endpoint), and everything they decide starts by recalling what
earlier sessions already knew. The shared memory is the product: run the
briefing on Day 2 and the agents quote Day 1's findings, risk flags and
allocation back at you — and they obey the user's remembered preferences
("avoid Energy", "max 20% per position") without being told twice.

## The memory moment (why this wins the "best use of shared memory" angle)

```
Session 1 (Dec 9)                          Session 2 (Dec 10)
Researcher: "SHIP +26% 20d …"     ──────▶  Researcher recalls it
Risk: "SHIP is volatile, size it small" ─▶  Risk: "Still true from earlier session(s)…"
Portfolio: "SHIP 10%, INSR 20% …" ─────▶  Portfolio: "Previous allocation recalled: …"
User: "avoid the Energy sector"    ─────▶  SOLR (Energy) disappears from the picks
```

Every briefing ends with a **"What the team remembered"** section that lists
the exact memories each agent recalled, with the session they came from —
auditability in one glance.

## How it works

```
┌─────────────┐   recall    ┌──────────────────────────────────┐
│ Researcher  │ ──────────▶ │  Shared memory                   │
│  momentum,  │   remember  │  Meko Cloud (MCP) when           │
│  headlines  │ ◀────────── │  MEKO_API_KEY is set, else the   │
├─────────────┤             │  local file-backed mirror with   │
│ Risk        │ ──────────▶ │  the same tool surface           │
│  vol,       │   remember  │                                  │
│  drawdown   │ ◀────────── │  memory_add · memory_search ·    │
├─────────────┤             │  context_search · conversation_* │
│ Portfolio   │ ──────────▶ │  knowledgebase_*                 │
│  allocation │   remember  │                                  │
│  vs prefs   │ ◀────────── └──────────────────────────────────┘
└─────────────┘
        │  daily briefing (Markdown + web UI)
        ▼
```

* **Memory interface** (`app/memory.py`) mirrors Meko's MCP tools one-for-one:
  `memory_add`, `memory_search`, `context_search`, `conversation_create`,
  `conversation_add_message`, `knowledgebase_upload_document`.
  The local backend implements the same methods and return shapes, so the
  agents never know which backend they are talking to — swap by setting one
  environment variable.
* **Meko client** (`MekoMemoryClient`) speaks streamable-HTTP MCP JSON-RPC to
  `https://mcp.mekodata.ai/mcp` with `Authorization: Bearer <API key>`.
  Free tier, **no credit card**: 10 datapacks, 1,000 conversation turns,
  10,000 memory adds, 1,000 searches of each type (lifetime on Free).
  See [docs/MEKO_SETUP.md](docs/MEKO_SETUP.md).
* **Agents** (`app/agents.py`) are deterministic and rule-based (momentum,
  volatility, drawdown, position limits) — no LLM key needed to run the demo.
  The memory layer is the integration point: plug any LLM agent in front of
  the same `memory_*` calls and nothing else changes.
* **Data** (`data/stocks.json`) is **synthetic, generated** (seeded random
  walk, 12 tickers × 60 days). No paid market data, no real prices.
  *Not investment advice.*

## Quick start

```bash
python3 app.py demo            # two back-to-back sessions: Day 1, then Day 2 recalling Day 1
python3 app.py briefing        # one briefing, printed as Markdown
python3 app.py serve           # web UI at http://127.0.0.1:8000
python3 -m unittest discover -s tests -v   # 9 tests
```

No dependencies — Python 3.10+ standard library only.

Seed the demo with user preferences + two prior sessions:

```bash
curl -X POST http://127.0.0.1:8000/api/seed
# or: python3 app.py seed
```

### Use real Meko (recommended for the submission video)

1. Create a free Meko account at https://cloud.mekodata.ai (no credit card).
2. Create a datapack, e.g. `dragonquant-agents`.
3. Settings → API Keys → create a key.
4. Run with it:

```bash
export MEKO_API_KEY="mko_tkn_..."
export MEKO_DATAPACK_ID="<datapack id>"
python3 app.py serve
```

The UI badge flips from `LocalMemory` to `MekoMemoryClient` and every
memory the agents write lands in your Meko datapack — visible in the Meko
portal and reusable from Claude/Cursor/Codex via the same MCP endpoint.
Full steps: [docs/MEKO_SETUP.md](docs/MEKO_SETUP.md).

> Note: the Meko client is implemented from the public MCP docs and follows
> the documented tool schemas, but it has not been exercised against a live
> Meko account in this environment (creating the account is a user-side step).
> The local backend is fully tested and is what the demo runs on by default.

## Repo layout

```
app.py                  CLI: serve | briefing | demo | seed
app/
  memory.py             LocalMemory + MekoMemoryClient (MCP), one interface
  agents.py             Researcher / Risk / Portfolio + briefing orchestrator
  market_data.py        synthetic dataset generator + analytics
  server.py             stdlib web UI (dashboard, briefing, memory explorer)
data/stocks.json        generated synthetic dataset (12 tickers, 60 days)
tests/test_app.py       9 tests, incl. "session 2 recalls session 1"
docs/
  MEKO_SETUP.md         free Meko account + API key + datapack setup
  DEMO_SCRIPT.md        under-5-minute video script + shot list
  SUBMISSION_CHECKLIST.md  everything the user must do to submit
```

## API (local UI)

| Route | What it does |
|---|---|
| `GET /` | Dashboard: latest briefing, recalled memories, memory explorer |
| `POST /api/briefing` `{"date": "YYYY-MM-DD"}` | Run a briefing |
| `GET /api/memories` | All stored memories (newest first) |
| `POST /api/preference` `{"text": "User preference: …"}` | Teach the team a preference |
| `POST /api/seed` | Seed preferences + 2 prior sessions |
| `POST /api/reset` | Wipe the local memory store |

## Hackathon facts (verified 2026-12-11)

* **Event:** ContextCon: Remember Everything, Yugabyte on HackerEarth —
  https://www.hackerearth.com/community/challenges/hackathon/contextcon-remember-everything/
* **Deadline:** Jan 17, 2027 11:59 PM PT (Jan 18, 2027 15:59 CST)
* **Prizes:** $10,000 — Grand $4,000 · 2nd $2,500 · 3rd $1,500 ·
  Best Use of Shared Memory $1,000 · People's Choice $1,000
* **Eligibility:** developers 18+, anywhere; solo or teams of 1–4; free entry.
  No rule requires the project to be created during the hackathon period.
* **Submission needs:** demo video (< 5 min), presentation, working demo link,
  public repo URL, setup instructions. Meko use is 30% of the score.
* **Judging:** Jan 18–24, 2027; winners announced Feb 2027.

## License

MIT. Synthetic data only; not investment advice.
