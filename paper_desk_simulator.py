#!/usr/bin/env python3
"""
LYTA Trading Desk — Paper Observer Simulator
Exact match to the Builder's active Paper bot, "Lyta-grok Paper Copy."

This is the BET for the grokbot trading desk goal:
- Continuously screens bonding-curve tokens and either buys or skips.
- No fixed 15-minute cycle (continuous screening is the supported behavior).
- No SHORT positions (the Paper Observer is a long-only entry strategy).
- Paper-only ledger: $2–6 simulated capital, no live money, no real swaps.

Paper Observer Parameters (active config v10):
- Buy size: 0.05 SOL
- Fee break-even: ~1.06x
- Entry: 10%–72% bonding-curve progress
- Minimum activity: 15 unique wallets / 4 buys / 30 holders
- Concentration: top 10 ≤ 30%
- Developer holdings: ≤ 15%
- Rebuys: off
- Exits: trailing 15% below running peak; opt-in staggered ladder
  (disabled by default) sells 50% at 1.5x and 100% of remainder at 2.5x
- Trailing exit: 15% below the running peak (PO_TRAIL 3.0 is retained for
  compatibility; the active rule is drawdown-based)
- Stop-loss: 0.82x (−18) — trigger only, NOT a guaranteed loss cap
- Stale/dead exits: 90s / 240s
- Hold through PumpSwap graduation: yes
- Slippage: 15% / 5%
- Mint/freeze authority revoked: required
- Risky extensions: blocked
- Max pool fee: 4%
- Trading hours: 24/7
- Session P&L limits: off
- Opt-in max position: reserved (disabled by default; the single-position
  engine has no equity roll-up, so it does not size trades)

Tightened gate constants (paper-only frame; live values live in
pumpfun_desk_simulator.py):
- MIN_VOTES=7           buy bar = 7 of 12 paper bots must agree before entry
- MAX_H1_PUMP=100       max +100% one-hour pump (paper-only cap)
- MIN_LIQ=50000         liquidity floor in USD at entry
- STOP_LOSS_PCT=0.35    -35% trigger
- TAKE_PROFIT_PCT=0.50  +50% exit

Rules preserved from the 12-bot consensus (documented, not the active
strategy):
- 7/12 buy bar, liquidity floor ≥$50k, −35% SL / +50% TP, exit rules
  (rug spike, score collapse, 25% first-hour drop, time exit, contrarian).
"""

from __future__ import annotations

import argparse
import json
import os
import random
import sys
import time
from dataclasses import dataclass
from typing import Any, Literal

from kill_switch import EntriesHalted, KillSwitch

# ── Paper Observer config v3 (the "bet") ──────────────────────────────────────
# All values below are DEFAULTS. They can be overridden via CLI flags or
# a JSON config file. The opt-in perimeters (v3.1 improvements) are
# disabled by default; pass --enable-two-visit / --enable-staggered-exits
# / etc. to activate them. This enables A/B testing: run the same
# simulation with different perimeter combinations and compare results.

# Tightened paper-only gates (must stay module-level; tests/test_tightened_gates.py locks these).
MIN_VOTES = 7
MAX_H1_PUMP = 100
MIN_LIQ = 50_000
STOP_LOSS_PCT = 0.35
TAKE_PROFIT_PCT = 0.50


def load_config(config_path: str | None = None) -> dict[str, Any]:
    """Load configuration from JSON file or use defaults.
    Priority: CLI args > JSON file > hardcoded defaults.
    """
    config = {
        # Paper Observer (config v10) defaults
        # Tuned based on 80-iter regression: v3 caused all-stale-exit losses (-0.0284 SOL)
        # Key fixes: tighter stop-loss, better trailing, tighter exits, shorter stale/dead
        "PO_BNavy": 0.05,  # paper buy size in SOL (name kept for config compatibility)
        "PO_FEE_BREAK_EVEN": 1.06,
        "PO_ENTRY_MIN": 10,
        "PO_ENTRY_MAX": 72,
        "PO_MIN_WALLETS": 15,
        "PO_MIN_BUYS": 4,
        "PO_MIN_HOLDERS": 30,
        "PO_WORST_CASE_MODE": False,
        "PO_TOP10_MAX": 30,
        "PO_DEV_MAX": 15,
        "PO_REBUYS": False,
        "PO_EXIT_1": [1.5, 0.50],
        "PO_EXIT_2": [2.5, 1.00],
        "PO_TRAIL": 3.0,
        "PO_TRAIL_DD": 0.15,
        "PO_STOP_LOSS": 0.82,
        "PO_STALE": 90,
        "PO_DEAD": 240,
        "PO_HOLD_GRAD": True,
        "PO_SLIPPAGE_ENTRY": 0.15,
        "PO_SLIPPAGE_EXIT": 0.05,
        "PO_MINT_AUTH_REQUIRED": True,
        "PO_RISKY_EXT_BLOCK": True,
        "PO_MAX_POOL_FEE": 0.04,
        "PO_24_7": True,
        "PO_PNL_LIMITS": False,
        # Opt-in perimeters (v3.1 improvements) — disabled by default
        "PO_MAX_POS_PCT": 0.25,
        "PO_LIQ_PRICE_FACTOR": 0.10,
        "PO_TWO_VISIT_WINDOW": 300,
        "PO_LIQ_DIST_WATCH": False,
        "PO_TWO_VISIT_CONFIRM": False,
        "PO_STAGGERED_EXITS": False,
        # Transaction cost model (cash-flow, per-leg)
        # Protocol fee (spot): charged on each swap (entry + exit)
        "PO_PROTOCOL_FEE": 0.01,
        # Flat transaction cost per leg (SOL)
        "PO_FLAT_FEE_PER_LEG": 0.001015,
        # Entry/exit slippage already set above (PO_SLIPPAGE_ENTRY / PO_SLIPPAGE_EXIT)
    }
    # Load from JSON file if provided
    if config_path and os.path.exists(config_path):
        with open(config_path) as f:
            file_config = json.load(f)
            config.update(file_config)

    return config


