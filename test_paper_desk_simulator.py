"""Test suite for paper_desk_simulator.py — verifier of the simulator and the
2026-11-07 regression fixes (trailing exit bug, market simulation stability)."""

import atexit
import io
import os
import shutil
import sys
import tempfile
import time
import unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import paper_desk_simulator as pds
from kill_switch import KillSwitch

_TMPDIR = tempfile.mkdtemp(prefix="lyta-paper-kill-")
atexit.register(shutil.rmtree, _TMPDIR, ignore_errors=True)


def armed_switch():
    """A per-test armed kill switch for the fail-closed paper desk."""
    path = Path(_TMPDIR) / "kill_switch.json"
    path.unlink(missing_ok=True)
    switch = KillSwitch(path)
    switch.arm(reason="test", updated_by="kubo")
    return switch


class _Market:
    """Minimal Market stub for exit/logic tests (avoids 13-arg constructor)."""

    def __init__(self, price, asset="TEST"):
        self.price = price
        self.asset = asset
        self.bonding_curve_progress = 50.0
        self.is_new_launch = False
        self.analyst_score = 0.5
        self.rug_risk = 0.5
        self.liquidity = 1000.0
        self.buys_5m = 10
        self.unique_wallets = 50
        self.holders = 50
        self.top10_concentration = 10.0
        self.dev_holdings = 0.0
        self.change_1h = 0.5
        self.change_24h = 2.0


class TestTrailingExit(unittest.TestCase):
    """Verify the trailing exit fix: exit on 15% drawdown from peak, not 2.5x."""

    def setUp(self):
        self.pos = {"entry_price": 100.0, "quantity": 1.0, "peak_price": 100.0, "side": "long"}

    def test_exit_at_15pct_drawdown(self):
        import time as _t

        m = _Market(85.0)
        _pos, reason, _exit_price, _fees = pds.check_exits(self.pos, m, 0.0, _t.time())
        self.assertEqual(reason, "trailing exit")

    def test_no_exit_at_5pct_gain(self):
        import time as _t

        m = _Market(105.0)
        _pos, reason, _, _ = pds.check_exits(self.pos, m, 0.0, _t.time())
        self.assertNotEqual(reason, "trailing exit")

    def test_no_exit_at_10pct_gain(self):
        import time as _t

        m = _Market(110.0)
        _pos, reason, _, _ = pds.check_exits(self.pos, m, 0.0, _t.time())
        self.assertNotEqual(reason, "trailing exit")

    def test_peak_updated_on_gain(self):
        import time as _t

        m = _Market(116.0)
        pos, _, _, _ = pds.check_exits(self.pos, m, 0.0, _t.time())
        self.assertEqual(pos["peak_price"], 116.0)

    def test_exit_at_20pct_drawdown(self):
        import time as _t

        # v10 config: PO_STOP_LOSS=0.82 (18% stop), PO_TRAIL=3.0
        # 20% DD = 0.80x which is BELOW stop-loss 0.82 → stop-loss triggers first
        # This tests the v10 tighter stop-loss behavior
        m = _Market(80.0)  # 100 * 0.80 = 80.0 → 20% DD
        _pos, reason, _, _ = pds.check_exits(self.pos, m, 0.0, _t.time())
        self.assertEqual(reason, "stop-loss trigger")  # v10: stop-loss at 18% DD


class TestMarketSimulation(unittest.TestCase):
    """Verify the market moves realistically (small steps, mean reversion)."""

    def test_price_movement_small(self):
        base = 1.0
        prices = []
        for _ in range(100):
            m = pds.make_realistic_market("TEST", base)
            prices.append(m.price)
        # No ±50% swings expected; step is ±5%
        self.assertTrue(all(abs(p - base) <= base * 0.20 for p in prices))

    def test_price_positive(self):
        for _ in range(1000):
            m = pds.make_realistic_market("TEST", 1.0)
            self.assertGreater(m.price, 0.0)


