"""Spot lane implementation."""

from __future__ import annotations

from papercore.feeds import SpotFeed
from papercore.lane import BaseLane

from .bots import BOTS


class SpotLane(BaseLane):
    bots = BOTS
    feed: SpotFeed

    def __init__(self, spec):
        super().__init__(spec)
        self.feed = SpotFeed()

    def snapshot(self, tick: int, rng):
        return self.feed.advance(rng)

    def entry_gate(self, snap):
        f = snap.features
        if snap.spread_bps > 10:
            return "spread_above_10"
        if snap.liquidity_usd < 100_000:
            return "liquidity_below_100k"
        if f["volatility"] > 0.15:
            return "volatility_above_0.15"
        if f["rsi"] > 95 or f["rsi"] < 5:
            return "rsi_extreme"
        if abs(f["price_change_1h"]) > 0.50:
            return "price_change_1h_extreme"
        if f["volume_24h"] < 10_000:
            return "volume_below_10k"
        return None
