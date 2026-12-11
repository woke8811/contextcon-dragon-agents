"""DragonQuant Agents — local web UI (Python stdlib only, no dependencies).

Routes:
    GET  /            dashboard (briefing + memory explorer)
    POST /api/briefing   run today's briefing (JSON: {"date": "YYYY-MM-DD"})
    GET  /api/briefing  latest briefing as JSON
    GET  /api/memories  all stored memories as JSON
    POST /api/preference  store a user preference in shared memory
                          (JSON: {"text": "..."})
    POST /api/seed     seed demo preferences + two prior sessions
    POST /api/reset    wipe the local memory store (local backend only)
"""

from __future__ import annotations

import html
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

from .agents import run_briefing
from .memory import LocalMemory, get_memory

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LATEST_PATH = os.path.join(BASE_DIR, "data", "latest_briefing.json")


def seed_demo(memory) -> list[str]:
    """Seed user preferences + two prior briefing sessions so the first
    live run already demonstrates cross-session recall."""
    seeded = []
    prefs = [
        ("User preference: risk tolerance is moderate; avoid the Energy "
         "sector; maximum single position 20%.", "preference"),
        ("User preference: prefers dividend-paying stocks when all else "
         "is equal.", "preference"),
    ]
    for text, kind in prefs:
        memory.memory_add(text, agent_id="user", kind=kind, session="onboarding")
        seeded.append(text)
    # Two prior sessions, so recall is visible immediately.
    for d in ("2026-12-09", "2026-12-10"):
        run_briefing(memory, date=d, session=f"briefing-{d}")
        seeded.append(f"prior session briefing-{d}")
    return seeded


