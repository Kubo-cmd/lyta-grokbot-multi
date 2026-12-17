"""Twelve deterministic bots for the spot lane."""

from __future__ import annotations

from papercore.engine import Bot, Snapshot


def _vote(action: str, confidence: float, reason: str) -> tuple[str, float, str]:
    return action, max(0.0, min(1.0, confidence)), reason


def trend_confirm(snap: Snapshot) -> tuple[str, float, str]:
    f = snap.features
    if f["ema_fast"] > f["ema_slow"] and f["price_change_1h"] > 0:
        return _vote("long", 0.70, "EMA stack is bullish")
    if f["ema_fast"] < f["ema_slow"] and f["price_change_1h"] < 0:
        return _vote("short", 0.70, "EMA stack is bearish")
    return _vote("pass", 0.10, "EMA stack unresolved")


def rsi_contrarian(snap: Snapshot) -> tuple[str, float, str]:
    rsi = snap.features["rsi"]
    if rsi < 30:
        return _vote("long", 0.64, "RSI oversold")
    if rsi > 70:
        return _vote("short", 0.64, "RSI overbought")
    return _vote("pass", 0.10, "RSI neutral")


def volume_confirmation(snap: Snapshot) -> tuple[str, float, str]:
    f = snap.features
    if f["volume_z"] > 1.0 and f["price_change_1h"] > 0:
        return _vote("long", 0.66, "volume and price aligned up")
    if f["volume_z"] < -1.0 and f["price_change_1h"] < 0:
        return _vote("short", 0.66, "volume and price aligned down")
    return _vote("pass", 0.10, "volume/price disagreement")


def mean_reversion(snap: Snapshot) -> tuple[str, float, str]:
    f = snap.features
    if f["rsi"] < 25 and f["volume_z"] > 0.0:
        return _vote("long", 0.58, "oversold with volume")
    if f["rsi"] > 75 and f["volume_z"] < 0.0:
        return _vote("short", 0.58, "overbought with volume")
    return _vote("pass", 0.10, "no mean-reversion signal")


def momentum(snap: Snapshot) -> tuple[str, float, str]:
    change = snap.features["price_change_1h"]
    if change > 1.0:
        return _vote("long", 0.68, "strong 1h momentum")
    if change < -1.0:
        return _vote("short", 0.68, "strong 1h momentum")
    return _vote("pass", 0.10, "momentum weak")


def volatility_breakout(snap: Snapshot) -> tuple[str, float, str]:
    f = snap.features
    if f["volatility"] > 0.04:
        change = f["price_change_1h"]
        if change > 0:
            return _vote("long", 0.60, "high-vol upside breakout")
        if change < 0:
            return _vote("short", 0.60, "high-vol downside breakout")
    return _vote("pass", 0.10, "no breakout")


def trend_following_4h(snap: Snapshot) -> tuple[str, float, str]:
    change = snap.features["price_change_4h"]
    if change > 0:
        return _vote("long", 0.60, "4h trend up")
    if change < 0:
        return _vote("short", 0.60, "4h trend down")
    return _vote("pass", 0.10, "4h trend flat")


def risk_gate(snap: Snapshot) -> tuple[str, float, str]:
    f = snap.features
    if (
        snap.spread_bps > 10
        or snap.liquidity_usd < 100_000
        or f["volatility"] > 0.05
        or f["volume_24h"] < 10_000
    ):
        return _vote("pass", 0.10, "risk gate failed")
    change = f["price_change_1h"]
    if change > 0:
        return _vote("long", 0.72, "risk gate passes, upside")
    if change < 0:
        return _vote("short", 0.72, "risk gate passes, downside")
    return _vote("pass", 0.10, "no direction")


def liquidity_depth(snap: Snapshot) -> tuple[str, float, str]:
    if snap.liquidity_usd < 250_000 or snap.spread_bps > 15:
        return _vote("pass", 0.10, "book too thin")
    change = snap.features["price_change_1h"]
    if change > 0:
        return _vote("long", 0.62, "deep book, upside")
    if change < 0:
        return _vote("short", 0.62, "deep book, downside")
    return _vote("pass", 0.10, "no move")


def volume_spike(snap: Snapshot) -> tuple[str, float, str]:
    f = snap.features
    if f["volume_z"] > 1.5 and f["price_change_1h"] > 0:
        return _vote("long", 0.68, "volume spike up")
    if f["volume_z"] < -1.5 and f["price_change_1h"] < 0:
        return _vote("short", 0.68, "volume spike down")
    return _vote("pass", 0.10, "no volume spike")


def breakout(snap: Snapshot) -> tuple[str, float, str]:
    f = snap.features
    if f["ema_fast"] > f["ema_slow"] and f["rsi"] < 80 and f["price_change_1h"] > 0:
        return _vote("long", 0.62, "breakout with room")
    if f["ema_fast"] < f["ema_slow"] and f["rsi"] > 20 and f["price_change_1h"] < 0:
        return _vote("short", 0.62, "breakdown with room")
    return _vote("pass", 0.10, "no breakout")


def contrarian_fade(snap: Snapshot) -> tuple[str, float, str]:
    f = snap.features
    if f["rsi"] < 20 and f["price_change_1h"] < -2.0:
        return _vote("long", 0.52, "extreme dip fade")
    if f["rsi"] > 80 and f["price_change_1h"] > 2.0:
        return _vote("short", 0.52, "extreme spike fade")
    return _vote("pass", 0.10, "no fade")


BOTS: tuple[Bot, ...] = (
    Bot("trend_confirm", trend_confirm),
    Bot("rsi_contrarian", rsi_contrarian),
    Bot("volume_confirmation", volume_confirmation),
    Bot("mean_reversion", mean_reversion),
    Bot("momentum", momentum),
    Bot("volatility_breakout", volatility_breakout),
    Bot("trend_following_4h", trend_following_4h),
    Bot("risk_gate", risk_gate),
    Bot("liquidity_depth", liquidity_depth),
    Bot("volume_spike", volume_spike),
    Bot("breakout", breakout),
    Bot("contrarian_fade", contrarian_fade),
)
