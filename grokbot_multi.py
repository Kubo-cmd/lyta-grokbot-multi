#!/usr/bin/env python3
"""
LYTA Trading Desk — Autonomous Multi-Bot Paper Trader

Open source multi-personality autonomous trader.
Inspired by:
- Pump.fun AI agents (6-agent desk style) + video feedback
- Oren ⚡ (agentic trading terminal for tokenized stocks on Solana by @itsdavetech)
  https://x.com/itsdavetech/status/2115571527509017068

Explicit multiple Grok bots / personalities (now 12 for fuller agentic desk):

  - SCOUT          (early pair hunter, aggressive on new launches)
  - FILTER         (strict rule-based killer, only ultra-clean setups)
  - ANALYST        (heavy analyst_score focus, high conviction scorer)
  - DEV_WATCH    (loves is_pump signals, classic early momentum chaser)
  - CONVICTION     (selective high-conviction plays)
  - MOMENTUM       (price change + buys focused)
  - SCALPER        (fast in/out, tight stops, small quick targets)
  - CONTRARIAN     (bets against crowd momentum on cleaner setups)
  - TREND          (rides stronger sustained moves, higher TP targets)
  # Oren-inspired agentic additions (tokenized stock / portfolio focus)
  - RESEARCHER     (deep market research, fundamental-style analysis, lower noise)
  - PORTFOLIO      (portfolio-level allocation, risk overlay, overall book health)
  - EXECUTOR       (clean execution focus, slippage-aware, disciplined exits)

All 100% paper trading. Zero burn. Observation only.
Realistic liquidity/volume model + bot-specific risk + liq-aware sizing.

Run:
  python3 grokbot_multi.py
  python3 grokbot_multi.py 5
  python3 grokbot_multi.py viable_test
"""

import csv

# ── Shared paper-only run engine for BOTH desks (OpenBot + Grok-Bot) ─────────
# lyta-grok-desk is a hyphen dir → not a Python package, so load by path.
import importlib.util as _ilu
import json
import os
import random
import sys
import time
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime

_CORE_PATH = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "lyta-grok-desk", "paper_run_core.py"
)
_CORE_SPEC = _ilu.spec_from_file_location("lyta_grok_desk_paper_core", _CORE_PATH)
if _CORE_SPEC is None:
    raise RuntimeError(f"failed to load paper run engine: {_CORE_PATH}")
_CORE_MOD = _ilu.module_from_spec(_CORE_SPEC)
sys.modules["lyta_grok_desk_paper_core"] = _CORE_MOD
_CORE_SPEC.loader.exec_module(_CORE_MOD)
import contextlib

from lyta_grok_desk_paper_core import PAPER_MAX_POSITIONS, PaperDesk, Signal

# === Branding ===
BRAND = "LYTA GROKBOT MULTI • AUTONOMOUS PAPER TRADER"
MODE = "MULTI-BOT GROK SYSTEM — PAPER ONLY (ZERO BURN)"

# === Shared constants (from desk logic) ===
# Paper-run capital. The video/spec pilot is a $2-$6 micro desk; 6.0 is the
# top of that band and keeps a tradeable sample without risking real capital.
START_EQUITY = 6.0
MAX_POSITION_PCT = 0.08  # Video-aligned: 8% max size
# One committee position is capped at a $0.85 micro lot. At START_EQUITY=6 the
# 8% profile size ($0.48) is already under the cap; the cap only matters if
# someone raises the desk capital, so a single token can never become a
# $8 position on a $100 pilot by accident.
MAX_COMMITTEE_NOTIONAL = 0.85
# The shared core defaults to a $25 floor for the $100 OpenBot pilot. This
# desk is $6, so its floor must scale down (half of opening capital) or the
# first buy is silently blocked by a guard written for a different desk.
MIN_EQUITY_GROKBOT = min(25.0, START_EQUITY * 0.5)
# Position floor scales with capital: ~1% of equity, never below a $0.20 micro
# lot. An absolute $5 floor silently disabled small-sizing bots (and any
# $100-capital run) while looking like a legitimate minimum.
MIN_PAPER_NOTIONAL = 0.20
MIN_POSITION_PCT = 0.01
# Exit targets are expressed as R multiples of the hard stop, not fixed percent
# moves. 1.5R keeps a micro-cap paper desk in a realistic win-rate band (roughly
# 40% wins with a 6% stop) instead of needing a 40-75% rally to exit.
TP_R_MULTIPLE = 1.5

