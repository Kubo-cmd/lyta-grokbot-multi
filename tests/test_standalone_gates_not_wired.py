"""Standalone #4/#5/#7/#8/#9 must not be imported by live or paper runners."""

from __future__ import annotations

from pathlib import Path

from lyta_go_live_gate import evaluate_go_live

ROOT = Path(__file__).resolve().parents[1]
MODULES = (
    "lyta_identity_consensus",
    "lyta_evidence_contract",
    "lyta_mint_safety",
    "lyta_kill_switch",
    "lyta_loss_budget",
)
RUNNERS = (
    "paper_run.py",
    "paper_desk_simulator.py",
    "pumpfun_desk_simulator.py",
    "pumpfun_adapter.py",
    "lyta_proof_replay.py",
    "consensus_aggregator.py",
    "lyta-grok-desk/index.ts",
    "lyta-grok-desk/_trader_agent.ts",
    "lyta-grok-desk/_signal_agent.ts",
    "lyta-grok-desk/_risk_agent.ts",
    "lyta-grok-desk/_scout_agent.ts",
    "lyta-grok-desk/_trencher_agent.ts",
)


def test_modules_declare_not_wired() -> None:
    import lyta_evidence_contract
    import lyta_identity_consensus
    import lyta_kill_switch
    import lyta_loss_budget
    import lyta_mint_safety

    for mod in (
        lyta_identity_consensus,
        lyta_evidence_contract,
        lyta_mint_safety,
        lyta_kill_switch,
        lyta_loss_budget,
    ):
        assert mod.WIRED_INTO_RUNNER is False
        assert "observation only" in mod.DECLARATION


def test_runners_do_not_import_standalone_gates() -> None:
    for rel in RUNNERS:
        text = (ROOT / rel).read_text(encoding="utf-8")
        for name in MODULES:
            assert name not in text, f"{rel} imports or mentions {name}"


def test_go_live_bits_stay_false() -> None:
    report = evaluate_go_live()
    assert report["all_green"] is False
    assert report["mainnet_conversation"] is False
    bits = report["evidence"]
    assert bits["issue8_9_real_inputs"] is False
    assert bits["issue7_observed_accounting"] is False
    assert bits["probe_passed"] is False
    assert bits["chain_reader_real_evidence"] is False
    assert bits["devnet_roundtrip_and_failure_drills"] is False
