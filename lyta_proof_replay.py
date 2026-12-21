"""Deterministic proof-gate replay: consensus → safety → budget → kill.

Recorded evidence only. Byte-identical decision logs. No live execution.
"""
from __future__ import annotations

import json
import sys
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from consensus_aggregator import ConsensusAggregator, build_production_voters
from lyta_budget import evaluate_budget
from lyta_realized_ledger import ConfirmedTx, KillSwitch, reconcile_intent

GOLDEN_SCENARIOS: tuple[str, ...] = (
    "stand_down_weak_tape",
    "observe_qualified_no_fill",
    "budget_loss_stand_down",
    "recon_mismatch_kill",
    "failed_tx_fee_only",
)

ROOT = Path(__file__).resolve().parent
DEFAULT_GOLDEN = ROOT / "tests" / "fixtures" / "proof_gates"
DECLARATION = "This run is observation only. No trades executed."


def _wallets(n: int, prefix: str) -> list:
    return [f"{prefix}{i:02d}" for i in range(n)]


def healthy_pair() -> dict:
    return {
        "base": "GOBLIN",
        "quote": "SOL",
        "vol24_usd": 4_000_000,
        "liquidity_usd": 5_000_000,
        "fee": 0.002,
        "age_minutes": 60,
        "narrative": "green",
        "holders": 80,
        "holder_count": 80,
        "top10_concentration": 10.0,
        "dev_holdings": 1.0,
        "holder_addresses": _wallets(20, "H"),
        "buyer_wallets": _wallets(12, "B"),
        "change_5m": 6.0,
        "change_24h": 8.0,
        "rug_risk": 0.1,
        "wash_est_pct": 0.0,
        "net_sells_vs_buys_pct": 0.0,
    }


def weak_pair() -> dict:
    return {
        "base": "THIN",
        "quote": "SOL",
        "vol24_usd": 1_000,
        "liquidity_usd": 500,
        "fee": 0.003,
        "age_minutes": 2,
        "narrative": "",
    }


def _confirmed(**overrides) -> dict:
    base = {
        "intent_id": "intent-1",
        "signature": "sig-aaa",
        "slot": 100,
        "status": "confirmed",
        "pre_sol": 100_000_000,
        "post_sol": 47_955_720,
        "pre_token": 0,
        "post_token": 1_000_000_000,
        "fee_lamports": 5_000,
        "rent_lamports": 2_039_280,
        "evidence_ref": "ev-1",
        "consensus_ref": "cs-1",
        "day": "2026-12-16",
        "mint": "Mint1111111111111111111111111111111111111",
        "flow_type": "trade",
    }
    base.update(overrides)
    return base


def scenario_packets() -> dict[str, dict]:
    return {
        "stand_down_weak_tape": {
            "id": "stand_down_weak_tape",
            "pair": weak_pair(),
            "narrative": "",
            "budget": {"latency_s": 0.01, "cost_tokens": 0, "pnl_pct": 0.0},
        },
        "observe_qualified_no_fill": {
            "id": "observe_qualified_no_fill",
            "pair": healthy_pair(),
            "narrative": "green",
            "budget": {"latency_s": 0.01, "cost_tokens": 0, "pnl_pct": 0.0},
        },
        "budget_loss_stand_down": {
            "id": "budget_loss_stand_down",
            "pair": healthy_pair(),
            "narrative": "green",
            "budget": {"latency_s": 0.01, "cost_tokens": 0, "pnl_pct": -0.10},
        },
        "recon_mismatch_kill": {
            "id": "recon_mismatch_kill",
            "pair": healthy_pair(),
            "narrative": "green",
            "budget": {"latency_s": 0.01, "cost_tokens": 0, "pnl_pct": 0.0},
            "intent": {
                "pre_sol": 100_000_000,
                "post_sol": 47_955_720,
                "pre_token": 0,
                "post_token": 1_000_000_000,
            },
            "confirmed": _confirmed(post_sol=47_955_719, signature="sig-mis"),
        },
        "failed_tx_fee_only": {
            "id": "failed_tx_fee_only",
            "pair": weak_pair(),
            "narrative": "",
            "budget": {"latency_s": 0.01, "cost_tokens": 0, "pnl_pct": 0.0},
            "intent": {
                "pre_sol": 100_000_000,
                "post_sol": 99_995_000,
                "pre_token": 0,
                "post_token": 0,
            },
            "confirmed": _confirmed(
                signature="sig-fail",
                status="failed",
                post_sol=99_995_000,
                post_token=0,
                fee_lamports=5_000,
                rent_lamports=0,
            ),
        },
    }


