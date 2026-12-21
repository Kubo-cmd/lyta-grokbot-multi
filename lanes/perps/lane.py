"""Perps lane implementation."""

from __future__ import annotations

from papercore.feeds import PerpsFeed
from papercore.lane import BaseLane

from .bots import BOTS


class PerpsLane(BaseLane):
    bots = BOTS
    feed: PerpsFeed

    def __init__(self, spec):
        super().__init__(spec)
        self.feed = PerpsFeed()

    def snapshot(self, tick: int, rng):
        return self.feed.advance(rng)

    def entry_gate(self, snap):
        f = snap.features
        if snap.spread_bps > 10:
            return "spread_above_10"
        if snap.liquidity_usd < 100_000:
            return "liquidity_below_100k"
        if abs(f["funding_rate"]) > 0.003:
            return "funding_abs_above_0.003"
        if f["oi_change_1h"] > 0.50 or f["oi_change_1h"] < -0.50:
            return "oi_change_extreme"
        if f["liquidations_5m"] > 500_000:
            return "liquidations_above_500k"
        if f["volatility"] > 0.05:
            return "volatility_above_0.05"
        return None
