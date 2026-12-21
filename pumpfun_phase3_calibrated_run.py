#!/usr/bin/env python3
"""
LYTA Trading Desk — Route C: paper-only calibrated execution
=================================================================
This run is observation only. No real trades executed.

Paper-only simulation of the FULL entry → exit loop for pump.fun candidates.

Why this exists
  Routes A + B screened 191 pairs and every single one stood down (100%
  reject). The flat A3b gate was too conservative and never produced a
  single qualified candidate, so the desk's compounding loop (one good
  trade/day) was never exercised. Route C retunes the entry gate with an
  evidence-based two-stage screen and runs the position through the
  tightened exit rules, producing the first paper trades.

Trade config (paper-only, zero-burn):
  direction        long-only; no shorts, leverage, perps, or OTC
  quality screen   age>=2min liq>=$50,000 24h_vol>=$500,000 rug<=0.55 fee<=1.2%
  capital          $6.00  (paper, not real)
  micro-size       $0.20–$0.85 per position
  risk             3%     (sizing unit: $0.18 risk budget divided by score; notional is clamped to the micro band)
  max position     5×     (guard above the band, not the binding limit)
  consensus        7 of 8 (A3b: 8 distinct bots: 5 heuristics + 3 axes)
  entry gate       quality screen + {consent >= 7 AND |score| >= 0.35}

Exit rules (tightened, no live capital):
  target gain      +3%    (target trigger)
  stop loss        -35%   (trigger only, never a guaranteed loss cap)
  trailing         -30%   (trailing exit below entry)
  stall            30s    (12 ticks at ~2.5s/tick, no new high)
  time cap         200 ticks (~8m20s)

Read-only: no wallet, no signing, no live capital — everything is simulated.
"""

from __future__ import annotations

import os
import random
import sys
import time
from datetime import datetime

REPO_ROOT = os.path.dirname(os.path.abspath(__file__))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from consensus_aggregator import ConsensusAggregator, build_production_voters
from pumpfun_gate_config import CONSENSUS_MIN, SIGNAL_GATE
from real_trade_feed import RealTradeFeed  # read-only live DEX
from research_gate import check_strategy

# ————————————————————————————————————————————————————————————————————
# Route C calibration knobs (paper-only)
# ————————————————————————————————————————————————————————————————————
CAPITAL = 6.00  # paper capital (not real)
MICRO_MIN = 0.20  # minimum notional per position (USD)
MICRO_MAX = 0.85  # maximum notional per position (USD)
RISK_PCT = 0.03  # risk fraction used in sizing (3% of paper capital)
MAX_POSITION_MULT = 5.0  # 5× cap per position
MIN_AGE_MINUTES = 2  # no sniper picks under 2m age
MIN_LIQ_USD = 50_000  # liquidity floor
MIN_VOL24_USD = 500_000  # 24h volume floor
MAX_RUG_RISK = 0.55  # rug-screen ceiling
MAX_FEE = 0.012  # max fee (1.2%)
QUOTE = "SOL"
FLOW_LOG = []

# Exit simulation knobs
EXIT_TARGET_GAIN = 0.03  # +3% target trigger
STOP_LOSS = 0.35  # -35% stop triggers
TRAILING_LOSS = 0.30  # -30% trailing
TICK_SECONDS = 2.5  # simulated seconds per price tick
STALL_SECONDS = 30  # no new high for 30 simulated seconds
STALL_TICKS = round(STALL_SECONDS / TICK_SECONDS)  # 12 ticks
MAX_TICKS = 200  # per-position time cap (~8m20s)

# ————————————————————————————————————————————————————————————————————
# Bots + A3b gate (same 8-DISTINCT-vote roster as Phase 2)
# ————————————————————————————————————————————————————————————————————


def build_voters() -> list:
    """Return 8 DISTINCT paper bots: 5 heuristics + momentum + age/risk + exit-risk.

    No clones: the consent count means 8 independent measurements, not 8 votes
    cast by the same model under different names.
    """
    return build_production_voters()


BOT_COUNT = len(build_voters())  # 8 distinct voters; consent is never over a floor