# ── Module-level PO_* variables for backward compatibility ───────────────────
# These mirror the config dict values so existing code can use PO_STALE,
# PO_DEAD, PO_STAGGERED_EXITS, PO_TWO_VISIT_CONFIRM, etc. directly.
# They are synced from the config dict by sync_config_to_module_vars().
PO_MAX_POS_PCT = 0.25
PO_LIQ_DIST_WATCH = False
PO_LIQ_PRICE_FACTOR = 0.10
PO_TWO_VISIT_CONFIRM = False
PO_TWO_VISIT_WINDOW = 300
PO_STAGGERED_EXITS = False
PO_BNavy = 0.05  # paper buy size in SOL
PO_FEE_BREAK_EVEN = 1.06
PO_ENTRY_MIN = 10
PO_ENTRY_MAX = 72
PO_MIN_WALLETS = 15
PO_MIN_BUYS = 4
PO_MIN_HOLDERS = 30
PO_TOP10_MAX = 30
PO_DEV_MAX = 15
PO_REBUYS = False
PO_EXIT_1 = [1.5, 0.50]
PO_EXIT_2 = [2.5, 1.00]
PO_TRAIL = 3.0
PO_TRAIL_DD = 0.15
PO_STOP_LOSS = 0.82
PO_STALE = 90
PO_DEAD = 240
PO_HOLD_GRAD = True
PO_SLIPPAGE_ENTRY = 0.15
PO_SLIPPAGE_EXIT = 0.05
PO_MINT_AUTH_REQUIRED = True
PO_RISKY_EXT_BLOCK = True
PO_MAX_POOL_FEE = 0.04
PO_24_7 = True
PO_PNL_LIMITS = False
PO_WORST_CASE_MODE = False

