"""Regression tests for the multi-bot Grok desk.

The invariant that matters: all 12 bots vote on ONE token per tick and every
buy executes on that same token. An earlier build sampled a fresh survivor per
bot at execution time, so a 7/12 "consensus" could open positions in coins no
bot had voted on. These tests pin that binding down, plus the paper-capital
floor that was silently disabling small-sizing bots.

Run: python3 -m pytest tests/test_grokbot_multi.py -q
"""

import json
import pathlib
import sys

import pytest

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

import grokbot_multi as gbm  # noqa: E402

STRONG = {
    "symbol": "STRONG",
    "analyst_score": 0.90,
    "is_pump": True,
    "price_change_m5": 12.0,
    "buys_m5": 18,
    "liquidity": 2400.0,
    "rug_risk": 0.10,
    "volume_5m": 1600.0,
    "price": 0.000123,
}


def _bots():
    specs = [
        ("SCOUT", "scout", 0.85),
        ("FILTER", "filter", 0.75),
        ("ANALYST", "analyst", 0.80),
        ("DEV_WATCH", "pump", 0.70),
        ("CONVICTION", "conviction", 0.75),
        ("MOMENTUM", "momentum", 0.70),
        ("SCALPER", "scalper", 0.65),
        ("CONTRARIAN", "contrarian", 0.70),
        ("TREND", "trend", 0.75),
        ("RESEARCHER", "researcher", 0.80),
        ("PORTFOLIO", "portfolio", 0.85),
        ("EXECUTOR", "executor", 0.80),
    ]
    return [gbm.GrokBot(name, bias, conviction=c) for name, bias, c in specs]


class TestVoteBinding:
    def test_every_bot_receives_the_same_survivor(self):
        pair = dict(STRONG)
        seen = []
        bots = _bots()
        for bot in bots:
            orig = bot.decide
            bot.decide = lambda survivor, _orig=orig: (
                seen.append(survivor),
                _orig(survivor),
            )[1]

        votes = gbm.build_votes(bots, pair)

        assert len(seen) == len(bots)
        assert all(survivor is pair for survivor in seen)
        assert set(votes) == {bot.name for bot in bots}

    def test_execute_buys_only_buy_voters_and_only_the_voted_pair(self, monkeypatch):
        pair = dict(STRONG)
        bought = []
        monkeypatch.setattr(
            gbm,
            "paper_buy",
            lambda state, survivor, name, voters=(): (bought.append(survivor), True)[1],
        )
        state = gbm.DeskState(equity=100.0)
        bots = _bots()
        votes = gbm.build_votes(bots, pair)

        acted = gbm.execute_buys(state, pair, bots, votes)

        assert acted
        # One committee position for the whole vote, not one per buyer.
        assert len(bought) == 1
        assert bought == [pair]
        assert all(survivor is pair for survivor in bought)
        buy_votes = {b.name for b in bots if votes[b.name].kind == "buy"}
        assert set(acted) <= buy_votes

    def test_execute_buys_opens_one_committee_position_for_seven_buyers(self, monkeypatch):
        """7/12 buy votes open one shared position and record all 7 voters."""
        pair = dict(STRONG)
        opened = {}

        def fake_buy(state, survivor, name, voters=()):
            opened[name] = tuple(voters)
            state.open_positions[f"{survivor['symbol']}_{name}"] = object()
            return True

        monkeypatch.setattr(gbm, "paper_buy", fake_buy)
        state = gbm.DeskState(equity=100.0)
        bots = _bots()
        votes = {b.name: gbm.Signal(name=b.name, kind="buy", score=1.0) for b in bots[:7]}
        votes.update({b.name: gbm.Signal(name=b.name, kind="pass", score=0.0) for b in bots[7:]})

        acted = gbm.execute_buys(state, pair, bots, votes)

        assert acted == ["SCOUT"]  # highest conviction among the 7 buyers
        assert list(opened) == ["SCOUT"]
        assert len(opened["SCOUT"]) == 7


