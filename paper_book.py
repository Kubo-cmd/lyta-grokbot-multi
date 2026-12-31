"""Paper position book for the LYTA paper runner.

Paper only. No wallet, no signing, no orders.

Accounting follows papercore.engine (open at the observed price, close on a
later observed price, fees charged on notional):

* A position opens at the live price plus entry slippage.
* It stays open across ticks and is marked to the latest observed price.
* Equity = cash + open positions at market.
* It closes on a stop, take profit, trailing stop, or the max-hold tick cap.
* PnL scales with the position size, and fees plus slippage are charged on
  both legs.

Defaults match lanes/memecoins/lane.json: 100 bps fee each way, 0.001 USD flat
fee, -10% stop, +20% take profit, 2% trailing after a 2% rise, 160-tick cap.
Every value can be overridden with a LYTA_PAPER_* environment variable.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field


def _env_float(name: str, default: float) -> float:
    raw = os.environ.get(name)
    if raw is None or raw == "":
        return default
    try:
        return float(raw)
    except ValueError:
        return default


@dataclass
class BookConfig:
    start_cash: float = 100.0
    position_pct: float = 0.10
    max_positions: int = 4
    per_token_cap: int = 1
    cooldown_ticks: int = 12
    fee_bps: float = 100.0
    flat_fee_usd: float = 0.001
    slippage_base: float = 0.001
    slippage_impact: float = 1.0
    slippage_max: float = 0.05
    stop_pct: float = 0.10
    take_profit_pct: float = 0.20
    trailing_pct: float = 0.02
    trail_trigger_pct: float = 0.02
    max_hold_ticks: int = 160
    min_equity: float = 25.0

    @classmethod
    def from_env(cls) -> BookConfig:
        cfg = cls()
        cfg.position_pct = _env_float("LYTA_PAPER_POSITION_PCT", cfg.position_pct)
        cfg.cooldown_ticks = int(_env_float("LYTA_PAPER_COOLDOWN_TICKS", cfg.cooldown_ticks))
        cfg.fee_bps = _env_float("LYTA_PAPER_FEE_BPS", cfg.fee_bps)
        cfg.slippage_base = _env_float("LYTA_PAPER_SLIPPAGE_BASE", cfg.slippage_base)
        cfg.slippage_impact = _env_float("LYTA_PAPER_SLIPPAGE_IMPACT", cfg.slippage_impact)
        cfg.stop_pct = _env_float("LYTA_PAPER_STOP_PCT", cfg.stop_pct)
        cfg.take_profit_pct = _env_float("LYTA_PAPER_TP_PCT", cfg.take_profit_pct)
        cfg.trailing_pct = _env_float("LYTA_PAPER_TRAIL_PCT", cfg.trailing_pct)
        cfg.max_hold_ticks = int(_env_float("LYTA_PAPER_MAX_HOLD_TICKS", cfg.max_hold_ticks))
        return cfg

    @property
    def fee_rate(self) -> float:
        return self.fee_bps / 10_000.0


@dataclass
class OpenPosition:
    id: str
    token: str
    symbol: str
    entry_tick: int
    entry_time: str
    entry_price: float  # observed market price at entry
    fill_price: float  # after entry slippage
    size_usd: float  # cash spent on the tokens
    qty: float
    entry_fee: float
    entry_slippage: float
    liquidity_usd: float
    last_price: float
    high_water: float
    last_mark_tick: int
    voters: list[str] = field(default_factory=list)
    data_source: str = "dexscreener"


class PaperBook:
    """Cash plus open long positions, marked to observed prices."""

    def __init__(self, config: BookConfig | None = None) -> None:
        self.cfg = config or BookConfig.from_env()
        self.cash = float(self.cfg.start_cash)
        self.start_cash = float(self.cfg.start_cash)
        self.positions: dict[str, OpenPosition] = {}
        self.closed: list[dict] = []
        self.equity_series: list[dict] = []
        self.cooldown_until: dict[str, int] = {}
        self.realized_pnl = 0.0
        self.fees_paid = 0.0
        self.next_id = 1
        self.peak_equity = self.cash
        self.max_drawdown = 0.0

    # -- valuation ---------------------------------------------------------
    def slippage(self, notional: float, liquidity_usd: float) -> float:
        liq = max(float(liquidity_usd or 0.0), 1.0)
        slip = self.cfg.slippage_base + self.cfg.slippage_impact * max(notional, 0.0) / liq
        return min(self.cfg.slippage_max, max(0.0, slip))

    def position_value(self, pos: OpenPosition) -> float:
        """Liquidation value at the last mark, after exit slippage and exit fee."""
        gross = pos.qty * pos.last_price
        slip = self.slippage(gross, pos.liquidity_usd)
        proceeds = gross * (1.0 - slip)
        return proceeds - (proceeds * self.cfg.fee_rate + self.cfg.flat_fee_usd)

    @property
    def equity(self) -> float:
        return self.cash + sum(self.position_value(p) for p in self.positions.values())

    @property
    def unrealized_pnl(self) -> float:
        return sum(
            self.position_value(p) - p.size_usd - p.entry_fee for p in self.positions.values()
        )

    # -- lifecycle ---------------------------------------------------------
    def entry_block_reason(self, token: str, tick: int, real_data: bool) -> str | None:
        if not real_data:
            return "trading paused: synthetic data, no real price"
        if self.equity <= self.cfg.min_equity:
            return "paper guard: minimum equity not met"
        if len(self.positions) >= self.cfg.max_positions:
            return "paper guard: open-position cap reached"
        held = sum(1 for p in self.positions.values() if p.token == token)
        if held >= self.cfg.per_token_cap:
            return "per-token cap: already holding this token"
        if tick < self.cooldown_until.get(token, -1):
            return "cooldown: token closed recently"
        size = self.equity * self.cfg.position_pct
        if self.cash < size + size * self.cfg.fee_rate + self.cfg.flat_fee_usd:
            return "not enough paper cash"
        return None

    def open(
        self,
        *,
        token: str,
        symbol: str,
        price: float,
        liquidity_usd: float,
        tick: int,
        time_str: str,
        voters: list[str] | None = None,
        data_source: str = "dexscreener",
    ) -> OpenPosition | None:
        if price <= 0:
            return None
        size = self.equity * self.cfg.position_pct
        slip = self.slippage(size, liquidity_usd)
        fill = price * (1.0 + slip)
        fee = size * self.cfg.fee_rate + self.cfg.flat_fee_usd
        if self.cash < size + fee:
            return None
        pos = OpenPosition(
            id=f"{symbol}-{self.next_id}",
            token=token,
            symbol=symbol,
            entry_tick=tick,
            entry_time=time_str,
            entry_price=price,
            fill_price=fill,
            size_usd=size,
            qty=size / fill,
            entry_fee=fee,
            entry_slippage=slip,
            liquidity_usd=float(liquidity_usd or 0.0),
            last_price=price,
            high_water=price,
            last_mark_tick=tick,
            voters=list(voters or []),
            data_source=data_source,
        )
        self.next_id += 1
        self.cash -= size + fee
        self.fees_paid += fee
        self.positions[pos.id] = pos
        return pos

    def mark(self, quotes: dict[str, dict], tick: int) -> None:
        """Mark open positions to the latest observed price for their token."""
        for pos in self.positions.values():
            quote = quotes.get(pos.token)
            if not quote:
                continue
            price = float(quote.get("price") or 0.0)
            if price <= 0:
                continue
            pos.last_price = price
            pos.high_water = max(pos.high_water, price)
            if quote.get("dex_liquidity_usd"):
                pos.liquidity_usd = float(quote["dex_liquidity_usd"])
            pos.last_mark_tick = tick

    def exit_reason(self, pos: OpenPosition, tick: int) -> str | None:
        price = pos.last_price
        entry = pos.entry_price
        if price <= entry * (1.0 - self.cfg.stop_pct):
            return "STOP"
        if price >= entry * (1.0 + self.cfg.take_profit_pct):
            return "TAKE_PROFIT"
        if pos.high_water > entry * (
            1.0 + self.cfg.trail_trigger_pct
        ) and price <= pos.high_water * (1.0 - self.cfg.trailing_pct):
            return "TRAILING"
        if tick - pos.entry_tick >= self.cfg.max_hold_ticks:
            return "MAX_HOLD"
        return None

    def close(self, pos_id: str, tick: int, time_str: str, reason: str) -> dict:
        pos = self.positions.pop(pos_id)
        gross_value = pos.qty * pos.last_price
        slip = self.slippage(gross_value, pos.liquidity_usd)
        exit_fill = pos.last_price * (1.0 - slip)
        proceeds = pos.qty * exit_fill
        exit_fee = proceeds * self.cfg.fee_rate + self.cfg.flat_fee_usd
        cash_in = proceeds - exit_fee
        self.cash += cash_in
        self.fees_paid += exit_fee
        pnl = cash_in - pos.size_usd - pos.entry_fee
        self.realized_pnl += pnl
        self.cooldown_until[pos.token] = tick + self.cfg.cooldown_ticks
        trade = {
            "id": pos.id,
            "symbol": pos.symbol,
            "token": pos.token,
            "side": "LONG",
            "entry_tick": pos.entry_tick,
            "exit_tick": tick,
            "tick": tick,
            "time": time_str,
            "entry_time": pos.entry_time,
            "entry_price": pos.entry_price,
            "exit_price": pos.last_price,
            "size": round(pos.size_usd, 4),
            "price": pos.last_price,
            "gross_pnl_usd": round(pos.qty * (pos.last_price - pos.entry_price), 4),
            "fees_usd": round(pos.entry_fee + exit_fee, 4),
            "pnl_usd": round(pnl, 4),
            "pnl_pct": round(pnl / pos.size_usd * 100.0, 2) if pos.size_usd else 0.0,
            "hold_ticks": tick - pos.entry_tick,
            "exit_reason": reason,
            "voters": list(pos.voters),
            "data_source": pos.data_source,
        }
        self.closed.append(trade)
        return trade

    def check_exits(self, tick: int, time_str: str) -> list[dict]:
        closed = []
        for pos_id, pos in list(self.positions.items()):
            reason = self.exit_reason(pos, tick)
            if reason:
                closed.append(self.close(pos_id, tick, time_str, reason))
        return closed

    # -- reporting ---------------------------------------------------------
    def record_equity(self, tick: int, time_str: str) -> None:
        equity = self.equity
        self.peak_equity = max(self.peak_equity, equity)
        if self.peak_equity > 0:
            self.max_drawdown = max(
                self.max_drawdown, (self.peak_equity - equity) / self.peak_equity
            )
        self.equity_series.append(
            {
                "tick": tick,
                "time": time_str,
                "equity": round(equity, 4),
                "cash": round(self.cash, 4),
            }
        )
        del self.equity_series[:-2000]

    def stats(self) -> dict:
        pnls = [t["pnl_usd"] for t in self.closed]
        wins = [p for p in pnls if p > 0]
        losses = [p for p in pnls if p <= 0]
        n = len(pnls)
        return {
            "closed_count": n,
            "wins": len(wins),
            "losses": len(losses),
            "win_rate": round(len(wins) / n * 100.0, 2) if n else None,
            "expectancy": round(sum(pnls) / n, 4) if n else None,
            "avg_win": round(sum(wins) / len(wins), 4) if wins else None,
            "avg_loss": round(sum(losses) / len(losses), 4) if losses else None,
            "max_drawdown_pct": round(self.max_drawdown * 100.0, 2),
        }

    def open_positions_view(self) -> list[dict]:
        out = []
        for p in self.positions.values():
            value = self.position_value(p)
            unreal = value - p.size_usd - p.entry_fee
            out.append(
                {
                    "id": p.id,
                    "token": p.token,
                    "symbol": p.symbol,
                    "entry_tick": p.entry_tick,
                    "entry_price": p.entry_price,
                    "fill_price": p.fill_price,
                    "current_price": p.last_price,
                    "size": round(p.size_usd, 4),
                    "qty": p.qty,
                    "market_value": round(value, 4),
                    "unrealized_pnl": round(unreal, 4),
                    "unrealized_pnl_pct": round(unreal / p.size_usd * 100.0, 2)
                    if p.size_usd
                    else 0.0,
                    "high_water": p.high_water,
                    "last_mark_tick": p.last_mark_tick,
                    "voters": list(p.voters),
                }
            )
        return out
