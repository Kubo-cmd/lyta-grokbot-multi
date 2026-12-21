"""Memecoin lane implementation."""

from __future__ import annotations

from papercore.feeds import MemecoinFeed
from papercore.lane import BaseLane

from .bots import BOTS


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
        if f["analyst_score"] < 0.60:
            return "analyst_score_below_0.60"
        return None
