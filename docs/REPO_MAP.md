# Repo map — canonical, legacy, and experiment surfaces

> Paper-only throughout. This map says where things belong so the repo root
> stops reading like a dump of every run. **No file moves happen without
> a reference search** (`pumpfun_guardian.py` writes guardian results by path,
> SKILL.md and the nightclose JSON reference `research/artifacts/` paths,
> and docs/tests link many filenames directly).

## External repo snapshot (2026-12-17)

| Item | Verified value |
|---|---|
| URL | https://github.com/Kubo-cmd/lyta-grokbot-multi |
| Visibility | PUBLIC |
| License | MIT |
| Default branch | `phase2-paper` |
| Created | 2026-11-04T00:05:57Z |
| Last push (remote) | 2026-12-17T00:14:14Z |
| Stars / forks / watchers | 0 / 0 / 0 |
| Open issues | 0 |
| Description | "LYTA Trading Desk — OpenBot platform with 12 agents, paper-only trading simulation" |
| Canonical name | **LYTA Trading Desk** ("Grok Bot" = control plane; "pump.fun" = Phase 2 market) |
| Topics | multi-agent, paper-trading, pump-fun, simulator, solana, trading-bot |
| Primary language | Python (repo page also shows HTML/JS/Makefile/Shell/TypeScript) |
| Top contributor | Kubo-cmd (88 contributions) |
| External reference reviewed | [RitOnchain/pitcall](https://github.com/RitOnchain/pitcall) — MIT voice-first paper desk; no live/on-chain/pump.fun; see `docs/PITCALL_REFERENCE.md` |

The GitHub default branch was switched to `phase2-paper` on 2026-12-17 so the
public page shows the current 564-test pass. `main` remains the older
snapshot; fast-forwarding it requires an explicit merge/go. The last push includes
`e08383f`, `136fa1d`, and the docs update; the lane/docs pass is `0e9262a` +
`249789f`, pushed to `origin/phase2-paper` at 2026-12-16T22:38:52-08:00.
The `gh` description above is the repo metadata. Canonical name: **LYTA
Trading Desk** — "Grok Bot" is the control-plane platform and "pump.fun" is
the Phase 2 market. The About field was updated 2026-12-16 to this name.

## Canonical entrypoints (start here)

| Surface | Path | Notes |
|---|---|---|
| Verified results | `RESULTS.md` | What was run, what it does not claim |
| Safety/freeze rules | `GOVERNANCE.md`, `FREEZE_LOCK.md` | Approval gate; historical freeze record |
| Quick start | `GET_STARTED.md` | Circuit prompt + local simulator |
| Active paper desk | `paper_desk_simulator.py` | Frozen 7/12, 0.05 SOL Phase 2 desk; −18% trigger / 15% trailing; tightened gates 35%/50 |
| 4-lane paper runner | `run_paper.py` + `lanes/*/lane.json` | 7/12 (spot 5/12), $6/lane, $0.20–$0.85, −20%/15%/10%/+8% |
| Gate demo | `consensus_aggregator.py` | QUALIFIED BUY only on scan #3 |
| Fair-value replay | `paper_fair_value.py` | Deterministic replay (`--demo`) |
| Test suite | `tests/`, `test_paper_desk_simulator.py` | `make tests` → 564 passed (546 + 18) |
| CI | `.github/workflows/ci.yml` | tests + check-repo (TS/JS + guard) + guard + x20 + secret scan + proof-gates |
| Research matrix | `research/x20/` | 20 rows / 10 sources, `make research-x20` |
| Research notes | `research/notes/` | Claim checks (RGK, PMetaTrader, Athrix, Frogify/Stanford) |
| Agent workspace | `lyta-grok-desk/` | OpenBot TS agents + `paper.toml` |
| Standalone go-live gates | `lyta_mint_safety.py`, `lyta_kill_switch.py`, `lyta_loss_budget.py`, `lyta_identity_consensus.py`, `lyta_evidence_contract.py` | Fixture / specified-not-wired #4/#5/#7/#8/#9. Not imported by runners. Live bits stay False. |

## Legacy / adapters (keep, labeled)

| Surface | Path | Notes |
|---|---|---|
| 100x comparison adapter | `pumpfun_desk_simulator.py` | 100x / 600 SOL legacy adapter — **not** the Phase 2 quick start |
| Dashboard | `web_dashboard.py` | Guard-gated runner (`make guard` e2e) |
| Platform comparison | `ARCHITECTURE.md`, `docs/` | Grok Bot vs OpenBot history |

## Experiments and tracked outputs (historical evidence)

Root-level seed CSVs (`seed*_v10.csv`, `v10_tuning_baseline.csv`), guardian
result dumps (`pumpfun_guardian_results_*.json`), and reverse-engineer rounds
(`research/artifacts/round_*.json`) are **tracked historical outputs**.
They are evidence for past runs, not entrypoints. New dumps of these shapes
are now git-ignored (see `.gitignore`); summaries belong in `research/notes/`.

## Where they live now

- Guardian results: `research/artifacts/pumpfun_guardian_results_<run_id>.json`
- Reverse rounds: `research/artifacts/round_<ts>.json`
- Seed/tuning CSVs: `research/artifacts/seed*_v10.csv`, `v10_tuning_baseline.csv`

The paths are referenced by `pumpfun_guardian.py`, `pumpfun_reverse_engineer.py`,
`pumpfun_phase2_reverse.py`, `pumpfun_paper_gate.py`, `SKILL.md`, the nightclose
JSONs, and `tests/test_guardian_cli.py`. Keep new dumps in `research/artifacts/`
or ignored locations; summarize in `research/notes/`.

## Local-only (ignored, never commit)

`*.log` run logs, `.cache/`, `scratch/`, `config/` overrides, `.pytest_cache/`,
`lyta-grok-desk/node_modules/`, `.paper/` state, generated `*.d.ts`, and
`pumpfun_pipeline_output/state.json`. Regenerable or machine-local by design.

## Where new work goes

- New desk behavior → canonical entrypoints above + tests in `tests/`
- New claim checks → `research/notes/` + index row + discoverability test
- New generated outputs → ignored paths; summarize in a research note
- Anything live/capital/signing → **not in this repo** (see `GOVERNANCE.md`)