class TestPaperCapital:
    def test_every_bot_can_enter_at_micro_capital(self):
        """The old absolute $5 floor blocked small-sizing bots at pilot capital."""
        for name in gbm.BOT_PROFILES:
            state = gbm.DeskState(equity=gbm.START_EQUITY)
            assert gbm.paper_buy(state, dict(STRONG), name), name
            position = next(iter(state.open_positions.values()))
            assert gbm.MIN_PAPER_NOTIONAL <= position.size <= gbm.MAX_COMMITTEE_NOTIONAL, name

    def test_committee_position_capped_at_micro_lot_even_at_large_capital(self):
        """The $0.85 cap must win over an 8% profile size on a bigger desk."""
        state = gbm.DeskState(equity=100.0)
        assert gbm.paper_buy(state, dict(STRONG), "SCOUT")
        position = next(iter(state.open_positions.values()))
        assert position.size <= gbm.MAX_COMMITTEE_NOTIONAL
        assert position.size >= gbm.MIN_PAPER_NOTIONAL

    def test_paper_buy_uses_shared_position_cap(self, monkeypatch):
        """The per-bot cap must come from the core constant, not a duplicate 4."""
        state = gbm.DeskState(equity=gbm.START_EQUITY)
        assert gbm.paper_buy(state, dict(STRONG), "SCOUT")
        monkeypatch.setattr(gbm, "PAPER_MAX_POSITIONS", 1)
        assert not gbm.paper_buy(state, dict(STRONG, symbol="TWO"), "FILTER")


class TestEquityReporting:
    def test_equity_at_cost_includes_open_position(self):
        """Cash alone drops on entry; total equity must include open cost."""
        state = gbm.DeskState(equity=90.0)
        state.open_positions["X"] = gbm.Position(
            symbol="X",
            entry_price=0.001,
            size=10.0,
            high_water=0.001,
            entry_time="2026-01-01T00:00:00Z",
            analyst_score=0.9,
            liquidity_usd=1000.0,
            volume_5m=100.0,
            bot="SCOUT",
        )
        assert gbm.open_position_cost(state) == 10.0
        assert gbm.equity_at_cost(state) == 100.0

    def test_export_reports_cash_and_open_cost_separately(self, tmp_path, monkeypatch):
        """The JSON must not conflate cash balance with total equity."""
        monkeypatch.chdir(tmp_path)

        class _Bot:
            name = "SCOUT"
            bias = "scout"
            conviction = 0.85

        state = gbm.DeskState(equity=90.0)
        state.open_positions["X"] = gbm.Position(
            symbol="X",
            entry_price=0.001,
            size=10.0,
            high_water=0.001,
            entry_time="2026-01-01T00:00:00Z",
            analyst_score=0.9,
            liquidity_usd=1000.0,
            volume_5m=100.0,
            bot="SCOUT",
        )
        gbm.export_grok_signals(state, [_Bot()])

        data = json.loads((tmp_path / "grok_signals_for_real_bot.json").read_text())
        assert data["current_equity"] == 100.0
        assert data["cash_equity"] == 90.0
        assert data["open_position_cost"] == 10.0


class TestAdvisoryScope:
    def test_advisory_scores_only_the_voted_pair(self, monkeypatch, tmp_path):
        """A committee must not average scores across unrelated survivors."""
        monkeypatch.chdir(tmp_path)
        monkeypatch.setattr(gbm.time, "sleep", lambda _s: None)
        voted = dict(STRONG)
        never_voted = dict(STRONG, symbol="OTHER")
        monkeypatch.setattr(gbm, "load_survivors", lambda limit=12: [voted, never_voted])
        seen = []

        def scorer(survivor):
            seen.append(survivor["symbol"])
            return 0.5

        monkeypatch.setattr(gbm, "_grok_committee_score", scorer)
        gbm.run_autonomous_grok_bots(1)

        assert seen, "committee should have been consulted"
        assert set(seen) == {"STRONG"}, seen


