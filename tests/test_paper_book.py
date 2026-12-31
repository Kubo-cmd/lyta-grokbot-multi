"""Paper runner accounting: PnL comes from later observed prices."""

import importlib.util
import json
import sys
from pathlib import Path

import pytest

import paper_book

ROOT = Path(__file__).resolve().parents[1]


def cfg(**kw):
    base = {"slippage_base": 0.0, "slippage_impact": 0.0, "flat_fee_usd": 0.0, "fee_bps": 0.0}
    base.update(kw)
    return paper_book.BookConfig(**base)


def open_one(book, price=1.0, token="T1", tick=1):
    return book.open(
        token=token,
        symbol=token,
        price=price,
        liquidity_usd=1_000_000,
        tick=tick,
        time_str="00:00:00",
    )


def test_defaults_match_memecoin_lane():
    lane = json.loads((ROOT / "lanes/memecoins/lane.json").read_text())
    c = paper_book.BookConfig()
    assert c.fee_bps == lane["fees"]["entry_bps"] == lane["fees"]["exit_bps"] == 100
    assert c.stop_pct == lane["risk"]["stop_pct"]
    assert c.take_profit_pct == lane["risk"]["take_profit_pct"]
    assert c.trailing_pct == lane["risk"]["trailing_pct"]
    assert c.max_hold_ticks == lane["risk"]["max_hold_ticks"] == 160
    assert c.start_cash == 100.0


def test_pnl_waits_for_a_later_price_and_scales_with_size():
    book = paper_book.PaperBook(cfg())
    pos = open_one(book, price=2.0)
    assert pos is not None
    assert book.equity == pytest.approx(100.0)
    assert book.cash == pytest.approx(90.0)
    assert pos.size_usd == pytest.approx(10.0)
    book.mark({"T1": {"price": 2.0}}, 2)
    assert book.equity == pytest.approx(100.0)
    # Later price up 10%: gain is 10% of the 10 dollar position, not of 100.
    book.mark({"T1": {"price": 2.2}}, 3)
    assert book.equity == pytest.approx(101.0)
    assert book.unrealized_pnl == pytest.approx(1.0)


def test_mark_ignores_unknown_tokens_and_bad_prices():
    book = paper_book.PaperBook(cfg())
    pos = open_one(book, price=1.0)
    book.mark({"OTHER": {"price": 5.0}, "T1": {"price": 0}}, 2)
    assert pos.last_price == 1.0


def test_fees_apply_on_both_legs():
    book = paper_book.PaperBook(cfg(fee_bps=100.0, flat_fee_usd=0.001))
    pos = open_one(book, price=1.0)
    assert pos.entry_fee == pytest.approx(0.101)
    trade = book.close(pos.id, 2, "00:00:05", "TEST")
    assert trade["pnl_usd"] == pytest.approx(-0.202, abs=1e-4)
    assert book.equity == pytest.approx(100.0 + trade["pnl_usd"], abs=1e-3)


def test_slippage_grows_when_liquidity_falls():
    book = paper_book.PaperBook(paper_book.BookConfig())
    deep = book.slippage(10.0, 1_000_000)
    thin = book.slippage(10.0, 20_000)
    assert thin > deep
    assert book.slippage(10.0, 1.0) <= book.cfg.slippage_max


def test_realized_pnl_uses_exit_price_and_size():
    book = paper_book.PaperBook(cfg())
    pos = open_one(book, price=1.0)
    book.mark({"T1": {"price": 0.95}}, 2)
    trade = book.close(pos.id, 2, "t", "STOP")
    assert trade["pnl_usd"] == pytest.approx(-0.5)
    assert trade["entry_price"] == 1.0
    assert trade["exit_price"] == 0.95
    assert book.realized_pnl == pytest.approx(-0.5)
    assert book.cash == pytest.approx(99.5)
    assert book.equity == pytest.approx(99.5)


def _exit_after(prices, **kw):
    book = paper_book.PaperBook(cfg(**kw))
    open_one(book, price=1.0, tick=1)
    for i, price in enumerate(prices, start=2):
        book.mark({"T1": {"price": price}}, i)
        closed = book.check_exits(i, "t")
        if closed:
            return closed[0]["exit_reason"]
    return None


def test_stop_loss_fires():
    assert _exit_after([0.95, 0.89]) == "STOP"


def test_take_profit_fires():
    assert _exit_after([1.1, 1.21]) == "TAKE_PROFIT"


def test_trailing_stop_fires():
    assert _exit_after([1.05, 1.10, 1.07]) == "TRAILING"


def test_max_hold_fires_at_160_ticks():
    book = paper_book.PaperBook(cfg())
    open_one(book, price=1.0, tick=1)
    assert book.check_exits(160, "t") == []
    closed = book.check_exits(161, "t")
    assert closed and closed[0]["exit_reason"] == "MAX_HOLD"


def test_synthetic_data_blocks_entries():
    book = paper_book.PaperBook(cfg())
    assert book.entry_block_reason("T1", 1, real_data=False)
    assert book.entry_block_reason("T1", 1, real_data=True) is None


def test_per_token_cap_position_cap_and_cooldown():
    book = paper_book.PaperBook(cfg())
    pos = open_one(book, token="T1")
    assert "per-token" in book.entry_block_reason("T1", 2, True)
    for tok in ("T2", "T3", "T4"):
        open_one(book, token=tok)
    assert len(book.positions) == 4
    assert "cap" in book.entry_block_reason("T5", 2, True)
    book.close(pos.id, 3, "t", "STOP")
    assert "cooldown" in book.entry_block_reason("T1", 4, True)
    assert book.entry_block_reason("T1", 3 + book.cfg.cooldown_ticks, True) is None