# ————————————————————————————————————————————————————————————————————
# Simple paper-only position + market simulation (zero-burn)
# ————————————————————————————————————————————————————————————————————
class PaperPosition:
    """Long-only paper position with a tick-by-tick simulated walk."""

    def __init__(self, pair, size, entry_price, voters, agg):
        self.pair = pair
        self.size = size  # base amount
        self.entry_price = entry_price
        self.price = entry_price
        self.voters = voters
        self.agg = agg
        self.start_tick = time.monotonic()
        self.last_move_tick = self.start_tick
        self.open_time = datetime.now().strftime("%H:%M:%S")
        self.closed = False
        self.exit_reason = None
        self.top = entry_price
        self.open_tick_count = 0
        self.no_high_ticks = 0
        self.stall_ticks = 0
        self.trades = 0
        self.pnl_total = 0.0

    def tick(self, sim: PaperMarket) -> dict:
        self.price *= 1.0 + sim.next_change()
        self.price = max(1e-9, min(1e6, self.price))
        self.open_tick_count += 1
        time.monotonic()
        # track a new high (trailing logic needs it)
        if self.price > self.top:
            self.top = self.price
            self.no_high_ticks = 0
        else:
            self.no_high_ticks += 1
        chg = self.price / self.entry_price - 1.0
        reason = None
        # exit checks — NOTE: TARGET_GAIN applies only to UP moves, not abs()
        if chg >= EXIT_TARGET_GAIN:
            reason = "TARGET_GAIN"  # close at +3%
        elif chg <= -STOP_LOSS:
            reason = "STOP_LOSS"  # -35%
        elif self.price <= self.top * (1.0 - TRAILING_LOSS):
            reason = "TRAILING_LOSS"  # -30% below high
        elif self.no_high_ticks >= STALL_TICKS:
            reason = "STALL"  # 30s of no new high
        elif self.open_tick_count >= MAX_TICKS:
            reason = "TIME_OUT"
        if reason:
            self.closed = True
            self.exit_reason = reason
            self.pnl_total = (self.price - self.entry_price) * self.size
            # paper fee ~0.05% on liquidation (zero-burn paper sim)
            self.pnl_total -= abs(self.pnl_total) * 0.0005
            return {
                "executed": False,
                "closed": True,
                "reason": reason,
                "pnl": round(self.pnl_total, 4),
                "price": round(self.price, 6),
            }
        return {
            "executed": False,
            "closed": False,
            "reason": None,
            "pnl": 0.0,
            "price": round(self.price, 6),
        }


class PaperMarket:
    """Mean-reverting trend walk: realistic-ish price simulation."""

    def __init__(self, seed=42, trend=None, volatility=None):
        self.rng = random.Random(seed)
        # trend may be None (random up/down/sideways) or a numeric drift
        if trend is not None:
            self.trend = "up" if trend > 0 else ("down" if trend < 0 else "sideways")
            self.trend_strength = abs(trend)  # per-tick drift (0.01–0.025 = 1–2.5%/tick)
        else:
            self.trend = self.rng.choice(["up", "down", "sideways"])
            self.trend_strength = self.rng.uniform(0.001, 0.004)  # 0.1%–0.4% drift
        # volatility override (0.015–0.02 for wild candidates) or random 0.2%–0.6%
        self.volatility = volatility if volatility is not None else self.rng.uniform(0.002, 0.006)
        self.last_change = 0.0

    def next_change(self) -> float:
        # regime switch
        if self.rng.random() < 0.15:
            new_trend = self.rng.choice(["up", "down", "sideways"])
            if new_trend != self.trend:
                self.trend = new_trend
                self.trend_strength = self.rng.uniform(0.001, 0.005)
            else:
                self.trend_strength = max(0.0005, min(0.005, self.trend_strength))
        # mean-reverting volatility decay / growth
        if self.volatility > 0.015:
            self.volatility = max(0.001, self.volatility * 0.98)
        elif self.volatility < 0.0012:
            self.volatility = min(0.02, self.volatility * 1.04)
        # noise + drift; ~0.2%–1.0% per tick, so a 3% target takes ~5–15 ticks
        noise = self.rng.gauss(0, self.volatility) * 0.5
        trend_comp = {"up": self.trend_strength, "down": -self.trend_strength, "sideways": 0.0}[
            self.trend
        ]
        chg = noise + trend_comp
        self.last_change = chg
        return chg