PAGE = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<title>DragonQuant Agents — shared memory stock briefing</title>
<style>
body{font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif;max-width:900px;
margin:0 auto;padding:24px;color:#1a1a1a;line-height:1.5}
h1{font-size:26px}h2{font-size:19px;margin-top:28px}
.card{border:1px solid #ddd;border-radius:10px;padding:16px;margin:12px 0}
.badge{display:inline-block;background:#eef4ff;border:1px solid #bcd;padding:2px 8px;
border-radius:20px;font-size:12px;margin-right:6px}
button{padding:8px 14px;border-radius:8px;border:1px solid #888;background:#fff;cursor:pointer}
pre{background:#f6f6f6;padding:14px;border-radius:8px;white-space:pre-wrap}
.mem{font-size:13px;border-left:3px solid #6a8;margin:6px 0;padding:4px 8px;background:#f8fbf8}
small{color:#666}
</style></head><body>
<h1>&#128009; DragonQuant Agents</h1>
<p>Three agents — <b>Researcher</b>, <b>Risk</b>, <b>Portfolio</b> — share
<b>one memory</b> through Meko (MCP) or the local mirror when no Meko key is set.
Backend: <span class="badge">%%BACKEND%%</span>
<span class="badge">%%MEM_COUNT%% memories stored</span></p>
<p><small>All prices are synthetic generated data. Not investment advice.
Demo for the ContextCon hackathon (Financial Planning brief).</small></p>
<form method="post" action="/api/briefing" style="display:inline">
<button type="submit">Run today's briefing</button></form>
<form method="post" action="/api/seed" style="display:inline">
<button type="submit">Seed demo (prefs + 2 prior sessions)</button></form>
<form method="post" action="/api/reset" style="display:inline">
<button type="submit">Reset local memory</button></form>
<h2>Latest briefing</h2>
<div class="card"><pre>%%BRIEFING%%</pre></div>
<h2>What the team remembered this run</h2>
<div class="card">%%RECALLED%%</div>
<h2>Shared memory (newest first)</h2>
<div>%%MEMORIES%%</div>
<h2>Teach the team a preference</h2>
<form method="post" action="/api/preference">
<input name="text" size="70" placeholder="e.g. User preference: avoid the Energy sector">
<button type="submit">Remember it</button></form>
<p><small>With a free Meko account, set <code>MEKO_API_KEY</code> and
<code>MEKO_DATAPACK_ID</code> and restart — the same agents then share memory
through Meko Cloud. See README and docs/MEKO_SETUP.md.</small></p>
</body></html>
"""


def _render(memory, latest: dict | None) -> str:
    mems = []
    try:
        mems = memory.memory_get_all(limit=50)
    except Exception:
        mems = []
    mem_html = "".join(
        f'<div class="mem"><b>[{html.escape(m.kind)}]</b> '
        f'{html.escape(m.text)} <small>— {html.escape(m.agent_id)}, '
        f'session {html.escape(m.session or "-")}</small></div>'
        for m in mems
    ) or "<p>No memories yet.</p>"
    recalled = ""
    if latest:
        items = (latest["researcher"]["recalled"] + latest["risk"]["recalled"]
                 + latest["portfolio"]["recalled"])
        items = list(dict.fromkeys(items))
        recalled = "".join(f"<div class='mem'>{html.escape(t)}</div>" for t in items) \
            or "<p>First session — nothing to recall yet.</p>"
        recalled += (f"<p><small>{latest['memories_recalled']} memories recalled "
                     f"across the three agents this run.</small></p>")
    briefing = latest["markdown"] if latest else "No briefing yet — run one."
    return (PAGE.replace("%%BACKEND%%", html.escape(type(memory).__name__))
                .replace("%%MEM_COUNT%%", str(len(mems)))
                .replace("%%BRIEFING%%", html.escape(briefing))
                .replace("%%RECALLED%%", recalled)
                .replace("%%MEMORIES%%", mem_html))


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):  # keep test output clean
        pass

    def _json(self, obj, status=200):
        body = json.dumps(obj, indent=2).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _redirect_home(self):
        self.send_response(303)
        self.send_header("Location", "/")
        self.end_headers()

    def _load_latest(self):
        if os.path.exists(LATEST_PATH):
            with open(LATEST_PATH, encoding="utf-8") as f:
                return json.load(f)
        return None

    def _save_latest(self, briefing):
        os.makedirs(os.path.dirname(LATEST_PATH), exist_ok=True)
        with open(LATEST_PATH, "w", encoding="utf-8") as f:
            json.dump(briefing, f, indent=2)

    def do_GET(self):
        path = urlparse(self.path).path
        memory = get_memory()
        if path == "/":
            page = _render(memory, self._load_latest()).encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(page)))
            self.end_headers()
            self.wfile.write(page)
        elif path == "/api/briefing":
            latest = self._load_latest()
            self._json(latest or {"error": "no briefing yet"})
        elif path == "/api/memories":
            try:
                mems = [m.to_dict() for m in memory.memory_get_all(limit=100)]
            except Exception as e:
                mems = {"error": str(e)}
            self._json(mems)
        else:
            self.send_response(404)
            self.end_headers()

    def do_POST(self):
        path = urlparse(self.path).path
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b""
        memory = get_memory()
        try:
            payload = json.loads(raw) if raw else {}
        except json.JSONDecodeError:
            payload = {}
        if path == "/api/briefing":
            import datetime
            date = payload.get("date") or datetime.date.today().isoformat()
            briefing = run_briefing(memory, date=date)
            self._save_latest(briefing)
            if self.headers.get("Accept", "").startswith("text/html") or \
                    self.headers.get("Content-Type", "").startswith(
                        "application/x-www-form-urlencoded"):
                self._redirect_home()
            else:
                self._json(briefing)
        elif path == "/api/seed":
            seeded = seed_demo(memory)
            self._json({"seeded": seeded})
        elif path == "/api/preference":
            text = payload.get("text", "")
            if not text and raw:
                # form-encoded fallback
                from urllib.parse import parse_qs
                text = parse_qs(raw.decode()).get("text", [""])[0]
            if not text:
                self._json({"error": "text required"}, status=400)
                return
            memory.memory_add(text, agent_id="user", kind="preference",
                              session="onboarding")
            if self.headers.get("Content-Type", "").startswith(
                    "application/x-www-form-urlencoded"):
                self._redirect_home()
            else:
                self._json({"stored": text})
        elif path == "/api/reset":
            if isinstance(memory, LocalMemory) and os.path.exists(memory.path):
                os.remove(memory.path)
            if os.path.exists(LATEST_PATH):
                os.remove(LATEST_PATH)
            self._json({"reset": True})
        else:
            self.send_response(404)
            self.end_headers()


def serve(port: int = 8000) -> None:
    print(f"DragonQuant Agents on http://127.0.0.1:{port} "
          f"(backend: {type(get_memory()).__name__})")
    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()