class TestConfig(unittest.TestCase):
    """Verify configuration is readable."""

    def test_fee_config(self):
        self.assertGreater(pds.config["PO_FEE_BREAK_EVEN"], 0)
        self.assertGreater(pds.config["PO_ENTRY_MIN"], 0)

    def test_config_file_overrides_defaults(self):
        """A JSON config file must supply values the CLI does not override."""
        import json
        import tempfile
        from pathlib import Path

        cfg = {"PO_BNavy": 0.07, "PO_MIN_WALLETS": 25, "PO_ENTRY_MIN": 12, "PO_ENTRY_MAX": 70}
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "config.json"
            path.write_text(json.dumps(cfg))
            args = pds.parse_args(
                ["--config-file", str(path), "--test-mode", "--test-iterations", "1"]
            )
            final = pds.apply_config(args)

        self.assertEqual(final["PO_BNavy"], 0.07)
        self.assertEqual(final["PO_MIN_WALLETS"], 25)
        self.assertEqual(final["PO_ENTRY_MIN"], 12)
        self.assertEqual(final["PO_ENTRY_MAX"], 70)

    def test_explicit_cli_overrides_config_file(self):
        """An explicit CLI flag must beat the JSON config file."""
        import json
        import tempfile
        from pathlib import Path

        cfg = {"PO_BNavy": 0.07, "PO_MIN_WALLETS": 25, "PO_ENTRY_MIN": 12, "PO_ENTRY_MAX": 70}
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "config.json"
            path.write_text(json.dumps(cfg))
            args = pds.parse_args(
                [
                    "--config-file",
                    str(path),
                    "--buy-size",
                    "0.05",
                    "--min-wallets",
                    "15",
                    "--test-mode",
                    "--test-iterations",
                    "1",
                ]
            )
            final = pds.apply_config(args)

        self.assertEqual(final["PO_BNavy"], 0.05)
        self.assertEqual(final["PO_MIN_WALLETS"], 15)
        self.assertEqual(final["PO_ENTRY_MIN"], 12)
        self.assertEqual(final["PO_ENTRY_MAX"], 70)


class TestEntryLogic(unittest.TestCase):
    """Verify the entry filters work with the test market."""

    def test_entry_min_holders_satisfied(self):
        self.assertEqual(pds.config["PO_MIN_HOLDERS"], 30)


class TestExitFractions(unittest.TestCase):
    """Partial/staggered exits must never sell more than the remaining position."""

    def test_staggered_tiers_are_sized_to_remainder(self):
        from unittest import mock

        pos = {
            "entry_price": 100.0,
            "quantity": 1.0,
            "peak_price": 100.0,
            "remaining_fraction": 1.0,
        }
        with (
            mock.patch.object(pds, "PO_STAGGERED_EXITS", True),
            mock.patch.object(pds, "PO_EXIT_1", [1.5, 0.50]),
            mock.patch.object(pds, "PO_EXIT_2", [2.5, 1.00]),
        ):
            pos, reason, _, sold = pds.check_exits(pos, _Market(150.0), 0.0, time.time())
            self.assertEqual(reason, "staggered exit @1.5x (50%)")
            self.assertAlmostEqual(sold, 0.50)
            self.assertAlmostEqual(pos["remaining_fraction"], 0.50)

            pos2 = {
                "entry_price": 100.0,
                "quantity": 0.5,
                "peak_price": 150.0,
                "remaining_fraction": 0.5,
            }
            pos2, reason, _, sold = pds.check_exits(pos2, _Market(250.0), 0.0, time.time())
            self.assertIsNotNone(pos2)
            self.assertIn("staggered exit", reason)
            # Tier 2 is "100% of remainder", so it must not overshoot
            self.assertAlmostEqual(sold, 0.50)
            self.assertAlmostEqual(pos2["remaining_fraction"], 0.0)


