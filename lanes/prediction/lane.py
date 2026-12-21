"""Prediction lane implementation (binary yes/no markets)."""

from __future__ import annotations

from papercore.feeds import PredictionFeed
from papercore.lane import BaseLane

from .bots import BOTS


class PredictionLane(BaseLane):
    bots = BOTS
    feed: PredictionFeed

    def __init__(self, spec):
        super().__init__(spec)
        self.feed = PredictionFeed()

    def snapshot(self, tick: int, rng):
        return self.feed.advance(rng)

    def entry_gate(self, snap):
        f = snap.features
        if snap.resolved:
            return None
        if not (0.03 <= f["yes_price"] <= 0.97):
            return "yes_outside_0.03_0.97"
        if snap.liquidity_usd < 10_000:
            return "liquidity_below_10k"
        if f["volume_24h"] < 1_000:
            return "volume_below_1k"
        if f["time_to_resolution_hours"] <= 1:
            return "time_to_resolution_le_1h"
        if f["disagreement"] > 0.60:
            return "disagreement_above_0.60"
        if f["sophisticated_volume_pct"] < 0.20:
            return "sophisticated_volume_below_0.20"
        return None
