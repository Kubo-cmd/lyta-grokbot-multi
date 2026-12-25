"""Twelve deterministic bots for the memecoin lane."""

from __future__ import annotations

from papercore.engine import Bot, Snapshot


def _vote(action: str, confidence: float, reason: str) -> tuple[str, float, str]:
    return action, max(0.0, min(1.0, confidence)), reason


def scout_activity(snap: Snapshot) -> tuple[str, float, str]:
    f = snap.features
    if f["progress"] is None:
        # No on-chain progress source in this feed -> honest abstain, never a
        # fabricated progress value.
        return _vote("pass", 0.10, "progress unavailable (no on-chain source)")
    if f["buys_5m"] >= 6 and f["wallets"] >= 20 and 10 <= f["progress"] <= 72:
        return _vote("long", 0.65, "buys and wallets are active")
    return _vote("pass", 0.10, "activity too thin")


def liquidity_depth(snap: Snapshot) -> tuple[str, float, str]:
    if snap.liquidity_usd >= 100_000 and snap.spread_bps <= 30:
        return _vote("long", 0.60, "deep enough book")
    return _vote("pass", 0.10, "liquidity/spread too thin")


def holder_health(snap: Snapshot) -> tuple[str, float, str]:
    f = snap.features
    if f["holders"] >= 50 and f["top10_pct"] <= 25:
        return _vote("long", 0.62, "holder base is not top-heavy")
    return _vote("pass", 0.10, "holder concentration too high")


def dev_safety(snap: Snapshot) -> tuple[str, float, str]:
    f = snap.features
    if f["dev_pct"] is None:
        # No creator-balance source in this feed -> honest abstain, never a
        # fabricated dev number or a fabricated pass.
        return _vote("pass", 0.10, "dev_pct unavailable (no creator-balance source)")
    if f["dev_pct"] <= 12 and f["rug_risk"] <= 3:
        return _vote("long", 0.70, "dev/rug checks pass")
    return _vote("pass", 0.10, "dev or rug risk too high")


def narrative_score(snap: Snapshot) -> tuple[str, float, str]:
    if snap.features["analyst_score"] >= 0.70:
        return _vote("long", 0.68, "narrative score is strong")
    return _vote("pass", 0.10, "narrative score weak")


def curve_progress(snap: Snapshot) -> tuple[str, float, str]:
    f = snap.features
    if f["progress"] is None:
        # No on-chain progress source in this feed -> honest abstain.
        return _vote("pass", 0.10, "progress unavailable (no on-chain source)")
    if 15 <= f["progress"] <= 65:
        return _vote("long", 0.55, "curve is in an active band")
    return _vote("pass", 0.10, "curve outside active band")


def buy_spike(snap: Snapshot) -> tuple[str, float, str]:
    f = snap.features
    if f["buys_5m"] >= 12 and f["volume_24h"] >= 75_000:
        return _vote("long", 0.66, "buy spike with volume")
    return _vote("pass", 0.10, "no buy spike")


def holder_growth(snap: Snapshot) -> tuple[str, float, str]:
    f = snap.features
    if f["holders"] >= 100 and f["top10_pct"] <= 30:
        return _vote("long", 0.60, "holder growth without concentration")
    return _vote("pass", 0.10, "holder growth absent")


def wash_filter(snap: Snapshot) -> tuple[str, float, str]:
    f = snap.features
    if f["dev_pct"] is None:
        # Cannot assess dev, but top10/rug are present -> evaluate what we have.
        if f["top10_pct"] > 30 or f["rug_risk"] > 5:
            return _vote("pass", 0.10, "wash/owner risk flags (dev unavailable)")
        return _vote("long", 0.55, "no obvious wash/owner flags (dev unavailable)")
    if f["top10_pct"] > 30 or f["dev_pct"] > 18 or f["rug_risk"] > 5:
        return _vote("pass", 0.10, "wash/owner risk flags")
    return _vote("long", 0.55, "no obvious wash/owner flags")


def social_volume(snap: Snapshot) -> tuple[str, float, str]:
    f = snap.features
    if f["volume_24h"] >= 150_000 and f["buys_5m"] >= 8:
        return _vote("long", 0.58, "social/volume breadth")
    return _vote("pass", 0.10, "volume breadth weak")


def risk_gate(snap: Snapshot) -> tuple[str, float, str]:
    f = snap.features
    if f["dev_pct"] is None:
        # dev unavailable -> fall back to the rug/spread checks we do have.
        if f["rug_risk"] <= 2 and snap.spread_bps <= 25:
            return _vote("long", 0.75, "rug/spread tight (dev unavailable)")
        return _vote("pass", 0.10, "risk gate failed (dev unavailable)")
    if f["rug_risk"] <= 2 and snap.spread_bps <= 25 and f["dev_pct"] <= 15:
        return _vote("long", 0.75, "tight risk gate")
    return _vote("pass", 0.10, "risk gate failed")


def contrarian(snap: Snapshot) -> tuple[str, float, str]:
    f = snap.features
    if f["price_change_5m"] < -1.0 and f["analyst_score"] >= 0.65 and f["rug_risk"] <= 3:
        return _vote("long", 0.50, "dip with intact fundamentals")
    return _vote("pass", 0.10, "no dip signal")


BOTS: tuple[Bot, ...] = (
    Bot("scout_activity", scout_activity),
    Bot("liquidity_depth", liquidity_depth),
    Bot("holder_health", holder_health),
    Bot("dev_safety", dev_safety),
    Bot("narrative_score", narrative_score),
    Bot("curve_progress", curve_progress),
    Bot("buy_spike", buy_spike),
    Bot("holder_growth", holder_growth),
    Bot("wash_filter", wash_filter),
    Bot("social_volume", social_volume),
    Bot("risk_gate", risk_gate),
    Bot("contrarian", contrarian),
)