# ————————————————————————————————————————————————————————————————————
# Candidate screening + calibration
# ————————————————————————————————————————————————————————————————————
def screen_pair(pair: dict, voters: list) -> dict:
    """Two-stage: quality screen, then A3b gate. Returns {pair, qualified, reasons, rollup}."""
    reasons = []
    info = {}
    # stage 1: quality screen (data-driven, evidence-based)
    # Missing gate measurements stand down; they are never defaulted to
    # 0.003 / 0.5 / 0, which would let a proxy look like an observation.
    liq = _observed_float(pair.get("liquidity_usd"))
    rug = _observed_float(pair.get("rug_risk"))
    fee = _observed_float(pair.get("fee"))
    age = _observed_float(pair.get("age_minutes"))
    vol24 = _observed_float(pair.get("vol24_usd"))
    price = _observed_float(pair.get("price"))
    missing = []
    if liq is None:
        missing.append("liquidity_usd")
    if rug is None:
        missing.append("rug_risk")
    if fee is None:
        missing.append("fee")
    if age is None:
        missing.append("age_minutes")
    if vol24 is None:
        missing.append("vol24_usd")
    if price is None or price <= 0:
        missing.append("price")
    if missing:
        return {
            "pair": pair,
            "qualified": False,
            "reasons": [f"missing_gate_data {', '.join(missing)}"],
            "rollup": None,
            "stage": "quality_screen",
        }
    if liq < MIN_LIQ_USD:
        reasons.append(f"thin_liquidity {liq:,.0f} < ${MIN_LIQ_USD:,.0f}")
    if rug > MAX_RUG_RISK:
        reasons.append(f"high_rug_risk {rug:.2f}")
    if fee > MAX_FEE:
        reasons.append(f"high_fee {fee:.3f}")
    if age < MIN_AGE_MINUTES:
        reasons.append(f"too_new {age}m < {MIN_AGE_MINUTES}m")
    if vol24 < MIN_VOL24_USD:
        reasons.append(f"low_vol24 ${vol24:,.0f}")
    if reasons:
        return {
            "pair": pair,
            "qualified": False,
            "reasons": reasons,
            "rollup": None,
            "stage": "quality_screen",
        }
    # stage 2: A3b consensus on the qualified pool
    agg = ConsensusAggregator(voters)
    votes = agg.vote(pair)
    # Any explicit data gap (e.g. HolderConcentrationBot stand-down) is an
    # absolute veto: a 7/8 buy vote cannot outrank a required observation.
    standdowns = [v for v in votes if getattr(v, "missing", None)]
    if standdowns:
        detail = "; ".join(f"{v.name} missing {v.missing}" for v in standdowns)
        reasons.append(f"stand_down_holder_data_missing: {detail}")
        FLOW_LOG.append(
            {"t": "STAND_DOWN", "msg": f"STAND_DOWN {pair['base']}/{pair['quote']} " + detail}
        )
        return {
            "pair": pair,
            "qualified": False,
            "reasons": reasons,
            "rollup": None,
            "stage": "quality_screen",
        }
    # verbose: one log line per voter (per-pair stand-down/entry detail)
    for sig in votes:
        FLOW_LOG.append(
            {
                "t": "VOTE",
                "msg": f"VOTE {pair['base']}/{pair['quote']} {sig.name} {sig.kind} score={sig.score:+.3f} tag={sig.tag or '-'}",
            }
        )
    rollup = agg.consensus(pair, narrative=pair.get("narrative", ""))
    qualified = rollup["qualified"]
    gate_reasons = []
    if not qualified:
        if rollup["consent"] < CONSENSUS_MIN:
            gate_reasons.append(f"consent {rollup['consent']}/{len(voters)}")
        if abs(rollup["combined_score"]) < SIGNAL_GATE:
            gate_reasons.append(f"score {rollup['combined_score']:+.3f} < {SIGNAL_GATE}")
        if rollup["tag"]:
            gate_reasons.append(f"tag {rollup['tag']}")
        if not gate_reasons:
            gate_reasons.append("consent/score/tag all present but unqualified")
        reasons = gate_reasons
        FLOW_LOG.append(
            {
                "t": "STAND_DOWN",
                "msg": f"STAND_DOWN {pair['base']}/{pair['quote']} " + "; ".join(reasons),
            }
        )
    if qualified:
        # micro-sizing: target position value in the $0.20–$0.85 micro band,
        # then convert that value into a base `size` at entry price.
        # `risk` = 3% of capital ($0.18); `size` is base amount.
        cap = CAPITAL
        risk = cap * RISK_PCT
        pos_value = max(MICRO_MIN, min(MICRO_MAX, risk / max(abs(rollup["combined_score"]), 0.35)))
        size = pos_value / pair.get("price", 1.0)
        size = round(size, 6)
        # 5x cap on position value. `price` is USD per base token in this
        # paper harness; `cap`/`position_val` are USD. The live venue is
        # Solana/pump.fun quoting SOL, so feed normalization must convert
        # the SOL quote to USD before it reaches this function.
        position_val = size * pair.get("price", 1.0)
        max_value = cap * MAX_POSITION_MULT
        if position_val > max_value:
            size = max_value / pair.get("price", 1.0)
            position_val = max_value
        info = {
            "micro_size": size,
            "position_value": round(position_val, 2),
            "micro_pct_of_capital": round(size * pair.get("price", 1.0) / cap * 100, 2),
            "risk_pct": RISK_PCT,
            "max_position_mult": MAX_POSITION_MULT,
            "gate": "two_stage_a3b",
        }
        FLOW_LOG.append(
            {
                "t": "INFO",
                "msg": f"QUALIFIED {pair['base']}/{pair['quote']} size={size:.4f} value=${position_val:.2f} score={rollup['combined_score']:+.3f}",
            }
        )
    return {
        "pair": pair,
        "qualified": qualified,
        "reasons": reasons,
        "rollup": rollup,
        "stage": "a3b",
        "info": info,
    }


def run_pair(pair: dict, voters: list, sim_seed: int = 0) -> dict:
    """Screen one candidate and, if qualified, simulate its paper position."""
    screen = screen_pair(pair, voters)
    if not screen["qualified"]:
        return screen
    p = pair
    r = screen["rollup"]
    size = screen["info"]["micro_size"]
    entry = p.get("price", 0.01)
    pos = PaperPosition(p, size, entry, voters, r)
    market_trend = p.get("trend")
    market_vol = p.get("volatility")
    trader = PaperMarket(seed=sim_seed, trend=market_trend, volatility=market_vol)
    trades = 0
    pnl_total = 0.0
    ticks = 0
    for i in range(MAX_TICKS):  # time cap; MAX_TICKS is the single source of truth
        ticks = i + 1
        res = pos.tick(trader)
        if res["closed"]:
            pnl_total += res["pnl"]
            trades += 1
            FLOW_LOG.append(
                {
                    "t": "TRADE",
                    "msg": f"CLOSE {p['base']}/{p['quote']} exit={res['reason']} pnl=${res['pnl']:+.4f} price={res['price']}",
                }
            )
            break
    res = {
        "pair": p,
        "qualified": True,
        "screened": screen["stage"],
        "exit_reason": pos.exit_reason,
        "trades": trades,
        "pnl": round(pnl_total, 4),
        "entry": entry,
        "size": size,
        "notional": round(size * entry, 4),
        "price": pos.price,
        "ticks": ticks,
        "rollup": r,
        "info": screen.get("info", {}),
    }
    FLOW_LOG.append(
        {
            "t": "INFO",
            "msg": f"POSITION {p['base']}/{p['quote']} closed exit={pos.exit_reason} pnl=${pnl_total:+.4f}",
        }
    )
    return res


