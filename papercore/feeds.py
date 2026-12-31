"""Deterministic synthetic feed for the memecoin paper lane.

This feed is not market data. It exists so the lane logic can be tested
offline with zero burn. The feed emits a :class:`Snapshot`; memecoin
interpretations live in the lane module.
"""

from __future__ import annotations

import random

from .engine import Snapshot


def _snap(
    tick: int,
    symbol: str,
    price: float,
    spread_bps: float,
    liquidity_usd: float,
    volume_24h: float,
    volume_5m: float,
    features: dict[str, float],
    resolved: bool | None = None,
) -> Snapshot:
    half = price * max(spread_bps, 0.0) / 10_000.0 / 2.0
    return Snapshot(
        tick=tick,
        symbol=symbol,
        price=price,
        bid=price - half,
        ask=price + half,
        spread_bps=spread_bps,
        liquidity_usd=liquidity_usd,
        volume_24h=volume_24h,
        volume_5m=volume_5m,
        features=features,
        resolved=resolved,
    )


class MemecoinFeed:
    """Pump.fun-style token with a persistent up/down/flat regime."""

    def __init__(self) -> None:
        self.tick = 0
        self.price = 1.0
        self.start_price = 1.0
        self.regime = "flat"
        self.regime_ticks = 0
        self.progress = 12.0
        self.liquidity = 250_000.0
        self.holders = 80
        self.volume_24h = 120_000.0
        self.price_5m = 1.0
        self.price_1h = 1.0

    def advance(self, rng: random.Random) -> Snapshot:
        self.tick += 1
        if self.tick % 5 == 0:
            self.price_5m = self.price
        if self.tick % 20 == 0:
            self.price_1h = self.price

        self.regime_ticks -= 1
        if self.regime_ticks <= 0:
            self.regime = rng.choices(
                ["up", "down", "flat"],
                weights=[0.38, 0.27, 0.35],
                k=1,
            )[0]
            self.regime_ticks = rng.randint(8, 35)

        if self.regime == "up":
            drift = rng.uniform(0.004, 0.030)
            shock = rng.gauss(0.0, 0.010)
            self.price *= max(0.2, 1.0 + drift + shock)
            self.progress = min(75.0, self.progress + rng.uniform(0.4, 1.8))
            self.liquidity *= rng.uniform(0.995, 1.030)
            self.holders += rng.randint(1, 8)
            self.volume_24h *= rng.uniform(0.98, 1.10)
        elif self.regime == "down":
            drift = rng.uniform(-0.035, -0.004)
            shock = rng.gauss(0.0, 0.014)
            self.price *= max(0.05, 1.0 + drift + shock)
            self.progress = max(8.0, self.progress - rng.uniform(0.2, 1.2))
            self.liquidity *= rng.uniform(0.970, 1.010)
            self.holders = max(10, self.holders - rng.randint(0, 6))
            self.volume_24h *= rng.uniform(0.90, 1.02)
        else:
            self.price *= max(0.2, 1.0 + rng.gauss(0.0, 0.008))
            self.progress = min(75.0, max(8.0, self.progress + rng.uniform(-0.4, 0.6)))
            self.liquidity *= rng.uniform(0.990, 1.010)
            self.holders += rng.randint(-2, 3)
            self.volume_24h *= rng.uniform(0.96, 1.04)

        # Rare rug/dump shock; the entry gate is expected to filter most of it.
        if rng.random() < 0.010:
            self.price *= rng.uniform(0.25, 0.70)
            self.regime = "down"
            self.regime_ticks = 8

        self.liquidity = max(20_000.0, min(2_000_000.0, self.liquidity))
        self.holders = max(10, min(1_000, self.holders))
        self.volume_24h = max(10_000.0, min(2_000_000.0, self.volume_24h))
        self.progress = max(8.0, min(75.0, self.progress))

        if self.regime == "up":
            buys = rng.randint(10, 35)
            top10 = rng.uniform(8, 20)
            rug = rng.uniform(0, 2)
        elif self.regime == "down":
            buys = rng.randint(0, 8)
            top10 = rng.uniform(30, 70)
            rug = rng.uniform(3, 9)
        else:
            buys = rng.randint(4, 18)
            top10 = rng.uniform(15, 35)
            rug = rng.uniform(1, 4)

        # analyst_score is a deterministic function of the candidate's inputs,
        # using the SAME desk scorer the live lane and lane.py use (no RNG draw).
        from pumpfun_desk_simulator import _desk_analyst_score

        analyst = _desk_analyst_score(
            liquidity_usd=self.liquidity,
            buys_5m=buys,
            volume_24h=self.volume_24h,
            top10_pct=top10,
            rug_risk=rug,
        )
        # The synthetic feed has no creator-balance source, so dev_pct is honestly
        # MISSING (None) rather than an RNG-fabricated number.
        dev_pct = None

        volume_5m = self.volume_24h / 288.0 * rng.uniform(0.5, 2.0)
        features = {
            "age_min": min(180.0, self.tick * 0.5),
            "buys_5m": float(buys),
            "wallets": float(max(5, int(self.holders * rng.uniform(0.6, 1.8)))),
            "holders": float(self.holders),
            "top10_pct": top10,
            "dev_pct": dev_pct,
            "analyst_score": analyst,
            "rug_risk": rug,
            "liquidity_usd": self.liquidity,
            "volume_24h": self.volume_24h,
            "volume_5m": volume_5m,
            # The synthetic feed has no on-chain progress source, so progress is
            # honestly MISSING (None) rather than a simulated/RNG-fabricated value.
            "progress": None,
            "pump_h1": (self.price / self.start_price - 1.0) * 100.0,
            "price_change_5m": (self.price / self.price_5m - 1.0 if self.price_5m else 0.0),
            "price_change_1h": (self.price / self.price_1h - 1.0 if self.price_1h else 0.0),
        }
        return _snap(
            tick=self.tick,
            symbol="TOKEN",
            price=self.price,
            spread_bps=8.0,
            liquidity_usd=self.liquidity,
            volume_24h=self.volume_24h,
            volume_5m=volume_5m,
            features=features,
        )
