"""Tests: the web dashboard must gate runner launches behind the paper-only guard.

These tests exercise the real ``check_spawn`` entry point in ``web_dashboard.py``
so the wiring cannot drift from the policy engine.
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import web_dashboard  # noqa: E402


def paper_command(*extra: str) -> list[str]:
    return ["python3", str(ROOT / "paper_run.py"), *extra]


class SpawnGateTests(unittest.TestCase):
    def _allow(self, command, *, policy=None):
        allowed, decision = web_dashboard.check_spawn(command, policy=policy)
        if decision is None:
            self.fail(f"expected a guard decision, got allowed={allowed}")
        return allowed, decision

    def test_allows_paper_run(self):
        allowed, decision = self._allow(paper_command("--minutes", "60", "--interval", "10"))
        self.assertTrue(allowed)
        self.assertEqual(decision.rule_id, "paper_runner")

    def test_blocks_wallet_import_smuggled_after_the_script(self):
        allowed, decision = self._allow(
            paper_command("--minutes", "60", "--interval", "10", "--note", "import solana")
        )
        self.assertFalse(allowed)
        self.assertIn("no_wallet_import", decision.matched_rules)

    def test_blocks_signing_after_the_script(self):
        allowed, decision = self._allow(paper_command("--note", "place_order(...)"))
        self.assertFalse(allowed)
        self.assertIn("no_signing_or_order_execution", decision.matched_rules)

    def test_blocks_unmatched_command(self):
        # Fails closed: an unmatched command must not launch unattended.
        allowed, _ = web_dashboard.check_spawn(
            ["curl", "http://127.0.0.1:8080/api/state"]
        )
        self.assertFalse(allowed)

    def test_blocks_when_policy_is_missing(self):
        allowed, decision = web_dashboard.check_spawn(
            paper_command("--minutes", "1"), policy=ROOT / "no-such-policy.json"
        )
        self.assertFalse(allowed)
        self.assertIsNone(decision)

    def test_blocks_when_policy_is_broken(self):
        bad = ROOT / "tests" / "_bad_guard_policy.json"
        bad.write_text('{"policy_version": 1, "rules": [{"id": "x"}]}')
        try:
            allowed, decision = web_dashboard.check_spawn(
                paper_command("--minutes", "1"), policy=bad
            )
        finally:
            bad.unlink(missing_ok=True)
        self.assertFalse(allowed)
        self.assertIsNone(decision)


if __name__ == "__main__":
    unittest.main()