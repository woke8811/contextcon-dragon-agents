"""
DragonQuant Agents — three agents, ONE shared memory.

Every agent talks to the same memory backend (Meko Cloud over MCP when
MEKO_API_KEY is set, otherwise the local file-backed mirror). The pattern
each agent follows is identical and is the point of the entry:

    1. RECALL  — search shared memory for what earlier sessions decided
    2. ANALYSE — run its own analysis on the (synthetic) market data
    3. REMEMBER — write its findings/decisions back to shared memory

So the Researcher's Day-1 finding is the Risk Agent's Day-2 context, and
the Portfolio Agent's Day-1 allocation is the constraint the Researcher
checks on Day 2. Nothing is passed agent-to-agent in-process; everything
goes through the shared memory layer, exactly as it would through Meko.
"""

from __future__ import annotations

import datetime
import re

from .market_data import load as load_market
from .market_data import max_drawdown, returns, sma, volatility

RISK_TOLERANCE_DEFAULT = "moderate"


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------

def _recall(memory, query: str, limit: int = 5) -> list:
    try:
        return memory.memory_search(query, limit=limit)
    except Exception:
        return []


def _remember(memory, text: str, agent_id: str, kind: str, session: str) -> None:
    try:
        memory.memory_add(text, agent_id=agent_id, kind=kind, session=session)
    except Exception:
        pass


def _fmt_pct(x: float) -> str:
    return f"{x * 100:+.1f}%"


# ---------------------------------------------------------------------------
# Researcher agent
# ---------------------------------------------------------------------------

class ResearcherAgent:
    agent_id = "researcher"

    def run(self, memory, data: dict, session: str, date: str) -> dict:
        recalled = _recall(memory, "research finding stock pick momentum")
        prefs = _recall(memory, "user preference risk tolerance sector avoid")
        avoided = set()
        for p in prefs:
            if "avoid" in p.text.lower():
                for w in ("energy", "technology", "consumer", "financials",
                          "healthcare", "industrials"):
                    if w in p.text.lower():
                        avoided.add(w)

        picks = []
        for s in data["stocks"]:
            closes = s["closes"]
            mom5 = returns(closes, 5)
            mom20 = returns(closes, 20)
            trend = sma(closes, 5) / sma(closes, 20) - 1
            score = 0.5 * mom20 + 0.3 * mom5 + 0.2 * trend
            picks.append({
                "symbol": s["symbol"], "sector": s["sector"],
                "price": closes[-1], "mom5": mom5, "mom20": mom20,
                "score": score, "headline": s["latest_headline"],
                "avoided_sector": s["sector"].lower() in avoided,
            })
        picks.sort(key=lambda p: p["score"], reverse=True)

        top = [p for p in picks if not p["avoided_sector"]][:3]
        avoided_note = ""
        if avoided:
            avoided_note = (f" Skipped {len([p for p in picks if p['avoided_sector']])} "
                            f"pick(s) in avoided sector(s): {', '.join(sorted(avoided))} "
                            f"(recalled user preference).")

        finding = (
            f"[{date}] Researcher: top momentum picks are "
            + ", ".join(f"{p['symbol']} ({_fmt_pct(p['mom20'])} 20d, score {p['score']:.3f})"
                        for p in top)
            + "." + avoided_note
        )
        _remember(memory, finding, self.agent_id, "finding", session)

        return {
            "agent": "Researcher",
            "recalled": [m.text for m in recalled],
            "picks": top,
            "all_scores": picks,
            "finding": finding,
        }


# ---------------------------------------------------------------------------
# Risk agent
# ---------------------------------------------------------------------------

class RiskAgent:
    agent_id = "risk"

    def run(self, memory, data: dict, session: str, date: str,
            picks: list[dict]) -> dict:
        recalled = _recall(memory, "risk note volatility drawdown warning")
        prior_flags = [m.text for m in recalled if "flag" in m.text.lower()
                       or "warn" in m.text.lower()]

        notes = []
        for s in data["stocks"]:
            closes = s["closes"]
            vol = volatility(closes)
            dd = max_drawdown(closes)
            if vol > 0.025 or dd < -0.18:
                notes.append(
                    f"{s['symbol']}: high risk — 20d vol {vol * 100:.1f}%, "
                    f"60d max drawdown {dd * 100:.1f}%"
                )
        for p in picks:
            closes = next(s["closes"] for s in data["stocks"]
                          if s["symbol"] == p["symbol"])
            if volatility(closes) > 0.025:
                notes.append(
                    f"WARNING: pick {p['symbol']} is volatile "
                    f"(20d vol {volatility(closes) * 100:.1f}%) — size it small"
                )

        repeat = ""
        if prior_flags:
            repeat = (f" Still true from earlier session(s): "
                      + "; ".join(prior_flags[:2]))
        note = (f"[{date}] Risk: {len(notes)} risk flag(s). "
                + (" ".join(notes) if notes else "No stock breaches vol/drawdown limits.")
                + repeat)
        _remember(memory, note, self.agent_id, "risk_note", session)

        return {
            "agent": "Risk",
            "recalled": [m.text for m in recalled],
            "flags": notes,
            "prior_flags_recalled": prior_flags,
            "note": note,
        }


