"""Issue #10: proof gates — deterministic replay, goldens, go-live conjunction.

Paper-only. Recorded evidence only. No live execution.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from lyta_go_live_gate import GO_LIVE_REQUIRED, evaluate_go_live
from lyta_proof_replay import (
    GOLDEN_SCENARIOS,
    canonical_decision_log,
    replay_packet,
    replay_scenario,
)

ROOT = Path(__file__).resolve().parents[1]
GOLDEN_DIR = ROOT / "tests" / "fixtures" / "proof_gates"
FAILURE_CATALOG = GOLDEN_DIR / "failure_paths.json"


def test_five_golden_scenarios_are_named():
    assert GOLDEN_SCENARIOS == (
        "stand_down_weak_tape",
        "observe_qualified_no_fill",
        "budget_loss_stand_down",
        "recon_mismatch_kill",
        "failed_tx_fee_only",
    )


@pytest.mark.parametrize(
    "name",
    [
        "stand_down_weak_tape",
        "observe_qualified_no_fill",
        "budget_loss_stand_down",
        "recon_mismatch_kill",
        "failed_tx_fee_only",
    ],
)
def test_replay_byte_identical_to_golden(name):
    path = GOLDEN_DIR / f"{name}.json"
    assert path.is_file(), path
    expected = path.read_bytes()
    got = canonical_decision_log(replay_scenario(name))
    assert got == expected


def test_replay_never_executes_a_trade():
    for name in GOLDEN_SCENARIOS:
        log = replay_scenario(name)
        assert log["execution"] == "none"
        assert log["observation_only"] is True
        assert "This run is observation only. No trades executed." in log["declaration"]


def test_decision_log_has_no_wall_clock():
    blob = canonical_decision_log(replay_scenario("stand_down_weak_tape")).decode("utf-8")
    lowered = blob.lower()
    for banned in ("timestamp", "datetime", "now(", "wall_clock"):
        assert banned not in lowered


def test_failure_path_catalog_points_at_existing_tests():
    catalog = json.loads(FAILURE_CATALOG.read_text(encoding="utf-8"))
    assert catalog["title"] == "phase-failure-paths"
    missing = []
    for phase, paths in catalog["phases"].items():
        assert paths, phase
        for rel in paths:
            if not (ROOT / rel).is_file():
                missing.append(rel)
    assert missing == []


def test_go_live_gate_is_conjunctive_and_not_all_green():
    report = evaluate_go_live()
    assert report["required"] == list(GO_LIVE_REQUIRED)
    assert report["all_green"] is False
    assert report["mainnet_conversation"] is False
    # Fixture lanes may already be green; live/devnet lanes must not be asserted.
    assert report["evidence"]["probe_passed"] is False
    assert report["evidence"]["chain_reader_real_evidence"] is False
    assert report["evidence"]["issue8_9_real_inputs"] is False
    assert report["evidence"]["issue7_observed_accounting"] is False
    assert report["evidence"]["devnet_roundtrip_and_failure_drills"] is False


def test_cli_check_and_write_goldens(tmp_path):
    from lyta_proof_replay import check_goldens, main, replay_scenario, write_goldens

    assert check_goldens(GOLDEN_DIR) == 0
    assert main(["--check-golden", str(GOLDEN_DIR)]) == 0
    dest = tmp_path / "goldens"
    write_goldens(dest)
    assert (dest / "observe_qualified_no_fill.json").is_file()
    assert main(["--golden", str(dest), "--write-golden"]) == 0
    assert main(["--check-golden", str(dest)]) == 0
    (dest / "stand_down_weak_tape.json").write_bytes(b"{}\n")
    assert check_goldens(dest) == 1
    with pytest.raises(KeyError):
        replay_scenario("not-a-scenario")


def test_replay_packet_kill_on_mismatch():
    packet = {
        "id": "pkt-mismatch",
        "pair": {"base": "X", "quote": "SOL", "vol24_usd": 1000, "liquidity_usd": 1000},
        "narrative": "",
        "budget": {"latency_s": 0.01, "cost_tokens": 0, "pnl_pct": 0.0},
        "intent": {
            "pre_sol": 100,
            "post_sol": 90,
            "pre_token": 0,
            "post_token": 1,
        },
        "confirmed": {
            "intent_id": "pkt-mismatch",
            "signature": "sig-mis",
            "slot": 1,
            "status": "confirmed",
            "pre_sol": 100,
            "post_sol": 89,
            "pre_token": 0,
            "post_token": 1,
            "fee_lamports": 1,
            "rent_lamports": 0,
            "evidence_ref": "ev",
            "consensus_ref": "cs",
            "day": "2026-12-16",
            "mint": "Mint",
            "flow_type": "trade",
        },
    }
    log = replay_packet(packet)
    assert log["kill_switch"]["tripped"] is True
    assert log["action"] == "kill"
    assert log["execution"] == "none"
