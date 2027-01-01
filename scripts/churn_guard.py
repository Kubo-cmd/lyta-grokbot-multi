"""Fee-churn guard for the OpenBot paper desk (paper only).

The paper desk used to re-buy the same flat tokens after a MAX_HOLD exit and pay
fees twice for a move that never happened. This module adds four rules to the
entry path, applied only when the 7-of-12 consensus wants a new position and
only after the book's own guards:

1. Entry gate - skip unless the token's recent move (largest of change5m,
   change1h, and the observed price range) clears LYTA_CHURN_COST_MULT times the
   round-trip cost computed from the book's own cost config.
2. Per-token cooldown - after any exit, block re-entry for
   LYTA_CHURN_COOLDOWN_MIN minutes; after a losing exit, or a flat MAX_HOLD
   exit, block for LYTA_CHURN_LOSS_COOLDOWN_MIN minutes.
3. Hourly cap - at most LYTA_CHURN_MAX_ENTRIES_PER_HOUR entries per rolling hour.
4. A flat MAX_HOLD exit is recorded (flat_max_hold) and treated as a loss, so
   it gets the loss cooldown instead of a neutral one.

All state - entry times, exit records, per-token price history and skip counts -
lives in the paper book counters, so it survives restarts; a fresh book or
--reset clears it.
"""

from __future__ import annotations

import os
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

DEFAULT_COST_MULT = 2.0
DEFAULT_LOOKBACK_MIN = 60
DEFAULT_COOLDOWN_MIN = 60
DEFAULT_LOSS_COOLDOWN_MIN = 180
DEFAULT_MAX_ENTRIES_PER_HOUR = 4

HOURLY_WINDOW_SECONDS = 3600.0
MAX_PRICE_SAMPLES = 1200
MAX_EXIT_RECORDS = 200
MAX_ENTRY_RECORDS = 500
MAX_SKIP_RECORDS = 100


def _env_float(name: str, default: float) -> float:
    """Read a positive float env var; unusable values fall back to default."""
    raw = os.environ.get(name)
    if raw is None or not raw.strip():
        return default
    try:
        value = float(raw)
    except ValueError:
        return default
    return value if value > 0 else default


def _env_int(name: str, default: int) -> int:
    """Read a positive int env var; unusable values fall back to default."""
    raw = os.environ.get(name)
    if raw is None or not raw.strip():
        return default
    try:
        value = int(raw)
    except ValueError:
        return default
    return value if value > 0 else default


def _env_bool(name: str, default: bool) -> bool:
    raw = os.environ.get(name)
    if raw is None or not raw.strip():
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _number(value: Any) -> bool:
    try:
        float(value)
    except (TypeError, ValueError):
        return False
    return True


@dataclass(frozen=True)
class ChurnConfig:
    """Effective churn-guard configuration, all values from the environment."""

    enabled: bool = True
    cost_mult: float = DEFAULT_COST_MULT
    lookback_min: int = DEFAULT_LOOKBACK_MIN
    cooldown_min: int = DEFAULT_COOLDOWN_MIN
    loss_cooldown_min: int = DEFAULT_LOSS_COOLDOWN_MIN
    max_entries_per_hour: int = DEFAULT_MAX_ENTRIES_PER_HOUR

    @classmethod
    def from_env(cls) -> ChurnConfig:
        return cls(
            enabled=_env_bool("LYTA_CHURN_ENABLED", True),
            cost_mult=_env_float("LYTA_CHURN_COST_MULT", DEFAULT_COST_MULT),
            lookback_min=_env_int("LYTA_CHURN_LOOKBACK_MIN", DEFAULT_LOOKBACK_MIN),
            cooldown_min=_env_int("LYTA_CHURN_COOLDOWN_MIN", DEFAULT_COOLDOWN_MIN),
            loss_cooldown_min=_env_int(
                "LYTA_CHURN_LOSS_COOLDOWN_MIN", DEFAULT_LOSS_COOLDOWN_MIN
            ),
            max_entries_per_hour=_env_int(
                "LYTA_CHURN_MAX_ENTRIES_PER_HOUR", DEFAULT_MAX_ENTRIES_PER_HOUR
            ),
        )

    def as_dict(self) -> dict[str, Any]:
        return {
            "enabled": self.enabled,
            "cost_mult": self.cost_mult,
            "lookback_min": self.lookback_min,
            "cooldown_min": self.cooldown_min,
            "loss_cooldown_min": self.loss_cooldown_min,
            "max_entries_per_hour": self.max_entries_per_hour,
        }


