"""Tests for the OpenBot <-> paper desk bridge (paper only, no wallets)."""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
BRIDGE = ROOT / "scripts" / "openbot_desk_bridge.py"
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
TOKEN = "TestToken1111111111111111111111111111111111"


def market(
    price: float = 0.00123,
    change: float = 12.5,
    change1h: float = 15.0,
) -> dict:
    """A DexScreener-shaped Solana market (the shape paper_run feeds).

    change1h is the short-term move the churn entry gate needs; it is
    additive to the existing fields and defaults to a qualifying move.
    """
    return {
        "symbol": "TESTMEME",
        "token_address": TOKEN,
        "pair_address": "pair",
        "dex": "pumpswap",
        "score": 90,
        "rug_risk": 0.1,
        "liquidity": 1.0,
        "volume": 1.0,
        "dex_liquidity_usd": 500_000,
        "dex_volume_usd": 900_000,
        "change24h": change,
        "change1h": change1h,
        "price": price,
        "volatility": 0.0,
        "trend": "up" if change > 0 else "down",
        "trend_strength": 0.5,
        "trend_age": 0,
        "data_source": "dexscreener",
    }


def votes(buy_count: int) -> dict[str, str]:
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


def run_tick(
    payload: dict,
    state_file: Path,
    book_file: Path,
    reset: bool = False,
    env: dict[str, str] | None = None,
) -> dict:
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
    environment = os.environ.copy()
    # The veto needs network data; existing bridge tests exercise the book and
    # churn logic only, so they disable it rather than touch the network.
    environment["LYTA_RISK_ENABLED"] = "0"
    if env:
        environment.update(env)
    result = subprocess.run(
        command,
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        timeout=60,
        cwd=ROOT,
        env=environment,
    )
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)


def test_book_persists_across_ticks_and_mark_to_market(tmp_path):
    state = tmp_path / "trading_desk_state.json"
    book = tmp_path / "openbot_book_state.json"

    first = run_tick(
        {
            "market": market(0.00123),
            "quotes": [market(0.00123)],
            "votes": votes(7),
            "engine_meta": engine_meta(),
            "interval": 5.0,
        },
        state,
        book,
    )
    assert first["opened"] is True
    assert first["open_positions_count"] == 1
    assert first["equity"] == pytest.approx(99.7778, abs=0.01)

    stored_book = json.loads(book.read_text())
    assert stored_book["book"]["positions"], "position must persist in the book file"
    assert stored_book["counters"]["tick"] == 1
    assert stored_book["counters"]["opened_count"] == 1

    # A later observed price marks the open position; fewer buys must not
    # open a second one (per-token cap / consensus gate).
    up = market(0.00135)
    second = run_tick(
        {
            "market": up,
            "quotes": [up],
            "votes": votes(7),
            "engine_meta": engine_meta(),
        },
        state,
        book,
    )
    assert second["opened"] is False
    assert second["open_positions_count"] == 1
    assert second["equity"] > first["equity"]
    state_data = json.loads(state.read_text())
    assert state_data["open_positions"][0]["current_price"] == pytest.approx(0.00135)
    assert state_data["ticks"] == 2
    assert state_data["equity"] == pytest.approx(second["equity"], abs=1e-6)


def test_exit_executes_on_later_observed_price(tmp_path):
    state = tmp_path / "trading_desk_state.json"
    book = tmp_path / "openbot_book_state.json"

    run_tick(
        {
            "market": market(0.00123),
            "quotes": [market(0.00123)],
            "votes": votes(7),
            "engine_meta": engine_meta(),
        },
        state,
        book,
    )
    dropped = market(0.0011, change=-18.0, change1h=-18.0)
    third = run_tick(
        {
            "market": dropped,
            "quotes": [dropped],
            "votes": votes(7),
            "engine_meta": engine_meta(),
        },
        state,
        book,
    )
    assert third["closed"] == 1
    assert third["open_positions_count"] == 0
    state_data = json.loads(state.read_text())
    assert state_data["closed_trades"][0]["exit_reason"] == "STOP"
    assert state_data["closed_trades"][0]["exit_price"] == pytest.approx(0.0011)
    assert state_data["closed_trades"][0]["entry_price"] == pytest.approx(0.00123)
    assert json.loads(book.read_text())["counters"]["tick"] == 2


def test_seven_of_twelve_consensus_gate(tmp_path):
    state = tmp_path / "six_state.json"
    book = tmp_path / "six_book.json"
    six = run_tick(
        {
            "market": market(),
            "quotes": [market()],
            "votes": votes(6),
            "engine_meta": engine_meta(),
        },
        state,
        book,
    )
    assert six["buy_votes"] == 6
    assert six["opened"] is False
    assert six["open_positions_count"] == 0
    assert six["equity"] == pytest.approx(100.00, abs=1e-6)
    assert "consensus" in six["last_decision"].lower()

    state7 = tmp_path / "seven_state.json"
    book7 = tmp_path / "seven_book.json"
    seven = run_tick(
        {
            "market": market(),
            "quotes": [market()],
            "votes": votes(7),
            "engine_meta": engine_meta(),
        },
        state7,
        book7,
    )
    assert seven["buy_votes"] == 7
    assert seven["opened"] is True
    assert seven["open_positions_count"] == 1
    assert json.loads(state7.read_text())["open_positions"]


