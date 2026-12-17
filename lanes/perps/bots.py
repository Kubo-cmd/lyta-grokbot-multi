"""Twelve deterministic bots for the perps lane."""

from __future__ import annotations

from papercore.engine import Bot, Snapshot


def _vote(action: str, confidence: float, reason: str) -> tuple[str, float, str]:
    return action, max(0.0, min(1.0, confidence)), reason


def trend_filter(snap: Snapshot) -> tuple[str, float, str]:
    f = snap.features
    change = f["price_change_1h"]
    if change > 0.30 and f["funding_rate"] < 0.001:
        return _vote("long", 0.70, "positive trend with benign funding")
    if change < -0.30 and f["funding_rate"] > -0.001:
        return _vote("short", 0.70, "negative trend with benign funding")
    return _vote("pass", 0.10, "trend/funding conflict")


def funding_flow(snap: Snapshot) -> tuple[str, float, str]:
    f = snap.features
    if f["funding_rate"] < 0.0002:
        return _vote("long", 0.58, "funding not crowded long")
    if f["funding_rate"] > 0.0005:
        return _vote("short", 0.58, "funding crowded long")
    return _vote("pass", 0.10, "funding neutral")


def oi_build(snap: Snapshot) -> tuple[str, float, str]:
    f = snap.features
    change = f["price_change_1h"]
    if f["oi_change_1h"] > 0.005 and change > 0:
        return _vote("long", 0.64, "OI and price both rising")
    if f["oi_change_1h"] > 0.005 and change < 0:
        return _vote("short", 0.64, "OI and price both falling")
    return _vote("pass", 0.10, "OI not expanding with price")


def liquidation_risk(snap: Snapshot) -> tuple[str, float, str]:
    f = snap.features
    if f["liquidations_5m"] > 300_000:
        return _vote("pass", 0.10, "liquidation cascade too large")
    change = f["price_change_1h"]
    if change > 0:
        return _vote("long", 0.55, "clean book, upside flow")
    if change < 0:
        return _vote("short", 0.55, "clean book, downside flow")
    return _vote("pass", 0.10, "no directional flow")


def spread_liquidity(snap: Snapshot) -> tuple[str, float, str]:
    if snap.spread_bps >= 3 or snap.liquidity_usd < 100_000:
        return _vote("pass", 0.10, "spread/liquidity too wide")
    change = snap.features["price_change_1h"]
    if change > 0:
        return _vote("long", 0.60, "liquid, upside move")
    if change < 0:
        return _vote("short", 0.60, "liquid, downside move")
    return _vote("pass", 0.10, "no move")


def volatility_trend(snap: Snapshot) -> tuple[str, float, str]:
    f = snap.features
    if f["volatility"] > 0.05:
        return _vote("pass", 0.10, "volatility too high for mean reversion")
    change = f["price_change_1h"]
    if change > 0:
        return _vote("long", 0.55, "low-vol upside")
    if change < 0:
        return _vote("short", 0.55, "low-vol downside")
    return _vote("pass", 0.10, "no move")


def basis_carry(snap: Snapshot) -> tuple[str, float, str]:
    f = snap.features
    change = f["price_change_1h"]
    if f["funding_rate"] < 0 and change > -0.50:
        return _vote("long", 0.52, "carry-positive long")
    if f["funding_rate"] > 0.001 and change < 0.50:
        return _vote("short", 0.52, "carry-negative short")
    return _vote("pass", 0.10, "carry signal weak")


def order_flow(snap: Snapshot) -> tuple[str, float, str]:
    flow = snap.features["flow_1h"]
    if flow > 0.20:
        return _vote("long", 0.57, "order flow positive")
    if flow < -0.20:
        return _vote("short", 0.57, "order flow negative")
    return _vote("pass", 0.10, "order flow neutral")


def risk_gate(snap: Snapshot) -> tuple[str, float, str]:
    f = snap.features
    if (
        snap.spread_bps > 10
        or snap.liquidity_usd < 100_000
        or abs(f["funding_rate"]) > 0.003
        or f["liquidations_5m"] > 500_000
    ):
        return _vote("pass", 0.10, "risk gate failed")
    change = f["price_change_1h"]
    if change > 0:
        return _vote("long", 0.72, "risk gate passes, upside")
    if change < 0:
        return _vote("short", 0.72, "risk gate passes, downside")
    return _vote("pass", 0.10, "no direction")


def momentum_confirm(snap: Snapshot) -> tuple[str, float, str]:
    f = snap.features
    if f["volatility"] >= 0.04:
        return _vote("pass", 0.10, "volatility blocks momentum")
    change = f["price_change_1h"]
    if change > 0.80:
        return _vote("long", 0.66, "strong momentum")
    if change < -0.80:
        return _vote("short", 0.66, "strong momentum")
    return _vote("pass", 0.10, "momentum weak")


def market_breadth(snap: Snapshot) -> tuple[str, float, str]:
    f = snap.features
    if f["volatility"] >= 0.02:
        return _vote("pass", 0.10, "breadth too noisy")
    change = f["price_change_4h"]
    if change > 0:
        return _vote("long", 0.54, "low-vol 4h trend up")
    if change < 0:
        return _vote("short", 0.54, "low-vol 4h trend down")
    return _vote("pass", 0.10, "no breadth trend")


def contrarian_fade(snap: Snapshot) -> tuple[str, float, str]:
    f = snap.features
    if f["volatility"] < 0.02:
        return _vote("pass", 0.10, "fade needs volatility")
    change = f["price_change_1h"]
    if change < -2.0:
        return _vote("long", 0.50, "sharp dip, liquid book")
    if change > 2.0:
        return _vote("short", 0.50, "sharp spike, liquid book")
    return _vote("pass", 0.10, "no fade signal")


BOTS: tuple[Bot, ...] = (
    Bot("trend_filter", trend_filter),
    Bot("funding_flow", funding_flow),
    Bot("oi_build", oi_build),
    Bot("liquidation_risk", liquidation_risk),
    Bot("spread_liquidity", spread_liquidity),
    Bot("volatility_trend", volatility_trend),
    Bot("basis_carry", basis_carry),
    Bot("order_flow", order_flow),
    Bot("risk_gate", risk_gate),
    Bot("momentum_confirm", momentum_confirm),
    Bot("market_breadth", market_breadth),
    Bot("contrarian_fade", contrarian_fade),
)