class TestRunLoopStaggeredExit(unittest.TestCase):
    """A partial tier1 exit must keep the remainder live, not close the trade."""

    def test_partial_tier1_keeps_remainder_until_tier2(self):
        from unittest import mock

        prices = [100.0, 150.0, 200.0, 250.0, 80.0]
        markets = iter([_Market(price) for price in prices])
        from contextlib import redirect_stdout

        def fake_enter(market):
            if market.price == 100.0:
                return {
                    "size_sol": 0.05,
                    "liquidity": 1000.0,
                    "analyst_score": 0.9,
                    "progress": 10.0,
                }
            return None

        with (
            mock.patch.object(
                pds, "make_realistic_market", lambda _asset, _base, **kwargs: next(markets)
            ),
            mock.patch.object(pds, "paper_observer_enter", fake_enter),
            mock.patch.object(pds, "PO_STAGGERED_EXITS", True),
            mock.patch.object(pds, "PO_EXIT_1", [1.5, 0.50]),
            mock.patch.object(pds, "PO_EXIT_2", [2.5, 1.00]),
            mock.patch.object(pds, "PO_LIQ_DIST_WATCH", False),
            mock.patch.object(pds, "PO_STALE", 100000),
            mock.patch.object(pds, "PO_DEAD", 1000000),
        ):
            buf = io.StringIO()
            with redirect_stdout(buf):
                pds.run_paper_desk(
                    collateral=6.0,
                    verbose=True,
                    test_iterations=len(prices),
                    kill_switch=armed_switch(),
                )

        output = buf.getvalue()
        self.assertIn("Partial exit: staggered exit @1.5x (50%) | remaining=0.50", output)
        self.assertIn("sell_legs=2 | completed=1", output)
        self.assertNotIn("[COMPLETED] position 2", output)


class TestMarketPath(unittest.TestCase):
    """The stateful path should be able to reach staggered-exit tiers."""

    def test_path_reaches_1_5x_from_base(self):
        import random

        rng = random.Random(0)
        path = pds.MarketPath(100.0, rng=rng)
        peak = 100.0
        for _ in range(500):
            peak = max(peak, path.next_price())
        self.assertGreaterEqual(peak, 150.0)

    def test_make_realistic_market_accepts_price_path(self):
        import random

        path = pds.MarketPath(100.0, rng=random.Random(3))
        market = pds.make_realistic_market("TEST", 100.0, price_path=path)
        self.assertGreaterEqual(market.price, 10.0)
        self.assertLessEqual(market.price, 300.0)


class TestStaggeredRealPath(unittest.TestCase):
    """The real run loop (not just check_exits) must wire partial exits."""

    def test_real_loop_fires_partial_with_ladder_path(self):
        import contextlib
        import random
        from unittest import mock

        out = io.StringIO()
        random.seed(123)

        def fake_enter(market):
            if market.price >= 41.0:
                return {
                    "size_sol": 0.05,
                    "liquidity": 100000.0,
                    "analyst_score": 0.9,
                    "progress": 50.0,
                }
            return None

        with (
            mock.patch.multiple(
                pds,
                PO_STAGGERED_EXITS=True,
                PO_EXIT_1=[1.5, 0.50],
                PO_EXIT_2=[2.5, 1.00],
                PO_LIQ_DIST_WATCH=False,
                PO_STALE=100000,
                PO_DEAD=1000000,
                PO_STOP_LOSS=0.5,
                PO_TRAIL_DD=0.90,
                PO_TWO_VISIT_CONFIRM=False,
            ),
            mock.patch.object(pds, "paper_observer_enter", fake_enter),
            contextlib.redirect_stdout(out),
        ):
            pds.run_paper_desk(
                collateral=6.0,
                verbose=True,
                test_iterations=500,
                kill_switch=armed_switch(),
            )

        output = out.getvalue()
        self.assertIn("Partial exit: staggered exit @1.5x", output)
        self.assertIn("sell_legs=2", output)


class TestElapsedTime(unittest.TestCase):
    """Stale/dead exits must use elapsed time, not wall-clock time."""

    def test_stale_exit_uses_elapsed_seconds(self):
        import time as _t

        pos = {
            "entry_price": 100.0,
            "quantity": 1.0,
            "peak_price": 100.0,
            "remaining_fraction": 1.0,
        }
        _, reason, _, sold = pds.check_exits(
            pos, _Market(100.0), elapsed_seconds=1000.0, last_update=_t.time()
        )
        self.assertEqual(reason, "stale exit")
        self.assertAlmostEqual(sold, 1.0)

    def test_legacy_position_market_now_last_update_signature(self):
        import time as _t

        now = _t.time()
        pos = {
            "entry_price": 100.0,
            "quantity": 1.0,
            "peak_price": 100.0,
            "remaining_fraction": 1.0,
        }
        # Old call shape: (position, market, now, last_update)
        _, reason, _, _ = pds.check_exits(pos, _Market(100.0), now, now - 1000.0)
        self.assertEqual(reason, "stale exit")


if __name__ == "__main__":
    unittest.main(verbosity=2)
