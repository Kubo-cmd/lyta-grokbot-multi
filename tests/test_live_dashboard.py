"""Regression tests for the paper runner defaults and the live web dashboard."""

import http.client
import importlib.util
import json
import socket
import sys
import threading
import time
from pathlib import Path

import pytest

import web_dashboard

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def dashboard(tmp_path, monkeypatch):
    """Run the real dashboard server in attach mode on a random port."""
    monkeypatch.chdir(tmp_path)
    desk = web_dashboard.TradingDeskServer(port=0, attach=True, open_browser=False)
    thread = threading.Thread(target=desk.start, daemon=True)
    thread.start()
    deadline = time.time() + 5
    while not hasattr(desk, "_server") and time.time() < deadline:
        time.sleep(0.02)
    assert hasattr(desk, "_server")
    yield desk, tmp_path
    desk._server.shutdown()
    thread.join(timeout=5)
    desk._server.server_close()


def get(desk, path):
    conn = http.client.HTTPConnection("127.0.0.1", desk._server.server_address[1], timeout=3)
    try:
        conn.request("GET", path)
        response = conn.getresponse()
        return response.status, dict(response.getheaders()), response.read()
    finally:
        conn.close()


def test_dashboard_serves_complete_page_with_idle_browser_connection(dashboard):
    desk, tmp_path = dashboard
    state = {"capital": 101.0, "ticks": 1, "trade_count": 1, "data_source": "synthetic"}
    (tmp_path / "trading_desk_state.json").write_text(json.dumps(state))
    idle = socket.create_connection(("127.0.0.1", desk._server.server_address[1]), timeout=3)
    try:
        time.sleep(0.1)
        status, headers, body = get(desk, "/")
        assert status == 200
        assert body == web_dashboard.DASHBOARD_HTML.encode("utf-8")
        assert int(headers["Content-Length"]) == len(body)
        assert headers["Cache-Control"] == "no-store"
        status, _, body = get(desk, "/api/state")
        assert status == 200
        served = json.loads(body)
        assert {key: served[key] for key in state} == state
        assert served["dashboard_view"]["capital"] == state["capital"]
        assert not hasattr(desk, "_proc")
    finally:
        idle.close()


def test_dashboard_keeps_last_complete_state(dashboard):
    desk, tmp_path = dashboard
    path = tmp_path / "trading_desk_state.json"
    path.write_text(json.dumps({"capital": 100.0, "ticks": 2}))
    assert desk.get_state()["ticks"] == 2
    path.write_text('{"capital":')
    assert desk.get_state()["ticks"] == 2


def test_attached_dashboard_still_enforces_guard(tmp_path, monkeypatch):
    policy = tmp_path / "policy.json"
    policy.write_text(
        json.dumps(
            {
                "policy_version": 1,
                "rules": [{"id": "block_all", "tools": ["subprocess"], "pattern": ".*"}],
            }
        )
    )
    monkeypatch.setenv("LYTA_GUARD_POLICY", str(policy))
    desk = web_dashboard.TradingDeskServer(port=0, attach=True, open_browser=False)
    with pytest.raises(SystemExit):
        desk.start()
    assert not hasattr(desk, "_server")


@pytest.fixture
def runner():
    spec = importlib.util.spec_from_file_location("lyta_test_paper_run", ROOT / "paper_run.py")
    module = importlib.util.module_from_spec(spec)
    saved = {name: sys.modules.get(name) for name in ("trading_desk", "pumpfun_desk_simulator")}
    spec.loader.exec_module(module)
    yield module
    for name, previous in saved.items():
        if previous is None:
            sys.modules.pop(name, None)
        else:
            sys.modules[name] = previous


PAIR = {
    "chainId": "solana",
    "dexId": "pumpswap",
    "pairAddress": "Pair111",
    "baseToken": {"symbol": "MEME", "address": "Token111"},
    "priceUsd": "0.001",
    "liquidity": {"usd": 200000},
    "volume": {"h24": 400000},
    "priceChange": {"h1": 2, "h24": 8},
    "txns": {"h1": {"buys": 80, "sells": 20}},
}


def test_default_capital_allows_shared_engine_trades(runner, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(runner, "TELEGRAM_CONFIGURED", False)
    monkeypatch.setattr(runner, "run_bot", lambda name, signal: "buy")
    monkeypatch.setattr(runner, "REPO_ROOT", str(tmp_path))

    # Keep the shared engine available while writing the final record to tmp_path.
    (tmp_path / "lyta-grok-desk").mkdir()
    (tmp_path / "lyta-grok-desk" / "paper_run_core.py").write_text(
        (ROOT / "lyta-grok-desk" / "paper_run_core.py").read_text()
    )

    def stop(_):
        raise KeyboardInterrupt

    monkeypatch.setattr(runner.time, "sleep", stop)
    assert runner.PAPER_CAPITAL == 100.0
    assert runner.run_session(minutes=1, interval=0) == 0
    state = json.loads((tmp_path / "trading_desk_state.json").read_text())
    assert state["starting_capital"] == 100.0
    assert state["paper_only"] is True
    # Synthetic data never opens a position, so capital stays at the start.
    assert state["trade_count"] == 0
    assert state["opened_count"] == 0
    assert state["capital"] == 100.0
    assert state["net_pnl"] == 0
    assert state["trading_paused"] is True
    assert state["data_source"] == "synthetic"
    assert state["session_running"] is False


def test_dex_feed_reads_live_pairs_and_labels_fallback(runner, monkeypatch):
    def fake_get(path):
        if path.startswith("/token-"):
            return [{"chainId": "solana", "tokenAddress": "Token111"}]
        return [PAIR]

    monkeypatch.setattr(runner, "_dex_get", fake_get)
    feed = runner.DexMarketFeed()
    market = feed.next_market()
    assert market["symbol"] == "MEME"
    assert market["price"] == 0.001
    assert market["data_source"] == "dexscreener"

    def fail(path):
        raise OSError("offline")

    monkeypatch.setattr(runner, "_dex_get", fail)
    fallback = runner.DexMarketFeed().next_market()
    assert fallback["data_source"] == "synthetic"
    assert "offline" in fallback["data_fallback_reason"]