# Gate knobs: the desk requires 7 of 12 buy votes by default; the 5+ rule is
# a floor, so PAPER_CONSENSUS_MIN=5 is the documented loosest setting.
PAPER_CONSENSUS_MIN = int(os.environ.get("PAPER_CONSENSUS_MIN", "7"))
PAPER_SIGNAL_GATE = float(os.environ.get("PAPER_SIGNAL_GATE", "0.35"))

# === Bot-specific risk parameters (multi-bot core) ===
# Tuned closer to video: baseline ~ -6% hard stop, strict 8% sizing
# Expanded to 12 personalities for a fuller autonomous desk
BOT_PROFILES = {
    "SCOUT": {
        "hard_stop": -0.065,  # close to video -6%
        "trailing_trigger": 0.09,
        "max_rug_tolerance": 0.55,
        "position_mult": 1.10,
    },
    "FILTER": {
        "hard_stop": -0.055,
        "trailing_trigger": 0.14,
        "max_rug_tolerance": 0.22,
        "position_mult": 0.70,  # very conservative
    },
    "ANALYST": {
        "hard_stop": -0.06,
        "trailing_trigger": 0.15,
        "max_rug_tolerance": 0.32,
        "position_mult": 0.80,
    },
    "DEV_WATCH": {
        "hard_stop": -0.06,
        "trailing_trigger": 0.11,
        "max_rug_tolerance": 0.52,
        "position_mult": 1.0,
    },
    "CONVICTION": {
        "hard_stop": -0.05,
        "trailing_trigger": 0.17,
        "max_rug_tolerance": 0.35,
        "position_mult": 0.85,
    },
    "MOMENTUM": {
        "hard_stop": -0.062,
        "trailing_trigger": 0.10,
        "max_rug_tolerance": 0.45,
        "position_mult": 0.95,
    },
    # === NEW: even more bots per user request ===
    "SCALPER": {
        "hard_stop": -0.045,  # tighter for quick scalps
        "trailing_trigger": 0.08,
        "max_rug_tolerance": 0.40,
        "position_mult": 0.65,
    },
    "CONTRARIAN": {
        "hard_stop": -0.07,
        "trailing_trigger": 0.20,
        "max_rug_tolerance": 0.50,
        "position_mult": 0.75,
    },
    "TREND": {
        "hard_stop": -0.055,
        "trailing_trigger": 0.12,
        "max_rug_tolerance": 0.42,
        "position_mult": 1.05,
    },
    # === Oren-inspired agentic bots (tokenized stock / portfolio / execution focus) ===
    "RESEARCHER": {
        "hard_stop": -0.055,
        "trailing_trigger": 0.18,
        "max_rug_tolerance": 0.35,
        "position_mult": 0.90,
    },
    "PORTFOLIO": {
        "hard_stop": -0.08,
        "trailing_trigger": 0.15,
        "max_rug_tolerance": 0.60,
        "position_mult": 0.55,  # acts as risk overlay / smaller sizing
    },
    "EXECUTOR": {
        "hard_stop": -0.04,
        "trailing_trigger": 0.10,
        "max_rug_tolerance": 0.30,
        "position_mult": 0.85,
    },
}


@dataclass
class Position:
    symbol: str
    entry_price: float
    size: float
    high_water: float
    entry_time: str = ""
    analyst_score: float = 0.0
    liquidity_usd: float = 4500.0
    volume_5m: float = 1200.0
    bot: str = "GROK"
    voters: tuple[str, ...] = ()


@dataclass
class DeskState:
    equity: float = START_EQUITY
    open_positions: dict[str, Position] = field(default_factory=dict)
    trades: list[dict] = field(default_factory=list)
    logs: list[str] = field(default_factory=list)
    grok_committee_advice: list[float] = field(default_factory=list)
    next_pos_id: int = 1