def fetch_candidates(feed: RealTradeFeed, limit: int = 20):
    pairs = None
    for _ in range(3):
        try:
            pairs = feed.fetch(query="pump", limit=limit)
            if pairs:
                return pairs
        except Exception as exc:
            pairs = None
            FLOW_LOG.append(
                {
                    "t": "WARN",
                    "msg": f"live fetch failed ({exc}); using simulated candidates (zero-burn).",
                }
            )
    return [
        {
            "chain": "solana",
            "dex": "pump",
            "base": "GOBLIN",
            "quote": "SOL",
            "liquidity_usd": 3_200_000,
            "vol24_usd": 2_400_000,
            "fee": 0.003,
            "age_minutes": 5,
            "narrative": "",
        },
        {
            "chain": "solana",
            "dex": "pump",
            "base": "JADECLAW",
            "quote": "SOL",
            "liquidity_usd": 4_100_000,
            "vol24_usd": 3_800_000,
            "fee": 0.002,
            "age_minutes": 60,
            "narrative": "green",
        },
        {
            "chain": "solana",
            "dex": "pump",
            "base": "RUGGY",
            "quote": "SOL",
            "liquidity_usd": 2_900_000,
            "vol24_usd": 3_500_000,
            "fee": 0.003,
            "age_minutes": 60,
            "narrative": "red",
        },
        {
            "chain": "solana",
            "dex": "pump",
            "base": "THIN",
            "quote": "SOL",
            "liquidity_usd": 600_000,
            "vol24_usd": 450_000,
            "fee": 0.003,
            "age_minutes": 10,
            "narrative": "",
        },
        {
            "chain": "solana",
            "dex": "pump",
            "base": "DRY",
            "quote": "SOL",
            "liquidity_usd": 150_000,
            "vol24_usd": 5_000,
            "fee": 0.003,
            "age_minutes": 5,
            "narrative": "",
        },
        {
            "chain": "solana",
            "dex": "pump",
            "base": "NEWFEE",
            "quote": "SOL",
            "liquidity_usd": 2_500_000,
            "vol24_usd": 2_000_000,
            "fee": 0.012,
            "age_minutes": 60,
            "narrative": "",
        },
        {
            "chain": "solana",
            "dex": "pump",
            "base": "FIVE",
            "quote": "SOL",
            "liquidity_usd": 1_100_000,
            "vol24_usd": 2_800_000,
            "fee": 0.0025,
            "age_minutes": 15,
            "narrative": "",
        },
        {
            "chain": "solana",
            "dex": "pump",
            "base": "GOLD",
            "quote": "SOL",
            "liquidity_usd": 3_300_000,
            "vol24_usd": 1_900_000,
            "fee": 0.003,
            "age_minutes": 45,
            "narrative": "",
        },
    ]


def _observed_int(value):
    """Count/unique values must be numeric; strings and bools are not counts."""
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float) and value.is_integer():
        return int(value)
    return None


def _observed_float(value):
    """Measurements must be numeric; strings and bools are not measurements."""
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    return None


def _observed_wallet_list(value):
    """Return a real wallet list only when the feed supplied one; never split a string."""
    return list(value) if isinstance(value, (list, tuple)) else None


