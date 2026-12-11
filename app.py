"""DragonQuant Agents — CLI entry point.

Usage:
    python3 app.py serve [--port 8000]   run the web UI
    python3 app.py briefing [--date YYYY-MM-DD]
                                          print one daily briefing
    python3 app.py demo                   run two back-to-back sessions
                                          (Day 1, then Day 2) to show
                                          cross-session recall
    python3 app.py seed                   seed preferences + 2 prior sessions
"""

from __future__ import annotations

import argparse
import datetime
import sys

from app.agents import run_briefing
from app.memory import get_memory
from app.server import seed_demo, serve


def cmd_briefing(date: str | None) -> int:
    memory = get_memory()
    briefing = run_briefing(memory, date=date or datetime.date.today().isoformat())
    print(briefing["markdown"])
    print(f"\n[backend: {briefing['memory_backend']}, "
          f"memories recalled this run: {briefing['memories_recalled']}]")
    return 0


def cmd_demo() -> int:
    memory = get_memory()
    print("=== DragonQuant Agents — two-session memory demo ===\n")
    print("--- Session 1 (2026-12-09): first run, nothing to recall ---")
    b1 = run_briefing(memory, date="2026-12-09")
    print(b1["markdown"])
    print(f"\n[recalled: {b1['memories_recalled']}]\n")
    print("--- Session 2 (2026-12-10): agents recall Session 1 ---")
    b2 = run_briefing(memory, date="2026-12-10")
    print(b2["markdown"])
    print(f"\n[recalled: {b2['memories_recalled']}]")
    print("\nProof of shared memory: Session 2's 'What the team remembered' "
          "section quotes Session 1's findings, risk flags and allocation.")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="app.py",
                                     description="DragonQuant Agents")
    sub = parser.add_subparsers(dest="cmd", required=True)
    p_serve = sub.add_parser("serve")
    p_serve.add_argument("--port", type=int, default=8000)
    p_brief = sub.add_parser("briefing")
    p_brief.add_argument("--date")
    sub.add_parser("demo")
    sub.add_parser("seed")
    args = parser.parse_args(argv)

    if args.cmd == "serve":
        serve(args.port)
    elif args.cmd == "briefing":
        return cmd_briefing(args.date)
    elif args.cmd == "demo":
        return cmd_demo()
    elif args.cmd == "seed":
        seeded = seed_demo(get_memory())
        print("Seeded:")
        for s in seeded:
            print(f"  - {s}")
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
