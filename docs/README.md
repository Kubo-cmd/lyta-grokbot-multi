# 📖 Documentation Index

This workspace contains the **grok bot trading desk** — a paper-only
trading desk built on OpenBot (local agent execution) + Grok Bot (server router)
+ Paper Papertrade SDK. **Paper-only. No live capital.**

## 📋 Core Documentation

| Document | Purpose |
|----------|---------|
| [`PAPER_COMPLETE.md`](PAPER_COMPLETE.md) | Paper run status, frozen rules, v3 evidence log |
| [`REPO_MAP.md`](REPO_MAP.md) | Canonical vs legacy vs experiment map; where new files belong |
| [`STRATEGY_FINALIZE.md`](STRATEGY_FINALIZE.md) | The "bet" document — entry/exit strategy spec |
| [`CAUSAL-GUARD.md`](CAUSAL-GUARD.md) | Causality policy: pre-trade features, no target/verdict leaks |
| [`GO_LIVE_GATE.md`](GO_LIVE_GATE.md) | Conjunction of evidence bits before any mainnet conversation |
| [`MULTI_VERSION_REPORT.md`](MULTI_VERSION_REPORT.md) | Version comparison (v2/v3/v9/v10) |
| [`comparison_showcase.md`](comparison_showcase.md) | Comparison framework showcase |
| [`PITCALL_REFERENCE.md`](PITCALL_REFERENCE.md) | External voice-first paper-desk reference: verified scope, reusable patterns, what not to copy |

## 🔬 Research target (x20, read-only)

The x20 research target maps ten public X posts into a 20-row decision matrix.
It is observation-only and paper-only; no trades, wallets, or signing.

| Document | Purpose |
|----------|---------|
| [`../research/x20/REPORT.md`](../research/x20/REPORT.md) | Generated decision report: status, fit, evidence, risks, next steps |
| [`../research/x20/matrix.csv`](../research/x20/matrix.csv) | 20 candidate rows across 10 public posts |
| [`../research/x20/sources.json`](../research/x20/sources.json) | Post metadata, correction notes, and source ledger |
| [`../research/x20/validator.py`](../research/x20/validator.py) | Structural validator (`make research-x20`) |
| [`../research/x20/build_report.py`](../research/x20/build_report.py) | Report builder (`make research-x20-report`) |

## 🤖 Agent Documentation

| Document | Purpose |
|----------|---------|
| [`lyta-grok-desk/AGENTS.md`](lyta-grok-desk/AGENTS.md) | 10 OpenBot agent workspace overview |
| [`lyta-grok-desk/paper.toml`](lyta-grok-desk/paper.toml) | Paper papertrade config + agent definitions |
| [`lyta-grok-desk/BOT-COMPARE.md`](lyta-grok-desk/BOT-COMPARE.md) | OpenBot vs Grok Bot yes/no contrast |
| [`lyta-grok-desk/DESCRIPTION.md`](lyta-grok-desk/DESCRIPTION.md) | Agent workspace description |
| [`lyta-grok-desk/grok_team.py`](lyta-grok-desk/grok_team.py) | Paper team routing + lint-rule self-check (no live capital) |

## 🛠️ Scripts

| Script | Purpose |
|--------|---------|
| [`test_paper_desk_simulator.py`](test_paper_desk_simulator.py) | Module resolution test |
| [`../tests/test_research_x20.py`](../tests/test_research_x20.py) | x20 matrix/report validation tests (6) |
| [`../tests/test_meteora_lp_research.py`](../tests/test_meteora_lp_research.py) | PMetaTrader DLMM LP lane: 12 arithmetic + 1 x20 guard (13) |
| [`../tests/test_telemetry.py`](../tests/test_telemetry.py) | Causal-guard + eval-builder regression tests |
| [`../tests/test_tightened_gates.py`](../tests/test_tightened_gates.py) | Tightened-lock tests (9) |
| [`../tools/telemetry.py`](../tools/telemetry.py) | Observation-only JSONL run/trace recorder |
| [`../tools/make_eval_dataset.py`](../tools/make_eval_dataset.py) | Sliding-window paper eval dataset builder (causal guard) |
| [`scripts/multi_version_runner.py`](scripts/multi_version_runner.py) | Multi-version comparison runner |
| [`scripts/reward_tracker.py`](scripts/reward_tracker.py) | Agent performance reward tracker |

> `make tests` runs the full suite (398 passed: 380 in `tests/` + 18 paper-desk adapter).
> `make tests-smoke` runs the 18-test simulator suite and is the green health check used by `make run-nice`.

## 📦 Configuration

| File | Purpose |
|------|---------|
| [`config/bot_versions_config.json`](config/bot_versions_config.json) | v2/v3/v9/v10 tightener configs |
| [`config/your_run_config.json`](config/your_run_config.json) | Current run configuration |
| [`lyta-grok-desk/tsconfig.json`](lyta-grok-desk/tsconfig.json) | TypeScript build config |

## 🎯 Version Selector

| Version | Description | Config |
|---------|-------------|--------|
| `v10_tuned` | Tighter stops, better trails, higher conviction | `PO_STOP_LOSS=0.82, PO_TRAIL=3.0, PO_MIN_BUYS=4, PO_MAX_POOL_FEE=0.04, PO_POSITION_MULT=1.2, PO_ENTRY_MAX=72` |
| `v9` | Previous version (historical) | `PO_STOP_LOSS=0.82, PO_TRAIL=3.0, PO_MIN_BUYS=4, PO_MAX_POOL_FEE=0.04, PO_POSITION_MULT=1.2, PO_ENTRY_MAX=72` |
| `v2` | Balanced / best activity | `PO_STOP_LOSS=0.9, PO_TRAIL=3.0, PO_ENTRY_MIN=10, PO_ENTRY_MAX=75, PO_MIN_BUYS=4, PO_MAX_POOL_FEE=0.04, PO_POSITION_MULT=1.5` |

Switch via `config/bot_versions_config.json` in repo root.
