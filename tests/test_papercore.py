"""Offline tests for the consolidated LYTA paper desk.

No network, no RPC, no live execution: these checks run the deterministic
synthetic feeds and the paper-only engine.
"""

from __future__ import annotations

import copy
import json
import random
import subprocess
import sys
import unittest
from pathlib import Path

from papercore.lanes import lane_for, run_lane
from papercore.spec import ALLOWED_FOCUSES, LaneSpec, load_all_lanes, load_lane

ROOT = Path(__file__).resolve().parents[1]
LANES = ROOT / "lanes"


class LaneSpecTests(unittest.TestCase):
    def test_four_lanes_load_and_are_paper_only(self) -> None:
        specs = load_all_lanes(LANES)
        self.assertEqual(set(specs), set(ALLOWED_FOCUSES))
        for spec in specs.values():
            self.assertEqual(spec.focus, spec.id)
            self.assertTrue(spec.paper_only)
            self.assertFalse(spec.live_execution)
            self.assertEqual(spec.mode, "paper-only")
            self.assertGreaterEqual(spec.bots, 1)
            self.assertLessEqual(spec.consensus_min, spec.bots)
            self.assertGreaterEqual(spec.min_size, 0.20)
            self.assertLessEqual(spec.max_size, 0.85)

    def test_live_spec_is_refused(self) -> None:
        raw = json.loads((LANES / "memecoins" / "lane.json").read_text())
        for field, value in (
            ("paper_only", False),
            ("live_execution", True),
        ):
            broken = copy.deepcopy(raw)
            broken[field] = value
            with self.assertRaises(ValueError):
                LaneSpec.from_dict(broken).validate()

    def test_unsupported_focus_is_refused(self) -> None:
        raw = json.loads((LANES / "spot" / "lane.json").read_text())
        broken = copy.deepcopy(raw)
        broken["focus"] = "options"
        with self.assertRaises(ValueError):
            LaneSpec.from_dict(broken).validate()


class LaneTests(unittest.TestCase):
    def test_lane_registry_returns_implemented_lanes(self) -> None:
        specs = load_all_lanes(LANES)
        expected = {
            "memecoins": "MemecoinLane",
            "perps": "PerpsLane",
            "prediction": "PredictionLane",
            "spot": "SpotLane",
        }
        for focus, name in expected.items():
            lane = lane_for(specs[focus])(specs[focus])
            self.assertEqual(type(lane).__name__, name)
            self.assertEqual(lane.spec.focus, focus)
            self.assertEqual(len(lane.bots), 12)
            self.assertEqual(lane.bots[0].__class__.__name__, "Bot")

    def test_prediction_uses_yes_no_legs(self) -> None:
        spec = load_lane(LANES / "prediction" / "lane.json")
        lane = lane_for(spec)(spec)
        self.assertEqual(lane.allowed_sides(), ("yes", "no"))

    def test_memecoins_and_spot_are_long_only(self) -> None:
        for focus in ("memecoins", "spot"):
            spec = load_lane(LANES / focus / "lane.json")
            lane = lane_for(spec)(spec)
            self.assertEqual(lane.allowed_sides(), ("long",))


class RunTests(unittest.TestCase):
    def test_all_lanes_trade_and_preserve_paper_only(self) -> None:
        specs = load_all_lanes(LANES)
        for focus, spec in specs.items():
            result = run_lane(spec, seed=7, iterations=120)
            self.assertTrue(result.paper_only)
            self.assertGreater(len(result.trades), 0, focus)
            self.assertGreater(result.final_equity, 0)

    def test_runs_are_deterministic(self) -> None:
        specs = load_all_lanes(LANES)
        first = run_lane(specs["memecoins"], seed=11, iterations=80)
        second = run_lane(specs["memecoins"], seed=11, iterations=80)
        self.assertEqual(first.trades, second.trades)
        self.assertEqual(first.realized_pnl, second.realized_pnl)
        self.assertEqual(first.final_equity, second.final_equity)

    def test_pass_votes_do_not_block_consensus(self) -> None:
        # A lane must not refuse merely because some bots pass.  The
        # prediction lane has both yes and no bots, and its first tick has
        # passing votes alongside a yes majority.
        spec = load_lane(LANES / "prediction" / "lane.json")
        lane = lane_for(spec)(spec)
        decision = lane.decide(lane.snapshot(0, random.Random(7)))
        self.assertIsNotNone(decision.side)
        self.assertEqual(decision.stand_down_reason, None)

    def test_cli_can_limit_run_to_one_focus(self) -> None:
        result = subprocess.run(
            [sys.executable, "run_paper.py", "--lane", "spot"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("lanes=1", result.stdout)
        self.assertIn("cell spot", result.stdout)


if __name__ == "__main__":
    unittest.main()