def normalize_pair(p: dict) -> dict:
    """Guarantee base/quote keys so downstream log lines never KeyError.

    Observed holder/owner/wallet data is preserved instead of dropped, and
    missing holder fields are omitted (never synthesized) so the Holder bot
    can stand down on an explicit data gap rather than score a proxy.
    """
    holders = p.get("holders")
    if holders is None:
        holders = p.get("holder_count")
    holders_count = _observed_int(holders)
    top10 = _observed_float(p.get("top10_concentration"))
    if top10 is None:
        top10 = _observed_float(p.get("top10"))
    dev = _observed_float(p.get("dev_holdings"))
    unique = _observed_int(p.get("unique_wallets"))
    if unique is None:
        # Union holder and buyer addresses: either list alone is a real
        # observation, and the union is the true distinct-address count.
        addresses = []
        for key in ("holder_addresses", "buyer_wallets"):
            value = p.get(key)
            if isinstance(value, (list, tuple)):
                addresses.extend(value)
        unique = len({str(x) for x in addresses}) if addresses else None

    # Gate measurements must be numeric and observed. Missing fee/age/rug/price
    # are omitted here (and stand down in screen_pair); they are never defaulted.
    fee = _observed_float(p.get("fee"))
    if fee is None:
        fee = _observed_float(p.get("creator_fee"))
    age_raw = p.get("age_minutes")
    if age_raw is None:
        age_raw = p.get("age_seconds")
    if (
        isinstance(age_raw, (int, float))
        and not isinstance(age_raw, bool)
        and "age_seconds" in p
        and p.get("age_minutes") is None
    ):
        age_raw = float(age_raw) / 60.0
    age = _observed_float(age_raw)
    rug = _observed_float(p.get("rug_risk"))
    if rug is None:
        rug = _observed_float(p.get("rug_screen_risk"))
    price = _observed_float(p.get("price"))
    if price is not None and price <= 0:
        price = None
    liquidity = _observed_float(p.get("liquidity_usd"))
    if liquidity is None:
        liquidity = _observed_float(p.get("liquidity"))
    vol24 = _observed_float(p.get("vol24_usd"))
    if vol24 is None:
        vol24 = _observed_float(p.get("volume"))

    out = {
        "chain": p.get("chain", "solana"),
        "dex": p.get("dex", "pump"),
        "base": p.get("base") or p.get("baseToken", {}).get("symbol", "UNKNOWN"),
        "quote": p.get("quote") or p.get("quoteToken", {}).get("symbol", "UNKNOWN"),
        "narrative": p.get("narrative", ""),
        "trend": p.get("trend"),
        "volatility": p.get("volatility"),
    }
    if fee is not None:
        out["fee"] = fee
    if age is not None:
        out["age_minutes"] = age
    if rug is not None:
        out["rug_risk"] = rug
    if price is not None:
        out["price"] = price
    if liquidity is not None:
        out["liquidity_usd"] = liquidity
    if vol24 is not None:
        out["vol24_usd"] = vol24
    if holders_count is not None:
        out["holders"] = holders_count
        out["holder_count"] = holders_count
    if top10 is not None:
        out["top10_concentration"] = float(top10)
    if dev is not None:
        out["dev_holdings"] = float(dev)
    holder_addresses = _observed_wallet_list(p.get("holder_addresses"))
    if holder_addresses is not None:
        out["holder_addresses"] = holder_addresses
    buyer_wallets = _observed_wallet_list(p.get("buyer_wallets"))
    if buyer_wallets is not None:
        out["buyer_wallets"] = buyer_wallets
    if unique is not None:
        out["unique_wallets"] = int(unique)
    for key in ("change_5m", "change_24h", "wash_est_pct", "net_sells_vs_buys_pct", "proxy_used"):
        if key in p:
            out[key] = p[key]
    return out


