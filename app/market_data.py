"""
Synthetic market data for DragonQuant Agents.

All prices are GENERATED (seeded random walk) — no paid market data, no
live quotes, no real tickers' real prices. Ticker symbols are used only as
labels for the demo dataset. 60 trading days ending on the briefing date.

Regenerate deterministically with:  python3 -m app.market_data
"""

from __future__ import annotations

import json
import math
import os
import random

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_PATH = os.path.join(BASE_DIR, "data", "stocks.json")

# label, sector, start price, daily drift, daily volatility, dividend yield %
UNIVERSE = [
    ("DRGN", "Technology", 182.0, 0.0012, 0.021, 0.4),
    ("QNTM", "Technology", 96.0, 0.0008, 0.026, 0.0),
    ("VOLT", "Energy", 54.0, -0.0004, 0.019, 3.1),
    ("SOLR", "Energy", 31.0, 0.0015, 0.031, 0.0),
    ("BEAN", "Consumer", 74.0, 0.0005, 0.014, 2.2),
    ("BREW", "Consumer", 128.0, 0.0003, 0.016, 1.8),
    ("BANK", "Financials", 61.0, 0.0006, 0.015, 2.9),
    ("INSR", "Financials", 88.0, 0.0004, 0.012, 3.4),
    ("HLTH", "Healthcare", 143.0, 0.0009, 0.017, 1.1),
    ("PHRM", "Healthcare", 47.0, 0.0002, 0.024, 0.0),
    ("RAIL", "Industrials", 112.0, 0.0005, 0.013, 2.0),
    ("SHIP", "Industrials", 39.0, -0.0002, 0.028, 4.2),
]

NEWS_POOL = [
    "{t} beats revenue expectations; management raises guidance.",
    "{t} announces a new buyback program.",
    "{t} faces supply-chain delays in its largest division.",
    "Analysts upgrade {t} on improving margins.",
    "{t} reports softer-than-expected orders; shares volatile.",
    "{t} unveils a new product line aimed at enterprise customers.",
    "Regulators open a review into {t}'s pricing practices.",
    "{t} signs a multi-year distribution deal.",
]


def generate(seed: int = 20261211, days: int = 60) -> dict:
    rng = random.Random(seed)
    stocks = []
    for symbol, sector, start, drift, vol, div_yield in UNIVERSE:
        closes = []
        price = start
        for _ in range(days):
            shock = rng.gauss(drift, vol)
            price = max(price * (1 + shock), 1.0)
            closes.append(round(price, 2))
        headline = rng.choice(NEWS_POOL).format(t=symbol)
        stocks.append({
            "symbol": symbol,
            "sector": sector,
            "dividend_yield_pct": div_yield,
            "closes": closes,
            "latest_headline": headline,
        })
    return {"generated": True, "synthetic": True, "days": days,
            "seed": seed, "stocks": stocks}


def load() -> dict:
    if not os.path.exists(DATA_PATH):
        data = generate()
        os.makedirs(os.path.dirname(DATA_PATH), exist_ok=True)
        with open(DATA_PATH, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
        return data
    with open(DATA_PATH, encoding="utf-8") as f:
        return json.load(f)


# -- simple analytics used by the agents -----------------------------------

def sma(closes: list[float], n: int) -> float:
    return sum(closes[-n:]) / min(n, len(closes))


def returns(closes: list[float], n: int) -> float:
    if len(closes) <= n:
        return 0.0
    return closes[-1] / closes[-1 - n] - 1


def volatility(closes: list[float], n: int = 20) -> float:
    window = closes[-n:]
    if len(window) < 2:
        return 0.0
    rets = [window[i] / window[i - 1] - 1 for i in range(1, len(window))]
    mean = sum(rets) / len(rets)
    var = sum((r - mean) ** 2 for r in rets) / len(rets)
    return math.sqrt(var)


def max_drawdown(closes: list[float], n: int = 60) -> float:
    window = closes[-n:]
    peak, worst = window[0], 0.0
    for p in window:
        peak = max(peak, p)
        worst = min(worst, p / peak - 1)
    return worst


if __name__ == "__main__":
    data = generate()
    os.makedirs(os.path.dirname(DATA_PATH), exist_ok=True)
    with open(DATA_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    print(f"wrote {DATA_PATH} ({len(data['stocks'])} tickers, "
          f"{data['days']} days, synthetic)")