def _signals_out(signals: Iterable[Any]) -> list:
    rows = []
    for s in signals:
        rows.append(
            {
                "name": s.name,
                "kind": s.kind,
                "score": s.score,
                "tag": s.tag,
                "missing": s.missing,
            }
        )
    return rows


def replay_packet(packet: dict) -> dict:
    agg = ConsensusAggregator(build_production_voters())
    pair = packet["pair"]
    narrative = packet.get("narrative", "") or pair.get("narrative", "")
    raw = agg.consensus(pair, narrative)
    consensus = {
        "consent": raw["consent"],
        "consent_min": raw["consent_min"],
        "signal_gate": raw["signal_gate"],
        "combined_score": raw["combined_score"],
        "tag": raw["tag"],
        "narrative": raw["narrative"],
        "qualified": raw["qualified"],
        "decision": raw["decision"],
        "signals": _signals_out(raw["signals"]),
    }
    b = packet.get("budget") or {}
    budget = evaluate_budget(
        float(b.get("latency_s", 0.0)),
        int(b.get("cost_tokens", 0)),
        b.get("pnl_pct", 0.0),
    )
    kill = KillSwitch()
    recon_ok = True
    if packet.get("intent") and packet.get("confirmed"):
        tx = ConfirmedTx(**packet["confirmed"])
        recon = reconcile_intent(packet["intent"], tx, kill)
        recon_ok = recon.ok
    if kill.tripped:
        action = "kill"
    elif packet.get("confirmed", {}).get("status") == "failed" and recon_ok:
        action = "failed-tx"
    elif budget["verdict"] == "stand-down":
        action = "budget-stand-down"
    elif consensus["qualified"]:
        action = "observe-qualified"
    else:
        action = "stand-down"
    return {
        "id": packet["id"],
        "action": action,
        "execution": "none",
        "observation_only": True,
        "declaration": DECLARATION,
        "consensus": consensus,
        "budget": budget,
        "kill_switch": {"tripped": kill.tripped, "reason": kill.reason},
        "safety": {
            "qualified": bool(consensus["qualified"]),
            "kill": kill.tripped,
            "budget_verdict": budget["verdict"],
        },
    }


def replay_scenario(name: str) -> dict:
    packets = scenario_packets()
    if name not in packets:
        raise KeyError(name)
    return replay_packet(packets[name])


def canonical_decision_log(obj: dict) -> bytes:
    return (
        json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
        + "\n"
    ).encode("utf-8")


def write_goldens(directory: Path | None = None) -> None:
    directory = Path(directory or DEFAULT_GOLDEN)
    directory.mkdir(parents=True, exist_ok=True)
    for name in GOLDEN_SCENARIOS:
        path = directory / f"{name}.json"
        path.write_bytes(canonical_decision_log(replay_scenario(name)))


def check_goldens(directory: Path | None = None) -> int:
    directory = Path(directory or DEFAULT_GOLDEN)
    failed = 0
    for name in GOLDEN_SCENARIOS:
        path = directory / f"{name}.json"
        got = canonical_decision_log(replay_scenario(name))
        expected = path.read_bytes()
        if got != expected:
            print(f"GOLDEN_MISMATCH {name}")
            failed += 1
        else:
            print(f"GOLDEN_OK {name}")
    return failed


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    directory = DEFAULT_GOLDEN
    if "--golden" in argv:
        i = argv.index("--golden")
        directory = Path(argv[i + 1])
    if "--check-golden" in argv:
        i = argv.index("--check-golden")
        directory = Path(argv[i + 1])
        n = check_goldens(directory)
        return 0 if n == 0 else 1
    if "--write-golden" in argv:
        write_goldens(directory)
        print(f"wrote goldens -> {directory}")
        return 0
    print(DECLARATION)
    n = check_goldens(directory)
    return 0 if n == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