class TestAccounting:
    def test_target_close_is_net_of_entry_exit_and_slide_costs(self, monkeypatch):
        """Closed-trade PnL must include entry fee, exit slippage and exit fee.

        The equity roll-forward (cash + open cost) is the audit trail: after a
        +10% target close the desk must equal start equity plus the net PnL,
        not the gross move.
        """
        # 90.0 cash because the 10.0 entry was already deducted at buy time.
        state = gbm.DeskState(equity=90.0)
        state.open_positions["X"] = gbm.Position(
            symbol="X",
            entry_price=1.0,
            size=10.0,
            high_water=1.0,
            entry_time="2026-01-01T00:00:00Z",
            bot="SCOUT",
        )
        # Just past the target so float rounding cannot land a hair under it.
        later_price = 1.0 + abs(gbm.BOT_PROFILES["SCOUT"]["hard_stop"]) * gbm.TP_R_MULTIPLE + 1e-6
        quotes = [{"symbol": "X", "price": later_price}]
        monkeypatch.setattr(gbm.random, "uniform", lambda a, b: 0.0)

        gbm.manage_risk_autonomous(state, quotes)

        assert len(state.trades) == 1
        assert state.trades[0]["reason"] == "1.5R target"
        # The target is TP_R_MULTIPLE * the bot's stop, not a fixed +10%.
        fill_pct = abs(gbm.BOT_PROFILES["SCOUT"]["hard_stop"]) * gbm.TP_R_MULTIPLE
        assert state.trades[0]["exit_price"] == pytest.approx(1.0 + fill_pct)
        expected_pnl = 10.0 * (fill_pct - 0.015 - 0.0 - 0.01)
        assert state.trades[0]["pnl"] == pytest.approx(round(expected_pnl, 2))
        assert state.trades[0]["pnl_pct"] == pytest.approx(round(expected_pnl / 10.0 * 100, 1))
        assert state.equity == pytest.approx(90.0 + 10.0 + round(expected_pnl, 2))
        assert state.open_positions == {}

    def test_stop_fill_uses_stop_price_not_the_gap(self, monkeypatch):
        """A gap through the stop fills at the stop (paper model)."""
        # 90.0 cash because the 10.0 entry was already deducted at buy time.
        state = gbm.DeskState(equity=90.0)
        state.open_positions["X"] = gbm.Position(
            symbol="X",
            entry_price=1.0,
            size=10.0,
            high_water=1.0,
            entry_time="2026-01-01T00:00:00Z",
            bot="EXECUTOR",  # -4% hard stop
        )
        quotes = [{"symbol": "X", "price": 0.80}]
        monkeypatch.setattr(gbm.random, "uniform", lambda a, b: 0.0)

        gbm.manage_risk_autonomous(state, quotes)

        assert state.trades[0]["reason"] == "hard stop -4%"
        expected_pnl = 10.0 * (-0.04 - 0.015 - 0.0 - 0.01)
        assert state.trades[0]["pnl"] == pytest.approx(expected_pnl)
        assert state.equity == pytest.approx(90.0 + 10.0 + expected_pnl)


class TestRunLoop:
    def test_default_steps_is_80_not_the_old_18(self):
        """The default was 18 steps; 80 gives a usable 35-55% band sample."""
        import inspect

        default = inspect.signature(gbm.run_autonomous_grok_bots).parameters["steps"].default
        assert default == 80

    def test_run_loop_only_buys_the_voted_token(self, monkeypatch, tmp_path):
        """A 'consensus' must not be executed on a token no bot voted on."""
        monkeypatch.chdir(tmp_path)
        monkeypatch.setattr(gbm.time, "sleep", lambda _s: None)
        voted = dict(STRONG)
        never_voted = dict(STRONG, symbol="OTHER")
        monkeypatch.setattr(gbm, "load_survivors", lambda limit=12: [voted, never_voted])
        # Force the execution path to be unable to pick the other token; the
        # committee hook must still be bound to the token the bots voted on.
        monkeypatch.setattr(gbm.random, "choice", lambda seq: never_voted)

        observed = []
        monkeypatch.setattr(
            gbm,
            "paper_buy",
            lambda state, survivor, name, voters=(): (
                observed.append(survivor["symbol"]),
                True,
            )[1],
        )

        gbm.run_autonomous_grok_bots(2)

        assert observed
        assert set(observed) == {"STRONG"}

    def test_run_records_only_realistic_exits(self, monkeypatch, tmp_path):
        """No synthetic zero-PnL 'paper buy' rows from the old harness."""
        monkeypatch.chdir(tmp_path)
        monkeypatch.setattr(gbm.time, "sleep", lambda _s: None)
        monkeypatch.setattr(gbm, "load_survivors", lambda limit=12: [dict(STRONG)])
        # The later observed price is far below entry, so the hard stop fires.
        monkeypatch.setattr(
            gbm, "load_survivors", lambda limit=12: [dict(STRONG, price=STRONG["price"] * 0.5)]
        )

        desk = gbm.run_autonomous_grok_bots(2)

        assert len(desk.trades) > 0
        assert all(t["symbol"] == "STRONG" for t in desk.trades)
        assert all(t["reason"] != "paper buy" for t in desk.trades)


