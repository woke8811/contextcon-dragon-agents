"""
Shared-memory layer for DragonQuant Agents.

Two backends implement the same interface, which mirrors the Meko MCP
tool surface (docs: https://docs.mekodata.ai/reference/mcp-server/):

    memory_add(text, agent_id, ...)          -> store a durable fact
    memory_search(query, limit)              -> semantic/keyword recall
    context_search(query, limit)             -> recall across memory +
                                                knowledge base + conversations
    conversation_create(session_id, title)   -> open a stored conversation
    conversation_add_message(...)            -> save one exchange; Meko
                                                extracts durable facts from it
    knowledgebase_upload_document(title, text) -> add a searchable document

Backends
--------
* LocalMemory  — file-backed (JSON) store used when no Meko credentials are
  configured. Same method names and return shapes as the Meko client, so the
  agents never know which backend they are talking to.
* MekoMemoryClient — talks to Meko Cloud over its single MCP endpoint
  (https://mcp.mekodata.ai/mcp) with a user API key
  (Settings > API Keys in the Meko portal). Free tier, no credit card:
  10 datapacks, 1,000 conversation turns, 10,000 memory adds and 1,000
  searches of each type (lifetime allowances on Free).

Select with env vars:
    MEKO_API_KEY     -> use Meko Cloud (real shared memory)
    MEKO_DATAPACK_ID -> datapack id (optional; default datapack otherwise)
    DRAGON_MEMORY_FILE -> path for the local store (default data/memory_store.json)
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import time
import urllib.request
import uuid
from dataclasses import dataclass, field

MEKO_MCP_URL = "https://mcp.mekodata.ai/mcp"


# ---------------------------------------------------------------------------
# Shared record shape
# ---------------------------------------------------------------------------

@dataclass
class Memory:
    """One durable fact / decision / note in the shared store."""

    id: str
    text: str
    agent_id: str
    kind: str = "fact"  # fact | preference | decision | risk_note | finding
    session: str = ""
    created_at: float = field(default_factory=time.time)
    metadata: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "text": self.text,
            "agent_id": self.agent_id,
            "kind": self.kind,
            "session": self.session,
            "created_at": self.created_at,
            "metadata": self.metadata,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "Memory":
        return cls(
            id=d.get("id", uuid.uuid4().hex[:12]),
            text=d.get("text", ""),
            agent_id=d.get("agent_id", "unknown"),
            kind=d.get("kind", "fact"),
            session=d.get("session", ""),
            created_at=d.get("created_at", time.time()),
            metadata=d.get("metadata", {}) or {},
        )


def _score(query: str, text: str) -> float:
    """Cheap keyword-overlap relevance used by the local backend.

    Meko does semantic + keyword + entity-aware ranking server-side; the
    local backend approximates it with token overlap so the demo behaves
    the same way (most relevant memories first).
    """
    q = set(re.findall(r"[a-z0-9]+", query.lower()))
    t = set(re.findall(r"[a-z0-9]+", text.lower()))
    if not q:
        return 0.0
    overlap = len(q & t)
    return overlap / max(len(q), 1) + 0.1 * (overlap / max(len(t), 1))


# ---------------------------------------------------------------------------
# Local backend (no account needed)
# ---------------------------------------------------------------------------

class LocalMemory:
    """File-backed memory store with the Meko-shaped API."""

    def __init__(self, path: str):
        self.path = path
        self.memories: list[Memory] = []
        self.documents: list[dict] = []  # knowledge base
        self.conversations: dict[str, dict] = {}
        self._load()

    # -- persistence ------------------------------------------------------
    def _load(self) -> None:
        if os.path.exists(self.path):
            try:
                with open(self.path, encoding="utf-8") as f:
                    raw = json.load(f)
                self.memories = [Memory.from_dict(m) for m in raw.get("memories", [])]
                self.documents = raw.get("documents", [])
                self.conversations = raw.get("conversations", {})
            except (json.JSONDecodeError, OSError):
                self.memories, self.documents, self.conversations = [], [], {}

    def _save(self) -> None:
        os.makedirs(os.path.dirname(self.path) or ".", exist_ok=True)
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(
                {
                    "memories": [m.to_dict() for m in self.memories],
                    "documents": self.documents,
                    "conversations": self.conversations,
                },
                f,
                indent=2,
            )
        os.replace(tmp, self.path)

    # -- Meko-shaped tools ------------------------------------------------
    def memory_add(self, text: str, agent_id: str, kind: str = "fact",
                   session: str = "", metadata: dict | None = None) -> Memory:
        mem = Memory(
            id=uuid.uuid4().hex[:12],
            text=text,
            agent_id=agent_id,
            kind=kind,
            session=session,
            metadata=metadata or {},
        )
        self.memories.append(mem)
        self._save()
        return mem

    def memory_search(self, query: str, limit: int = 10) -> list[Memory]:
        scored = [(m, _score(query, m.text)) for m in self.memories]
        scored = [(m, s) for m, s in scored if s > 0]
        scored.sort(key=lambda ms: (ms[1], ms[0].created_at), reverse=True)
        return [m for m, _ in scored[:limit]]

    def memory_get_all(self, limit: int = 100) -> list[Memory]:
        return sorted(self.memories, key=lambda m: m.created_at, reverse=True)[:limit]

    def context_search(self, query: str, limit: int = 10) -> dict:
        """Recall across memory + knowledge base + conversations, in buckets
        (same three-bucket shape Meko returns)."""
        mem_hits = self.memory_search(query, limit)
        doc_hits = [
            d for d in self.documents
            if _score(query, d.get("title", "") + " " + d.get("text", "")) > 0
        ][:limit]
        conv_hits = []
        for conv in self.conversations.values():
            for msg in conv.get("messages", []):
                if _score(query, msg.get("input", "") + " " + msg.get("output", "")) > 0:
                    conv_hits.append({"conversation_id": conv["id"], **msg})
        return {
            "memory": [m.to_dict() for m in mem_hits],
            "knowledge_base": doc_hits[:limit],
            "conversation": conv_hits[:limit],
        }

    def conversation_create(self, session_id: str, title: str = "",
                            agent_id: str = "orchestrator") -> dict:
        conv_id = hashlib.sha256(session_id.encode()).hexdigest()[:12]
        if conv_id not in self.conversations:
            self.conversations[conv_id] = {
                "id": conv_id, "session_id": session_id, "title": title,
                "agent_id": agent_id, "messages": [],
            }
            self._save()
        return self.conversations[conv_id]

    def conversation_add_message(self, conversation_id: str, input: str,
                                 output: str, agent_id: str = "orchestrator",
                                 metadata: dict | None = None) -> dict:
        conv = self.conversations.setdefault(
            conversation_id,
            {"id": conversation_id, "session_id": conversation_id,
             "title": "", "agent_id": agent_id, "messages": []},
        )
        msg = {"id": uuid.uuid4().hex[:12], "input": input, "output": output,
               "agent_id": agent_id, "ts": time.time(), "metadata": metadata or {}}
        conv["messages"].append(msg)
        self._save()
        return msg

    def knowledgebase_upload_document(self, title: str, text: str) -> dict:
        doc = {"id": uuid.uuid4().hex[:12], "title": title, "text": text,
               "ts": time.time()}
        self.documents.append(doc)
        self._save()
        return doc


# ---------------------------------------------------------------------------
# Meko Cloud backend (real shared memory over MCP)
# ---------------------------------------------------------------------------

class MekoMemoryClient:
    """Minimal MCP client for Meko Cloud (streamable HTTP, JSON-RPC).

    Speaks the documented tools endpoint-for-endpoint; only the transport
    differs from the local backend. Auth: ``Authorization: Bearer <API key>``
    from Settings > API Keys in the Meko portal.
    """

    def __init__(self, api_key: str, datapack_id: str | None = None,
                 url: str = MEKO_MCP_URL, timeout: int = 30):
        self.api_key = api_key
        self.datapack_id = datapack_id
        self.url = url
        self.timeout = timeout
        self._rpc_id = 0

    def _call(self, tool: str, arguments: dict) -> dict:
        self._rpc_id += 1
        payload = json.dumps({
            "jsonrpc": "2.0",
            "id": self._rpc_id,
            "method": "tools/call",
            "params": {"name": tool, "arguments": arguments},
        }).encode()
        req = urllib.request.Request(
            self.url, data=payload, method="POST",
            headers={
                "Content-Type": "application/json",
                "Accept": "application/json, text/event-stream",
                "Authorization": f"Bearer {self.api_key}",
                "User-Agent": "dragonquant-agents/1.0",
            },
        )
        with urllib.request.urlopen(req, timeout=self.timeout) as resp:
            body = resp.read().decode()
        # Streamable HTTP may return SSE frames; unwrap them.
        if body.startswith("event:"):
            data_lines = [ln[5:].strip() for ln in body.splitlines()
                          if ln.startswith("data:")]
            body = data_lines[-1] if data_lines else "{}"
        return json.loads(body)

    @staticmethod
    def _text(result: dict) -> str:
        content = result.get("result", {}).get("content", [])
        return "".join(c.get("text", "") for c in content if c.get("type") == "text")

    def _base(self, agent_id: str) -> dict:
        args: dict = {"agent_id": agent_id}
        if self.datapack_id:
            args["datapack_id"] = self.datapack_id
        return args

    def memory_add(self, text: str, agent_id: str, kind: str = "fact",
                   session: str = "", metadata: dict | None = None) -> Memory:
        args = self._base(agent_id)
        args["text"] = text
        if metadata:
            args["metadata"] = {**metadata, "kind": kind, "session": session}
        self._call("memory_add", args)
        return Memory(id="meko", text=text, agent_id=agent_id, kind=kind,
                      session=session, metadata=metadata or {})

    def memory_search(self, query: str, limit: int = 10) -> list[Memory]:
        args = self._base("orchestrator")
        args.update({"query": query, "limit": limit})
        raw = self._text(self._call("memory_search", args))
        try:
            items = json.loads(raw).get("results", [])
        except (json.JSONDecodeError, AttributeError):
            items = []
        return [Memory(id=str(i.get("id", uuid.uuid4().hex[:12])),
                       text=i.get("text", i.get("memory", "")),
                       agent_id=i.get("agent_id", "meko"),
                       kind=(i.get("metadata") or {}).get("kind", "fact"))
                for i in items]

    def memory_get_all(self, limit: int = 100) -> list[Memory]:
        args = self._base("orchestrator")
        args.update({"page": 1, "page_size": min(limit, 100)})
        raw = self._text(self._call("memory_get_all", args))
        try:
            items = json.loads(raw).get("memories", [])
        except (json.JSONDecodeError, AttributeError):
            items = []
        return [Memory.from_dict(i) for i in items]

    def context_search(self, query: str, limit: int = 10) -> dict:
        args = self._base("orchestrator")
        args.update({"query": query, "limit": limit})
        raw = self._text(self._call("context_search", args))
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            return {"memory": [], "knowledge_base": [], "conversation": []}

    def conversation_create(self, session_id: str, title: str = "",
                            agent_id: str = "orchestrator") -> dict:
        args = self._base(agent_id)
        args.update({"session_id": session_id, "title": title})
        raw = self._text(self._call("conversation_create", args))
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            return {"id": session_id, "session_id": session_id, "title": title}

    def conversation_add_message(self, conversation_id: str, input: str,
                                 output: str, agent_id: str = "orchestrator",
                                 metadata: dict | None = None) -> dict:
        args = self._base(agent_id)
        args.update({"conversation_id": conversation_id, "input": input,
                     "output": output})
        if metadata:
            args["metadata"] = metadata
        self._call("conversation_add_message", args)
        return {"conversation_id": conversation_id, "input": input, "output": output}

    def knowledgebase_upload_document(self, title: str, text: str) -> dict:
        args = self._base("orchestrator")
        args.update({"filename": title, "content_head_base64": ""})
        # Meko's knowledgebase_upload_document returns a presigned URL; the
        # caller then PUTs the file bytes. The full two-step flow is
        # documented in docs/MEKO_SETUP.md. For the demo, the local backend
        # covers this path; here we record the request and return the stub.
        raise NotImplementedError(
            "knowledgebase_upload_document via Meko needs the two-step "
            "presigned-URL upload; see docs/MEKO_SETUP.md. "
            "Use the local backend for the offline demo."
        )


def get_memory() -> LocalMemory | MekoMemoryClient:
    """Pick the backend: Meko Cloud when MEKO_API_KEY is set, else local."""
    key = os.environ.get("MEKO_API_KEY", "").strip()
    if key:
        return MekoMemoryClient(key, os.environ.get("MEKO_DATAPACK_ID") or None)
    path = os.environ.get(
        "DRAGON_MEMORY_FILE",
        os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                     "data", "memory_store.json"),
    )
    return LocalMemory(path)