def round_trip_cost(
    fee_rate: float, slippage: float, flat_fee_usd: float, size: float
) -> float:
    """Round-trip cost as a fraction of size: entry and exit fees/slippage/flat."""
    if size <= 0:
        return 0.0
    return 2.0 * fee_rate + 2.0 * slippage + 2.0 * flat_fee_usd / size


def _absolute_percent(value: Any) -> float | None:
    try:
        return abs(float(value))
    except (TypeError, ValueError):
        return None


def _sample_price(sample: Any) -> float | None:
    if not isinstance(sample, (list, tuple)) or len(sample) < 2:
        return None
    try:
        price = float(sample[1])
    except (TypeError, ValueError):
        return None
    return price if price > 0 else None


def recent_move_percent(
    market: dict[str, Any], price_history: list[Any] | tuple[Any, ...]
) -> tuple[float | None, str]:
    """Largest short-term move in percent: change5m, change1h, or observed range.

    Returns (move, source); (None, "") when no short-term measure exists.
    """
    candidates: list[tuple[float, str]] = []
    for key in ("change5m", "change1h"):
        value = _absolute_percent(market.get(key))
        if value is not None:
            candidates.append((value, key))

    prices = [price for price in map(_sample_price, price_history) if price is not None]
    if len(prices) >= 2:
        low, high = min(prices), max(prices)
        if low > 0:
            candidates.append(((high - low) / low * 100.0, "price range"))

    if not candidates:
        return None, ""
    move, source = max(candidates, key=lambda item: item[0])
    return move, source


@dataclass(frozen=True)
class Decision:
    """Result of one entry evaluation."""

    allowed: bool
    reason: str = ""
    rule: str = ""