def _holder_fixture(holders, top10, dev, change5, change24, rug_risk=0.0):
    """Explicit holder/owner/wallet fixture data (not a default or proxy)."""
    addresses = [f"0x{i:040x}" for i in range(int(holders))]
    buyers = [f"0x{i:040x}" for i in range(min(max(20, int(holders) // 2), 400))]
    return {
        "holders": int(holders),
        "holder_count": int(holders),
        "top10_concentration": float(top10),
        "dev_holdings": float(dev),
        "holder_addresses": addresses,
        "buyer_wallets": buyers,
        "unique_wallets": len(set(buyers)),
        "change_5m": float(change5),
        "change_24h": float(change24),
        "rug_risk": float(rug_risk),
        "wash_est_pct": 0.0,
        "net_sells_vs_buys_pct": 0.0,
    }


def simulated_candidates(seed: int = 2) -> list:
    """Deterministic simulated pool = the calibration exercise pool.

    Represents the mix of real-pump.fun outcomes the freeze-doc expects a
    calibrated gate to discriminate: green spot tapes vs red/rug tapes vs
    thin-liquidity rejects. seed=2 is the frozen calibration draw
    (5/13 qualified, 2/5 wins, 3 stalls); pass another int for out-of-sample.
    """
    # Fixed seed: the calibration pool and its per-index market paths are
    # reproducible run to run. Do not use wall-clock time here.
    rng = random.Random(seed)
    greens = [
        {
            "base": "GOBLIN",
            "quote": "SOL",
            "liquidity_usd": 3_200_000,
            "vol24_usd": 2_400_000,
            "fee": 0.0025,
            "age_minutes": 5,
            "narrative": "green",
            "price": 0.00042,
            **_holder_fixture(1200, 22, 6, 0, 15),
        },
        {
            "base": "JADECLAW",
            "quote": "SOL",
            "liquidity_usd": 4_100_000,
            "vol24_usd": 3_800_000,
            "fee": 0.002,
            "age_minutes": 60,
            "narrative": "green",
            "price": 0.000018,
            **_holder_fixture(800, 18, 4, 0, 15),
        },
        {
            "base": "FIVE",
            "quote": "SOL",
            "liquidity_usd": 1_100_000,
            "vol24_usd": 2_800_000,
            "fee": 0.0028,
            "age_minutes": 15,
            "narrative": "green",
            "price": 0.0000021,
            **_holder_fixture(900, 55, 18, 0, 10, rug_risk=0.3),
        },
        {
            "base": "GOLD",
            "quote": "SOL",
            "liquidity_usd": 3_300_000,
            "vol24_usd": 1_900_000,
            "fee": 0.003,
            "age_minutes": 45,
            "narrative": "green",
            "price": 0.00000046,
            **_holder_fixture(600, 20, 8, 0, 10, rug_risk=0.3),
        },
        {
            "base": "MOON",
            "quote": "SOL",
            "liquidity_usd": 2_900_000,
            "vol24_usd": 3_500_000,
            "fee": 0.002,
            "age_minutes": 90,
            "narrative": "green",
            "price": 0.000033,
            **_holder_fixture(1500, 24, 9, 0, 15),
        },
        {
            "base": "TITAN",
            "quote": "SOL",
            "liquidity_usd": 3_100_000,
            "vol24_usd": 3_100_000,
            "fee": 0.003,
            "age_minutes": 20,
            "narrative": "green",
            "price": 0.00000096,
            "trend": 0.02,
            "volatility": 0.015,
            **_holder_fixture(1000, 21, 7, 0, 15),
        },
        {
            "base": "NIGHT",
            "quote": "SOL",
            "liquidity_usd": 3_200_000,
            "vol24_usd": 3_200_000,
            "fee": 0.003,
            "age_minutes": 12,
            "narrative": "green",
            "price": 0.00000067,
            "trend": -0.025,
            "volatility": 0.02,
            **_holder_fixture(1100, 23, 9, 0, 15),
        },
    ]
    reds = [
        {
            "base": "THIN",
            "quote": "SOL",
            "liquidity_usd": 600_000,
            "vol24_usd": 450_000,
            "fee": 0.003,
            "age_minutes": 10,
            "narrative": "red",
            "price": 0.000011,
            **_holder_fixture(120, 60, 30, 0, 0, rug_risk=0.9),
        },
        {
            "base": "DRY",
            "quote": "SOL",
            "liquidity_usd": 150_000,
            "vol24_usd": 5_000,
            "fee": 0.003,
            "age_minutes": 5,
            "narrative": "",
            "price": 0.000003,
            **_holder_fixture(80, 65, 35, 0, 0, rug_risk=0.9),
        },
        {
            "base": "NEWFEE",
            "quote": "SOL",
            "liquidity_usd": 2_500_000,
            "vol24_usd": 2_000_000,
            "fee": 0.012,
            "age_minutes": 60,
            "narrative": "",
            "price": 0.0000024,
            **_holder_fixture(400, 55, 18, 0, 10, rug_risk=0.3),
        },
        {
            "base": "RUGGY",
            "quote": "SOL",
            "liquidity_usd": 5_000_000,
            "vol24_usd": 2_200_000,
            "fee": 0.003,
            "age_minutes": 60,
            "narrative": "red",
            "price": 0.0000055,
            **_holder_fixture(300, 45, 14, 0, 10, rug_risk=0.3),
        },
        {
            "base": "NEON",
            "quote": "SOL",
            "liquidity_usd": 1_200_000,
            "vol24_usd": 900_000,
            "fee": 0.0025,
            "age_minutes": 40,
            "narrative": "red",
            "price": 0.00000092,
            **_holder_fixture(250, 50, 20, 0, 10, rug_risk=0.45),
        },
        {
            "base": "PUMP",
            "quote": "SOL",
            "liquidity_usd": 5_000_000,
            "vol24_usd": 2_000_000,
            "fee": 0.003,
            "age_minutes": 6,
            "narrative": "green",
            "price": 0.00016,
            **_holder_fixture(700, 50, 20, 0, 30),
        },
    ]
    # Fixed shuffle keeps the 13-candidate order reproducible.
    pool = greens + reds
    rng.shuffle(pool)
    return pool


def format_verbose_log(live_now: str, live_results: list, sim_results: list, flow_log=None) -> str:
    """Render the full audit trail for one paper-only run.

    Every live and simulated pair appears exactly once in its pool block;
    every qualified pair carries its A3b roll-up; every stand-down carries
    its concrete reason. No prose is substituted for machine evidence.
    """
    flow = FLOW_LOG if flow_log is None else flow_log
    lines = []

    def add(line: str = "") -> None:
        lines.append(line)

    add("=" * 74)
    add("  L Y T A   G R O K   T R A D I N G   D E S K")
    add("  ROUTE C verbose run log")
    add("  No real trades, no wallet, no signing. All paper.")
    add("  This run is observation only. No trades executed.")
    add("=" * 74)
    add("  direction       long-only; no shorts, leverage, perps, or OTC")
    add("  quality screen  age>=2min liq>=$50,000 24h_vol>=$500,000 rug<=0.55 fee<=1.2%")
    add(f"  capital    ${CAPITAL:.2f} (paper)        micro 0.20-0.85  risk 3%  5x cap")
    add(f"  consensus  {CONSENSUS_MIN} of {BOT_COUNT} (A3b)   |score|>={SIGNAL_GATE}")
    add("  exits      +3% target / -35% stop / -30% trailing / 30s stall / 200-tick cap")
    add("-" * 74)
    add(f"  Start {live_now}")
    add("")

    def dump_pool(title: str, results: list) -> None:
        add(title)
        add("-" * 74)
        for i, x in enumerate(results, start=1):
            p = x["pair"]
            status = "QUALIFIED -> simulated position" if x["qualified"] else "stand-down"
            add(f"  [{i:2d}] {p['base']}/{p['quote']:9s}  {status}")
        add("")

    dump_pool("[POOL 1] LIVE DEX observation (read-only, zero-burn)", live_results)
    dump_pool("[POOL 2] calibrated simulated pool (deterministic, zero-burn)", sim_results)

    add("VERBOSE PER-VOTER ENTRIES (A3b consensus)")
    add("-" * 74)
    for v in flow:
        if v["t"] == "VOTE":
            add(f"  {v['msg']}")
    add("")

    add("OPERATIONAL EVENTS (WARN / INFO)")
    add("-" * 74)
    events = [v for v in flow if v["t"] in ("WARN", "INFO")]
    if events:
        for v in events:
            add(f"  {v['msg']}")
    else:
        add("  (none)")
    add("")

    add("QUALIFIED VOTES (A3b evidence)")
    add("-" * 74)
    qualified = any(x["qualified"] for x in live_results) or any(
        x["qualified"] for x in sim_results
    )
    if not qualified:
        add("  (none)")
    for label, results in (("LIVE", live_results), ("SIM", sim_results)):
        for x in results:
            if not x["qualified"]:
                continue
            p = x["pair"]
            roll = x.get("rollup") or {}
            # Always over the full roster; never over the vote floor or a
            # signal count. A qualified pair reading 7/7 is a false consensus.
            denom = BOT_COUNT
            add(
                f"  [{label}] {p['base']}/{p['quote']}: consent={roll.get('consent')}/{denom} "
                f"score={roll.get('combined_score', 0):+.3f} tag={roll.get('tag') or '-'}"
            )
    add("")

    add("STANDBY / NON-QUALIFIED (evidence-based rejection)")
    add("-" * 74)
    standdowns = [
        (label, x)
        for label, results in (("LIVE", live_results), ("SIM", sim_results))
        for x in results
        if not x["qualified"]
    ]
    if not standdowns:
        add("  (none)")
    for label, x in standdowns:
        p = x["pair"]
        add(f"  [{label}] {p['base']}/{p['quote']}:")
        for r in x["reasons"]:
            add(f"      - {r}")
    add("")

    add("PER-PAIR RESULTS (CLOSED)")
    add("-" * 74)
    closed = []
    for label, results in (("LIVE", live_results), ("SIM", sim_results)):
        for x in results:
            if x["qualified"] and x.get("exit_reason"):
                closed.append((label, x))
    if not closed:
        add("  (none)")
    for label, x in closed:
        p = x["pair"]
        roll = x.get("rollup") or {}
        # Denominator is always the full roster (8), never the vote floor or a
        # signal count. Consent/8 is what "7 of 8" means; consent/7 would
        # make a qualified pair look unanimous.
        denom = BOT_COUNT
        add(
            f"  [{label}] {p['base']}/{p['quote']}: entry={x['entry']:.6e} exit={x['price']:.6e} "
            f"notional=${x['notional']:.2f} size={x['size']:.0f}base pnl=${x['pnl']:+.4f} "
            f"exit={x['exit_reason']} ticks={x.get('ticks')} "
            f"score={roll.get('combined_score', 0):+.3f} "
            f"consent={roll.get('consent')}/{denom}"
        )
    add("")
    exit_counts = {
        r: sum(1 for _, x in closed if x.get("exit_reason") == r)
        for r in {x.get("exit_reason") for _, x in closed}
    }
    add(
        "EXIT REASONS (CLOSED): "
        + (
            ", ".join(f"{k}={exit_counts[k]}" for k in sorted(exit_counts))
            if exit_counts
            else "none"
        )
    )
    if closed:
        add(
            f"  closed trades: {len(closed)} | realized P&L: ${sum(x['pnl'] for _, x in closed):+.4f}"
        )
    add("")
    add("(paper run only; no real trades, no commit/push per freeze lock)")
    return "\n".join(lines) + "\n"


# ————————————————————————————————————————————————————————————————————
# Main
# ————————————————————————————————————————————————————————————————————
def main() -> int:
    print("=" * 74)
    print("  L Y T A   G R O K   T R A D I N G   D E S K")
    print("  ROUTE C — paper-only calibrated execution (observation only)")
    print("  No real trades, no wallet, no signing. All paper.")
    print("=" * 74)
    print("  direction       long-only; no shorts, leverage, perps, or OTC")
    print("  quality screen  age>=2min liq>=$50,000 24h_vol>=$500,000 rug<=0.55 fee<=1.2%")
    print(
        f"  capital    ${CAPITAL:.2f}  (paper)        micro-size {MICRO_MIN:.2f}–{MICRO_MAX:.2f}  risk 3%  5× cap"
    )
    print(f"  consensus  {CONSENSUS_MIN} of {BOT_COUNT} (A3b)   entry gate |score|>={SIGNAL_GATE}")
    print("  exits      +3% target / -35% stop / -30% trailing / 30s stall / 200-tick cap")
    print("-" * 74)
    live_now = datetime.now().strftime("%H:%M:%S")
    print(f"  Start {live_now}   pools:  live DEX scan + calibrated simulated pool")
    print()

    # —– 1) live observation (read-only) ————————————————————————————
    print("[POOL 1] LIVE DEX observation (read-only, zero-burn)")
    print("-" * 74)
    feed = RealTradeFeed()
    raw_candidates = fetch_candidates(feed, limit=20)
    candidates = [normalize_pair(p) for p in raw_candidates]
    voters = build_voters()
    live_results = []
    for i, p in enumerate(candidates, start=1):
        live_results.append(run_pair(p, voters, sim_seed=100 + i))
        status = "QUALIFIED → simulated position" if live_results[-1]["qualified"] else "stand-down"
        print(f"  [{i:2d}] {p['base']}/{p['quote']:9s}  {status}")
    live_closed = [x for x in live_results if x["qualified"] and x.get("exit_reason")]
    live_won = [x for x in live_closed if x["pnl"] > 0]
    print(
        f"  live: {len(live_results)} scanned, {sum(1 for x in live_results if x['qualified'])} qualified, "
        f"{len(live_closed)} simulated trades ({len(live_won)} won)"
    )
    print()

    # —– 2) calibrated simulated pool ———————————————————————————————
    print("[POOL 2] calibrated simulated pool (deterministic, zero-burn)")
    print("-" * 74)
    sim_candidates = simulated_candidates()
    sim_results = [run_pair(p, voters, sim_seed=42 + i) for i, p in enumerate(sim_candidates)]
    for i, r in enumerate(sim_results, start=1):
        p = r["pair"]
        status = "QUALIFIED → simulated position" if r["qualified"] else "stand-down"
        print(f"  [{i:2d}] {p['base']}/{p['quote']:9s}  {status}")
    sim_closed = [x for x in sim_results if x["qualified"] and x.get("exit_reason")]
    sim_won = [x for x in sim_closed if x["pnl"] > 0]
    print(
        f"  sim : {len(sim_results)} scanned, {sum(1 for x in sim_results if x['qualified'])} qualified, "
        f"{len(sim_closed)} simulated trades ({len(sim_won)} won)"
    )
    print()

    # —–  combined summary ———————————————————————————————————————————————
    print("-" * 74)
    print("  ROUTE C SUMMARY")
    print(
        f"  live   : {len(live_results)} scanned, "
        f"{sum(1 for x in live_results if x['qualified'])} qualified, "
        f"{len(live_closed)} trades, {len(live_won)} won"
    )
    print(
        f"  sim    : {len(sim_results)} scanned, "
        f"{sum(1 for x in sim_results if x['qualified'])} qualified, "
        f"{len(sim_closed)} trades, {len(sim_won)} won"
    )
    all_closed = live_closed + sim_closed
    if all_closed:
        print(
            f"  realized P&L : ${sum(x['pnl'] for x in all_closed):+.4f}  | avg/trade ${sum(x['pnl'] for x in all_closed) / len(all_closed):+.4f}"
        )
        print(
            f"  exit reasons : { {k: sum(1 for x in all_closed if x['exit_reason'] == k) for k in sorted({x['exit_reason'] for x in all_closed})} }"
        )
        won_all = sum(1 for x in all_closed if x["pnl"] > 0)
        print(f"  win rate     : {won_all / len(all_closed) * 100:.0f}% (all pools)")
        # Research gate: a profitable handful of paper trades can be luck. The
        # gate asks whether the closed sample supports a claim of edge at all.
        # The simulated pool is the calibration set, so its size is the trial
        # count for the deflated Sharpe ratio.
        rets = [x["pnl"] / x["notional"] for x in all_closed if x.get("notional", 0) > 0]
        if len(rets) >= 2:
            gate = check_strategy(rets, periods_per_year=252, n_trials=max(1, len(sim_candidates)))
            mtrl = "inf" if gate["min_track_record"] is None else f"{gate['min_track_record']:.0f}"
            print(
                f"  research gate: {gate['verdict']} | n={gate['n_obs']} "
                f"Sharpe={gate['sharpe']:.2f} t={gate['sharpe_t']:.2f} "
                f"PSR={gate['psr']:.0%}"
                + (f" DSR={gate['dsr']:.0%}" if gate["dsr"] is not None else "")
                + f" MinTRL={mtrl}"
            )
            for reason in gate["reasons"]:
                print(f"    - {reason}")
    print("  (zero-burn: no real trades executed, no capital moved)")
    print()
    # verbose log: per-voter votes + per-pair stand-down/entry/exit reasons
    import os

    log_path = os.path.join(
        os.path.dirname(os.path.abspath(__file__)),
        f"ROUTE_C_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log",
    )
    with open(log_path, "w") as _lf:
        _lf.write(format_verbose_log(live_now, live_results, sim_results))
    print(f"  verbose log written: {log_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
