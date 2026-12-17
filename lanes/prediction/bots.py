"""Twelve deterministic bots for the prediction lane (yes/no)."""

from __future__ import annotations

from papercore.engine import Bot, Snapshot


def _vote(action: str, confidence: float, reason: str) -> tuple[str, float, str]:
    return action, max(0.0, min(1.0, confidence)), reason


def _side_from_yes(snap: Snapshot, bias: float, reason: str) -> tuple[str, float, str]:
    yes = snap.features["yes_price"]
    action = "yes" if yes + bias >= 0.50 else "no"
    return _vote(action, 0.62, reason)


def book_bias(snap: Snapshot) -> tuple[str, float, str]:
    return _side_from_yes(snap, 0.00, "book bias")


def probability_edge(snap: Snapshot) -> tuple[str, float, str]:
    yes = snap.features["yes_price"]
    if 0.40 <= yes <= 0.75:
        return _side_from_yes(snap, 0.03, "mid-probability edge")
    return _vote("pass", 0.10, "probability outside edge band")


def time_pressure(snap: Snapshot) -> tuple[str, float, str]:
    hours = snap.features["time_to_resolution_hours"]
    if hours > 24:
        return _vote("pass", 0.10, "too much time pressure to be useful")
    return _side_from_yes(snap, 0.00, "short horizon")


def sophisticated_flow(snap: Snapshot) -> tuple[str, float, str]:
    f = snap.features
    if f["sophisticated_volume_pct"] >= 0.45:
        return _side_from_yes(snap, 0.02, "sophisticated flow present")
    return _vote("pass", 0.10, "sophisticated flow thin")


def volume_trend(snap: Snapshot) -> tuple[str, float, str]:
    f = snap.features
    if f["volume_trend"] > 0.20:
        return _vote("yes", 0.60, "volume trend up")
    if f["volume_trend"] < -0.20:
        return _vote("no", 0.60, "volume trend down")
    return _vote("pass", 0.10, "volume trend flat")


def social_flow(snap: Snapshot) -> tuple[str, float, str]:
    f = snap.features
    if f["social_sentiment"] > 0.20:
        return _vote("yes", 0.58, "social sentiment positive")
    if f["social_sentiment"] < -0.20:
        return _vote("no", 0.58, "social sentiment negative")
    return _vote("pass", 0.10, "social sentiment neutral")


def disagreement_gate(snap: Snapshot) -> tuple[str, float, str]:
    f = snap.features
    if f["disagreement"] > 0.60:
        return _vote("pass", 0.10, "disagreement too high")
    return _side_from_yes(snap, 0.01, "book disagreement acceptable")


def liquidity_gate(snap: Snapshot) -> tuple[str, float, str]:
    if snap.liquidity_usd < 50_000 or snap.spread_bps > 30:
        return _vote("pass", 0.10, "liquidity/spread too thin")
    return _side_from_yes(snap, 0.00, "liquidity gate passes")


def resolution_awareness(snap: Snapshot) -> tuple[str, float, str]:
    f = snap.features
    if f["time_to_resolution_hours"] < 6 and 0.40 <= f["yes_price"] <= 0.60:
        return _vote("pass", 0.10, "coin-flip near resolution")
    return _side_from_yes(snap, 0.00, "resolution-aware")


def mean_reversion(snap: Snapshot) -> tuple[str, float, str]:
    f = snap.features
    yes = f["yes_price"]
    if yes < 0.35 and f["volume_trend"] > 0.0:
        return _vote("yes", 0.50, "low yes with positive volume")
    if yes > 0.65 and f["volume_trend"] < 0.0:
        return _vote("no", 0.50, "high yes with negative volume")
    return _vote("pass", 0.10, "no reversion signal")


def contrarian_fade(snap: Snapshot) -> tuple[str, float, str]:
    f = snap.features
    if f["yes_price"] > 0.75 and f["volume_trend"] < -0.10:
        return _vote("no", 0.50, "fade overheated book")
    if f["yes_price"] < 0.25 and f["volume_trend"] > 0.10:
        return _vote("yes", 0.50, "fade oversold book")
    return _vote("pass", 0.10, "no fade signal")


def consensus_alignment(snap: Snapshot) -> tuple[str, float, str]:
    f = snap.features
    if (
        f["sophisticated_volume_pct"] > 0.50
        and f["social_sentiment"] > 0.10
        and f["volume_trend"] > 0.0
    ):
        return _vote("yes", 0.68, "sophisticated flow, sentiment, volume aligned")
    if (
        f["sophisticated_volume_pct"] > 0.50
        and f["social_sentiment"] < -0.10
        and f["volume_trend"] < 0.0
    ):
        return _vote("no", 0.68, "sophisticated flow, sentiment, volume aligned")
    return _vote("pass", 0.10, "alignment absent")


BOTS: tuple[Bot, ...] = (
    Bot("book_bias", book_bias),
    Bot("probability_edge", probability_edge),
    Bot("time_pressure", time_pressure),
    Bot("sophisticated_flow", sophisticated_flow),
    Bot("volume_trend", volume_trend),
    Bot("social_flow", social_flow),
    Bot("disagreement_gate", disagreement_gate),
    Bot("liquidity_gate", liquidity_gate),
    Bot("resolution_awareness", resolution_awareness),
    Bot("mean_reversion", mean_reversion),
    Bot("consensus_alignment", consensus_alignment),
    Bot("contrarian_fade", contrarian_fade),
)
