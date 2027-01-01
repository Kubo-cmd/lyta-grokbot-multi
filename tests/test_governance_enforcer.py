import importlib.util
import tempfile
import unittest
from pathlib import Path

MODULE_PATH = Path(__file__).resolve().parents[1] / "governance_enforcer.py"
SPEC = importlib.util.spec_from_file_location("governance_enforcer_under_test", MODULE_PATH)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(MODULE)


class GovernanceEnforcerTests(unittest.TestCase):
    def test_council_requires_exactly_nine_voters(self):
        prompts = {f"Voter {chr(65 + i)}": "safe paper-only review" for i in range(8)}
        with self.assertRaises(ValueError):
            MODULE.council_of_9_vote("paper-only observation", prompts)

    def test_denied_council_generates_deny_sigil_and_relic(self):
        """Per lyta-governance: DENY council outcome generates a DENY-sigil that blocks re-execution."""
        council = {
            "status": "DENIED",
            "votes": {f"Voter {chr(65 + i)}": "DENY" for i in range(9)},
            "action_hash": "hash",
            "sigil_eligible": False,
            "quorum_met": True,
        }
        orchestration = {"status": "DENIED", "sigil_eligible": False}
        with tempfile.TemporaryDirectory() as temp_dir:
            result = MODULE.generate_sigil_and_relic(
                "buy",
                "hash",
                council,
                orchestration,
                relic_root=Path(temp_dir),
            )
            # DENY council generates a DENY-sigil that blocks re-execution
            self.assertEqual(result["generation_status"], "DENY_SIGIL_ONLY (action stands down)")
            self.assertIsNotNone(result["sigil"])
            self.assertEqual(result["sigil"]["status"], "DENY_SIGIL_GENERATED")
            self.assertTrue(result["sigil"]["blocks_reexecution"])
            # Relic is written (to the relic_root path or default)
            self.assertIsNotNone(result["relic"])
            self.assertEqual(result["relic"]["vote_outcome"], "DENIED")

    def test_chain_uses_injected_device_gate_and_records_step_statuses(self):
        def device():
            return {
                "status": "PASS",
                "details": {
                    "ram_total_gb": 16.0,
                    "ram_available_gb": 12.0,
                    "disk_available_gib": 186.0,
                    "active_skill_count": 10,
                },
            }
        prompts = {f"Voter {chr(65 + i)}": "safe paper-only review" for i in range(9)}
        context = {
            "symbol": "TEST",
            "size_sol": 0.2,
            "price_entry": 1.0,
            "consensus_votes": 5,
            "current_state": "idle",
            "paper_only": True,
            "system_state_after": {},
        }
        with tempfile.TemporaryDirectory() as temp_dir:
            enforcer = MODULE.GovernanceEnforcer(
                profile_name="experimental",
                relic_root=Path(temp_dir),
                device_check=device,
            )
            result = enforcer.run_verification_chain(
                "buy", "paper-only observation of TEST", context, prompts
            )
            self.assertEqual(result["final_outcome"], "FULL")
            self.assertEqual(result["step_results"]["step_6_sigil_relic"]["generation_status"], "SIGIL_AND_RELIC_GENERATED")
            self.assertEqual(result["step_results"]["step_7_verify"]["status"], "CONSISTENT")
            self.assertEqual(result["relic"]["action_type"], "buy")
            self.assertEqual(result["relic"]["action_type"], "buy")

    def test_device_resource_report_has_positive_total_memory(self):
        result = MODULE.check_device_resources()
        self.assertGreater(result["details"]["ram_total_gb"], 0)


if __name__ == "__main__":
    unittest.main()