def realistic_price_move(liquidity_usd: float = 5000.0, volume_5m: float = 1000.0) -> float:
    """Realistic price move based on liquidity + volume (core model)."""
    liq = max(300.0, liquidity_usd)
    vol_factor = 0.28 * (8000.0 / liq)
    vol = max(0.08, min(0.65, vol_factor))

    move = random.gauss(0.005, vol)

    vol_norm = min(1.0, volume_5m / 15000.0)
    if vol_norm > 0.6 and random.random() < 0.35:
        move = move * 0.6 + random.gauss(0.03, 0.08)

    rug_chance = 0.09
    if liq < 2500:
        rug_chance += 0.11
    if random.random() < rug_chance:
        move = random.uniform(-0.78, -0.48)

    if random.random() < 0.035:
        move = random.uniform(0.55, 2.8)

    return max(-0.96, min(3.5, move))


class GrokBot:
    """Autonomous Grok bot with personality bias (the multi-bot heart)."""

    def __init__(self, name: str, bias: str, conviction: float = 0.75):
        self.name = name
        self.bias = bias
        self.conviction = conviction
        self.trades_made = 0
        self.profile = BOT_PROFILES.get(name, BOT_PROFILES["MOMENTUM"])

    def decide(self, survivor: dict) -> bool:
        score = float(survivor.get("analyst_score", 0.7))
        is_pump = bool(survivor.get("is_pump", False))
        change = float(survivor.get("price_change_m5", 0))
        buys = int(survivor.get("buys_m5", 0))
        liq = float(survivor.get("liquidity", 1000))
        rug = float(survivor.get("rug_risk", 0.25))

        prof = self.profile

        if self.name == "SCOUT":
            # Early pair hunter - loves brand new + is_pump even if riskier
            return (is_pump or change > 5) and rug < prof["max_rug_tolerance"] and liq < 4000
        elif self.name == "FILTER":
            # Extremely strict filter - only the cleanest
            return score > 0.80 and rug < 0.30 and buys > 5 and liq > 1500
        elif self.name == "ANALYST":
            # Heavy on analyst score
            return score >= self.conviction and rug < prof["max_rug_tolerance"]
        elif self.name == "SCALPER":
            # Fast scalper: small quick moves, tight risk, prefers some volume
            return (change > 2 or buys > 6) and rug < 0.45 and liq > 800
        elif self.name == "CONTRARIAN":
            # Contrarian: goes against recent pump if score still high and not too risky
            return score > 0.78 and rug < prof["max_rug_tolerance"] and change < 3 and buys < 12
        elif self.name == "TREND":
            # Trend follower: rides stronger sustained moves
            return (change > 4 or buys > 8) and score > 0.72 and rug < prof["max_rug_tolerance"]
        elif self.name == "RESEARCHER":
            # Oren-style: deep research focus — prefers high score + clean liq, ignores hype
            return score > 0.82 and rug < 0.28 and liq > 2000 and buys > 3
        elif self.name == "PORTFOLIO":
            # Oren-style portfolio agent: conservative, cares about overall equity health
            # (simple proxy here; real version would look at state.equity)
            return score > 0.75 and rug < 0.35 and change > -3
        elif self.name == "EXECUTOR":
            # Oren-style execution focus: very clean entries, quick to cut
            return (score > 0.78 and rug < 0.22 and liq > 1800) and change > 1
        elif self.bias == "pump":
            if is_pump:
                return score > 0.65 and rug < prof["max_rug_tolerance"]
            return score > 0.88 and change > -5
        elif self.bias == "conviction":
            return score >= self.conviction and rug < prof["max_rug_tolerance"]
        else:  # momentum
            return (change > 1 or buys > 4) and score > 0.70 and liq > 300