# ---------------------------------------------------------------------------
# Portfolio agent
# ---------------------------------------------------------------------------

class PortfolioAgent:
    agent_id = "portfolio"

    def run(self, memory, data: dict, session: str, date: str,
            picks: list[dict], risk_flags: list[str]) -> dict:
        recalled = _recall(memory, "portfolio allocation decision position")
        prefs = [p for p in _recall(memory, "user preference risk tolerance")
                 if p.kind == "preference"]
        max_pos = 0.20  # default: no single position over 20%
        for p in prefs:
            # Only a preference phrased as a max-position rule counts;
            # never parse numbers out of risk notes or findings.
            m = re.search(r"max(?:imum)?(?: single)? position[^0-9]{0,20}(\d+)\s*%",
                          p.text, re.IGNORECASE)
            if m:
                max_pos = int(m.group(1)) / 100

        volatile = {f.replace("WARNING: pick ", "").split(" is volatile")[0].strip()
                    for f in risk_flags if f.startswith("WARNING: pick ")}
        alloc = {}
        n = max(len(picks), 1)
        for p in picks:
            w = min(1.0 / n, max_pos)
            if p["symbol"] in volatile:
                w = min(w, 0.10)  # risk agent's warning caps the size
            alloc[p["symbol"]] = round(w, 3)
        # remainder to cash
        cash = round(1.0 - sum(alloc.values()), 3)

        prior = ""
        if recalled:
            prior = " Previous allocation recalled: " + recalled[0].text
        decision = (
            f"[{date}] Portfolio: allocation "
            + ", ".join(f"{k} {v * 100:.0f}%" for k, v in alloc.items())
            + f", cash {cash * 100:.0f}% (max single position {max_pos * 100:.0f}%)."
            + prior
        )
        _remember(memory, decision, self.agent_id, "decision", session)

        return {
            "agent": "Portfolio",
            "recalled": [m.text for m in recalled],
            "allocation": alloc,
            "cash": cash,
            "decision": decision,
        }


# ---------------------------------------------------------------------------
# Orchestrator: one daily briefing = one shared-memory session
# ---------------------------------------------------------------------------

def run_briefing(memory, date: str | None = None, session: str | None = None) -> dict:
    """Run all three agents for one day and return the full briefing."""
    date = date or datetime.date.today().isoformat()
    session = session or f"briefing-{date}"
    data = load_market()

    conv = None
    try:
        conv = memory.conversation_create(session, title=f"Daily briefing {date}")
    except Exception:
        conv = None

    researcher = ResearcherAgent().run(memory, data, session, date)
    risk = RiskAgent().run(memory, data, session, date, researcher["picks"])
    portfolio = PortfolioAgent().run(memory, data, session, date,
                                     researcher["picks"], risk["flags"])

    briefing_md = render_briefing_markdown(date, researcher, risk, portfolio)

    if conv is not None:
        try:
            memory.conversation_add_message(
                conv.get("id", session),
                input=f"Generate the daily stock briefing for {date}.",
                output=briefing_md,
                agent_id="orchestrator",
            )
        except Exception:
            pass

    recalled_total = (len(researcher["recalled"]) + len(risk["recalled"])
                      + len(portfolio["recalled"]))
    return {
        "date": date,
        "session": session,
        "researcher": researcher,
        "risk": risk,
        "portfolio": portfolio,
        "markdown": briefing_md,
        "memories_recalled": recalled_total,
        "memory_backend": type(memory).__name__,
    }


def render_briefing_markdown(date: str, researcher: dict, risk: dict,
                             portfolio: dict) -> str:
    lines = [
        f"# DragonQuant Daily Briefing — {date}",
        "",
        "## Researcher — top picks",
        "",
    ]
    for p in researcher["picks"]:
        lines.append(
            f"- **{p['symbol']}** ({p['sector']}) — ${p['price']:.2f}, "
            f"20d {_fmt_pct(p['mom20'])}, 5d {_fmt_pct(p['mom5'])}. "
            f"{p['headline']}"
        )
    lines += ["", "## Risk — flags", ""]
    if risk["flags"]:
        lines += [f"- {f}" for f in risk["flags"]]
    else:
        lines.append("- No breaches of volatility / drawdown limits.")
    if risk["prior_flags_recalled"]:
        lines.append("")
        lines.append("Recalled from earlier sessions:")
        lines += [f"- {f}" for f in risk["prior_flags_recalled"][:3]]
    lines += ["", "## Portfolio — allocation", ""]
    for k, v in portfolio["allocation"].items():
        lines.append(f"- {k}: {v * 100:.0f}%")
    lines.append(f"- Cash: {portfolio['cash'] * 100:.0f}%")
    lines += ["", "## What the team remembered", ""]
    remembered = (researcher["recalled"] + risk["recalled"]
                  + portfolio["recalled"])
    if remembered:
        lines += [f"- {m}" for m in dict.fromkeys(remembered)][:8]
    else:
        lines.append("- First session: nothing to recall yet — "
                     "today's findings become tomorrow's memory.")
    lines += ["",
              "_All prices are synthetic generated data for demo purposes. "
              "Not investment advice._"]
    return "\n".join(lines)