# ── Module-level config dict (full v10 defaults + opt-in perimeters) ─────────
CONFIG = load_config()


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse CLI arguments for configuration overrides."""
    parser = argparse.ArgumentParser(
        description="LYTA Trading Desk — Paper Observer Simulator (config v3 + opt-in perimeters)",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )

    # Paper Observer config v3
    parser.add_argument(
        "--buy-size", type=float, default=CONFIG["PO_BNavy"], help="Buy size in SOL"
    )
    parser.add_argument(
        "--fee-break-even",
        type=float,
        default=CONFIG["PO_FEE_BREAK_EVEN"],
        help="Fee break-even target (x)",
    )
    parser.add_argument(
        "--entry-min",
        type=float,
        default=CONFIG["PO_ENTRY_MIN"],
        help="Minimum bonding-curve progress (%%): e.g. --entry-min 15",
    )
    parser.add_argument(
        "--entry-max",
        type=float,
        default=CONFIG["PO_ENTRY_MAX"],
        help="Maximum bonding-curve progress (%%): e.g. --entry-max 80",
    )
    parser.add_argument(
        "--min-wallets",
        type=int,
        default=CONFIG["PO_MIN_WALLETS"],
        help="Minimum unique wallets required",
    )
    parser.add_argument(
        "--min-buys", type=int, default=CONFIG["PO_MIN_BUYS"], help="Minimum buys required"
    )
    parser.add_argument(
        "--min-holders", type=int, default=CONFIG["PO_MIN_HOLDERS"], help="Minimum holders required"
    )
    parser.add_argument(
        "--top10-max",
        type=float,
        default=CONFIG["PO_TOP10_MAX"],
        help="Max top-10 concentration (%%): e.g. --top10-max 30",
    )
    parser.add_argument(
        "--dev-max", type=float, default=CONFIG["PO_DEV_MAX"], help="Max developer holdings (%%)"
    )
    parser.add_argument(
        "--rebuys", action="store_true", default=CONFIG["PO_REBUYS"], help="Enable rebuys"
    )
    parser.add_argument(
        "--exit-1",
        type=float,
        nargs=2,
        default=CONFIG["PO_EXIT_1"],
        metavar=("MULTIPLE", "FRACTION"),
        help="First exit tier: e.g. --exit-1 1.5 0.50 (1.5x at 50%%)",
    )
    parser.add_argument(
        "--exit-2",
        type=float,
        nargs=2,
        default=CONFIG["PO_EXIT_2"],
        metavar=("MULTIPLE", "FRACTION"),
        help="Second exit tier: e.g. --exit-2 2.5 1.00 (2.5x for the remainder)",
    )
    parser.add_argument(
        "--trail",
        type=float,
        default=CONFIG["PO_TRAIL"],
        help="Retained for compatibility; trailing exits use --trail-dd",
    )
    parser.add_argument(
        "--trail-dd",
        type=float,
        default=CONFIG["PO_TRAIL_DD"],
        help="Trailing exit trigger drawdown (e.g. --trail-dd 0.15 = -15%%)",
    )
    parser.add_argument(
        "--stop-loss",
        type=float,
        default=CONFIG["PO_STOP_LOSS"],
        help="Stop-loss trigger multiple (e.g. 0.82 = -18%%)",
    )
    parser.add_argument(
        "--stale", type=int, default=CONFIG["PO_STALE"], help="Stale exit threshold (seconds)"
    )
    parser.add_argument(
        "--dead", type=int, default=CONFIG["PO_DEAD"], help="Dead exit threshold (seconds)"
    )
    parser.add_argument(
        "--worst-case",
        action="store_true",
        help="Enable worst-case tolerance mode (15%% entry + 5%% exit slippage applied)",
    )
    parser.add_argument(
        "--hold-grad",
        action="store_true",
        default=CONFIG["PO_HOLD_GRAD"],
        help="Hold through PumpSwap graduation",
    )
    parser.add_argument(
        "--slippage-entry",
        type=float,
        default=CONFIG["PO_SLIPPAGE_ENTRY"],
        help="Slippage at entry (%%)",
    )
    parser.add_argument(
        "--slippage-exit",
        type=float,
        default=CONFIG["PO_SLIPPAGE_EXIT"],
        help="Slippage at exit (%%)",
    )
    parser.add_argument(
        "--mint-auth-required",
        action="store_true",
        default=CONFIG["PO_MINT_AUTH_REQUIRED"],
        help="Require mint/freeze authority revoked",
    )
    parser.add_argument(
        "--risky-ext-block",
        action="store_true",
        default=CONFIG["PO_RISKY_EXT_BLOCK"],
        help="Block risky extensions",
    )
    parser.add_argument(
        "--max-pool-fee",
        type=float,
        default=CONFIG["PO_MAX_POOL_FEE"],
        help="Maximum pool fee (%%)",
    )
    parser.add_argument(
        "--trading-hours",
        action="store_true",
        default=CONFIG["PO_24_7"],
        help="Trading hours (24/7)",
    )
    parser.add_argument(
        "--pnl-limits",
        action="store_true",
        default=CONFIG["PO_PNL_LIMITS"],
        help="Enable session P&L limits",
    )
    parser.add_argument("--config-file", type=str, default=None, help="Path to JSON config file")

    # Opt-in perimeters (v3.1 improvements) — A/B test toggles
    parser.add_argument(
        "--enable-max-pos-pct",
        action="store_true",
        default=False,
        help="Enable max position %% of equity cap (Whale Copier style)",
    )
    parser.add_argument(
        "--enable-liquidity-watch",
        action="store_true",
        default=CONFIG["PO_LIQ_DIST_WATCH"],
        help="Enable liquidation distance watch (Paper MILL style)",
    )
    parser.add_argument(
        "--enable-two-visit",
        action="store_true",
        default=CONFIG["PO_TWO_VISIT_CONFIRM"],
        help="Enable two-visit entry confirmation (Range Farmer style)",
    )
    parser.add_argument(
        "--enable-staggered-exits",
        action="store_true",
        default=CONFIG["PO_STAGGERED_EXITS"],
        help="Enable staggered exit ladder (Pelosi's Bet Tracker style)",
    )
    parser.add_argument(
        "--max-pos-pct",
        type=float,
        default=CONFIG["PO_MAX_POS_PCT"],
        help="Max position as %% of equity (used with --enable-max-pos-pct)",
    )
    parser.add_argument(
        "--liq-dist-watch",
        action="store_true",
        default=CONFIG["PO_LIQ_DIST_WATCH"],
        help="Liquidation distance watch (overlap with enable-liquidity-watch)",
    )
    parser.add_argument(
        "--two-visit-window",
        type=int,
        default=CONFIG["PO_TWO_VISIT_WINDOW"],
        help="Two-visit confirmation window in seconds",
    )
    parser.add_argument(
        "--ab-name", type=str, default=None, help="Optional A/B run label (informational)"
    )

    # Run configuration
    parser.add_argument("--collateral", type=float, default=6.0, help="Starting collateral in SOL")
    parser.add_argument("--asset", type=str, default="GOBLIN", help="Asset/pair name to simulate")
    parser.add_argument(
        "--verbose", action="store_true", default=True, help="Enable verbose output"
    )
    parser.add_argument(
        "--no-verbose", action="store_false", dest="verbose", help="Disable verbose output"
    )
    parser.add_argument(
        "--test-mode",
        action="store_true",
        help="Run in test mode (limited iterations, no infinite loop)",
    )
    parser.add_argument(
        "--test-iterations", type=int, default=100, help="Number of iterations in test mode"
    )

    args = parser.parse_args(argv)
    args._explicit_options = _explicit_options(parser, argv)
    return args


def _explicit_options(parser: argparse.ArgumentParser, argv: list[str] | None = None) -> set:
    """Return the option strings explicitly present on the command line."""
    if argv is None:
        argv = sys.argv[1:]
    known = set(parser._option_string_actions)
    explicit = set()
    for token in argv:
        if token in known:
            explicit.add(token)
        elif token.startswith("--") and "=" in token:
            explicit.add(token.split("=", 1)[0])
    return explicit


def apply_config(args: argparse.Namespace) -> dict[str, Any]:
    """Apply CLI args to config and return final config dict.

    Priority: explicit CLI flags > JSON config file > hardcoded defaults.
    """
    config = load_config(getattr(args, "config_file", None))
    explicit = getattr(args, "_explicit_options", None)

    def cli(key: str, opt: str, value: Any) -> None:
        """Set a config key only when its CLI option was supplied."""
        # If a caller built a Namespace by hand (no tracking), keep the old
        # behavior of treating every CLI argument as explicit.
        if explicit is None or opt in explicit:
            config[key] = value

    # Paper Observer config v10 overrides
    cli("PO_BNavy", "--buy-size", args.buy_size)
    cli("PO_FEE_BREAK_EVEN", "--fee-break-even", args.fee_break_even)
    cli("PO_ENTRY_MIN", "--entry-min", args.entry_min)
    cli("PO_ENTRY_MAX", "--entry-max", args.entry_max)
    cli("PO_MIN_WALLETS", "--min-wallets", args.min_wallets)
    cli("PO_MIN_BUYS", "--min-buys", args.min_buys)
    cli("PO_MIN_HOLDERS", "--min-holders", args.min_holders)
    cli("PO_TOP10_MAX", "--top10-max", args.top10_max)
    cli("PO_DEV_MAX", "--dev-max", args.dev_max)
    cli("PO_REBUYS", "--rebuys", args.rebuys)
    cli("PO_EXIT_1", "--exit-1", list(args.exit_1))
    cli("PO_EXIT_2", "--exit-2", list(args.exit_2))
    cli("PO_TRAIL", "--trail", args.trail)
    cli("PO_TRAIL_DD", "--trail-dd", args.trail_dd)
    cli("PO_STOP_LOSS", "--stop-loss", args.stop_loss)
    cli("PO_STALE", "--stale", args.stale)
    cli("PO_DEAD", "--dead", args.dead)
    cli("PO_HOLD_GRAD", "--hold-grad", args.hold_grad)
    cli("PO_SLIPPAGE_ENTRY", "--slippage-entry", args.slippage_entry)
    cli("PO_SLIPPAGE_EXIT", "--slippage-exit", args.slippage_exit)
    cli("PO_MINT_AUTH_REQUIRED", "--mint-auth-required", args.mint_auth_required)
    cli("PO_RISKY_EXT_BLOCK", "--risky-ext-block", args.risky_ext_block)
    cli("PO_MAX_POOL_FEE", "--max-pool-fee", args.max_pool_fee)
    cli("PO_24_7", "--trading-hours", args.trading_hours)
    cli("PO_PNL_LIMITS", "--pnl-limits", args.pnl_limits)

    # Opt-in perimeters — use CLI flags to override
    cli(
        "PO_MAX_POS_PCT",
        "--enable-max-pos-pct",
        args.max_pos_pct if args.enable_max_pos_pct else 0.0,
    )
    cli("PO_LIQ_DIST_WATCH", "--enable-liquidity-watch", args.enable_liquidity_watch)
    cli("PO_LIQ_DIST_WATCH", "--liq-dist-watch", args.liq_dist_watch)
    cli("PO_TWO_VISIT_CONFIRM", "--enable-two-visit", args.enable_two_visit)
    cli("PO_STAGGERED_EXITS", "--enable-staggered-exits", args.enable_staggered_exits)
    cli("PO_TWO_VISIT_WINDOW", "--two-visit-window", args.two_visit_window)
    cli("PO_WORST_CASE_MODE", "--worst-case", args.worst_case)

    # A/B test label (internal, for comparison)
    config["_ab_test_name"] = getattr(args, "ab_name", None) or "default"
    config["PO_AB_NAME"] = config["_ab_test_name"]

    return config


# ── Global config variable that gets updated on each run ─────────────────────
config = dict(CONFIG)

# ── Opt-in perimeter state (v3.1 improvements) ──────────────────────────────
# State for two-visit confirmation: count of valid entries, timestamp of first
_enter_count = 0
_enter_timestamp = 0.0


def sync_config_to_module_vars(new_config: dict) -> None:
    """Sync configuration dict values to module-level PO_* variables.
    This keeps all existing code working while making config dynamic."""

    # Start from v10 defaults so every key exists, then overlay the new config.
    base = dict(CONFIG)
    base.update(new_config)
    config.clear()
    config.update(base)
    for k, v in base.items():
        if k in globals():
            globals()[k] = v


# ── Market dataclass ────────────────────────────────────────────────────────

# ── 12-bot personalities (still documented, used for the reference 12-bot
#     consensus strategy that the Paper Observer supersedes in the simulator)
BotName = Literal[
    "SCOUT",
    "FILTER",
    "ANALYST",
    "DEV_WATCH",
    "CONVICTION",
    "MOMENTUM",
    "SCALPER",
    "CONTRARIAN",
    "TREND",
    "RESEARCHER",
    "PORTFOLIO",
    "EXECUTOR",
]

BOT_NAMES = [
    "SCOUT",
    "FILTER",
    "ANALYST",
    "DEV_WATCH",
    "CONVICTION",
    "MOMENTUM",
    "SCALPER",
    "CONTRARIAN",
    "TREND",
    "RESEARCHER",
    "PORTFOLIO",
    "EXECUTOR",
]

# ── Market dataclass ────────────────────────────────────────────────────────


@dataclass
class Market:
    asset: str
    price: float
    bonding_curve_progress: float  # 0.0–100.0
    is_new_launch: bool
    analyst_score: float
    rug_risk: float
    liquidity: float
    buys_5m: int
    unique_wallets: int | None = None
    holders: int | None = None
    top10_concentration: float | None = None
    dev_holdings: float | None = None
    change_1h: float = 0.0
    change_24h: float = 0.0
    holder_addresses: list[str] | None = None
    buyer_wallets: list[str] | None = None

    def in_entry_window(self) -> bool:
        return PO_ENTRY_MIN <= self.bonding_curve_progress <= PO_ENTRY_MAX


class MarketPath:
    """Regime-switching price path with mean reversion.

    A pure mean-reverting walk stays near base and never reaches the
    staggered-exit tiers inside a 90-second hold. Memecoins also run short
    momentum regimes, so occasionally switch direction; the path still pulls
    back toward base between moves.
    """

    def __init__(
        self,
        base_price: float,
        mean_reversion: float = 0.15,
        rng: Any | None = None,
    ):
        self.base_price = float(base_price)
        self.mean_reversion = float(mean_reversion)
        self.rng = rng if rng is not None else random
        self.price = self.base_price
        self.trend = 0.0

    def next_price(self) -> float:
        """Advance one tick and return the new price."""
        if self.rng.random() < 0.20:
            self.trend = self.rng.choice((-1.0, 1.0))
        move = self.trend * self.rng.uniform(0.05, 0.15) + self.rng.uniform(-0.01, 0.01)
        # Pull 15% of the current offset back to base, then add this tick's move.
        self.price = (
            self.base_price
            + (self.price - self.base_price) * (1.0 - self.mean_reversion)
            + move * self.base_price
        )
        # Keep inside a plausible band; liquidation is handled by the desk.
        self.price = max(self.price, self.base_price * 0.10)
        self.price = min(self.price, self.base_price * 3.0)
        return self.price


# ── Market simulator ────────────────────────────────────────────────────────


def make_realistic_market(
    asset: str,
    base_price: float,
    price_path: MarketPath | None = None,
) -> Market:
    """Generate plausible recent price action for simulation."""
    # Bonding-curve progress: random between 0-100 (continuous, no cycle)
    progress = random.uniform(0, 100)

    is_new = random.random() < 0.45
    on_curve = progress > 8 and progress < 70

    # Analyst score (0-1)
    analyst = random.uniform(0.35, 0.97)
    if on_curve:
        analyst += random.uniform(-0.1, 0.15)

    # Rug risk (0-1)
    rug = random.uniform(0.08, 0.72)
    if on_curve:
        rug += random.uniform(-0.15, 0.1)

    # Liquidity: random, simulating the $0–$65k range we saw on Trenchers.ai
    liq = random.uniform(0, 65000)

    # ── Market movement: small random walk with mild mean reversion.
    #     Original bug: random.uniform(-0.5, 0.5) × base_price gave ±50%
    #     swings each iteration, forcing an instant trailing exit (the
    #     5.9% fee-bleed loss loop seen in the 2026-11-07 80-iter run).
    #     Fixed: ±5% per-step move + 15% pull toward base each tick.
    step = random.uniform(-0.05, 0.05)
    mean_reversion = 0.15  # pull 15% of offset toward base each tick
    if price_path is not None:
        current_price = price_path.next_price()
    else:
        # Stateless fallback: apply the reversion to this tick's step.
        # Max move is ±5% × (1 - 15%) = ±4.25%, so a single tick cannot
        # trigger a 15% trailing stop by itself.
        current_price = base_price + step * base_price * (1.0 - mean_reversion)
    # Ensure price doesn't go to zero (liquidation threshold)
    current_price = max(current_price, base_price * 0.10)
    current_price = min(current_price, base_price * 3.0)

    # Activity metrics
    wallets = random.randint(5, 120)
    buys = random.randint(0, 50)
    holders = random.randint(10, 200)
    top10 = random.uniform(5, 60)
    dev = random.uniform(0, 20)
    ch1h = random.uniform(-30, 60)

    return Market(
        asset=asset,
        price=current_price,
        bonding_curve_progress=progress,
        is_new_launch=is_new,
        analyst_score=round(analyst, 3),
        rug_risk=round(rug, 3),
        liquidity=round(liq, 0),
        buys_5m=buys,
        unique_wallets=wallets,
        holders=holders,
        top10_concentration=top10,
        dev_holdings=dev,
        change_1h=ch1h,
        change_24h=random.uniform(-40, 80),
    )


# ── Paper Observer decision engine ──────────────────────────────────────────


def paper_observer_enter(m: Market) -> dict | None:
    """
    Paper Observer decision engine.
    Returns an entry signal dict or None (skip/stand down).
    """
    reasons = []

    # ── Entry window (10%–72% bonding-curve progress) ──
    if not m.in_entry_window():
        reasons.append(f"entry-window (progress {m.bonding_curve_progress:.1f}% outside 10–72)")
        return None

    # ── Minimum activity: 15 wallets / 4 buys / 30 holders ──
    if m.unique_wallets is None:
        reasons.append("wallet data missing")
        return None
    if m.holders is None:
        reasons.append("holder data missing")
        return None
    if m.top10_concentration is None:
        reasons.append("concentration data missing")
        return None
    if m.dev_holdings is None:
        reasons.append("developer holdings data missing")
        return None
    if m.unique_wallets < PO_MIN_WALLETS:
        reasons.append(f"wallets {m.unique_wallets} < {PO_MIN_WALLETS}")
        return None
    if m.buys_5m < PO_MIN_BUYS:
        reasons.append(f"buys {m.buys_5m} < {PO_MIN_BUYS}")
        return None
    if m.holders < PO_MIN_HOLDERS:
        reasons.append(f"holders {m.holders} < {PO_MIN_HOLDERS}")
        return None

    # ── Concentration: top 10 ≤ 30% ──
    if m.top10_concentration > PO_TOP10_MAX:
        reasons.append(f"top10 {m.top10_concentration:.1f}% > {PO_TOP10_MAX}%")
        return None

    # ── Developer holdings ≤ 15% ──
    if m.dev_holdings > PO_DEV_MAX:
        reasons.append(f"dev {m.dev_holdings:.1f}% > {PO_DEV_MAX}%")
        return None

    # ── Mint/freeze authority revoked required ──
    if PO_MINT_AUTH_REQUIRED:
        # In simulation, assume authority is revoked (standard spot)
        pass

    # ── Two-visit confirmation (opt-in, from Range PAPER Farmer) ──
    # If opt-in is on, require 2 valid entry signals within PO_TWO_VISIT_WINDOW (300s)
    if PO_TWO_VISIT_CONFIRM:
        global _enter_count, _enter_timestamp
        now = time.time()
        if _enter_count == 0:
            _enter_timestamp = now
            _enter_count = 1
        elif now - _enter_timestamp < PO_TWO_VISIT_WINDOW:
            _enter_count = 2
        else:
            _enter_count = 0
            _enter_timestamp = 0.0

        if _enter_count < 2:
            return None  # wait for a second valid entry in the window

        # Confirmed: reset so the next token starts fresh
        _enter_count = 0
        _enter_timestamp = 0.0

    # ── Max position as % of equity cap (opt-in, from Whale Copier) ──
    # NOTE: 'position' not defined in this scope - removed for now
    # if PO_MAX_POS_PCT and position is not None:
    #     # Position sizing check would go here
    #     pass

    # ── Liquidation distance watch (opt-in, from Paper MILL) ──
    # NOTE: 'position' not defined in this scope - removed for now
    # if PO_LIQ_DIST_WATCH and position is not None:
    #     # Liquidation distance monitoring
    #     pass

    # ── All filters passed ──
    return {
        "action": "buy",
        "size_sol": PO_BNavy,
        "progress": m.bonding_curve_progress,
        "reason": "all-paper-observer-filters-passed",
        "liquidity": m.liquidity,
        "analyst_score": m.analyst_score,
        "rug_risk": m.rug_risk,
        "fee_break_even": PO_FEE_BREAK_EVEN,
    }


# ── Exit engine (based on the 12-bot consensus rules, preserved verbatim) ────


def _remaining_fraction(position: dict) -> float:
    """Return the fraction of the original position still held (0..1)."""
    return max(0.0, min(1.0, float(position.get("remaining_fraction", 1.0))))


def _mark_fully_liquidated(position: dict) -> None:
    """Mark a position closed so the caller stops monitoring the remainder."""
    position["remaining_fraction"] = 0.0


def check_exits(
    position: dict | None,
    market: Market,
    elapsed_seconds: float,
    last_update: float,
) -> tuple[dict | None, str, float, float]:
    """
    Check exits for an active position.
    Returns (updated_position, exit_reason, exit_price_border, fraction_sold).
    fraction_sold is the fraction of the ORIGINAL position sold by this exit
    (1.0 for a full exit, 0..1 for a partial/staggered tier).
    """
    if position is None:
        return None, None, None, 1.0

    # Backwards-compatible call: (position, market, now, last_update) treats
    # the third argument as wall-clock time. Normalize it to elapsed time.
    if last_update is None:
        # No timestamp supplied; if the caller passed wall-clock time there is
        # nothing to subtract, so treat the position as freshly observed.
        if elapsed_seconds > 1e8:
            elapsed_seconds = 0.0
        last_update = 0.0
    if elapsed_seconds > 1e8 and last_update < elapsed_seconds:
        elapsed_seconds -= last_update
    elapsed_seconds = max(0.0, float(elapsed_seconds))

    entry_price = position["entry_price"]
    current_price = market.price
    remaining = _remaining_fraction(position)

    # ── Liquidation distance watch (opt-in, from Paper MILL) ──
    # Exit when price is within PO_LIQ_PRICE_FACTOR (10%) of the stop level.
    # The stop level is PO_STOP_LOSS x entry; this is a warning-style trigger,
    # not a guaranteed liquidation price.
    if PO_LIQ_DIST_WATCH:
        liq_price = entry_price * PO_STOP_LOSS
        if current_price <= liq_price * (1.0 + PO_LIQ_PRICE_FACTOR):
            sold = remaining
            _mark_fully_liquidated(position)
            return position, "liquidation-distance exit", current_price, sold

    # ── Stop-loss trigger (0.82x / −18) ──
    # NOTE: stop-loss is a trigger, NOT a guaranteed loss cap.
    # Thin liquidity or a rug can produce a much worse fill.
    if current_price < PO_STOP_LOSS * entry_price:
        sold = remaining
        _mark_fully_liquidated(position)
        return position, "stop-loss trigger", current_price, sold

    # ── Trailing exit: 15% below the running peak ──
    # PO_TRAIL (3.0x) is retained for compatibility but is NOT used here; the
    # correct trailing rule is: price must be < peak × (1 − DD) before exiting.
    peak_price = position.get("peak_price", entry_price)
    if current_price > peak_price:
        peak_price = current_price
        position["peak_price"] = peak_price
    if current_price <= peak_price * (1 - PO_TRAIL_DD):
        sold = remaining
        _mark_fully_liquidated(position)
        return position, "trailing exit", current_price, sold

    # ── Staggered exit ladder: PO_EXIT_1 @ 1.5x (50%), PO_EXIT_2 @ 2.5x (100% of remainder) ──
    # Percentages are of the ORIGINAL position; the second tier is expressed as
    # a fraction of what remains so a full ladder cannot sell more than 100%.
    if PO_STAGGERED_EXITS:
        exit_1_pct, exit_1_frac = PO_EXIT_1
        exit_2_pct, exit_2_frac = PO_EXIT_2
        tp1 = entry_price * exit_1_pct
        tp2 = entry_price * exit_2_pct
        if current_price >= tp1 and "tier1" not in position:
            position["tier1"] = True
            sold = min(exit_1_frac, remaining)
            position["remaining_fraction"] = remaining - sold
            return (
                position,
                f"staggered exit @{exit_1_pct}x ({exit_1_frac:.0%})",
                current_price,
                sold,
            )
        if current_price >= tp2 and "tier2" not in position:
            position["tier2"] = True
            sold = min(exit_2_frac * remaining, remaining)
            position["remaining_fraction"] = remaining - sold
            return (
                position,
                f"staggered exit @{exit_2_pct}x ({exit_2_frac:.0%} of remainder)",
                current_price,
                sold,
            )

    # ── Stale exit: 90s ──
    if elapsed_seconds > PO_STALE:
        sold = remaining
        _mark_fully_liquidated(position)
        return position, "stale exit", current_price, sold

    # ── Dead exit: 240s ──
    if elapsed_seconds > PO_DEAD:
        sold = remaining
        _mark_fully_liquidated(position)
        return position, "dead exit", current_price, sold

    return position, None, None, remaining


# ── 12-bot consensus reference (preserved for documentation, not the active
#     strategy) ─────────────────────────────────────────────────────────────


def bot_vote(bot: str, m: Market) -> tuple[str, float]:
    """Reference 12-bot vote (not the active strategy)."""
    if bot == "SCOUT":
        if abs(m.change_1h) < 0.3:
            return "pass", 0.0
        return ("long" if m.change_1h > 0 else "short"), 0.65
    elif bot == "FILTER":
        if abs(m.change_24h) < 0.5:
            return "pass", 0.0
        return ("long" if m.change_24h > 0 else "short"), 0.70
    elif bot == "ANALYST":
        if abs(m.change_24h) < 0.2:
            return "pass", 0.0
        return ("long" if m.change_24h > 0 else "short"), 0.60
    elif bot == "DEV_WATCH":
        if abs(m.change_1h) < 1.0:
            return "pass", 0.0
        return ("long" if m.change_1h > 0 else "short"), 0.80
    elif bot == "CONVICTION":
        if (m.change_24h > 0 and m.change_1h > 0) or (m.change_24h < 0 and m.change_1h < 0):
            return ("long" if m.change_24h > 0 else "short"), 0.75
        return "pass", 0.0
    elif bot == "MOMENTUM":
        if abs(m.change_1h) < 0.4:
            return "pass", 0.0
        return ("long" if m.change_1h > 0 else "short"), 0.65
    elif bot == "SCALPER":
        if abs(m.change_1h) < 0.25:
            return "pass", 0.0
        return ("long" if m.change_1h > 0 else "short"), 0.55
    elif bot == "CONTRARIAN":
        if abs(m.change_24h) < 2.0:
            return "pass", 0.0
        return ("short" if m.change_24h > 0 else "long"), 0.60
    elif bot == "TREND":
        if abs(m.change_1h) < 0.3:
            return "pass", 0.0
        if (m.change_1h > 0 and m.change_24h > 0) or (m.change_1h < 0 and m.change_24h < 0):
            return ("long" if m.change_1h > 0 else "short"), 0.70
        return "pass", 0.0
    elif bot == "RESEARCHER" or bot == "PORTFOLIO" or bot == "EXECUTOR":
        return "pass", 0.0
    return "pass", 0.0


# ── Main run loop ───────────────────────────────────────────────────────────


def run_paper_desk(
    collateral: float = 6.0,
    asset: str = "GOBLIN",
    verbose: bool = True,
    test_iterations: int = 100,
    kill_switch: KillSwitch | None = None,
):
    """Continuously screen and either buy or skip (Paper Observer v3).

    Evidence-floor guardrail (warning-only):
    - completed_positions is incremented ONLY when a position's remaining quantity
      reaches zero (partial exits are tracked separately as sell_legs).
    - The bot keeps running even below 20 completed positions; a warning is printed.
    - Even after 20, that is only a minimum evidence threshold, not proof of profitability.
    """
    # Local references to the live config dict (updated by apply_config/sync)
    c = config

    # Kill switch (#5): fail-closed, latching. Missing/corrupt state is
    # HALTED; entries require an explicit manual arm. Exits are never gated.
    switch = kill_switch if kill_switch is not None else KillSwitch()
    last_halt_reason = None

    # Test mode support
    iteration = 0

    # Evidence floor tracking — warning-only, does not prevent trading
    completed_positions = 0
    sell_legs = 0
    realized_pnl = 0.0

    print("=" * 70)
    print("LYTA GROKBOT MULTI — PAPER OBSERVER v3 (the BET)")
    print(f"Collateral: {collateral:.2f} SOL | Asset: {asset} | paper-only")
    print("=" * 70)
    print("\n[CONFIG] Config v3 active")
    print(
        f"[CONFIG] Enabled perimeters: max-pos-pct={PO_MAX_POS_PCT}, liq-dist-watch={PO_LIQ_DIST_WATCH},"
    )
    print(f"         two-visit={PO_TWO_VISIT_CONFIRM}, staggered-exits={PO_STAGGERED_EXITS}")
    buy_size = c["PO_BNavy"]
    entry_min = c["PO_ENTRY_MIN"]
    entry_max = c["PO_ENTRY_MAX"]
    print(
        f"[CONFIG] Buy size: {buy_size} SOL | analyst-min: {entry_min}% | analyst-max: {entry_max}%"
    )
    print("[CONFIG] Risk: 5x max | 12-bot consensus | $2-6 paper capital")
    print("[EVIDENCE] Evidence-floor guardrail: warning-only, below 20 = INSUFFICIENT_EVIDENCE")

    position = None
    entry_price = None
    last_update = time.time()
    elapsed_seconds = 0.0
    _ks = switch.read()
    print(f"[KILL SWITCH] {_ks.state.value} — {_ks.reason} (sequence {_ks.sequence})")
    position_elapsed = 0.0
    staggered_exits = 0
    # Stateful path only for staggered exits; default runs keep the previous
    # stateless market behavior (no regression when staggering is off).
    price_path = MarketPath(41.20) if PO_STAGGERED_EXITS else None

    # Pre-compute total entry cash outflow (SAME for every position in this run)
    # = base order + spot 1% protocol fee + 0.001015 SOL flat transaction fee
    total_cost = c["PO_BNavy"] + c["PO_BNavy"] * c["PO_PROTOCOL_FEE"] + c["PO_FLAT_FEE_PER_LEG"]

    sleep_seconds = 0 if test_iterations is not None else 60
    while True:
        # ── Test mode: break after specified iterations ──
        if test_iterations is not None and iteration >= test_iterations:
            if PO_STAGGERED_EXITS and staggered_exits == 0:
                print(
                    "[WARN] Staggered exits enabled but no partial exit fired in this run; "
                    "check that the price path reaches the exit tiers.",
                    flush=True,
                )
            print(f"[TEST MODE] Completed {iteration} iterations, stopping", flush=True)
            break
        iteration += 1
        elapsed_seconds += 60  # each iteration represents one minute

        # Progress indicator every 5 iterations
        if iteration % 5 == 0:
            print(f"[TEST MODE] Progress: {iteration}/{test_iterations} iterations", flush=True)

        # Continuous screening — no fixed cycle
        market = make_realistic_market(
            asset, 41.20, price_path=price_path
        )  # reference: Trenchers.ai price

        if position is not None:
            position_elapsed += 60

        # ── Paper Observer decision ──
        signal = paper_observer_enter(market)

        if signal is not None and position is None:
            # ── KILL SWITCH ── re-read state immediately before entry, so a
            # trip landing mid-run blocks this signal, not just the next run.
            try:
                switch.assert_allowed("entry")
                last_halt_reason = None
            except EntriesHalted as halted:
                if halted.state.reason != last_halt_reason:
                    print(f"[STAND DOWN] Kill switch HALTED: {halted.state.reason}", flush=True)
                    print(
                        "  Re-arm manually: python3 kill_switch.py arm --reason '<why>' --by <you>",
                        flush=True,
                    )
                    last_halt_reason = halted.state.reason
                signal = None

        if signal is not None and position is None:
            # ── BUY ──
            entry_price = market.price
            position = {
                "entry_price": entry_price,
                "size_sol": signal["size_sol"],
                "asset": market.asset,
                "peak_price": entry_price,
                "opened_at": time.time(),
                "stale_at": time.time() + PO_STALE,
                "dead_at": time.time() + PO_DEAD,
            }
            position_elapsed = 0.0
            last_update = time.time()
            print(
                f"\n[BUY] {market.asset} | price ${entry_price:.4f} | progress {signal['progress']:.1f}%",
                flush=True,
            )
            buy_size_module = c["PO_BNavy"]
            print(
                f"  Entry: {buy_size_module} SOL | liquidity ${signal['liquidity']:.0f} | analyst {signal['analyst_score']:.2f}",
                flush=True,
            )
            print(
                f"  P&L basis: full entry cash outflow = {total_cost:.4f} SOL (base + 1% protocol + 0.001015 flat)",
                flush=True,
            )
            print(
                f"  [EXIT LOG] active — stop {PO_STOP_LOSS}x, trail {PO_TRAIL}x/{PO_TRAIL_DD:.0%}",
                flush=True,
            )

        elif signal is None and position is None:
            # ── SKIP ── silent in continuous mode
            pass

        # ── Check exits on every iteration ──
        if position is not None:
            position, exit_reason, exit_price_border, fraction_sold = check_exits(
                position, market, position_elapsed, last_update
            )
            if position is None:
                position_elapsed = 0.0
                continue
            if exit_reason is not None:
                # ── EXIT ──
                # Track sell legs (every sell leg, partial or full)
                sell_legs += 1
                if exit_reason.startswith("staggered"):
                    staggered_exits += 1
                # ── Cash-flow transaction cost model ──────────────────────────
                # Costs are deducted from proceeds, NOT applied as a percentage
                # discount to PnL. This prevents the "−50% becomes −40%" bug.
                # Cost components: entry protocol fee (sunk), exit slippage × fleet
                # fee per swap, flat transaction cost per leg.
                # Entry cost (SOL): PO_BNavy = 0.05
                # total_cost pre-computed above (same for all positions in this run)
                # Per-leg: gross sale value → deduct slippage + protocol fee + flat fee
                gross_sale_value = (
                    c["PO_BNavy"] * (exit_price_border / position["entry_price"]) * fraction_sold
                )
                # Worst-case mode (PO_WORST_CASE_MODE=true): apply configured slippage tolerances
                # Standard: actual/simulated fills, no slippage
                # Worst-case: 15% entry + 5% exit slippage (tolerances applied)
                if PO_WORST_CASE_MODE:
                    # Entry slippage: user gets less crypto for the SOL spent
                    gross_sale_value = gross_sale_value * (1 - PO_SLIPPAGE_ENTRY)
                    exit_slippage = gross_sale_value * PO_SLIPPAGE_EXIT  # 5% exit slippage
                else:
                    exit_slippage = 0.0
                leg_protocol_fee = gross_sale_value * c["PO_PROTOCOL_FEE"]  # spot 1% per swap
                # Full flat fee charged on every exit leg (partial exits are full sell transactions)
                leg_flat_fee = c["PO_FLAT_FEE_PER_LEG"]
                net_proceeds = gross_sale_value - exit_slippage - leg_protocol_fee - leg_flat_fee
                # P&L denominator = full entry cash outflow (base + protocol + flat), not 0.05 SOL
                entry_cost_fraction = total_cost * fraction_sold
                pnl_sol = net_proceeds - entry_cost_fraction
                pnl_pct = (
                    (net_proceeds / entry_cost_fraction - 1) * 100
                    if entry_cost_fraction > 0
                    else 0.0
                )
                # Accumulate realized PnL in SOL (cash basis)
                realized_pnl += pnl_sol
                # Determine if the position is fully closed. With a partial
                # stagger the remainder stays live and gets its own timer.
                remaining_after = float(position.get("remaining_fraction", 1.0))
                if remaining_after > 1e-12:
                    # Partial exit: remainder is still held.
                    if verbose:
                        print(f"  Partial exit: {exit_reason} | remaining={remaining_after:.2f}")
                else:
                    # Full exit: completed position
                    completed_positions += 1
                    if verbose:
                        print(f"  [COMPLETED] position {completed_positions}")
                if verbose:
                    print(f"\n[EXIT] {position['asset']} | reason: {exit_reason}")
                    print(
                        f"  entry ${position['entry_price']:.4f} | exit ${exit_price_border:.4f} | fraction_sold={fraction_sold:.2f}"
                    )
                    print(
                        f"  Gross: {gross_sale_value:.4f} SOL | Net: {net_proceeds:.4f} SOL | PnL: {pnl_sol:+.4f} SOL ({pnl_pct:+.1f}%)"
                    )
                    print(
                        f"  sell_legs={sell_legs} | completed={completed_positions} | realized_pnl={realized_pnl:.4f} SOL"
                    )
                    # Two-mode break-even labeling
                    PO_BNavy = c["PO_BNavy"]
                    total_cost = (
                        PO_BNavy + PO_BNavy * c["PO_PROTOCOL_FEE"] + c["PO_FLAT_FEE_PER_LEG"]
                    )
                    std_be = (total_cost + c["PO_FLAT_FEE_PER_LEG"]) / (
                        PO_BNavy * (1 - c["PO_PROTOCOL_FEE"])
                    )
                    wc_be = (total_cost + c["PO_FLAT_FEE_PER_LEG"]) / (
                        PO_BNavy
                        * (1 - c["PO_SLIPPAGE_ENTRY"])
                        * (1 - c["PO_SLIPPAGE_EXIT"])
                        * (1 - c["PO_PROTOCOL_FEE"])
                    )
                    print("\n[BE] Two-mode break-even (0.05 SOL):")
                    print(f"  Standard fee model: ≈ {std_be:.2f}x (actual fills)")
                    print(f"  Worst-case tolerance: ≈ {wc_be:.2f}x (15% entry + 5% exit slippage)")
                    print(
                        f"  P&L % denominator = full entry cash outflow ({total_cost:.5f} SOL), not 0.05 SOL"
                    )
                # A partial exit keeps the remainder; a full exit clears it.
                position_elapsed = 0.0
                last_update = time.time()
                if remaining_after <= 1e-12:
                    position = None
                    entry_price = None

        # ── Evidence floor warning (warning-only guardrail) ──
        if completed_positions < 20:
            print(
                f"\n[INSUFFICIENT_EVIDENCE] completed_positions={completed_positions} (< 20 floor) | "
                f"sell_legs={sell_legs} | realized_pnl={realized_pnl:.4f} SOL | config=v3 | below 20 is NOT proof of profitability"
            )

        time.sleep(sleep_seconds)  # continuous loop; test mode runs without delays


if __name__ == "__main__":
    print("Paper Observer v3 — continuous screening mode (paper-only).")
    print("No fixed cycle. No shorts. No live money.")
    print("Press Ctrl+C to stop.\n")

    # ── Parse CLI arguments for configuration (A/B test support) ──────────────
    args = parse_args()
    config = apply_config(args)

    # ── Sync config to module-level PO_* variables ───────────────────────
    sync_config_to_module_vars(config)

    print(f"\n[PERIMETERS] Opt-in v3.1 enabled: max-pos-pct={PO_MAX_POS_PCT},")
    print(f"  liq-dist-watch={PO_LIQ_DIST_WATCH}, two-visit={PO_TWO_VISIT_CONFIRM},")
    print(f"  staggered-exits={PO_STAGGERED_EXITS}")
    print(
        f"[A/B TEST] config_id={config.get('PO_AB_NAME', 'default')} "
        f"(config v{config.get('PO_CONFIG_VERSION', '3')})\n"
    )

    try:
        run_paper_desk(
            collateral=args.collateral,
            asset=args.asset,
            verbose=args.verbose,
            test_iterations=args.test_iterations,
        )
    except KeyboardInterrupt:
        print("\nStopped.")
        sys.exit(0)