def load_survivors(limit: int = 12) -> list:
    """Load survivors from monitor_log.csv, or a labeled SYNTHETIC fallback."""
    monitor_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "monitor_log.csv")
    try:
        with open(monitor_path, newline="") as f:
            r = csv.DictReader(f)
            rows = list(r)
        passed = [
            row
            for row in rows
            if str(row.get("filter_passed", "")).lower() in ("true", "1", "yes")
        ]
        if not passed:
            print(
                "[WARN] monitor_log.csv has no filter_passed rows; not treating unfiltered rows as survivors",
                file=sys.stderr,
            )
            return []
        recent = passed[-limit:]
        out = []
        for r in recent:
            out.append(
                {
                    "symbol": str(r.get("symbol", "UNK")),
                    "analyst_score": float(r.get("analyst_score", 0.85)),
                    "is_pump": str(r.get("is_pump", "False")).lower() in ("true", "1"),
                    "price_change_m5": float(r.get("price_change_m5", 3.0)),
                    "buys_m5": int(r.get("buys_m5", 6)),
                    "liquidity": float(r.get("liquidity", 2500)),
                    "rug_risk": float(r.get("rug_risk", 0.18)),
                    "volume_5m": float(r.get("volume_5m", 800)),
                    "price": float(r.get("price", 0.00001)),
                    "synthetic": False,
                    "source": "monitor_log.csv",
                }
            )
        return out
    except Exception as exc:
        print(
            f"[SYNTHETIC] Cannot load monitor_log.csv ({type(exc).__name__}: {exc}); "
            "using generated candidates. These are not live market results.",
            file=sys.stderr,
        )
        symbols = ["PUMP1", "LOOT", "SPERM", "RUGGY", "BLOSSOM", "FRESH", "SCS", "NEKO"]
        fallback = []
        for _i in range(min(limit, 10)):
            sym = random.choice(symbols)
            fallback.append(
                {
                    "symbol": sym,
                    "analyst_score": round(random.uniform(0.65, 0.92), 3),
                    "is_pump": random.random() < 0.55,
                    "price_change_m5": round(random.uniform(-4, 18), 1),
                    "buys_m5": random.randint(3, 22),
                    "liquidity": round(random.uniform(1200, 5200), 0),
                    "rug_risk": round(random.uniform(0.12, 0.42), 3),
                    "volume_5m": round(random.uniform(250, 1800), 0),
                    "price": round(random.uniform(0.000005, 0.0008), 8),
                    "synthetic": True,
                    "source": "SYNTHETIC",
                }
            )
        return fallback


# --- Grok-Bot remote committee scoring (paper-only plug point) ---
# The Grok-Bot cloud VM (xAI managed) committee score/risk. Paper-only here:
# reads a secure-vault token; WITHOUT it the desk stand-downs and NEVER fabricates
# a numeric score. Real integration: drop the vault token + funding approval, then
# `GROK_BOT_TOKEN=<your_key> python3 grokbot_multi.py` engages the live network.
try:
    import grokbot_scorer as _grokbot
except Exception as exc:
    print(f"[WARN] grokbot_scorer unavailable: {type(exc).__name__}", file=sys.stderr)
    _grokbot = None


def _grok_committee_score(survivor: dict) -> float | None:
    """Paper-only Grok-Bot committee advisor.

    Real remote committee score/risk when a token is configured (Grok-Bot VM);
    otherwise a verified stand-down (None). Never fabricates a score. Read-only:
    emits no trades by itself.
    """
    if _grokbot is None or not _grokbot.is_configured():
        return None
    return _grokbot.GROK_BOT_SCORE(survivor.get("symbol", ""), survivor)


def paper_buy(
    state: DeskState, survivor: dict, bot_name: str, voters: tuple[str, ...] = ()
) -> bool:
    """Open the committee's one position for `survivor`.

    `bot_name` is the lead (the highest-conviction buy voter); `voters` records
    every bot that voted buy on the same token. A committee position is one
    shared risk, not one small position per voter — otherwise a 7/12 vote opens
    seven independent 8% bets and "consensus" becomes eight unregulated
    concentrated bets.
    """
    voters = tuple(voters) or (bot_name,)
    if len(state.open_positions) >= PAPER_MAX_POSITIONS or state.equity <= MIN_EQUITY_GROKBOT:
        return False

    liq = float(survivor.get("liquidity", 2500.0))
    vol = float(survivor.get("volume_5m", 800.0))
    prof = BOT_PROFILES.get(bot_name, BOT_PROFILES["MOMENTUM"])

    max_liq_size = liq * 0.035
    base_size = state.equity * MAX_POSITION_PCT * prof.get("position_mult", 1.0)
    size = min(base_size, max_liq_size, MAX_COMMITTEE_NOTIONAL, 45.0)
    # The $0.85 committee cap makes an absolute 5%-of-equity floor impossible
    # on a larger desk, so scale the floor down to half the cap. It never
    # exceeds the cap and still rejects dust on the micro pilot.
    min_size = max(
        MIN_PAPER_NOTIONAL,
        min(state.equity * MIN_POSITION_PCT, MAX_COMMITTEE_NOTIONAL * 0.5),
    )

    if size < min_size:
        return False

    price = max(0.0000001, survivor.get("price", 0.00001) or random.uniform(0.000005, 0.0008))

    slippage = random.uniform(0.02, 0.08)
    # `size` is the gross capital allocated. The entry slippage is in
    # entry_price; the 1.5% entry fee is charged with the exit PnL so the
    # equity roll-forward balances exactly (no silent per-trade leak).
    if hasattr(state, "next_pos_id"):
        pos_id = f"{survivor['symbol']}_{state.next_pos_id}_{bot_name[:3]}"
        state.next_pos_id += 1
    else:
        # Standalone DeskState: count open + closed entries, which is monotonic
        # for this engine (closed positions move to state.trades, never vanish).
        pos_id = (
            f"{survivor['symbol']}_"
            f"{len(state.open_positions) + len(state.trades) + 1}_{bot_name[:3]}"
        )
    state.open_positions[pos_id] = Position(
        symbol=survivor["symbol"],
        entry_price=price * (1 + slippage),
        size=size,
        high_water=price * (1 + slippage),
        entry_time=datetime.now().isoformat(),
        analyst_score=survivor.get("analyst_score", 0.8),
        liquidity_usd=liq,
        volume_5m=vol,
        bot=bot_name,
        voters=voters,
    )
    state.equity -= size
    return True


