"""Tests for DragonQuant Agents (stdlib unittest only).

Run:  python3 -m unittest discover -s tests -v
"""

import json
import os
import sys
import tempfile
import unittest
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.agents import run_briefing  # noqa: E402
from app.market_data import generate, load  # noqa: E402
from app.memory import LocalMemory  # noqa: E402


class TestMarketData(unittest.TestCase):
    def test_generated_and_deterministic(self):
        a = generate(seed=42)
        b = generate(seed=42)
        self.assertEqual(a, b)
        self.assertEqual(len(a["stocks"]), 12)
        self.assertTrue(all(len(s["closes"]) == 60 for s in a["stocks"]))
        self.assertTrue(a["synthetic"])

    def test_load_writes_file(self):
        data = load()
        self.assertEqual(len(data["stocks"]), 12)


class TestLocalMemory(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.mem = LocalMemory(os.path.join(self.tmp, "mem.json"))

    def test_add_search_recall(self):
        self.mem.memory_add("User preference: avoid the Energy sector.",
                            agent_id="user", kind="preference")
        hits = self.mem.memory_search("avoid energy sector")
        self.assertEqual(len(hits), 1)
        self.assertIn("Energy", hits[0].text)

    def test_context_search_buckets(self):
        self.mem.memory_add("Researcher: DRGN momentum strong.",
                            agent_id="researcher", kind="finding")
        self.mem.knowledgebase_upload_document("guide.md", "DRGN momentum notes")
        out = self.mem.context_search("DRGN momentum")
        self.assertIn("memory", out)
        self.assertIn("knowledge_base", out)
        self.assertIn("conversation", out)
        self.assertEqual(len(out["memory"]), 1)

    def test_conversation_roundtrip(self):
        conv = self.mem.conversation_create("s1", title="t")
        self.mem.conversation_add_message(conv["id"], "hi", "hello",
                                          agent_id="researcher")
        self.assertEqual(len(self.mem.conversations[conv["id"]]["messages"]), 1)


class TestAgentsShareMemory(unittest.TestCase):
    """The core claim: session 2 recalls session 1 through shared memory."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.mem = LocalMemory(os.path.join(self.tmp, "mem.json"))
        self.mem.memory_add(
            "User preference: risk tolerance is moderate; avoid the Energy "
            "sector; maximum single position 20%.",
            agent_id="user", kind="preference", session="onboarding")

    def test_second_session_recalls_first(self):
        b1 = run_briefing(self.mem, date="2026-12-09")
        self.assertGreaterEqual(b1["memories_recalled"], 1)  # the preference
        b2 = run_briefing(self.mem, date="2026-12-10")
        self.assertGreater(b2["memories_recalled"], b1["memories_recalled"])
        # Session 2's briefing quotes session 1's decision.
        self.assertIn("2026-12-09", b2["markdown"])
        self.assertIn("What the team remembered", b2["markdown"])

    def test_preferences_shape_allocation(self):
        b = run_briefing(self.mem, date="2026-12-09")
        # Energy avoided: no Energy ticker in the allocation.
        energy = {"VOLT", "SOLR"}
        self.assertTrue(energy.isdisjoint(b["portfolio"]["allocation"]))
        # No position over the 20% max from the remembered preference.
        self.assertTrue(all(w <= 0.20 for w in b["portfolio"]["allocation"].values()))

    def test_briefing_markdown_sections(self):
        b = run_briefing(self.mem, date="2026-12-09")
        for section in ("Researcher", "Risk", "Portfolio",
                        "What the team remembered"):
            self.assertIn(section, b["markdown"])


class TestServer(unittest.TestCase):
    def test_endpoints(self):
        import threading
        from http.server import ThreadingHTTPServer
        from app.server import Handler

        os.environ["DRAGON_MEMORY_FILE"] = os.path.join(self.tmpdir(), "m.json")
        srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        port = srv.server_address[1]
        t = threading.Thread(target=srv.serve_forever, daemon=True)
        t.start()
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/") as r:
                self.assertEqual(r.status, 200)
                self.assertIn(b"DragonQuant", r.read())
            req = urllib.request.Request(
                f"http://127.0.0.1:{port}/api/briefing",
                data=json.dumps({"date": "2026-12-11"}).encode(),
                headers={"Content-Type": "application/json"}, method="POST")
            with urllib.request.urlopen(req) as r:
                body = json.loads(r.read())
            self.assertIn("markdown", body)
            self.assertIn("Researcher", body["markdown"])
        finally:
            srv.shutdown()

    @staticmethod
    def tmpdir():
        return tempfile.mkdtemp()


if __name__ == "__main__":
    unittest.main()
