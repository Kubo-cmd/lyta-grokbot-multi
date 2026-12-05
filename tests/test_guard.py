"""Tests for the deterministic, LLM-free pre-tool guard."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from guard.guard import Guard, GuardAsk, GuardBlocked, PolicyError  # noqa: E402

POLICY_PATH = ROOT / "guard" / "policy.json"


def guard(**kwargs):
    return Guard(POLICY_PATH, **kwargs)


class GuardTests(unittest.TestCase):
    def test_blocks_wallet_import(self):
        decision = guard().check("shell", {"command": "python3 -c 'import solana'"})
        self.assertFalse(decision.allowed)
        self.assertEqual(decision.level, "enforce")
        self.assertIn("no_wallet_import", decision.matched_rules)

    def test_blocks_signing_and_order_execution(self):
        for command in (
            "python3 -c 'send_transaction(...)'",
            "python3 -c 'sign_transaction(...)'",
            "python3 -c 'place_order(...)'",
            "python3 -c 'execute_swap(...)'",
        ):
            decision = guard().check("shell", {"command": command})
            self.assertFalse(decision.allowed, command)
            self.assertIn("no_signing_or_order_execution", decision.matched_rules)

    def test_blocks_key_paths(self):
        for path in (".env", ".env.local", "keys/id_rsa", "cert.pem", "credentials.json"):
            decision = guard().check("file_read", {"path": path})
            self.assertFalse(decision.allowed, path)
            self.assertIn("no_secrets", decision.matched_rules)

    def test_allows_paper_outputs(self):
        for path in (
            "trading_desk.html",
            "paper_desk_openbot_record.json",
            "/repo/trading_desk.html",
        ):
            decision = guard().check(
                "file_write", {"path": path, "content": "<html>paper</html>"}
            )
            self.assertTrue(decision.allowed, path)
            self.assertEqual(decision.level, "allow")
            self.assertEqual(decision.rule_id, "paper_outputs")

    def test_shadow_mode_observes_without_blocking(self):
        decision = guard(mode="shadow").check(
            "shell", {"command": "python3 -c 'import solana'"}
        )
        self.assertTrue(decision.allowed)
        self.assertEqual(decision.level, "shadow")
        self.assertIn("no_wallet_import", decision.matched_rules)

    def test_ask_mode_requires_approval(self):
        decision = guard(mode="ask").check(
            "shell", {"command": "python3 -c 'import solana'"}
        )
        self.assertFalse(decision.allowed)
        self.assertTrue(decision.requires_approval)
        self.assertEqual(decision.level, "ask")

    def test_run_guarded_blocks_before_action(self):
        called = []
        with self.assertRaises(GuardBlocked):
            guard().run_guarded(
                "shell",
                {"command": "import solana"},
                lambda: called.append(True),
            )
        self.assertEqual(called, [])

    def test_run_guarded_executes_after_allow(self):
        called = []
        guard().run_guarded(
            "file_write",
            {"path": "trading_desk.html", "content": "x"},
            lambda: called.append(True),
        )
        self.assertEqual(called, [True])

    def test_run_guarded_ask_needs_approve(self):
        called = []
        with self.assertRaises(GuardAsk):
            guard(mode="ask").run_guarded(
                "shell",
                {"command": "import solana"},
                lambda: called.append(True),
            )
        guard(mode="ask").run_guarded(
            "shell",
            {"command": "import solana"},
            lambda: called.append(True),
            approve=True,
        )
        self.assertEqual(called, [True])

    def test_warns_when_paper_labels_missing(self):
        decision = guard().check(
            "file_write",
            {"path": "docs/SPEC.md", "content": "# spec\npaper_only: true\n"},
        )
        self.assertTrue(decision.allowed)
        self.assertEqual(decision.level, "warn")
        self.assertIn("paper_label_present", decision.matched_rules)
        self.assertIn("spec_simulation_only", decision.matched_rules)

    def test_state_flag_warns_when_missing(self):
        decision = guard().check(
            "file_write", {"path": "trading_desk_state.json", "content": "{}"}
        )
        self.assertTrue(decision.allowed)
        self.assertEqual(decision.level, "warn")
        self.assertIn("shared_state_paper_flag", decision.matched_rules)

    def test_state_flag_silent_when_present(self):
        decision = guard().check(
            "file_write",
            {"path": "trading_desk_state.json", "content": '{"paper_only": true}'},
        )
        self.assertTrue(decision.allowed)
        self.assertNotIn("shared_state_paper_flag", decision.matched_rules)

    def test_logs_decision(self):
        guard_instance = guard()
        with self.assertRaises(GuardBlocked):
            guard_instance.run_guarded(
                "shell",
                {"command": "import solana"},
                lambda: None,
            )
        self.assertEqual(len(guard_instance.logs), 1)
        self.assertEqual(guard_instance.logs[0]["level"], "enforce")


class PolicyValidationTests(unittest.TestCase):
    def _policy(self, **overrides):
        policy = {
            "policy_version": 1,
            "default_mode": "shadow",
            "allow": [],
            "rules": [{"id": "r1", "mode": "enforce", "pattern": "x"}],
        }
        policy.update(overrides)
        return policy

    def test_duplicate_ids(self):
        policy = self._policy(
            rules=[
                {"id": "r1", "pattern": "x"},
                {"id": "r1", "pattern": "y"},
            ]
        )
        with self.assertRaises(PolicyError):
            Guard(policy)

    def test_invalid_regex(self):
        policy = self._policy(rules=[{"id": "r1", "pattern": "["}])
        with self.assertRaises(PolicyError):
            Guard(policy)

    def test_unknown_mode(self):
        policy = self._policy(rules=[{"id": "r1", "mode": "block", "pattern": "x"}])
        with self.assertRaises(PolicyError):
            Guard(policy)

    def test_missing_pattern(self):
        policy = self._policy(rules=[{"id": "r1"}])
        with self.assertRaises(PolicyError):
            Guard(policy)

    def test_invalid_match(self):
        policy = self._policy(
            rules=[{"id": "r1", "match": "nope", "pattern": "x"}]
        )
        with self.assertRaises(PolicyError):
            Guard(policy)

    def test_missing_list_is_valid(self):
        policy = self._policy(
            rules=[{"id": "r1", "mode": "enforce", "missing": ["PAPER ONLY"]}]
        )
        decision = Guard(policy).check("file_write", {"path": "docs.md", "content": "x"})
        self.assertEqual(decision.level, "enforce")
        self.assertIn("r1", decision.matched_rules)

    def test_invalid_mode_override(self):
        with self.assertRaises(PolicyError):
            Guard(POLICY_PATH, mode="block")


if __name__ == "__main__":
    unittest.main()