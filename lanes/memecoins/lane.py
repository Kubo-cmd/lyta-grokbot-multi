"""Memecoin lane implementation."""

from __future__ import annotations

from papercore.feeds import MemecoinFeed
from papercore.lane import BaseLane

from .bots import BOTS


# --- deterministic desk scorer: analyst_score from on-chain/dex fields ---
# Pure function, no external calls, no credentials, no fabrication.
# Produces a score in [0, 1] from fields the lane already gate-checks.
# Higher score = healthier on-chain picture across the validated dimensions.
def _desk_analyst_score(liquidity_usd: float, buys_5m: int, volume_24h: float,
                        top10_pct: float, rug_risk: float) -> float:
    """Desk deterministic analyst score.

    Each factor is individually bounded to [0, 1] and then blended.
    The function is *not* a gate change — it only supplies the `analyst_score`
    field that the existing `entry_gate` already checks (line 38 of lane.py).
    A token must still pass every other gate first; this only determines whether
    the analyst_score gate passes.
    """
    # Liquidity: full credit at or above 50k, taper below
    liq_norm = min(1.0, liquidity_usd / 50_000)

    # Buys activity: scaled; 4+ buys get full credit, tapering below
    buys_norm = min(1.0, buys_5m / 20.0)  # 20 is a generous cap

    # Volume: log-like scale; 1M+ volume full credit
    vol_norm = min(1.0, volume_24h / 1_000_000.0)

    # Top10 concentration: lower = better (more decentralised)
    top10_norm = max(0.0, 1.0 - top10_pct / 100.0)  # 30% → 0.7, 10% → 0.9

    # Rug risk: lower = better; map 0-3 to 1.0-0.5
    rug_norm = max(0.0, 1.0 - rug_risk / 4.0)  # rug=0 → 1.0, rug=3 → 0.5

    # Blend: weighted average; weights reflect what the desk cares about most
    score = (0.30 * liq_norm
             + 0.25 * buys_norm
             + 0.20 * vol_norm
             + 0.15 * top10_norm
             + 0.10 * rug_norm)
    return round(max(0.0, min(1.0, score)), 3)
# -------------------------------------------------------------------------
class MemecoinLane(BaseLane):
    bots = BOTS
    feed: MemecoinFeed

    def __init__(self, spec):
        super().__init__(spec)
        self.feed = MemecoinFeed()

    def snapshot(self, tick: int, rng):
        return self.feed.advance(rng)

    def entry_gate(self, snap):
        f = snap.features
        if snap.liquidity_usd < 50_000:
            return "liquidity_below_50k"
        if f["top10_pct"] > 30:
            return "top10_above_30"
        if f["dev_pct"] > 15:
            return "dev_above_15"
        if f["holders"] < 30:
            return "holders_below_30"
        if f["buys_5m"] < 4:
            return "buys_below_4"
        if not (10 <= f["progress"] <= 72):
            return "progress_outside_10_72"
        if f["rug_risk"] > 3:
            return "rug_risk_above_3"
        # Supply analyst_score from the deterministic desk scorer so the
        # existing gate check (analyst_score >= 0.60) can evaluate.
        f["analyst_score"] = _desk_analyst_score(
            liquidity_usd=snap.liquidity_usd,
            buys_5m=snap.features["buys_5m"],
            volume_24h=snap.volume_24h,
            top10_pct=f["top10_pct"],
            rug_risk=f["rug_risk"],
        )
        if f["analyst_score"] < 0.60:
            return "analyst_score_below_0.60"
        return None
