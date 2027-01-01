#!/usr/bin/env python3
"""
LYTA Trading Desk — Trading Desk Dashboard
================================================
Shows the overall summary of the trading desk: bot votes, positions,
pnl, alerts, and paper capital state.

Render methods:
  1. Terminal (ASCII table) – run `python3 trading_desk.py` directly.
  2. HTML live dashboard – run `python3 trading_desk.py --html`
     and open the printed file path in a browser (or via Hermes frame).
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
import time
from dataclasses import dataclass, field
from datetime import datetime

# ---------------------------------------------------------------------------
# PHASE 2 ACTIVE — PUMP.FUN MEMECOIN (PAPER ONLY)
# pumpfun trigger: ACTIVATED. Paper-only trading, no live trades,
# no wallet import, no signing.
# Trading costs: 0.02% fees, 0.05% slippage, fixed gas per trade
# 12 bots: SCOUT, FILTER, ANALYST, DEV_WATCH, CONVICTION, MOMENTUM,
#          SCALPER, CONTRARIAN, TREND, RESEARCHER, PORTFOLIO, EXECUTOR
# Paper pool: $100.00 on the memecoin paper desk

# Bot roster (12 trading bots)
# ---------------------------------------------------------------------------
BOT_ROSTER = [
    "SCOUT",
    "FILTER",
    "ANALYST",
    "CONVICTION",
    "MOMENTUM",
    "SCALPER",
    "CONTRARIAN",
    "TREND",
    "RESEARCHER",
    "PORTFOLIO",
    "EXECUTOR",
    "DEV_WATCH",
]

# ---------------------------------------------------------------------------
# Global config: Phase 2 active, paper-only
PHASE = "2"
TRADING_MODE = "pumpfun"
PAPER_ONLY = True
LIVE_TRADES = False
WALLET_IMPORT = False
SIGNING = False
TELEGRAM_ALERTS = False


# State container
# ---------------------------------------------------------------------------
@dataclass
class Position:
    asset: str
    side: str  # "LONG" | "SHORT" | "PASS"
    entry: float  # entry price / price at open
    exit: float | None = None
    pnl: float | None = None
    bots: int = 0
    entry_time: float = field(default_factory=time.time)
    exit_time: float | None = None
    notional: float = 0.0  # notional value of position


@dataclass
class DeskState:
    config: str = "v3"
    capital: float = 100.0
    asset: str = "GOBLIN"
    positions: list[Position] = field(default_factory=list)
    positions_count: int = 0
    vote_results: dict = field(default_factory=lambda: {"total": 0, "buy": 0, "sell": 0, "pass": 0})
    completed_positions: int = 0
    sell_legs: int = 0
    realized_pnl: float = 0.0
    pending_alert: str | None = None
    last_updated: float = field(default_factory=time.time)
    tick_history: list[dict] = field(default_factory=list)

    # per-agent vote tally for the "12-bot consensus" dashboard row
    agent_votes: dict[str, dict] = field(
        default_factory=lambda: {
            b: {"buy": 0, "sell": 0, "pass": 0, "hold": 0, "stand_down": 0} for b in BOT_ROSTER
        }
    )

    # Trading cost tracking
    total_fees: float = 0.0
    total_slippage: float = 0.0
    total_gas: float = 0.0
    total_trades: int = 0

    # Performance metrics
    start_capital: float = 100.0
    max_drawdown: float = 0.0
    peak: float = 100.0


# ---------------------------------------------------------------------------
# Trading desk – the "trading desk" we talk about
# ---------------------------------------------------------------------------
class TradingDesk:
    """
    The trading desk is the single source of truth for the running paper
    session.  It aggregates bot votes, positions, pnl and alerts, and can
    render itself to the terminal or to an HTML page (for OpenBot/Telegram
    progress viewing).

    Usage:
        desk = TradingDesk(capital=100.0, asset="GOBLIN")
        desk.add_vote(bot_name, side)
        desk.add_position(asset, side, entry, bots)
        desk.close_position(asset, pnl)
        desk.render()            # terminal table
        desk.to_html()           # HTML string for OpenBot embedding
    """

    def __init__(self, capital: float = 100.0, asset: str = "GOBLIN", config: str = "v3"):
        self.state = DeskState(
            capital=capital,
            asset=asset,
            config=config,
            start_capital=capital,
            peak=capital,
        )

    # -- state updates ------------------------------------------------------
    def add_vote(self, bot: str, side: str) -> None:
        # Normalize vote side
        side_lower = side.lower()
        # Initialize or extend bot's vote dict
        if bot not in self.state.agent_votes:
            self.state.agent_votes[bot] = {
                "buy": 0,
                "sell": 0,
                "pass": 0,
                "hold": 0,
                "stand_down": 0,
            }
        elif not all(
            k in self.state.agent_votes[bot] for k in ("buy", "sell", "pass", "hold", "stand_down")
        ):
            existing = self.state.agent_votes[bot]
            self.state.agent_votes[bot] = {
                "buy": existing.get("buy", 0),
                "sell": existing.get("sell", 0),
                "pass": existing.get("pass", 0),
                "hold": existing.get("hold", 0),
                "stand_down": existing.get("stand_down", 0),
            }
        # Update bot's vote
        if side_lower in ("buy", "sell", "pass", "hold", "stand_down"):
            self.state.agent_votes[bot][side_lower] += 1
        # Update global vote results once (do not also call add_agent_vote)
        if side_lower in ("buy", "sell", "pass", "hold", "stand_down"):
            self.state.vote_results[side_lower] = self.state.vote_results.get(side_lower, 0) + 1
        self.state.vote_results["total"] = (
            self.state.vote_results.get("buy", 0)
            + self.state.vote_results.get("sell", 0)
            + self.state.vote_results.get("pass", 0)
            + self.state.vote_results.get("hold", 0)
            + self.state.vote_results.get("stand_down", 0)
        )

    def add_position(self, asset: str, side: str, entry: float, bots: int = 12) -> None:
        self.state.positions.append(Position(asset=asset, side=side, entry=entry, bots=bots))

    def close_position(self, asset: str, pnl: float) -> None:
        for _i, pos in enumerate(self.state.positions):
            if pos.asset == asset and pos.exit is None:
                pos.exit = time.time()
                pos.pnl = pnl
                pos.exit_time = pos.exit
                self.state.completed_positions += 1
                self.state.sell_legs += 1
                self.state.realized_pnl += pnl
                break

    def update_capital(self, capital: float) -> None:
        self.state.capital = capital
        # Track peak and max drawdown
        if capital > self.state.peak:
            self.state.peak = capital
        drawdown = (self.state.peak - capital) / self.state.peak
        self.state.max_drawdown = max(self.state.max_drawdown, drawdown)

    def update_trading_costs(self, fees: float, slippage: float, gas: float, trades: int) -> None:
        """Track cumulative trading costs."""
        self.state.total_fees += fees
        self.state.total_slippage += slippage
        self.state.total_gas += gas
        self.state.total_trades += trades

    def set_alert(self, message: str) -> None:
        self.state.pending_alert = message

    def add_agent_vote(self, bot_name: str, side: str) -> None:
        """Record an individual bot vote for the consensus dashboard."""
        if bot_name in self.state.agent_votes:
            self.state.agent_votes[bot_name][side] = (
                self.state.agent_votes[bot_name].get(side, 0) + 1
            )
        self.state.vote_results["total"] += 1
        if side == "buy":
            self.state.vote_results["buy"] += 1
        elif side == "sell":
            self.state.vote_results["sell"] += 1
        elif side == "pass":
            self.state.vote_results["pass"] += 1
        elif side == "hold":
            self.state.vote_results["hold"] = self.state.vote_results.get("hold", 0) + 1
        elif side == "stand_down":
            self.state.vote_results["stand_down"] = self.state.vote_results.get("stand_down", 0) + 1

    # -- rendering ----------------------------------------------------------
    def render(self, show_bot_votes: bool = True) -> str:
        """Terminal-friendly ASCII table of the overall desk summary."""
        s = self.state
        lines = []
        lines.append("=" * 62)
        lines.append("  LYTA GROK TRADING DESK  —  OVERALL SUMMARY")
        lines.append("=" * 62)
        lines.append(f"  Config:      {s.config}")
        lines.append(f"  Asset:       {s.asset}")
        lines.append(f"  Capital:     ${s.capital:.2f}  (paper-only, no real trades)")
        lines.append(f"  Open ports:  {len(s.positions)}")
        lines.append(f"  Closed port: {s.completed_positions}")
        lines.append(f"  Sell legs:   {s.sell_legs}")
        lines.append(f"  Realized PnL: ${s.realized_pnl:+.4f}")
        lines.append(f"  Peak:        ${s.peak:.2f}")
        lines.append(f"  Max DD:      {s.max_drawdown * 100:.2f}%")
        lines.append(f"  Last update: {time.strftime('%H:%M:%S')}")
        lines.append(
            f"  Total trades: {s.total_trades}  (fees ${s.total_fees:.4f} + slippage ${s.total_slippage:.4f} + gas ${s.total_gas:.4f} = ${s.total_fees + s.total_slippage + s.total_gas:.4f})"
        )
        lines.append("")
        if show_bot_votes and s.vote_results["total"] > 0:
            lines.append("  ─────────────────────────────────────────────")
            lines.append("  BOT VOTES  (12-bot consensus)")
            lines.append("  ─────────────────────────────────────────────")
            for bot in BOT_ROSTER:
                v = s.agent_votes.get(bot, {"buy": 0, "sell": 0, "pass": 0})
                lines.append(
                    f"    {bot:<12}  BUY={v['buy']:<3} SELL={v['sell']:<3} PASS={v['pass']:<3}"
                )
            lines.append(
                f"    {'TOTAL':<12}  BUY={s.vote_results.get('buy', 0):<3} SELL={s.vote_results.get('sell', 0):<3} PASS={s.vote_results.get('pass', 0)}"
            )
            lines.append("")

        if s.positions:
            lines.append("  ─────────────────────────────────────────────")
            lines.append("  OPEN POSITIONS")
            lines.append("  ─────────────────────────────────────────────")
            for pos in s.positions:
                pnl_str = f" PnL={pos.pnl:+.4f}" if pos.pnl is not None else ""
                lines.append(
                    f"    {pos.asset:<12} {pos.side:<6} entry={pos.entry:.4f} bots={pos.bots}/12{pnl_str}"
                )
            lines.append("")

        if s.realized_pnl != 0.0:
            lines.append(f"  TOTAL REALIZED PnL: {s.realized_pnl:+.4f} SOL")
        lines.append("=" * 62)
        return "\n".join(lines)

    # -- HTML output for OpenBot / Telegram progress view --------------------
    def to_html(self, title: str = "LYTA Trading Desk") -> str:
        """Return an HTML string with the overall desk summary."""
        s = self.state
        now = time.strftime("%H:%M:%S")

        # Position rows
        pos_rows = ""
        for pos in s.positions:
            pnl_str = f"{pos.pnl:+.4f}" if pos.pnl is not None else "—"
            pos_rows += f"""
            <tr>
              <td>{pos.asset}</td>
              <td>{pos.side}</td>
              <td>{pos.entry:.4f}</td>
              <td>{pos.bots}/12</td>
              <td>{pnl_str}</td>
            </tr>"""

        # P&L calculations
        _closed = [p for p in s.positions if p.pnl is not None]
        _win_rate = (sum(1 for p in _closed if p.pnl > 0) / len(_closed) * 100) if _closed else 0.0
        _expectancy = (sum(p.pnl for p in _closed) / len(_closed) * 100) if _closed else 0.0
        _drawdown = (s.max_drawdown * 100) if s.max_drawdown else 0.0

        # Build tick rows (last 10 ticks)
        _tick_rows = ""
        for i, t in enumerate(reversed(s.tick_history[-10:])):
            _tick_rows += f"""
