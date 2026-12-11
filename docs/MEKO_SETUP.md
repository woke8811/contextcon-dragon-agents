# Meko setup (free tier, no credit card)

Meko is Yugabyte's context engine. Agents connect to it through **one MCP
endpoint** and share one **datapack** — a governed container holding memories,
conversations, knowledge and decision traces.

* MCP endpoint: `https://mcp.mekodata.ai/mcp`
* Docs: https://docs.mekodata.ai/reference/mcp-server/
* Pricing: **Free $0 — no credit card.** 10 datapacks, 100 MB knowledge,
  1,000 conversation turns, 10,000 memory adds, 1,000 searches of each type
  (memory / knowledge base / context) as lifetime allowances on Free.
  Standard is $25/mo; you do not need it for this demo.
* Meko is also open source (Apache 2.0) at https://github.com/yugabyte/meko
  if you prefer to self-host — the app's local backend mirrors the same
  tool surface either way.

## 1. Create a free account

1. Go to https://cloud.mekodata.ai and sign up (email + password).
2. No payment method is asked for on the Free plan. **Do not enter any
   payment details** — the free tier is enough for this project.

## 2. Create a datapack

1. In the Meko portal, create a datapack named `dragonquant-agents`.
2. Note its datapack ID (shown in the portal / datapack settings).

## 3. Create an API key

1. Settings → API Keys → create a key.
2. Copy it once — it looks like `mko_tkn_...`.
3. **Never commit it.** It lives only in your shell environment, never in a
   file in this repo.

## 4. Run DragonQuant against Meko

```bash
export MEKO_API_KEY="mko_tkn_..."
export MEKO_DATAPACK_ID="<datapack id from step 2>"
python3 app.py serve        # UI badge now reads MekoMemoryClient
```

What changes:

* `memory_add` / `memory_search` / `context_search` /
  `conversation_create` / `conversation_add_message` calls go to Meko Cloud
  instead of `data/memory_store.json`.
* Every memory the agents write appears in the Meko portal and is searchable
  from any other MCP client (Claude Desktop, Cursor, Codex) pointed at the
  same datapack — that is the cross-tool shared-memory story for the video.
* Free-tier counters are lifetime allowances; a few dozen demo briefings use
  a tiny fraction (each briefing ≈ 3 memory adds + 3–4 searches + 1
  conversation turn).

## 5. Verify it worked

* Run `python3 app.py demo` and check the Meko portal: you should see the
  memories ("Researcher: top momentum picks…", "Risk: …", "Portfolio:
  allocation …") and the two briefing conversations in the datapack.
* In the web UI, the memory explorer lists the same memories (fetched back
  from Meko via `memory_get_all`).

## Without a Meko account

Just run the app — with no `MEKO_API_KEY` set it uses the local file-backed
`LocalMemory` backend, which implements the identical method names and
return shapes. The demo, tests and video script all work offline. The only
difference is where the memories live.

## Troubleshooting

* `401` from the MCP endpoint → the API key is wrong or revoked; regenerate
  it in Settings → API Keys.
* `free_tier_limit_reached` → a lifetime Free quota was hit (unlikely in a
  demo); check Settings → Usage in the portal.
* The local demo is unaffected by any Meko outage — unset `MEKO_API_KEY`
  to fall back.