def manage_risk_autonomous(state: DeskState):
    to_close = []
    for pid, pos in list(state.open_positions.items()):
        bot_name = getattr(pos, "bot", "MOMENTUM")
        prof = BOT_PROFILES.get(bot_name, BOT_PROFILES["MOMENTUM"])

        liq = getattr(pos, "liquidity_usd", 4500.0)
        vol = getattr(pos, "volume_5m", 1200.0)
        # Ticks are the unit of time. A tick that gaps through the stop is
        # filled at the stop price (paper model), and a tick that overshoots
        # the target is filled at the target, so the risk limits are real.
        stop_pct = prof["hard_stop"]
        target_pct = abs(stop_pct) * TP_R_MULTIPLE
        move = realistic_price_move(liquidity_usd=liq, volume_5m=vol)
        end_price = pos.entry_price * (1 + move)
        pnl_pct = (end_price - pos.entry_price) / pos.entry_price
        pos.high_water = max(pos.high_water, end_price)

        exit_reason = ""
        fill_pct = pnl_pct
        if pnl_pct <= stop_pct:
            fill_pct = stop_pct
            exit_reason = f"hard stop {int(stop_pct * 100)}%"
        elif pnl_pct >= target_pct:
            fill_pct = target_pct
            exit_reason = f"{TP_R_MULTIPLE:g}R target"
        elif pnl_pct >= prof["trailing_trigger"] and end_price < pos.high_water * 0.94:
            fill_pct = pnl_pct
            exit_reason = "trailing stop"
        elif random.random() < 0.08:
            fill_pct = pnl_pct
            exit_reason = "take profit"

        if exit_reason:
            exit_slip = random.uniform(0.01, 0.05)
            exit_fee = 0.01
            exit_price = pos.entry_price * (1 + fill_pct)
            # Net of the 1.5% entry fee and both exit costs. The position size
            # is the gross allocation, so this is the true PnL on capital.
            entry_fee = 0.015
            net_pnl_pct = fill_pct - entry_fee - exit_slip - exit_fee
            # Round once and credit that same ledger amount to equity; otherwise
            # a trade report can disagree with the equity roll-forward by a cent.
            pnl = round(pos.size * net_pnl_pct, 2)

            state.equity += pos.size + pnl
            state.trades.append(
                {
                    "symbol": pos.symbol,
                    "pnl": pnl,
                    "pnl_pct": round(net_pnl_pct * 100, 1),
                    "reason": exit_reason,
                    "entry_price": round(pos.entry_price, 8),
                    "exit_price": round(exit_price, 8),
                    "bot": bot_name,
                    "voters": list(pos.voters) if pos.voters else (bot_name,),
                    "simulated_fees_slippage_applied": True,
                }
            )
            to_close.append(pid)
    for pid in to_close:
        state.open_positions.pop(pid, None)


def open_position_cost(state: DeskState) -> float:
    """Cost basis of all open positions (paper-only; no fabricated marks)."""
    return sum(p.size for p in state.open_positions.values())