class ChurnGuard:
    """Entry gate, per-token cooldowns, and the hourly cap for the paper book."""

    def __init__(
        self,
        config: ChurnConfig | None = None,
        state: dict[str, Any] | None = None,
        cost_fn: Callable[[float, float], float] | None = None,
        now: Callable[[], float] = time.time,
    ) -> None:
        self.config = config or ChurnConfig.from_env()
        self.state = dict(state or {})
        self.cost_fn = cost_fn
        self._now = now
        self.entries = [float(ts) for ts in (self.state.get("entries") or []) if _number(ts)]
        self.exits = [
            dict(item) for item in (self.state.get("exits") or []) if isinstance(item, dict)
        ]
        self.price_history = {
            str(token): [
                [float(ts), float(price)]
                for ts, price in (samples or [])
                if _number(ts) and _number(price)
            ]
            for token, samples in (self.state.get("price_history") or {}).items()
            if isinstance(samples, list)
        }
        skip_counts = self.state.get("skip_counts") or {}
        self.skip_counts = {
            "entry_gate": int(skip_counts.get("entry_gate") or 0),
            "cooldown": int(skip_counts.get("cooldown") or 0),
            "hourly_cap": int(skip_counts.get("hourly_cap") or 0),
        }
        self.last_skip_reason = str(self.state.get("last_skip_reason") or "")
        self.skips = [
            dict(item) for item in (self.state.get("skips") or []) if isinstance(item, dict)
        ]

    # -- persistence -------------------------------------------------------
    def state_dict(self) -> dict[str, Any]:
        return {
            "entries": self.entries[-MAX_ENTRY_RECORDS:],
            "exits": self.exits[-MAX_EXIT_RECORDS:],
            "price_history": self.price_history,
            "skip_counts": dict(self.skip_counts),
            "last_skip_reason": self.last_skip_reason,
            "skips": self.skips[-MAX_SKIP_RECORDS:],
        }

    def record_prices(self, prices: dict[str, float], now: float | None = None) -> None:
        """Append observed prices per token, pruned to the lookback window."""
        now = self._now() if now is None else float(now)
        cutoff = now - self.config.lookback_min * 60.0
        for token, price in prices.items():
            if not token or price is None or price <= 0:
                continue
            samples = self.price_history.setdefault(str(token), [])
            if samples and abs(float(samples[-1][0]) - now) < 1e-9:
                samples[-1][1] = float(price)
            else:
                samples.append([now, float(price)])
            kept = [[ts, px] for ts, px in samples if float(ts) >= cutoff][-MAX_PRICE_SAMPLES:]
            if kept:
                self.price_history[str(token)] = kept
            else:
                self.price_history.pop(str(token), None)
        # Drop tokens whose whole history fell out of the lookback window so the
        # persisted counters do not grow with every token ever quoted.
        for token in list(self.price_history):
            samples = self.price_history[token]
            if not samples or all(float(ts) < cutoff for ts, _ in samples):
                self.price_history.pop(token, None)

    def record_entry(self, token: str, now: float | None = None) -> None:
        now = self._now() if now is None else float(now)
        self.entries.append(float(now))
        cutoff = now - 2 * HOURLY_WINDOW_SECONDS
        self.entries = [ts for ts in self.entries if ts >= cutoff][-MAX_ENTRY_RECORDS:]

    @property
    def last_exit(self) -> dict[str, dict]:
        latest: dict[str, dict] = {}
        for item in self.exits:
            token = str(item.get("token") or "")
            if token:
                latest[token] = item
        return latest

    def record_exit(
        self,
        trade: dict[str, Any],
        now: float | None = None,
        liquidity_usd: float | None = None,
        rtc: float | None = None,
    ) -> dict[str, Any]:
        """Record one exit, applying the flat MAX_HOLD loss treatment."""
        now = self._now() if now is None else float(now)
        size = float(trade.get("size") or 0.0)
        gross = float(trade.get("gross_pnl_usd") or 0.0)
        pnl = float(trade.get("pnl_usd") or 0.0)
        reason = str(trade.get("exit_reason") or "")
        if rtc is None and self.cost_fn is not None:
            rtc = self.cost_fn(size, float(liquidity_usd or 0.0))
        flat_max_hold = bool(
            reason.upper() == "MAX_HOLD"
            and size > 0
            and rtc is not None
            and abs(gross) / size * 100.0 < rtc * 100.0
        )
        loss = pnl < 0 or flat_max_hold
        cooldown_min = self.config.loss_cooldown_min if loss else self.config.cooldown_min
        record = {
            "token": str(trade.get("token") or trade.get("symbol") or ""),
            "symbol": str(trade.get("symbol") or ""),
            "tick": int(trade.get("tick") or 0),
            "exit_time": now,
            "block_until": now + cooldown_min * 60.0,
            "exit_reason": reason,
            "pnl_usd": pnl,
            "gross_pnl_usd": gross,
            "size": size,
            "cooldown_min": cooldown_min,
            "loss": loss,
            "flat_max_hold": flat_max_hold,
        }
        self.exits.append(record)
        del self.exits[:-MAX_EXIT_RECORDS]
        return record

    # -- rules -------------------------------------------------------------
    def cooldown_reason(self, token: str, symbol: str, now: float) -> str | None:
        """Why the token is blocked for re-entry, or None when it is clear."""
        exit_record = self.last_exit.get(token)
        if exit_record is None:
            return None
        block_until = float(exit_record.get("block_until") or 0.0)
        if now >= block_until:
            return None
        elapsed = max(0.0, (now - float(exit_record.get("exit_time") or now)) / 60.0)
        cooldown_min = int(exit_record.get("cooldown_min") or 0)
        after = "loss" if exit_record.get("loss") else "profit"
        return (
            f"cooldown: {symbol} exited {elapsed:.0f} min ago, "
            f"blocked {cooldown_min} min after {after}"
        )

    def evaluate(
        self,
        market: dict[str, Any],
        token: str,
        *,
        liquidity_usd: float = 0.0,
        size: float = 0.0,
        now: float | None = None,
    ) -> Decision:
        """Hourly cap, then per-token cooldown, then the entry gate."""
        if not self.config.enabled:
            return Decision(True)
        now = self._now() if now is None else float(now)
        symbol = str(market.get("symbol") or token)

        recent_entries = [ts for ts in self.entries if ts >= now - HOURLY_WINDOW_SECONDS]
        if len(recent_entries) >= self.config.max_entries_per_hour:
            return Decision(
                False,
                f"hourly cap: {len(recent_entries)} entries in last 60 min",
                "hourly_cap",
            )

        exit_record = self.last_exit.get(token)
        if exit_record is not None:
            blocked = self.cooldown_reason(token, symbol, now)
            if blocked is not None:
                return Decision(False, blocked, "cooldown")

        if size <= 0 or self.cost_fn is None:
            return Decision(
                False,
                f"entry gate: position size or cost config unavailable for {symbol}",
                "entry_gate",
            )
        rtc = self.cost_fn(size, liquidity_usd)
        threshold = self.config.cost_mult * rtc * 100.0
        move, _source = recent_move_percent(market, self.price_history.get(token, []))
        if move is None:
            return Decision(
                False,
                f"entry gate: no short-term move available for {symbol} "
                "(need change5m/change1h or 2+ price samples)",
                "entry_gate",
            )
        if move < threshold:
            return Decision(
                False,
                f"entry gate: recent move {move:.2f}% < {threshold:.2f}% "
                f"({self.config.cost_mult:g}x round-trip cost {rtc * 100.0:.2f}%)",
                "entry_gate",
            )
        return Decision(True)