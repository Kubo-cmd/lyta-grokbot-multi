"""Deterministic synthetic feeds for the four paper lanes.

These feeds are not market data.  They exist so the lane logic can be tested
offline with zero burn.  Every feed emits a :class:`Snapshot`; lane-specific
interpretations live in the lane modules.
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


class PerpsFeed:
    """Perp feed with funding, OI, liquidations, and a trend regime."""

    def __init__(self) -> None:
        self.tick = 0
        self.price = 100.0
        self.start_price = 100.0
        self.regime = "flat"
        self.regime_ticks = 0
        self.funding_rate = 0.0
        self.open_interest = 1_000_000.0
        self.oi_1h = self.open_interest
        self.liquidations_5m = 0.0
        self.volatility = 0.01
        self.price_1h = 100.0
        self.price_4h = 100.0

    def advance(self, rng: random.Random) -> Snapshot:
        self.tick += 1
        if self.tick % 20 == 0:
            self.price_1h = self.price
        if self.tick % 80 == 0:
            self.price_4h = self.price
        if self.tick % 20 == 0:
            self.oi_1h = self.open_interest

        self.regime_ticks -= 1
        if self.regime_ticks <= 0:
            self.regime = rng.choices(
                ["up", "down", "flat"],
                weights=[0.38, 0.27, 0.35],
                k=1,
            )[0]
            self.regime_ticks = rng.randint(8, 35)

        if self.regime == "up":
            drift = rng.uniform(0.002, 0.018)
            shock = rng.gauss(0.0, 0.006)
            self.price *= max(0.5, 1.0 + drift + shock)
            self.funding_rate = rng.uniform(0.0002, 0.0030)
            self.open_interest *= rng.uniform(1.000, 1.040)
            self.liquidations_5m = rng.uniform(0, 150_000)
            self.volatility = min(0.08, 0.008 + rng.uniform(0, 0.012))
        elif self.regime == "down":
            drift = rng.uniform(-0.018, -0.002)
            shock = rng.gauss(0.0, 0.007)
            self.price *= max(0.5, 1.0 + drift + shock)
            self.funding_rate = rng.uniform(-0.0030, -0.0002)
            self.open_interest *= rng.uniform(0.960, 1.000)
            self.liquidations_5m = rng.uniform(50_000, 450_000)
            self.volatility = min(0.08, 0.010 + rng.uniform(0, 0.015))
        else:
            self.price *= max(0.5, 1.0 + rng.gauss(0.0, 0.005))
            self.funding_rate = rng.uniform(-0.0005, 0.0005)
            self.open_interest *= rng.uniform(0.99, 1.01)
            self.liquidations_5m = rng.uniform(0, 250_000)
            self.volatility = min(0.06, 0.006 + rng.uniform(0, 0.010))

        self.liquidity = 500_000.0 * rng.uniform(0.95, 1.10)
        self.liquidations_5m = max(0.0, min(1_000_000.0, self.liquidations_5m))
        self.volatility = max(0.005, min(0.10, self.volatility))

        features = {
            "funding_rate": self.funding_rate,
            "open_interest": self.open_interest,
            "oi_change_1h": (self.open_interest / self.oi_1h - 1.0 if self.oi_1h else 0.0),
            "liquidations_5m": self.liquidations_5m,
            "volatility": self.volatility,
            "price_change_1h": (self.price / self.price_1h - 1.0 if self.price_1h else 0.0),
            "price_change_4h": (self.price / self.price_4h - 1.0 if self.price_4h else 0.0),
            "long_short_ratio": 1.0 + self.funding_rate * 1000.0,
            "basis": self.funding_rate * 10_000.0,
            "flow_1h": rng.gauss(0.0, 0.45)
            + (0.6 if self.regime == "up" else -0.6 if self.regime == "down" else 0.0),
            "liquidity_usd": self.liquidity,
            "volume_24h": rng.uniform(1_000_000, 10_000_000),
        }
        return _snap(
            tick=self.tick,
            symbol="PERP",
            price=self.price,
            spread_bps=rng.uniform(0.5, 5.0),
            liquidity_usd=self.liquidity,
            volume_24h=features["volume_24h"],
            volume_5m=features["volume_24h"] / 288.0 * rng.uniform(0.5, 2.0),
            features=features,
        )


class PredictionFeed:
    """Binary prediction feed with a yes/no book and an eventual oracle."""

    def __init__(self) -> None:
        self.tick = 0
        self.yes = 0.50
        self.regime = "flat"
        self.regime_ticks = 0
        self.resolve_tick = 80
        self.resolved_outcome = False

    def advance(self, rng: random.Random) -> Snapshot:
        self.tick += 1
        if self.tick >= self.resolve_tick:
            self.resolved_outcome = rng.random() < 0.5
            self.yes = 1.0 if self.resolved_outcome else 0.0
            no = 0.0 if self.resolved_outcome else 1.0
            features = {
                "yes_price": self.yes,
                "no_price": no,
                "liquidity_usd": 250_000.0,
                "volume_24h": 1_000_000.0,
                "volume_5m": 50_000.0,
                "sophisticated_volume_pct": 0.60,
                "social_sentiment": 0.0,
                "volume_trend": 0.0,
                "disagreement": 0.01,
                "time_to_resolution_hours": 0.0,
            }
            return _snap(
                tick=self.tick,
                symbol="EVENT",
                price=self.yes,
                spread_bps=0.0,
                liquidity_usd=250_000.0,
                volume_24h=1_000_000.0,
                volume_5m=50_000.0,
                features=features,
                resolved=True,
            )

        self.regime_ticks -= 1
        if self.regime_ticks <= 0:
            self.regime = rng.choices(
                ["up", "down", "flat"],
                weights=[0.38, 0.27, 0.35],
                k=1,
            )[0]
            self.regime_ticks = rng.randint(8, 35)

        if self.regime == "up":
            self.yes = min(0.98, self.yes + rng.uniform(0.004, 0.035))
        elif self.regime == "down":
            self.yes = max(0.02, self.yes - rng.uniform(0.004, 0.035))
        else:
            self.yes = min(0.98, max(0.02, self.yes + rng.gauss(0.0, 0.010)))

        no = max(0.0, min(1.0, 1.0 - self.yes - 0.010))
        features = {
            "yes_price": self.yes,
            "no_price": no,
            "liquidity_usd": rng.uniform(20_000, 500_000),
            "volume_24h": rng.uniform(5_000, 2_000_000),
            "volume_5m": rng.uniform(1_000, 100_000),
            "sophisticated_volume_pct": rng.uniform(0.20, 0.80),
            "social_sentiment": rng.gauss(0.0, 0.45)
            + (0.5 if self.regime == "up" else -0.5 if self.regime == "down" else 0.0),
            "volume_trend": rng.gauss(0.0, 0.45)
            + (0.6 if self.regime == "up" else -0.6 if self.regime == "down" else 0.0),
            "disagreement": rng.uniform(0.05, 0.55),
            "time_to_resolution_hours": max(0.1, (self.resolve_tick - self.tick) * 1.5),
        }
        return _snap(
            tick=self.tick,
            symbol="EVENT",
            price=self.yes,
            spread_bps=5.0,
            liquidity_usd=features["liquidity_usd"],
            volume_24h=features["volume_24h"],
            volume_5m=features["volume_5m"],
            features=features,
        )


class SpotFeed:
    """Spot crypto feed with trend, RSI, volume, and volatility."""

    def __init__(self) -> None:
        self.tick = 0
        self.price = 100.0
        self.start_price = 100.0
        self.regime = "flat"
        self.regime_ticks = 0
        self.ema_fast = 100.0
        self.ema_slow = 100.0
        self.price_1h = 100.0
        self.price_4h = 100.0

    def advance(self, rng: random.Random) -> Snapshot:
        self.tick += 1
        if self.tick % 20 == 0:
            self.price_1h = self.price
        if self.tick % 80 == 0:
            self.price_4h = self.price

        self.regime_ticks -= 1
        if self.regime_ticks <= 0:
            self.regime = rng.choices(
                ["up", "down", "flat"],
                weights=[0.38, 0.27, 0.35],
                k=1,
            )[0]
            self.regime_ticks = rng.randint(8, 35)

        if self.regime == "up":
            self.price *= max(0.5, 1.0 + rng.uniform(0.003, 0.020) + rng.gauss(0, 0.008))
            self.ema_fast = 0.70 * self.price + 0.30 * self.ema_fast
            self.ema_slow = 0.90 * self.price + 0.10 * self.ema_slow
        elif self.regime == "down":
            self.price *= max(0.5, 1.0 + rng.uniform(-0.020, -0.003) + rng.gauss(0, 0.009))
            self.ema_fast = 0.70 * self.price + 0.30 * self.ema_fast
            self.ema_slow = 0.90 * self.price + 0.10 * self.ema_slow
        else:
            self.price *= max(0.5, 1.0 + rng.gauss(0.0, 0.008))
            self.ema_fast = 0.70 * self.price + 0.30 * self.ema_fast
            self.ema_slow = 0.90 * self.price + 0.10 * self.ema_slow

        if self.tick % 20 == 0:
            self.price_1h = self.price
        if self.tick % 80 == 0:
            self.price_4h = self.price

        change_1h = self.price / self.price_1h - 1.0 if self.price_1h else 0.0
        change_4h = self.price / self.price_4h - 1.0 if self.price_4h else 0.0
        volatility = min(
            0.10,
            max(0.005, 0.010 + abs(change_1h) * 3.0 + rng.uniform(0, 0.008)),
        )
        rsi = max(
            5.0,
            min(95.0, 50.0 + change_1h * 1500.0 - volatility * 500.0),
        )
        volume_z = rng.gauss(0.0, 1.0) + (
            1.0 if self.regime == "up" else -1.0 if self.regime == "down" else 0.0
        )

        features = {
            "rsi": rsi,
            "volume_z": volume_z,
            "volatility": volatility,
            "ema_fast": self.ema_fast,
            "ema_slow": self.ema_slow,
            "price_change_1h": change_1h,
            "price_change_4h": change_4h,
            "liquidity_usd": rng.uniform(100_000, 2_000_000),
            "volume_24h": rng.uniform(10_000, 2_000_000),
            "spread_bps": rng.uniform(0.5, 8.0),
            "trend": change_4h,
        }
        return _snap(
            tick=self.tick,
            symbol="ASSET",
            price=self.price,
            spread_bps=features["spread_bps"],
            liquidity_usd=features["liquidity_usd"],
            volume_24h=features["volume_24h"],
            volume_5m=features["volume_24h"] / 288.0 * rng.uniform(0.5, 2.0),
            features=features,
        )