def equity_at_cost(state: DeskState) -> float:
    """Cash plus open positions at cost basis.

    The cash balance alone drops when a position is opened, so a step line that
    prints only cash makes a healthy open position look like a loss. Report
    total equity at cost, and keep the cash balance visible next to it.
    """
    return state.equity + open_position_cost(state)


def export_equity_curve(state: DeskState, start_equity: float):
    equity_curve = [start_equity]
    running = start_equity
    for t in state.trades:
        running += t["pnl"]
        equity_curve.append(running)

    with open("equity_curve_autonomous_grok.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["step", "equity_usd", "pnl_cumulative"])
        for i, e in enumerate(equity_curve):
            w.writerow([i, e, round(e - start_equity, 2)])
    print(f"[export] equity_curve_autonomous_grok.csv ({len(equity_curve)} points)")


def export_grok_signals(state: DeskState, bots: list):
    """Export actionable signals for real bot / monitoring (12-agent agentic desk: Pump + Oren tokenized stock style)."""
    signals = []
    for bot in bots:
        bot_trades = [t for t in state.trades if t.get("bot", "").upper() == bot.name.upper()]
        recent_open = [
            p for p in state.open_positions.values() if p.bot.upper() == bot.name.upper()
        ]

        signal = {
            "bot": bot.name,
            "bias": bot.bias,
            "conviction": round(bot.conviction, 2),
            "trades_this_run": len(bot_trades),
            "current_open_positions": len(recent_open),
            "profile": BOT_PROFILES.get(bot.name, {}),
            "last_action": bot_trades[-1] if bot_trades else None,
            "timestamp": datetime.now().isoformat(),
        }
        signals.append(signal)

    final_equity = equity_at_cost(state)
    cash_equity = state.equity
    open_cost = open_position_cost(state)
    _grok_board = [float(s) for s in state.grok_committee_advice if s is not None]
    with open("grok_signals_for_real_bot.json", "w") as f:
        json.dump(
            {
                "generated": datetime.now().isoformat(),
                "total_trades": len(state.trades),
                "current_equity": round(final_equity, 2),
                "cash_equity": round(cash_equity, 2),
                "open_position_cost": round(open_cost, 2),
                "agents": [b.name for b in bots],
                "signals": signals,
                "grok_committee_board": _grok_board,
                "grok_committee_advisory": round(sum(_grok_board) / max(1, len(_grok_board)), 4)
                if _grok_board
                else None,
            },
            f,
            indent=2,
        )

    print(f"[export] grok_signals_for_real_bot.json ({len(bots)} agents)")


def build_votes(bots, survivor: dict) -> dict[str, Signal]:
    """Build one vote per bot, all against the SAME survivor.

    Every bot must see the same token. Sampling a fresh survivor per bot would
    turn a per-token consensus into twelve unrelated opinions, and the A3b
    gate would be averaging a vote across coins nobody traded.
    """
    votes: dict[str, Signal] = {}
    for bot in bots:
        decided = bot.decide(survivor)
        votes[bot.name] = Signal(
            name=bot.name,
            kind="buy" if decided else "pass",
            score=1.0 if decided else 0.0,
        )
    return votes


def _committee_lead(buy_bots: list[GrokBot]) -> GrokBot:
    """One lead bot per token, chosen by conviction then position size.

    The lead's profile governs the committee position's risk. Recording every
    voter is what makes the vote auditable; opening a position for each voter
    would turn consensus into many independent bets.
    """
    return max(
        buy_bots,
        key=lambda b: (
            round(b.conviction, 6),
            BOT_PROFILES.get(b.name, {}).get("position_mult", 1.0),
        ),
    )


def execute_buys(desk: DeskState, pair: dict, bots, votes: dict[str, Signal]) -> list:
    """Execute the buy votes for `pair` as ONE committee position.

    Returns the name of the lead bot that opened the position (empty list if
    the committee stood down or the size floor/position cap blocked it).
    """
    buy_bots = [b for b in bots if votes.get(b.name) is not None and votes[b.name].kind == "buy"]
    if not buy_bots:
        return []

    lead = _committee_lead(buy_bots)
    voters = tuple(b.name for b in buy_bots)
    if not paper_buy(desk, pair, lead.name, voters=voters):
        return []
    lead.trades_made += 1
    return [lead.name]


def run_autonomous_grok_bots(steps: int = 80):
    """Run a short autonomous paper session and print a full report.

    The seed makes the simulation reproducible: the same step count and
    PAPER_SEED produce the same trade sequence, so a paper run can be audited
    instead of being a one-off sample.
    """
    seed = int(os.environ.get("PAPER_SEED", "0"))
    random.seed(seed)
    desk = PaperDesk(
        name="GrokBot",
        capital=START_EQUITY,
        min_equity=MIN_EQUITY_GROKBOT,
        consensus_min=PAPER_CONSENSUS_MIN,
        signal_gate=PAPER_SIGNAL_GATE,
    )
    print(
        f"=== AUTONOMOUS GROK BOTS | {steps} steps | paper seed {seed} | "
        f"gate {PAPER_CONSENSUS_MIN} votes @ {PAPER_SIGNAL_GATE:g} | PAPER ONLY ==="
    )

    bots = [
        GrokBot("SCOUT", "scout", conviction=0.70),
        GrokBot("FILTER", "filter", conviction=0.85),
        GrokBot("ANALYST", "analyst", conviction=0.82),
        GrokBot("DEV_WATCH", "pump", conviction=0.68),
        GrokBot("CONVICTION", "conviction", conviction=0.82),
        GrokBot("MOMENTUM", "momentum", conviction=0.72),
        GrokBot("SCALPER", "scalper", conviction=0.65),
        GrokBot("CONTRARIAN", "contrarian", conviction=0.78),
        GrokBot("TREND", "trend", conviction=0.75),
        # Oren-inspired agentic layer (research + portfolio + execution)
        GrokBot("RESEARCHER", "researcher", conviction=0.80),
        GrokBot("PORTFOLIO", "portfolio", conviction=0.70),
        GrokBot("EXECUTOR", "executor", conviction=0.75),
    ]

    for step in range(steps):
        survivors = load_survivors(10)
        # One market pair per tick: every bot votes on the SAME token and every
        # buy executes on that same token. Sampling a fresh survivor per bot
        # would make "consensus" a vote across different coins.
        current_pair = survivors[0] if survivors else {
            "symbol": "GOBLIN",
            "synthetic": True,
            "source": "SYNTHETIC",
        }
        if current_pair.get("synthetic"):
            print(
                f"  [SYNTHETIC] step {step + 1} is using generated candidate "
                f"{current_pair.get('symbol', 'UNK')}; this is not a live market result"
            )
        votes = build_votes(bots, current_pair)

        # Shared engine: BOTH desks call the SAME PaperDesk.run_tick. Only the
        # advisory source differs vs OpenBot — here it is the Grok-Bot committee
        # plug, which stands down (None) when no token is configured and never
        # fabricates. Neutral on stand-down; bot heuristics still run.
        def _vote_fn(pair_arg, _current_pair=current_pair, _votes=votes):
            # A vote set is only valid for the token it was taken on.
            if pair_arg.get("symbol") != _current_pair.get("symbol"):
                return {}
            return _votes

        def _advice_fn(pair_arg, votes=None, _current_pair=current_pair):
            # The committee may only score the token the desk is about to
            # execute. Averaging committee scores across unrelated survivors
            # would be another cross-coin "consensus" and could stand down or
            # advise a pair the bots never voted on.
            if pair_arg.get("symbol") != _current_pair.get("symbol"):
                return None
            score = _grok_committee_score(pair_arg)
            return None if score is None else round(score, 4)

        def _execute_fn(pair_arg, direction, gate, _current_pair=current_pair, _votes=votes):
            if pair_arg.get("symbol") != _current_pair.get("symbol"):
                return {"executed": False, "source": "paper", "reason": "pair mismatch"}
            _act = execute_buys(desk, _current_pair, bots, _votes)
            if _act:
                return {
                    "executed": True,
                    "source": "paper",
                    "bots": _act,
                    "trade": {"symbol": _current_pair.get("symbol", "GOBLIN")},
                }
            return {"executed": False, "source": "paper", "reason": "no buy vote"}

        result = desk.run_tick(
            current_pair,
            narrative="Grok-Bot committee advisory plug (paper-only, stand-down w/o token)",
            vote_fn=_vote_fn,
            advice_fn=_advice_fn,
            execute_fn=_execute_fn,
        )

        # run_tick already counts gate/guard stand-downs. Only an executor-level
        # decline (position cap filled, equity floor) needs this extra count.
        if not result.get("executed") and result.get("gate_passed"):
            desk.stand_downs += 1

        # Re-run unsupervised risk management on the shared state.
        manage_risk_autonomous(desk)

        is_pump_count = sum(1 for s in survivors if s.get("is_pump"))
        print(
            f"Step {step + 1}/{steps} | Equity ${equity_at_cost(desk):.2f} | "
            f"Cash ${desk.equity:.2f} | Open: {len(desk.open_positions)} | "
            f"Agents: {len(bots)} | is_pump: {is_pump_count}"
        )

        if step % 3 == 0 and desk.trades:
            last = desk.trades[-1]
            voters = last.get("voters") or (last["bot"],)
            print(
                f"  Last: {last['bot']} {last['symbol']} {last['reason']} "
                f"PnL {last['pnl']:+.2f} | voters {len(voters)}"
            )

        # Enhanced terminal desk dashboard (Oren-style agentic terminal feel)
        if (step + 1) % 5 == 0:
            active = {}
            for t in desk.trades[-25:]:
                b = t.get("bot", "?")
                active[b] = active.get(b, 0) + 1
            status = " | ".join(f"{k[:4]}:{v}" for k, v in sorted(active.items())[:7])
            open_count = len(desk.open_positions)
            equity_str = f"${equity_at_cost(desk):.2f}"
            print(
                f"  [DESK] Agents active: {status} | Open:{open_count} | Equity {equity_str} (cash ${desk.equity:.2f})"
            )

        # 0.4s/step makes a live-feel 80-step walk 32s. Batch/tuning runs set
        # PAPER_FAST=1 to skip the cadence; paper results are identical.
        if not os.environ.get("PAPER_FAST"):
            time.sleep(0.4)

    # Exports (pure stdlib)
    if desk.trades:
        with open("paper_trades_autonomous_grok.csv", "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=desk.trades[0].keys())
            w.writeheader()
            w.writerows(desk.trades)
        print(f"\n[export] paper_trades_autonomous_grok.csv ({len(desk.trades)} trades)")

    export_equity_curve(desk, START_EQUITY)
    export_grok_signals(desk, bots)

    # Summary
    wins = sum(1 for t in desk.trades if t["pnl"] > 0)
    total_pnl = sum(t["pnl"] for t in desk.trades)
    tp_label = f"{TP_R_MULTIPLE:g}R target"
    tp_hits = sum(1 for t in desk.trades if t["reason"] == tp_label)

    print(f"\n=== AUTONOMOUS GROK BOTS COMPLETE ({len(bots)} agents) ===")
    print(
        f"Total paper trades: {len(desk.trades)} | Wins: {wins} | Win rate: {wins / len(desk.trades) * 100:.1f}%"
        if desk.trades
        else "No trades"
    )
    print(f"Total paper PnL (closed trades): ${total_pnl:+.2f}")
    print(
        f"Cash equity: ${desk.equity:.2f} | Open positions: {len(desk.open_positions)} "
        f"(cost ${open_position_cost(desk):.2f})"
    )
    print(f"Final equity at cost: ${equity_at_cost(desk):.2f} (start ${START_EQUITY})")
    print(f"{TP_R_MULTIPLE:g}R TPs: {tp_hits}")

    print("\nPer-bot (lead / supporter on committee trades):")
    lead_counts = Counter(t.get("bot") for t in desk.trades)
    supporter_counts: Counter = Counter()
    for t in desk.trades:
        for name in t.get("voters") or (t.get("bot"),):
            supporter_counts[name] += 1
    for bot in bots:
        print(
            f"  {bot.name}: lead {lead_counts.get(bot.name, 0)} | "
            f"supporter {supporter_counts.get(bot.name, 0)}"
        )

    print("\nAll activity was PAPER ONLY. PATTERN PERSISTS.")
    return desk


if __name__ == "__main__":
    # 80 steps gives a usable sample for the 35-55% win-rate band; the old
    # 18-step default was too noisy to judge the multi-bot paper desk.
    steps = 80
    if len(sys.argv) > 1:
        arg = sys.argv[1]
        if arg == "viable_test":
            steps = 80
            print("=== VIABLE TEST MODE: 80 steps ===")
        else:
            with contextlib.suppress(ValueError):
                steps = int(arg)
    run_autonomous_grok_bots(steps)