<tr>
  <td>{i + 1}</td><td>{t.get("symbol", t.get("asset", "?"))}</td>
  <td>{t.get("signal", "—")}</td><td>{t.get("volume", t.get("vol", "—"))}</td>
  <td>{t.get("rug_risk", t.get("rug", "—"))}</td><td>{t.get("liquidity", t.get("liq", "—"))}</td>
  <td>{t.get("change24h", "—")}</td><td>{t.get("score", "—")}</td>
</tr>"""

        # Build agent rows
        agent_rows = ""
        for bot in BOT_ROSTER:
            v = s.agent_votes.get(bot, {"buy": 0, "sell": 0, "pass": 0})
            agent_rows += f"""
            <tr>
              <td>{bot}</td>
              <td>{v["buy"]}</td>
              <td>{v["sell"]}</td>
              <td>{v["pass"]}</td>
            </tr>"""

        html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<script>
// Phase 2 pump.fun config - paper-only mode
window.PHASE = "2";
window.TRADING_MODE = "pumpfun";
window.PAPER_ONLY = true;
window.LIVE_TRADES = false;
window.WALLET_IMPORT = false;
window.SIGNING = false;
window.TELEGRAM_ALERTS = false;
</script>
<style>
  :root {{
    --bg: #0b0f1a;
    --card: #111827;
    --border: #2a3a5a;
    --accent: #3b82f6;
    --accent-soft: #1e3a8a;
    --text: #e5e7eb;
    --muted: #9ca3af;
  }}
  * {{ margin:0; padding:0; box-sizing:border-box; }}
  body {{
    background:var(--bg);
    color:var(--text);
    font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,"Helvetica Neue",Arial,sans-serif;
    padding:16px;
  }}
  .card {{
    background:var(--card);
    border:1px solid var(--border);
    border-radius:10px;
    padding:18px;
    max-width:720px;
    margin:0 auto;
  }}
  h1 {{
    font-size:1.25rem;
    margin-bottom:2px;
    color:{(s.asset and "#f59e0b") or "white"};
  }}
  .sub {{ color:var(--muted); font-size:0.85rem; margin-bottom:14px; }}
  .grid {{
    display:grid;
    grid-template-columns:repeat(auto-fit,minmax(150px,1fr));
    gap:10px;
    margin-bottom:14px;
  }}
  .stat {{
    background:#0f172a;
    border:1px solid var(--border);
    border-radius:8px;
    padding:10px;
    text-align:center;
  }}
  .stat .label {{ font-size:0.72rem; color:var(--muted); }}
  .stat .value {{ font-size:1.05rem; font-weight:600; color:white; }}
  table {{ width:100%; border-collapse:collapse; font-size:0.82rem; }}
  th, td {{ text-align:left; padding:7px 8px; border-bottom:1px solid var(--border); }}
  th {{ color:var(--muted); font-weight:500; font-size:0.75rem; text-transform:uppercase; letter-spacing:0.03em; }}
  tr:hover td {{ background:#1e293b; }}
  .alert {{
    background:#1e293b;
    border-left:3px solid #ef4444;
    padding:10px 12px;
    border-radius:4px;
    margin-top:10px;
    font-size:0.85rem;
  }}
  .footer {{ text-align:center; color:var(--muted); font-size:0.72rem; margin-top:14px; }}
</style>
</head>
<body>
  <div class="card">
    <h1>{title}</h1>
    <div class="sub">Updated {now} &middot; paper-only &middot; {s.config}</div>
    
    <!-- Stats Grid -->
    <div class="grid">
      <div class="stat"><div class="label">Capital</div><div class="value">${s.capital:.2f}</div></div>
      <div class="stat"><div class="label">Open Ports</div><div class="value">{len(s.positions)}</div></div>
      <div class="stat"><div class="label">Closed Ports</div><div class="value">{s.completed_positions}</div></div>
      <div class="stat"><div class="label">Sell Legs</div><div class="value">{s.sell_legs}</div></div>
      <div class="stat"><div class="label">Realized PnL</div><div class="value">{s.realized_pnl:+.4f} SOL</div></div>
      <div class="stat"><div class="label">Votes Total</div><div class="value">{s.vote_results.get("total", 0)}</div></div>
    </div>
    
    <!-- P&L Metrics -->
    <div class="grid" style="grid-template-columns:repeat(auto-fit,minmax(140px,1fr));">
      <div class="stat" style="background:#0f172a;border-color:#10b981;">
        <div class="label">Win Rate</div>
        <div class="value" style="color:#10b981;">{_win_rate:.1f}%</div>
      </div>
      <div class="stat" style="background:#0f172a;border-color:#3b82f6;">
        <div class="label">Expectancy</div>
        <div class="value" style="color:#3b82f6;">{_expectancy:+.1f}%</div>
      </div>
      <div class="stat" style="background:#0f172a;border-color:#f59e0b;">
        <div class="label">Drawdown</div>
        <div class="value" style="color:#f59e0b;">{_drawdown:.1f}%</div>
      </div>
      <div class="stat" style="background:#0f172a;border-color:#ef4444;">
        <div class="label">Total Trades</div>
        <div class="value" style="color:#ef4444;">{len(_closed)}</div>
      </div>
    </div>
    
    <!-- Agent Voting -->
    <table>
      <thead><tr><th>Bot</th><th>Buy</th><th>Sell</th><th>Pass</th></tr></thead>
      <tbody>
        {agent_rows}
      </tbody>
    </table>
    
    <!-- Tick Data (Last 10) -->
    <table>
      <thead><tr>
        <th>#</th><th>Symbol</th><th>Signal</th><th>Vol</th><th>Rug</th><th>Liq</th><th>Chg24h</th><th>Score</th>
      </tr></thead>
      <tbody>
        {_tick_rows}
      </tbody>
    </table>
    
    <div class="footer">
      LYTA Trading Desk &middot; Paper Trading &middot; Phase 2 (Pump.fun) &middot; Observation Only
    </div>
  </div>
</body>
</html>"""

        return html

    def to_dict(self) -> dict:
        return {
            "config": self.state.config,
            "asset": self.state.asset,
            "capital": self.state.capital,
            "positions": [
                {
                    "asset": p.asset,
                    "side": p.side,
                    "entry": p.entry,
                    "pnl": p.pnl,
                    "bots": p.bots,
                    "entry_time": p.entry_time,
                    "exit_time": p.exit_time,
                }
                for p in self.state.positions
            ],
            "vote_results": self.state.vote_results,
            "agent_votes": self.state.agent_votes,
            "completed_positions": self.state.completed_positions,
            "sell_legs": self.state.sell_legs,
            "realized_pnl": self.state.realized_pnl,
            # P&L metrics
            "drawdown": self.state.max_drawdown * 100,
            "max_drawdown": self.state.max_drawdown * 100,
            "win_rate": self._calc_win_rate(),
            "expectancy": self._calc_expectancy(),
            "total_trades": self.state.total_trades,
            "last_updated": self.state.last_updated,
        }

    def _calc_expectancy(self) -> float:
        """Calculate average expectancy per trade."""
        closed = [p for p in self.state.positions if p.pnl is not None]
        if not closed:
            return 0.0
        avg_pnl = sum(p.pnl for p in closed) / len(closed)
        return avg_pnl * 100  # as percentage of capital

    def _calc_win_rate(self) -> float:
        """Calculate win rate from completed positions."""
        closed = [p for p in self.state.positions if p.pnl is not None]
        if not closed:
            return 0.0
        wins = sum(1 for p in closed if p.pnl is not None and p.pnl > 0)
        return wins / len(closed) * 100

    def update_state(self, updates: dict) -> None:
        """Update this TradingDesk instance state from a dict and write
        the standard state file for the web dashboard server."""
        # 'positions' is a computed count, not a state attribute to overwrite
        safe_updates = {k: v for k, v in updates.items() if k != "positions"}
        for k, v in safe_updates.items():
            if hasattr(self.state, k):
                setattr(self.state, k, v)
            else:
                setattr(self, k, v)
        # positions is a derived count; keep it separate in state file
        if "positions" in updates:
            self.state.positions_count = updates["positions"]
        # Also write the JSON state file for web_dashboard.py to serve
        from pathlib import Path

        state_file = Path("trading_desk_state.json")
        try:
            current = json.loads(state_file.read_text()) if state_file.exists() else {}
            current.update(updates)
            current["last_updated"] = datetime.now().strftime("%H:%M:%S")
            content = json.dumps(current, indent=2)
            fd, tmp_name = tempfile.mkstemp(prefix=".trading_desk_state-", suffix=".tmp", dir=state_file.parent)
            try:
                with os.fdopen(fd, "w") as tmp:
                    tmp.write(content)
                os.replace(tmp_name, state_file)
            finally:
                if os.path.exists(tmp_name):
                    os.unlink(tmp_name)
        except (OSError, TypeError, ValueError, AttributeError) as exc:
            print(
                f"[WARN] could not write trading_desk_state.json: {type(exc).__name__}: {exc}",
                file=sys.stderr,
            )
