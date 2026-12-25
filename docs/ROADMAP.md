# Phase 2 Roadmap — pump.fun Paper Trading Desk (zero-burn)

## Status at a glance (verified 2026-12-25: #10/#11 proof gates + ledger + bonding-curve fixture/owner check; `make tests` **564 passed**)
| Lane | State | Grounded fact |
|---|---|---|
| 🧊 Baseline | `main` (PR #13 merge; Dependabot #14–#16) | `aa8a75e` is the frozen pre-lane baseline ancestor — do not force-push or rebase it. `phase2-paper` is the current default branch; `main` remains the older pre-lane snapshot. |
| 📦 Phase 2 — pump.fun | In-progress · parked | Active `paper_desk_simulator.py` (7/12, 0.05 SOL, $6 default); legacy `pumpfun_desk_simulator.py` is the 100x / 600-SOL comparison adapter. No signing/wallet/capital. |
| 🚦 4-lane runner | Implemented · parked | `run_paper.py` + `lanes/*/lane.json` (memecoins, perps, prediction, spot); 7/12 except spot 5/12, $6/lane, $0.20–$0.85, −20%/15%/10%/+8% |
| 🔬 Research x20 | Ready | 20 matrix rows / 10 public posts; validator + 6 tests; report generated |
| 🔬 PMetaTrader DLMM LP | Ready (2026-12-06) | 13 new lane tests (12 + 1 x20 guard); at lane time `tests/` **205** / `make tests` **214**; LEARNINGS.md updated; no x20 change |
| 📝 RGK note (2026-12-06) | Ready | 3 note/linkage tests in `tests/test_rgk_degen_note_discoverability.py`; at note time `tests/` **234** / `make tests` **243**; LEARNINGS.md updated; no x20 change |
| 📝 Frogify Stanford/GrokBot (2026-12-13) | Ready | 3 note/linkage tests in `tests/test_frogify_stanford_note_discoverability.py`; `tests/` **237** / `make tests` **246**; LEARNINGS.md updated; no x20 change |
| 📝 11a Hrundel/0xGenAi adoption (2026-12-15) | Implemented | Holder/topology data path, derived dev-wallet exit, append-only guardian journal; key suite **46** passed / full **289** at 11a time; still paper-only |
| 🔐 #11 ledger + #10 proof gates (2026-12-16) | Implemented (fixtures) | Confirmed-tx hash-chained ledger + three-level recon; replay goldens; go-live conjunction all-red on live bits. `make tests` **398** (380 + 18); `make proof-gates` |
| 🥅 Freeze | Tight-lock slots green (**564 passed** on `make tests` — 546 in `tests/` + 18 paper-desk adapter) | No open slots; do not strip settings to force green |
| 🔒 Guardrails | On (GOVERNANCE) | Paper-only / zero-burn / approval gate before publishing |
| 📁 Parked artifacts | Untracked prompt/audit/JSON artifacts | Not committed; count changes as research is added |

> This index is the current freeze; the historical stage/contract content below is retained
> unchanged. If you want a stricter freeze, say so explicitly and
> `make tests` is the gate (not me editing the tree).

## Rules of this desk (contract)
- [x] Observation only — no trades executed (this run and every run).
- [x] Zero-burn: no API keys, no wallet extensions, no live credentials.
- [x] Read-only data: verified DEX feeds only (DexScreener via RealTradeFeed).
- [x] Multi-bot gate: 12-bot consensus (SCOUT/FILTER/ANALYST/DEV_WATCH/CONVICTION/MOMENTUM/SCALPER/CONTRARIAN/TREND/RESEARCHER/PORTFOLIO/EXECUTOR) — confirmed in code.
- [x] 4-lane runner: `run_paper.py` + `lanes/*/lane.json` (memecoins, perps, prediction, spot); 7/12 except spot 5/12, $6/lane, $0.20–$0.85, −20%/15%/10%/+8%.
- [x] Verbose rollup required: every pair prints per-bot votes, gate rollup, and one stand-down reason.
- [x] Full-suite gate: `make tests` → **564 passed** (546 in `tests/` + 18 paper-desk adapter).
- [x] Smoke gate: `make tests-smoke` → **18 passed / 0 failed**.
- [x] Research gate: `make research-x20` → 20 rows / 10 sources, 0 errors / 0 warnings.
- [x] Verbose logging of votes and stand-down reasons.

## Stage 1 — Current: verbose Phase-2 paper run (this PR)
- `pumpfun_phase2_verbose_run.py`
  - Replaces aggregate-only output with a per-pair verbose rollup.
  - Prints: each bot's kind/score/tag, consent out of 8, `|combined|`,
    gate tag, decision, and **stand-down reason** (consensus_min /
    signal_gate / tag).
  - Live fallback (`RealTradeFeed`) and a deterministic simulation table for
    offline runs with zero credentials.
- `docs/ROADMAP.md`, `PROMPTS.md` run prompt — ready to paste, observation only.
- Green smoke: `make run-nice` (when the `paper` CLI is on PATH; see current verification).

## Stage 2 — Later: new signal API (only if a real spec is supplied)
- A live-trading wallet-extension credential (e.g. Frontrun.pro browser
  extension) is not a repo-compatible signal API.
- If the user supplies an endpoint + payload/response shape, wire it as a new
  env-var-driven source (`FRONTRUN_PRO_API_KEY` style), add one test, and run
  the full `make tests` suite — paper-only, zero-burn.

## Verification snapshot (earlier run; superseded)
- `python3 pumpfun_phase2_verbose_run.py` → 30 observation pairs printed,
  verbose per-bot rollups + stand-down reasons, exit 0.
- Live feed: RealTradeFeed read-only spot pairs (schema: `chain/dex/base/quote/
  liquidity_usd/vol24_usd`) — pump.dev ticket fields (fee/age/narrative) not
  present in spot table; missing fields reported as observed, never fabricated.
- `make research-x20` → 20 matrix rows / 10 unique sources, 0 errors / 0 warnings.
- `make research-x20-report` → writes `research/x20/REPORT.md`.
- `make tests-smoke` → 9 passed / 0 failed.
- `make tests` → 3 failed / 96 passed (99 collected); the 3 failures were the
  intentional Tightened-lock slots in `tests/test_tightened_gates.py` (paper.toml
  / paper-settings.d.ts not stripped). Those slots are now resolved; at that
  time `make tests` was 398 passed / 0 failed (380 in `tests/` + 18 paper-desk adapter).
- `make run-nice` → currently blocked at step 1 in this environment:
  `bun run check` invokes the `paper` CLI, which is not on PATH
  (`/bin/bash: paper: command not found`). The smoke components (18 tests, x20
  validation, simulator) pass; the external Circuit check remains unverified here.
- Local HEAD includes the lane/docs pass (`0e9262a`, `249789f`); `make tests` is 564 passed / 0 failed (546 in `tests/` + 18 paper-desk adapter). Both commits are pushed to `origin/phase2-paper`; this hardening pass (venue floor + honest feeds + owner check) is committed and pushed as the next commit.