def test_state_records_openbot_engine_and_paper_only(tmp_path):
    state = tmp_path / "trading_desk_state.json"
    book = tmp_path / "book.json"
    summary = run_tick(
        {
            "market": market(),
            "quotes": [market()],
            "votes": votes(7),
            "engine_meta": engine_meta(pid=987654),
            "interval": 2.5,
        },
        state,
        book,
    )
    data = json.loads(state.read_text())
    assert data["engine"] == "openbot"
    assert data["openbot_version"] == "0.6.1"
    assert data["openbot_pid"] == 987654
    assert data["openbot_url"] == "http://127.0.0.1:4132"
    assert data["grok_router_enabled"] is False
    assert data["grok_router_url"] == ""
    assert data["paper_only"] is True
    assert data["data_source"] == "dexscreener"
    assert data["ticks"] == 1
    assert data["positions"] == 1
    assert data["opened_count"] == 1
    assert data["consensus_min"] == 7
    assert data["session_status"] == "PAPER-ONLY"
    assert summary["engine"] == "openbot"


def test_reset_starts_a_fresh_book(tmp_path):
    state = tmp_path / "trading_desk_state.json"
    book = tmp_path / "book.json"
    run_tick(
        {
            "market": market(0.00123),
            "quotes": [market(0.00123)],
            "votes": votes(7),
            "engine_meta": engine_meta(),
        },
        state,
        book,
    )
    reset = run_tick(
        {
            "market": market(0.00123),
            "quotes": [market(0.00123)],
            "votes": votes(6),
            "engine_meta": engine_meta(),
        },
        state,
        book,
        reset=True,
    )
    assert reset["tick"] == 1
    assert reset["opened"] is False
    assert reset["equity"] == pytest.approx(100.00, abs=1e-6)
    assert json.loads(state.read_text())["ticks"] == 1
    assert json.loads(book.read_text())["counters"]["tick"] == 1


def test_fetch_market_offline_falls_back_to_synthetic(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location("openbot_desk_bridge", BRIDGE)
    assert spec and spec.loader
    bridge = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(bridge)

    def unreachable(_path: str) -> list:
        raise OSError("connection refused")

    monkeypatch.setattr(bridge.paper_run, "_dex_get", unreachable)
    payload = bridge.fetch_market(str(tmp_path / "cache.json"), False)

    assert payload["data_source"] == "synthetic"
    assert payload["market"]["data_source"] == "synthetic"
    assert len(payload["quotes"]) == 1
    assert "failed" not in json.dumps(payload).lower()


def test_tick_history_records_replay_fields_and_agent_votes(tmp_path):
    state = tmp_path / "trading_desk_state.json"
    book = tmp_path / "book.json"

    payload_market = dict(market(0.00123, change=12.5, change1h=15.0))
    payload_market.update(
        {
            "change6h": 7.5,
            "buys_m5": 420,
            "sells_m5": 180,
            "buys_h1": 900,
            "sells_h1": 300,
            "buys_h6": 1200,
            "sells_h6": 500,
            "volume_h1_usd": 250_000,
            "pair_created_at": 1_700_000_000_000,
            "price": 0.00123,
            "dex_liquidity_usd": 500_000,
            "dex_volume_usd": 900_000,
        }
    )
    raw_votes = votes(7)

    for _ in range(12):
        run_tick(
            {
                "market": payload_market,
                "quotes": [payload_market],
                "votes": raw_votes,
                "engine_meta": engine_meta(),
            },
            state,
            book,
        )

    stored = json.loads(book.read_text())
    history = stored["counters"]["tick_history"]
    assert len(history) == 12
    last = history[-1]
    assert last["token"] == TOKEN
    assert last["price"] == pytest.approx(0.00123)
    assert last["dex_liquidity_usd"] == pytest.approx(500_000)
    assert last["dex_volume_usd"] == pytest.approx(900_000)
    assert last["change5m"] is None  # not supplied by the helper market
    assert last["change1h"] == pytest.approx(15.0)
    assert last["change6h"] == pytest.approx(7.5)
    assert last["buys_m5"] == 420
    assert last["sells_m5"] == 180
    assert last["buys_h1"] == 900
    assert last["sells_h1"] == 300
    assert last["pair_created_at"] == 1_700_000_000_000
    assert last["agent_votes"] == raw_votes

    # The dashboard state still shows only the last 10 entries.
    state_data = json.loads(state.read_text())
    assert len(state_data["tick_history"]) == 10
    assert state_data["tick_history"][-1]["agent_votes"] == raw_votes


def test_history_limit_env_defaults_and_falls_back(monkeypatch):
    spec = importlib.util.spec_from_file_location("openbot_desk_bridge_history", BRIDGE)
    assert spec and spec.loader
    bridge = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(bridge)

    monkeypatch.delenv("LYTA_TICK_HISTORY_LIMIT", raising=False)
    assert bridge.history_limit() == 5000

    monkeypatch.setenv("LYTA_TICK_HISTORY_LIMIT", "50")
    assert bridge.history_limit() == 50

    monkeypatch.setenv("LYTA_TICK_HISTORY_LIMIT", "0")
    assert bridge.history_limit() == 5000

    monkeypatch.setenv("LYTA_TICK_HISTORY_LIMIT", "not-a-number")
    assert bridge.history_limit() == 5000
