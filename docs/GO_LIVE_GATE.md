# Go-live gate — evidence, not assertion

Paper-only until every bit below is green **at the same time**.
A single False bit blocks any mainnet conversation. None of this
authorizes live capital, signing, or wallet import.

See GitHub issues #10 (proof gates) and #11 (P&L reconciliation).

## Required evidence bits

| Bit | Meaning | Current |
|---|---|---|
| `probe_passed` | Live probe of the chain/read path passed | **False** |
| `chain_reader_real_evidence` | Chain reader sources real confirmed evidence | **False** |
| `issue8_9_real_inputs` | #8/#9 wired with real inputs (not placeholders) | **False** |
| `issue7_observed_accounting` | #7 wired with observed accounting | **False** |
| `devnet_roundtrip_and_failure_drills` | Devnet round-trip **and** failure drills passed | **False** |
| `ledger_reconciles_to_lamport` | Confirmed-tx ledger reconciles at 1 lamport (fixture suite) | Fixture-true |
| `replay_deterministic` | Recorded evidence replays to byte-identical goldens | Fixture-true |

Conjunction: `all_green` is True only if every bit is True.
`mainnet_conversation` stays False in code even then — a human
approval gate in `GOVERNANCE.md` is still required.

## What #11 records

- Realized P&L comes only from confirmed balance deltas.
- Append-only, hash-chained ledger per confirmed transaction.
- Three recon levels: intent vs pre/post (mismatch kills), position
  round-trip (fees/rent = costs, remainder = inventory at cost), day
  vs wallet (external flows are flows, never P&L).
- Paper P&L is labeled `PAPER_MARK — not realized` and cannot mix in.

## What #10 adds on top of existing CI

CI already runs tests, the paper-only guard, x20, and a secret scan
(Dec 6–7). Remaining proof meaning:

- Deterministic replay through consensus → safety → loss budget → kill
  with byte-identical decision logs.
- Five golden scenarios (stand-down, observe-qualified, budget loss,
  recon kill, failed tx).
- Failure-path catalog collected from each phase.
- CI job: replay, golden-diff, safety-module coverage floor.

## Standalone gates (#4/#5/#7/#8/#9)

Fixture-only / specified-not-wired modules exist in-tree. They do **not**
flip `issue8_9_real_inputs` or `issue7_observed_accounting`. Those bits stay
False until the modules are wired with real chain/wallet inputs.

| Issue | Module | Status |
|---|---|---|
| #4 | `lyta_mint_safety.py` | Fixture-only, fail-closed, not wired |
| #5 | `lyta_kill_switch.py` | File-backed halt/arm, not wired |
| #7 | `lyta_loss_budget.py` | Verified-equity caps, not wired |
| #8 | `lyta_identity_consensus.py` | 12 identities, 7 on one side, not wired |
| #9 | `lyta_evidence_contract.py` | Same mint/pool/source or abstain, not wired |

`lyta_realized_ledger.KillSwitch` remains the in-memory replay switch.
`lyta_budget.py` remains the latency/cost/pnl taste-and-optimize ledger.
Neither is replaced by these modules.

## Reproduce

```bash
make tests
make proof-gates
python3 -c "from lyta_go_live_gate import evaluate_go_live; print(evaluate_go_live())"
```

This run is observation only. No trades executed.
