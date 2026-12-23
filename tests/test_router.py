"""Tests for the multi-lane paper router (observation only, zero-burn).

Covers: multi/single dispatch, strict single-lane filtering, paper-only
refusal, aggregation math, determinism, and consistency with run_lane.
"""

from __future__ import annotations

import copy
import json
import unittest
from pathlib import Path

from papercore.engine import EngineResult
from papercore.lanes import run_lane
from papercore.router import RouterResult, router_summary, run_router
from papercore.spec import ALLOWED_FOCUSES, LaneSpec, load_all_lanes

ROOT = Path(__file__).resolve().parents[1]
LANES = ROOT / "lanes"
ITER = 60  # small; the router is deterministic, so a short pass is enough


def _specs():
    return load_all_lanes(LANES)


class RouterDispatchTests(unittest.TestCase):
    def test_multi_runs_every_lane(self) -> None:
        specs = _specs()
        result = run_router(specs, mode="multi", iterations=ITER, seed=7)
        self.assertEqual(result.mode, "multi")
        self.assertEqual(set(result.foci), set(ALLOWED_FOCUSES))
        self.assertEqual(set(result.lanes), set(ALLOWED_FOCUSES))
        self.assertTrue(result.paper_only)

    def test_single_runs_only_focus(self) -> None:
        specs = _specs()
        result = run_router(
            specs, mode="single", focus="memecoins", iterations=ITER, seed=7
        )
        self.assertEqual(result.mode, "single")
        self.assertEqual(result.foci, ("memecoins",))
        self.assertEqual(set(result.lanes), {"memecoins"})

    def test_single_requires_focus(self) -> None:
        with self.assertRaises(ValueError):
            run_router(_specs(), mode="single", iterations=ITER)

    def test_unknown_focus_refused(self) -> None:
        with self.assertRaises(ValueError):
            run_router(_specs(), mode="single", focus="options", iterations=ITER)

    def test_invalid_mode_refused(self) -> None:
        with self.assertRaises(ValueError):
            run_router(_specs(), mode="both", iterations=ITER)

    def test_empty_specs_refused(self) -> None:
        with self.assertRaises(ValueError):
            run_router({}, mode="multi", iterations=ITER)


class RouterPaperOnlyTests(unittest.TestCase):
    def _bad_spec(self, **overrides) -> LaneSpec:
        raw = json.loads((LANES / "memecoins" / "lane.json").read_text())
        broken = copy.deepcopy(raw)
        broken.update(overrides)
        # from_dict does not validate; the router guard must catch it.
        return LaneSpec.from_dict(broken)

    def test_live_execution_refused(self) -> None:
        specs = {"memecoins": self._bad_spec(live_execution=True)}
        with self.assertRaises(ValueError):
            run_router(specs, mode="single", focus="memecoins", iterations=ITER)

    def test_paper_only_false_refused(self) -> None:
        specs = {"memecoins": self._bad_spec(paper_only=False)}
        with self.assertRaises(ValueError):
            run_router(specs, mode="single", focus="memecoins", iterations=ITER)

    def test_non_paper_mode_refused(self) -> None:
        specs = {"memecoins": self._bad_spec(mode="live")}
        with self.assertRaises(ValueError):
            run_router(specs, mode="single", focus="memecoins", iterations=ITER)


class RouterAggregationTests(unittest.TestCase):
    def test_totals_are_sums_of_lanes(self) -> None:
        result = run_router(_specs(), mode="multi", iterations=ITER, seed=7)
        self.assertEqual(
            result.total_trades, sum(len(r.trades) for r in result.lanes.values())
        )
        self.assertEqual(
            result.total_wins, sum(r.wins for r in result.lanes.values())
        )
        self.assertEqual(
            result.total_losses, sum(r.losses for r in result.lanes.values())
        )
        self.assertAlmostEqual(
            result.total_net_pnl, sum(r.realized_pnl for r in result.lanes.values())
        )

    def test_combined_win_rate_math(self) -> None:
        result = run_router(_specs(), mode="multi", iterations=ITER, seed=7)
        decided = result.total_wins + result.total_losses
        if decided:
            self.assertAlmostEqual(
                result.combined_win_rate, result.total_wins / decided
            )
        else:
            self.assertIsNone(result.combined_win_rate)

    def test_no_trades_gives_none_win_rate(self) -> None:
        flat = EngineResult(
            lane="memecoins",
            seed=7,
            iterations=10,
            start_equity=6.0,
            final_equity=6.0,
            realized_pnl=0.0,
            trades=[],
            wins=0,
            losses=0,
            win_rate=None,
            standdowns=0,
        )
        result = RouterResult(
            mode="multi",
            foci=("memecoins",),
            seed=7,
            iterations=10,
            lanes={"memecoins": flat},
            total_trades=0,
            total_wins=0,
            total_losses=0,
            total_net_pnl=0.0,
            combined_win_rate=None,
            all_paper_only=True,
        )
        self.assertIsNone(result.combined_win_rate)
        self.assertTrue(result.paper_only)

    def test_summary_is_json_ready(self) -> None:
        result = run_router(_specs(), mode="multi", iterations=ITER, seed=7)
        payload = router_summary(result)
        json.dumps(payload)  # must serialize
        self.assertEqual(payload["mode"], "multi")
        self.assertEqual(payload["paper_only"], True)
        self.assertEqual(
            payload["total_trades"],
            sum(len(r.trades) for r in result.lanes.values()),
        )


class RouterDeterminismTests(unittest.TestCase):
    def test_same_seed_reproduces_totals(self) -> None:
        specs = _specs()
        a = run_router(specs, mode="multi", iterations=ITER, seed=7)
        b = run_router(specs, mode="multi", iterations=ITER, seed=7)
        self.assertEqual(a.total_trades, b.total_trades)
        self.assertEqual(a.total_wins, b.total_wins)
        self.assertAlmostEqual(a.total_net_pnl, b.total_net_pnl)
        self.assertEqual(
            {f: r.final_equity for f, r in a.lanes.items()},
            {f: r.final_equity for f, r in b.lanes.items()},
        )

    def test_multi_matches_run_lane(self) -> None:
        specs = _specs()
        result = run_router(specs, mode="multi", iterations=ITER, seed=7)
        for focus, lane_result in result.lanes.items():
            ref = run_lane(specs[focus], seed=7, iterations=ITER)
            self.assertEqual(len(lane_result.trades), len(ref.trades))
            self.assertAlmostEqual(lane_result.final_equity, ref.final_equity)


if __name__ == "__main__":
    unittest.main()