def test_stats_win_rate_and_drawdown():
    book = paper_book.PaperBook(cfg())
    a = open_one(book, token="A")
    book.mark({"A": {"price": 1.10}}, 2)
    book.close(a.id, 2, "t", "TAKE_PROFIT")
    book.record_equity(2, "t")
    b = open_one(book, token="B", tick=3)
    book.mark({"B": {"price": 0.90}}, 4)
    book.close(b.id, 4, "t", "STOP")
    book.record_equity(4, "t")
    st = book.stats()
    assert st["win_rate"] == 50.0
    assert st["expectancy"] == pytest.approx(0.0, abs=0.01)
    assert st["max_drawdown_pct"] > 0


@pytest.fixture
def runner():
    spec = importlib.util.spec_from_file_location("lyta_book_paper_run", ROOT / "paper_run.py")
    module = importlib.util.module_from_spec(spec)
    saved = {name: sys.modules.get(name) for name in ("trading_desk", "pumpfun_desk_simulator")}
    spec.loader.exec_module(module)
    yield module
    for name, previous in saved.items():
        if previous is None:
            sys.modules.pop(name, None)
        else:
            sys.modules[name] = previous


def test_runner_consensus_is_seven(runner):
    assert runner.CONSENSUS_MIN == 7


def _pair(price):
    return {
        "chainId": "solana",
        "dexId": "pumpswap",
        "pairAddress": "Pair111",
        "baseToken": {"symbol": "MEME", "address": "Token111"},
        "priceUsd": str(price),
        "liquidity": {"usd": 200000},
        "volume": {"h24": 400000},
        "priceChange": {"h1": 2, "h24": 8},
        "txns": {"h1": {"buys": 80, "sells": 20}},
    }


def _run_live(runner, tmp_path, monkeypatch, prices, votes):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(runner, "TELEGRAM_CONFIGURED", False)
    monkeypatch.setattr(runner, "run_bot", lambda name, signal: votes(name))
    monkeypatch.setattr(runner, "REPO_ROOT", str(tmp_path))
    (tmp_path / "lyta-grok-desk").mkdir()
    (tmp_path / "lyta-grok-desk" / "paper_run_core.py").write_text(
        (ROOT / "lyta-grok-desk" / "paper_run_core.py").read_text()
    )
    seq = list(prices)
    state = {"i": 0}

    def fake_get(path):
        if path.startswith("/token-"):
            return [{"chainId": "solana", "tokenAddress": "Token111"}]
        if path.startswith("/latest/dex/search"):
            return {"pairs": []}
        price = seq[min(state["i"], len(seq) - 1)]
        return [_pair(price)]

    monkeypatch.setattr(runner, "_dex_get", fake_get)
    ticks = {"n": 0}

    def step(_):
        ticks["n"] += 1
        state["i"] += 1
        if ticks["n"] >= len(seq):
            raise KeyboardInterrupt

    monkeypatch.setattr(runner.time, "sleep", step)
    # Advance the clock 6s per read so the feed refetches prices every tick.
    clock = {"t": 1_000_000.0}

    def fake_time():
        clock["t"] += 6.0
        return clock["t"]

    monkeypatch.setattr(runner.time, "time", fake_time)
    runner.run_session(minutes=10, interval=0, live_data=True)
    return json.loads((tmp_path / "trading_desk_state.json").read_text())


def test_runner_holds_and_marks_to_later_price(runner, tmp_path, monkeypatch):
    state = _run_live(runner, tmp_path, monkeypatch, [1.0, 1.0, 1.05, 1.05], lambda name: "buy")
    assert state["data_source"] == "dexscreener"
    assert state["opened_count"] >= 1
    assert state["consensus_min"] == 7
    assert len(state["equity_series"]) == state["ticks"]
    assert state["open_positions"], state["last_decision"]
    pos = state["open_positions"][0]
    assert pos["entry_price"] == pytest.approx(1.0)
    assert pos["current_price"] == pytest.approx(1.05)
    assert pos["unrealized_pnl"] > 0
    # 5% on a 10% position, minus costs, is well under 1 dollar.
    assert 0 < state["equity"] - 100.0 < 0.6
    for key in ("cash", "realized_pnl", "closed_trades", "win_rate", "expectancy", "max_drawdown"):
        assert key in state


def test_runner_six_buy_votes_do_not_open(runner, tmp_path, monkeypatch):
    names = runner.BOT_NAMES[:6]
    state = _run_live(
        runner,
        tmp_path,
        monkeypatch,
        [1.0, 1.0, 1.0],
        lambda name: "buy" if name in names else "pass",
    )
    assert state["opened_count"] == 0
    assert state["equity"] == 100.0


def test_runner_closes_on_take_profit_from_later_price(runner, tmp_path, monkeypatch):
    state = _run_live(runner, tmp_path, monkeypatch, [1.0, 1.0, 1.25, 1.25], lambda name: "buy")
    assert state["closed_trades"], state["last_decision"]
    trade = state["closed_trades"][0]
    assert trade["exit_reason"] == "TAKE_PROFIT"
    assert trade["exit_price"] > trade["entry_price"]
    assert trade["pnl_usd"] > 0
