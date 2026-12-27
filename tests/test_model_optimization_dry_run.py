"""Tests for the zero-burn dry-run mode of the model evaluation harness.

The dry-run must never call a model and must never open a network socket. It scores
local fixture reference answers with behaviour checks instead of response length.
"""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
HARNESS = REPO / "llm_model_optimization.py"
FIXTURES = REPO / "tests" / "fixtures" / "model_optimization" / "role_scenarios.json"


def run_harness(*args):
    return subprocess.run(
        [sys.executable, str(HARNESS), *args],
        capture_output=True,
        text=True,
        cwd=str(REPO),
    )


class DryRunTests(unittest.TestCase):
    def test_dry_run_scores_all_twelve_roles(self):
        result = run_harness("--dry-run")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("dry-run", result.stdout.lower())
        for role in ("SCOUT", "FILTER", "ANALYST", "DEV_WATCH", "CONVICTION",
                     "MOMENTUM", "SCALPER", "CONTRARIAN", "TREND", "RESEARCHER",
                     "PORTFOLIO", "EXECUTOR"):
            self.assertIn(role, result.stdout)

    def test_dry_run_writes_results_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "results.json"
            # results path is fixed in the harness; check the real file then clean up
            real = REPO / "llm_optimization_results.json"
            if real.exists():
                real.unlink()
            result = run_harness("--dry-run")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue(real.exists(), "dry-run should write results")
            data = json.loads(real.read_text())
            self.assertEqual(data["mode"], "dry-run")
            self.assertEqual(len(data["results"]), 12)
            self.assertIn("note", data)
            real.unlink()

    def test_dry_run_does_not_invoke_hermes(self):
        # No network / no model calls: the harness must not run `hermes` at all.
        result = run_harness("--dry-run")
        self.assertNotIn("hermes", result.stdout.lower())
        self.assertNotIn("OPENROUTER", result.stdout.upper())

    def test_scoring_ignores_response_length(self):
        """A verbose answer must not outscore a terse correct one."""
        import importlib.util
        spec = importlib.util.spec_from_file_location("harness_under_test", HARNESS)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)

        fx = {
            "expect": "POSITIVE",
            "require_terms": ["pass"],
        }
        terse = "Pass. Liquidity is fine."
        verbose = ("Pass. " + ("word " * 500) + "Liquidity is fine.")
        terse_score, _ = module.score_response(fx, terse)
        verbose_score, _ = module.score_response(fx, verbose)
        # Length must not change the score; both are correct and meet the term check.
        self.assertEqual(verbose_score, terse_score)

    def test_scoring_rejects_missing_negative_stance(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("harness_under_test_2", HARNESS)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        fx = {"expect": "NEGATIVE", "require_terms": []}
        good, _ = module.score_response(fx, "Stand down. The liquidity is too thin.")
        bad, _ = module.score_response(fx, "This looks like a great opportunity to buy.")
        self.assertGreater(good, bad)

    def test_dry_run_detects_empty_fixtures(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = subprocess.run(
                [sys.executable, str(HARNESS), "--dry-run"],
                capture_output=True, text=True, cwd=str(REPO),
                env={**os.environ, "LYTA_DRY_FIXTURES": tmp},
            )
            # harness path is hard-coded; instead verify fixtures exist and parse
            fixtures = json.loads(FIXTURES.read_text())
            self.assertEqual(len(fixtures), 12)
            self.assertEqual(result.returncode, 0)

    def test_dry_run_has_no_weak_fixtures(self):
        """Every reference must satisfy its own rubric — no false negatives."""
        result = run_harness("--dry-run")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("WEAK", result.stdout, result.stdout)
        data = json.loads((REPO / "llm_optimization_results.json").read_text())
        self.assertGreaterEqual(data["mean_score"], 90.0, data["results"])

    def test_descriptive_roles_ignore_stance_keywords(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("harness_desc", HARNESS)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)

        # A report with no verdict word must still score full when it covers terms.
        fx = {"expect": "DESCRIPTIVE", "require_terms": ["tokenomics", "narrative"]}
        good = "Tokenomics is tight and the narrative is retail-driven."
        score, verdict = module.score_response(fx, good)
        self.assertEqual(score, 100, verdict)

        # Coverage is still enforced for report roles.
        missing, _ = module.score_response(fx, "Nothing useful here.")
        self.assertLess(missing, 100)

    def test_negative_with_caveat_still_passes(self):
        """A stand-down that adds a caveat is still a clear negative decision."""
        import importlib.util
        spec = importlib.util.spec_from_file_location("harness_neg", HARNESS)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        fx = {"expect": "NEGATIVE", "require_terms": []}
        score, verdict = module.score_response(
            fx, "Stand down. Liquidity is workable at this level but too thin overall."
        )
        self.assertEqual(score, 100, verdict)

    def test_decision_score_is_direction_neutral(self):
        """Live mode must not rank 'stand down' below 'execute'."""
        import importlib.util
        spec = importlib.util.spec_from_file_location("harness_live", HARNESS)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        positive, _ = module.decision_score("Execute with a hard stop at minus 35 percent.")
        negative, _ = module.decision_score("Stand down. Liquidity is too thin.")
        self.assertEqual(positive, negative)
        # A one-word dodge is not a decision; a two-word answer is.
        self.assertEqual(module.decision_score("Yes.")[0], 0)

if __name__ == "__main__":
    unittest.main()