class TestGateKnobs:
    """The consensus floor and score gate are separate, configurable knobs.

    Bench evidence (40 seeds x 80 steps; 160 consensus cells at 0.35 plus
    120 signal-gate cells at 7 votes): 7 votes @ 0.35 is the default and the
    best pooled sample (23/40 seeds in 35-55%, 37.6% pooled, 851 trades).
    At 0/1 scoring 0.35 is satisfied by 5 buys and is a safety invariant,
    not an active filter; 0.60/0.70 require 8/9 buys and cut trades to 714
    and 463 with lower pooled rates (34.7%/33.3%). The vote floor is the
    lever, not the score threshold.
    """

    def _core(self):
        core_dir = REPO_ROOT / "lyta-grok-desk"
        sys.path.insert(0, str(core_dir))
        import importlib

        return importlib.import_module("paper_run_core")

    def test_apply_a3b_gate_respects_signal_gate(self):
        mod = self._core()
        pair = {
            "symbol": "STRONG",
            "is_pump": True,
            "price_change_m5": 12.0,
            "buys_m5": 18,
            "liquidity": 2400.0,
            "rug_risk": 0.10,
            "volume_5m": 1600.0,
            "price": 0.000123,
        }
        votes = [mod.Signal(name=f"B{i}", kind="buy", score=1.0) for i in range(8)] + [
            mod.Signal(name=f"P{i}", kind="pass", score=0.0) for i in range(4)
        ]
        loose = mod.apply_a3b_gate(pair, votes, consensus_min=7, signal_gate=0.35)
        tight = mod.apply_a3b_gate(pair, votes, consensus_min=7, signal_gate=0.70)
        assert loose["qualified"] is True
        assert tight["qualified"] is False
        assert loose["combined_score"] == pytest.approx(0.6667)
        assert tight["consent"] == loose["consent"] == 8

    def test_apply_a3b_gate_vote_floor_is_the_binding_component(self):
        mod = self._core()
        pair = {
            "symbol": "STRONG",
            "is_pump": True,
            "price_change_m5": 12.0,
            "liquidity": 2400.0,
            "rug_risk": 0.10,
            "price": 0.000123,
        }
        votes = [mod.Signal(name=f"B{i}", kind="buy", score=1.0) for i in range(5)]
        five = mod.apply_a3b_gate(pair, votes, consensus_min=5, signal_gate=0.35)
        four = mod.apply_a3b_gate(pair, votes[:4], consensus_min=5, signal_gate=0.35)
        assert five["consent"] == 5 and five["qualified"] is True
        assert four["consent"] == 4 and four["qualified"] is False

    def test_paper_desk_signal_gate_kwarg_is_binding(self):
        mod = self._core()
        desk = mod.PaperDesk(
            name="KnobTest",
            capital=100.0,
            min_equity=25.0,
            consensus_min=7,
            signal_gate=0.70,
        )
        votes = {f"B{i}": mod.Signal(name=f"B{i}", kind="buy", score=1.0) for i in range(8)}
        votes.update({f"P{i}": mod.Signal(name=f"P{i}", kind="pass", score=0.0) for i in range(4)})
        result = desk.run_tick(
            {"symbol": "STRONG"},
            vote_fn=lambda pair: votes,
            advice_fn=lambda pair, v: 0.0,
        )
        assert result["gate_passed"] is False
        assert desk.stand_downs == 1

    def test_to_signal_requires_source_name(self):
        mod = self._core()
        sig = mod._to_signal("buy", 0.5, "BOT", tag="test")
        assert (sig.name, sig.kind, sig.score, sig.tag) == ("BOT", "buy", 0.5, "test")
        with pytest.raises(TypeError):
            mod._to_signal("buy", 0.5)
