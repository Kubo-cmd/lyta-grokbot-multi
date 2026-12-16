"""Go-live gate: every required evidence bit must be green at once.

None of these flags is a mainnet authorization. A False bit blocks
any mainnet conversation. Fixture-proven lanes may be True; live
lanes stay False until observed evidence exists.
"""
from __future__ import annotations

from typing import Dict


GO_LIVE_REQUIRED = (
    "probe_passed",
    "chain_reader_real_evidence",
    "issue8_9_real_inputs",
    "issue7_observed_accounting",
    "devnet_roundtrip_and_failure_drills",
    "ledger_reconciles_to_lamport",
    "replay_deterministic",
)


def evaluate_go_live() -> Dict:
    evidence = {
        "probe_passed": False,
        "chain_reader_real_evidence": False,
        "issue8_9_real_inputs": False,
        "issue7_observed_accounting": False,
        "devnet_roundtrip_and_failure_drills": False,
        # Fixture-proven in tests/test_realized_pnl_ledger.py — not a live wallet.
        "ledger_reconciles_to_lamport": True,
        # Fixture-proven in tests/test_proof_gates.py golden diffs.
        "replay_deterministic": True,
    }
    all_green = all(bool(evidence[k]) for k in GO_LIVE_REQUIRED)
    return {
        "required": list(GO_LIVE_REQUIRED),
        "evidence": evidence,
        "all_green": all_green,
        "mainnet_conversation": False,
        "declaration": "This run is observation only. No trades executed.",
    }
