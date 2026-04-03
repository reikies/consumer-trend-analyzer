from __future__ import annotations

import pandas as pd

BUY_INTENT_PHRASES = (
    "best ",
    "vs ",
    "versus ",
    "alternative ",
    "for ",
    "review",
    "price",
    "buy",
)


def compute_intent_score(keyword: str) -> float:
    text = (keyword or "").lower()
    score = 10.0
    for phrase in BUY_INTENT_PHRASES:
        if phrase in text:
            score += 12.5
    return min(score, 100.0)


def compute_opportunity_score(weeks_seen: int, breakout_hits: int, avg_growth: float, intent_score: float) -> float:
    # Weighted blend:
    # - consistency matters most for reducing one-off spike noise
    # - breakout frequency adds short-term upside
    # - avg growth keeps momentum in view
    # - intent score biases toward monetizable queries
    consistency = min((weeks_seen / 4.0) * 40.0, 40.0)
    breakout_signal = min((breakout_hits / 3.0) * 25.0, 25.0)
    growth_signal = min((max(avg_growth, 0.0) / 5000.0) * 20.0, 20.0)
    intent_signal = (max(min(intent_score, 100.0), 0.0) / 100.0) * 15.0
    return round(consistency + breakout_signal + growth_signal + intent_signal, 2)


def score_snapshot_df(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return df
    scored = df.copy()
    scored["intent_score"] = scored["keyword"].apply(compute_intent_score)
    scored["opportunity_score"] = scored.apply(
        lambda row: compute_opportunity_score(
            weeks_seen=int(row.get("weeks_seen", 0)),
            breakout_hits=int(row.get("breakout_hits", 0)),
            avg_growth=float(row.get("avg_growth", 0.0)),
            intent_score=float(row.get("intent_score", 0.0)),
        ),
        axis=1,
    )
    return scored
