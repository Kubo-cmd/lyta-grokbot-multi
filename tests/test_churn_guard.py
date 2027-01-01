"""Tests for the paper-only fee-churn guard (LYTA_CHURN_* rules).

Every rule is exercised through the bridge CLI (JSON on stdin, temp book and
state files) and, where timing precision matters, at the guard level with an
injected clock.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
BRIDGE = ROOT / "scripts" / "openbot_desk_bridge.py"
sys.path.insert(0, str(ROOT / "scripts"))

import churn_guard  # noqa: E402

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
TOKEN = "ChurnToken1111111111111111111111111111111111"
OTHER_TOKENS = [
    "ChurnA1111111111111111111111111111111111",
    "ChurnB1111111111111111111111111111111111",
    "ChurnC1111111111111111111111111111111111",
    "ChurnD1111111111111111111111111111111111",
    "ChurnE1111111111111111111111111111111111",
]


def market(
    symbol: str = "CHURN",
    price: float = 0.00123,
    change: float = 12.5,
    change5m: float | None = None,
    change1h: float | None = None,
    liquidity: float = 500_000.0,
    token: str = TOKEN,
) -> dict:
    """A DexScreener-shaped Solana market with explicit short-term moves."""
    return {
        "symbol": symbol,
        "token_address": token,
        "pair_address": "pair",
        "dex": "pumpswap",
        "score": 90,
        "rug_risk": 0.1,
        "liquidity": 1.0,
        "volume": 1.0,
        "dex_liquidity_usd": liquidity,
        "dex_volume_usd": 900_000,
        "change24h": change,
        "change5m": change5m,
        "change1h": change1h,
        "price": price,
        "volatility": 0.0,
        "trend": "up" if change > 0 else "down",
        "trend_strength": 0.5,
        "trend_age": 0,
        "data_source": "dexscreener",
    }


def votes(buy_count: int = 7) -> dict[str, str]:
    return {bot: "buy" if index < buy_count else "pass" for index, bot in enumerate(BOT_NAMES)}


def engine_meta(pid: int = 4242) -> dict:
    return {
        "engine": "openbot",
        "openbot_version": "0.6.1",
        "openbot_pid": pid,
        "openbot_url": "http://127.0.0.1:4132",
        "grok_router_enabled": False,
        "grok_router_url": "",
    }


def clean_env(extra: dict[str, str] | None = None) -> dict[str, str]:
    env = {
        key: value
        for key, value in os.environ.items()
        if not key.startswith(("LYTA_PAPER_", "LYTA_CHURN_", "LYTA_RISK_"))
    }
    # The veto needs network data; churn tests exercise book/churn logic only.
    env.setdefault("LYTA_RISK_ENABLED", "0")
    env.update(extra or {})
    return env


def run_tick(
    payload: dict,
    state_file: Path,
    book_file: Path,
    reset: bool = False,
    env: dict[str, str] | None = None,
) -> dict:
    summary, _stderr = run_tick_capture(payload, state_file, book_file, reset, env)
    return summary


def run_tick_capture(
    payload: dict,
    state_file: Path,
    book_file: Path,
    reset: bool = False,
    env: dict[str, str] | None = None,
) -> tuple[dict, str]:
    command = [
        sys.executable,
        str(BRIDGE),
        "tick",
        "--state-file",
        str(state_file),
        "--book-file",
        str(book_file),
    ]
    if reset:
        command.append("--reset")
    result = subprocess.run(
        command,
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        timeout=60,
        cwd=ROOT,
        env=clean_env(env),
    )
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout), result.stderr


def state_of(state_file: Path) -> dict:
    return json.loads(state_file.read_text())


def tick_payload(
    symbol: str = "CHURN",
    price: float = 0.00123,
    change: float = 12.5,
    change5m: float | None = 1.0,
    change1h: float | None = 15.0,
    token: str = TOKEN,
    buy_count: int = 7,
) -> dict:
    market_ = market(
        symbol=symbol,
        price=price,
        change=change,
        change5m=change5m,
        change1h=change1h,
        token=token,
    )
    return {
        "market": market_,
        "quotes": [market_],
        "votes": votes(buy_count),
        "engine_meta": engine_meta(),
        "interval": 5.0,
    }


# ── entry gate ────────────────────────────────────────────────────────────


def test_entry_gate_blocks_flat_token_and_allows_big_move(tmp_path):
    state = tmp_path / "state.json"
    book = tmp_path / "book.json"

    flat = tick_payload(change5m=0.1, change1h=0.2)
    first = run_tick(flat, state, book)
    assert first["opened"] is False
    assert first["last_decision"].startswith("Skipped: entry gate:")
    assert "recent move 0.20% <" in first["last_decision"]

    state_data = state_of(state)
    assert state_data["skip_counts"]["entry_gate"] == 1
    assert state_data["last_skip_reason"].startswith("entry gate:")
    assert state_data["churn_guard"]["cost_mult"] == 2.0

    # Same token, a real 1h move: the gate must open it.
    big = tick_payload(change5m=2.0, change1h=15.0)
    second = run_tick(big, state, book)
    assert second["opened"] is True
    assert second["open_positions_count"] == 1
    assert state_of(state)["skip_counts"]["entry_gate"] == 1


def test_entry_gate_threshold_follows_book_fee_config(tmp_path):
    state = tmp_path / "state.json"
    book = tmp_path / "book.json"
    mover = tick_payload(change5m=0.5, change1h=6.0)

    cheap = run_tick(mover, state, book)
    assert cheap["opened"] is True, cheap["last_decision"]

    # A fresh book with a 10% fee each way must push the threshold far above
    # a 3% one-hour move, so the same token is now blocked.
    high_state = tmp_path / "high_state.json"
    high_book = tmp_path / "high_book.json"
    expensive = run_tick(
        mover,
        high_state,
        high_book,
        env={"LYTA_PAPER_FEE_BPS": "1000"},
    )
    assert expensive["opened"] is False
    assert expensive["last_decision"].startswith("Skipped: entry gate:")
    threshold = float(re.search(r"< ([\d.]+)%", expensive["last_decision"]).group(1))
    assert threshold > 30.0
    assert state_of(high_state)["skip_counts"]["entry_gate"] == 1


def test_entry_gate_requires_a_short_term_measure():
    config = churn_guard.ChurnConfig()
    seen: list[float] = []

    def cost_fn(size: float, liquidity_usd: float) -> float:
        seen.append(size)
        return 0.0122

    guard = churn_guard.ChurnGuard(config=config, cost_fn=cost_fn)
    decision = guard.evaluate(
        {"symbol": "NODATA", "change5m": None, "change1h": None},
        "NODATA",
        size=10.0,
        liquidity_usd=500_000.0,
        now=1_800_000_000.0,
    )
    assert decision.allowed is False
    assert decision.reason.startswith("entry gate: no short-term move")


def test_round_trip_cost_scales_with_fee_config():
    base = churn_guard.round_trip_cost(0.01, 0.001, 0.001, 10.0)
    expensive = churn_guard.round_trip_cost(0.10, 0.001, 0.001, 10.0)
    assert base == pytest.approx(0.0222, abs=1e-6)
    assert expensive == pytest.approx(0.2022, abs=1e-6)
    assert expensive > 9 * base


# ── cooldowns ─────────────────────────────────────────────────────────────


def test_cooldown_blocks_reentry_after_profitable_and_losing_exits(tmp_path):
    state = tmp_path / "state.json"
    book = tmp_path / "book.json"

    opened = run_tick(tick_payload(), state, book)
    assert opened["opened"] is True

    # Take profit on the next tick with only 6 votes: the exit still happens,
    # but no new position is attempted on that tick.
    take_profit = tick_payload(price=0.0015, change=22.0, change1h=22.0, buy_count=6)
    run_tick(take_profit, state, book)
    closed = state_of(state)["closed_trades"]
    assert closed[0]["exit_reason"] == "TAKE_PROFIT"
    assert closed[0]["pnl_usd"] > 0

    reentry = tick_payload(price=0.0015, change=22.0, change1h=22.0)
    blocked = run_tick(reentry, state, book)
    assert blocked["opened"] is False
    assert blocked["last_decision"].startswith("Skipped: cooldown:")
    assert "60 min" in blocked["last_decision"]
    assert "after profit" in blocked["last_decision"]
    assert state_of(state)["skip_counts"]["cooldown"] == 1


def test_loss_exit_uses_the_longer_cooldown(tmp_path):
    state = tmp_path / "state.json"
    book = tmp_path / "book.json"

    run_tick(tick_payload(), state, book)
    stopped = tick_payload(price=0.0010, change=-18.0, change1h=-18.0, buy_count=6)
    run_tick(stopped, state, book)
    closed = state_of(state)["closed_trades"]
    assert closed[0]["exit_reason"] == "STOP"
    assert closed[0]["pnl_usd"] < 0

    blocked = run_tick(tick_payload(price=0.0010, change=-18.0, change1h=-18.0), state, book)
    assert blocked["opened"] is False
    assert blocked["last_decision"].startswith("Skipped: cooldown:")
    assert "180 min" in blocked["last_decision"]
    assert "after loss" in blocked["last_decision"]
    assert state_of(state)["skip_counts"]["cooldown"] == 1


def test_churn_cooldown_is_preferred_over_book_tick_cooldown(tmp_path):
    state = tmp_path / "state.json"
    book = tmp_path / "book.json"

    run_tick(tick_payload(), state, book)
    run_tick(tick_payload(price=0.0010, change=-18.0, change1h=-18.0, buy_count=6), state, book)
    blocked = run_tick(tick_payload(price=0.0010, change=-18.0, change1h=-18.0), state, book)
    assert blocked["opened"] is False
    assert "blocked 180 min after loss" in blocked["last_decision"]
    assert state_of(state)["skip_counts"]["cooldown"] == 1


def test_expired_churn_cooldown_falls_back_to_book_guard(tmp_path):
    state = tmp_path / "state.json"
    book = tmp_path / "book.json"

    run_tick(tick_payload(), state, book)
    run_tick(tick_payload(price=0.0010, change=-18.0, change1h=-18.0, buy_count=6), state, book)

    # Expire the wall-clock cooldown but leave the book's own 12-tick cooldown
    # active: the book guard must report its own reason, not count a churn skip.
    stored = json.loads(book.read_text())
    record = stored["counters"]["churn"]["exits"][0]
    record["exit_time"] = time.time() - 10 * 60
    record["block_until"] = time.time() - 60
    book.write_text(json.dumps(stored))

    blocked = run_tick(tick_payload(price=0.0010, change=-18.0, change1h=-18.0), state, book)
    assert blocked["opened"] is False
    assert blocked["last_decision"] == "Skipped: cooldown: token closed recently"
    assert state_of(state)["skip_counts"]["cooldown"] == 0


def test_guard_cooldowns_with_injected_clock():
    now = 1_800_000_000.0

    def guard_with(exits: list[dict]) -> churn_guard.ChurnGuard:
        return churn_guard.ChurnGuard(
            state={"exits": exits},
            cost_fn=lambda size, liquidity_usd: 0.0122,
            now=lambda: now,
        )

    def exit_record(
        token: str,
        minutes_ago: float,
        cooldown_min: int,
        loss: bool,
        reason: str = "STOP",
    ) -> dict:
        exit_time = now - minutes_ago * 60.0
        return {
            "token": token,
            "symbol": token,
            "tick": 1,
            "exit_time": exit_time,
            "block_until": exit_time + cooldown_min * 60.0,
            "exit_reason": reason,
            "pnl_usd": -0.5 if loss else 0.5,
            "gross_pnl_usd": 0.0,
            "size": 10.0,
            "cooldown_min": cooldown_min,
            "loss": loss,
            "flat_max_hold": False,
        }

    market_ = {"symbol": "TOK", "change5m": 1.0, "change1h": 15.0}
    blocked = guard_with([exit_record("TOK", 30, 60, loss=False)]).evaluate(
        market_, "TOK", size=10.0, liquidity_usd=500_000.0, now=now
    )
    assert blocked.allowed is False
    assert blocked.reason.startswith("cooldown: TOK exited 30 min ago")
    assert "60 min after profit" in blocked.reason

    stale = guard_with([exit_record("TOK", 90, 60, loss=False)]).evaluate(
        market_, "TOK", size=10.0, liquidity_usd=500_000.0, now=now
    )
    assert stale.allowed is True

    loss_recent = guard_with([exit_record("TOK", 170, 180, loss=True)]).evaluate(
        market_, "TOK", size=10.0, liquidity_usd=500_000.0, now=now
    )
    assert loss_recent.allowed is False
    assert "180 min after loss" in loss_recent.reason

    loss_stale = guard_with([exit_record("TOK", 190, 180, loss=True)]).evaluate(
        market_, "TOK", size=10.0, liquidity_usd=500_000.0, now=now
    )
    assert loss_stale.allowed is True


def test_flat_max_hold_exit_gets_the_loss_cooldown():
    config = churn_guard.ChurnConfig()
    guard = churn_guard.ChurnGuard(
        config=config,
        cost_fn=lambda size, liquidity_usd: 0.0122,
        now=lambda: 1_800_000_000.0,
    )
    trade = {
        "token": TOKEN,
        "symbol": "CHURN",
        "tick": 2,
        "size": 10.0,
        "gross_pnl_usd": 0.0,
        "pnl_usd": -0.05,
        "exit_reason": "MAX_HOLD",
    }
    record = guard.record_exit(trade, now=1_800_000_000.0, liquidity_usd=500_000.0)
    assert record["flat_max_hold"] is True
    assert record["cooldown_min"] == 180
    assert record["loss"] is True

    decision = guard.evaluate(
        {"symbol": "CHURN", "change5m": 1.0, "change1h": 15.0},
        TOKEN,
        size=10.0,
        liquidity_usd=500_000.0,
        now=1_800_000_000.0,
    )
    assert decision.allowed is False
    assert "180 min after loss" in decision.reason


def test_flat_max_hold_integration(tmp_path):
    state = tmp_path / "state.json"
    book = tmp_path / "book.json"
    env = {"LYTA_PAPER_MAX_HOLD_TICKS": "1"}

    opened = run_tick(tick_payload(), state, book, env=env)
    assert opened["opened"] is True

    # Close on the max-hold cap at a flat price with only 6 votes so the tick
    # itself does not attempt a re-entry.
    run_tick(tick_payload(buy_count=6), state, book, env=env)
    counters = json.loads(book.read_text())["counters"]
    exits = counters["churn"]["exits"]
    assert len(exits) == 1
    assert exits[0]["exit_reason"] == "MAX_HOLD"
    assert exits[0]["flat_max_hold"] is True
    assert exits[0]["cooldown_min"] == 180

    blocked = run_tick(tick_payload(), state, book, env=env)
    assert blocked["opened"] is False
    assert blocked["last_decision"].startswith("Skipped: cooldown:")
    assert "180 min after loss" in blocked["last_decision"]


# ── hourly cap ────────────────────────────────────────────────────────────


def test_hourly_cap_blocks_the_fifth_entry(tmp_path):
    state = tmp_path / "state.json"
    book = tmp_path / "book.json"

    for index, token in enumerate(OTHER_TOKENS[:4]):
        result = run_tick(
            tick_payload(symbol=f"T{index}", token=token, change1h=15.0),
            state,
            book,
        )
        assert result["opened"] is True, result["last_decision"]
    assert state_of(state)["opened_count"] == 4

    # Drop the four open positions so their slots free up, then try a fifth.
    quotes = [
        market(symbol="T0", price=0.0009, change=-20.0, change1h=-20.0, token=OTHER_TOKENS[0]),
        market(symbol="T1", price=0.0009, change=-20.0, change1h=-20.0, token=OTHER_TOKENS[1]),
        market(symbol="T2", price=0.0009, change=-20.0, change1h=-20.0, token=OTHER_TOKENS[2]),
        market(symbol="T3", price=0.0009, change=-20.0, change1h=-20.0, token=OTHER_TOKENS[3]),
        market(symbol="T4", price=0.00123, change=12.5, change1h=15.0, token=OTHER_TOKENS[4]),
    ]
    fifth = tick_payload(symbol="T4", token=OTHER_TOKENS[4], change1h=15.0)
    fifth["quotes"] = quotes
    blocked = run_tick(fifth, state, book)
    assert blocked["opened"] is False
    assert blocked["last_decision"].startswith("Skipped: hourly cap:")
    assert "4 entries in last 60 min" in blocked["last_decision"]
    assert state_of(state)["skip_counts"]["hourly_cap"] == 1
    assert state_of(state)["opened_count"] == 4


def test_hourly_cap_unit():
    now = 1_800_000_000.0
    guard = churn_guard.ChurnGuard(
        state={"entries": [now - 600.0] * 4},
        cost_fn=lambda size, liquidity_usd: 0.0122,
        now=lambda: now,
    )
    decision = guard.evaluate(
        {"symbol": "TOK", "change1h": 15.0},
        "TOK",
        size=10.0,
        liquidity_usd=500_000.0,
        now=now,
    )
    assert decision.allowed is False
    assert decision.reason == "hourly cap: 4 entries in last 60 min"


def test_hourly_cap_window_is_rolling():
    now = 1_800_000_000.0
    guard = churn_guard.ChurnGuard(
        state={"entries": [now - 3601.0, now - 3500.0, now - 3400.0, now - 3300.0]},
        cost_fn=lambda size, liquidity_usd: 0.0122,
        now=lambda: now,
    )
    decision = guard.evaluate(
        {"symbol": "TOK", "change1h": 15.0},
        "TOK",
        size=10.0,
        liquidity_usd=500_000.0,
        now=now,
    )
    assert decision.allowed is True


# ── state, logging, reset ────────────────────────────────────────────────


def test_skip_counts_and_reset_clear_them(tmp_path):
    state = tmp_path / "state.json"
    book = tmp_path / "book.json"

    flat_a = tick_payload(change5m=0.1, change1h=0.2, token=TOKEN)
    flat_b = tick_payload(change5m=0.1, change1h=0.2, token=OTHER_TOKENS[0])
    run_tick(flat_a, state, book)
    run_tick(flat_b, state, book)
    state_data = state_of(state)
    assert state_data["skip_counts"]["entry_gate"] == 2
    assert state_data["last_skip_reason"].startswith("entry gate:")

    # A fresh book restarts the counters and histories.
    reset = run_tick(
        tick_payload(change5m=2.0, change1h=15.0, token=OTHER_TOKENS[1]),
        state,
        book,
        reset=True,
    )
    assert reset["opened"] is True
    assert reset["tick"] == 1
    reset_state = state_of(state)
    assert reset_state["skip_counts"] == {
        "entry_gate": 0,
        "cooldown": 0,
        "hourly_cap": 0,
    }
    assert reset_state["last_skip_reason"] == ""
    entries = json.loads(book.read_text())["counters"]["churn"]["entries"]
    assert len(entries) == 1
    assert abs(entries[0] - time.time()) < 5


def test_skip_is_printed_to_stderr_and_persisted(tmp_path):
    state = tmp_path / "state.json"
    book = tmp_path / "book.json"
    summary, stderr = run_tick_capture(
        tick_payload(change5m=0.1, change1h=0.2), state, book
    )
    assert summary["last_decision"].startswith("Skipped: entry gate:")
    assert "tick 1: skipped CHURN (entry gate:" in stderr
    stored = json.loads(book.read_text())
    assert stored["counters"]["churn"]["skip_counts"]["entry_gate"] == 1
    assert stored["counters"]["churn"]["last_skip_reason"].startswith("entry gate:")
    assert any("skipped CHURN" in alert for alert in stored["counters"]["alerts"])
    # The guard keeps a per-token price history that survives in the counters.
    assert TOKEN in stored["counters"]["churn"]["price_history"]


def test_disabled_guard_opens_flat_tokens(tmp_path):
    state = tmp_path / "state.json"
    book = tmp_path / "book.json"
    result = run_tick(
        tick_payload(change5m=0.1, change1h=0.2),
        state,
        book,
        env={"LYTA_CHURN_ENABLED": "0"},
    )
    assert result["opened"] is True
    state_data = state_of(state)
    assert state_data["churn_guard"]["enabled"] is False
    assert state_data["skip_counts"]["entry_gate"] == 0


def test_entry_gate_uses_observed_price_range_without_change_fields(tmp_path):
    state = tmp_path / "state.json"
    book = tmp_path / "book.json"

    first = tick_payload(change5m=None, change1h=None)
    blocked = run_tick(first, state, book)
    assert blocked["opened"] is False
    assert "no short-term move" in blocked["last_decision"]

    # Two samples later the observed range (about 5.7%) clears the cost
    # threshold even though change5m/change1h are still missing.
    second = tick_payload(price=0.00130, change5m=None, change1h=None)
    allowed = run_tick(second, state, book)
    assert allowed["opened"] is True, allowed["last_decision"]


def test_invalid_env_values_fall_back_to_defaults(tmp_path):
    state = tmp_path / "state.json"
    book = tmp_path / "book.json"
    result = run_tick(
        tick_payload(),
        state,
        book,
        env={
            "LYTA_CHURN_COST_MULT": "not-a-number",
            "LYTA_CHURN_COOLDOWN_MIN": "0",
            "LYTA_CHURN_LOOKBACK_MIN": "-5",
            "LYTA_CHURN_MAX_ENTRIES_PER_HOUR": "many",
        },
    )
    assert result["opened"] is True
    assert state_of(state)["churn_guard"] == {
        "enabled": True,
        "cost_mult": 2.0,
        "lookback_min": 60,
        "cooldown_min": 60,
        "loss_cooldown_min": 180,
        "max_entries_per_hour": 4,
    }


def test_max_entries_env_is_honoured(tmp_path):
    state = tmp_path / "state.json"
    book = tmp_path / "book.json"
    env = {"LYTA_CHURN_MAX_ENTRIES_PER_HOUR": "2"}

    first = run_tick(
        tick_payload(symbol="A", token=OTHER_TOKENS[0], change1h=15.0),
        state,
        book,
        env=env,
    )
    second = run_tick(
        tick_payload(symbol="B", token=OTHER_TOKENS[1], change1h=15.0),
        state,
        book,
        env=env,
    )
    assert first["opened"] is True and second["opened"] is True

    third = run_tick(
        tick_payload(symbol="C", token=OTHER_TOKENS[2], change1h=15.0),
        state,
        book,
        env=env,
    )
    assert third["opened"] is False
    assert third["last_decision"].startswith("Skipped: hourly cap: 2 entries in last 60 min")