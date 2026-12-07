# FREEZE LOCK — pump.fun Phase 2 paper desk (observation only)

**This run is observation only. No trades executed.**

**Status: FINAL — paper freeze closed after user approval (2026-11-16).**
Filter-sensitivity probe executed on the frozen 24-candidate pool (V0 baseline /
V1 loose / V2 looser / V3 tight). Remote stays PRIVATE unless user approval.

**Update (2026-12-07):** PR #13 merged `phase2-paper` into `main`; Dependabot
PRs #14–#16 merged after it. The snapshot below is the historical
2026-12-01 record and is kept unchanged.

## 1. Freeze state (as of commit 636c8d7)
- **Remote (2026-12-01):** `origin/main` / `origin/phase2-paper` are **PUBLIC**
  (`Kubo-cmd/lyta-grokbot-multi`; GitHub shows 0 stars / 0 forks / 0 watchers, 11
  open issues, MIT, default branch `main`). `SECURITY.md` footnote: "This repo is
  PUBLIC (open GitHub). Mirror allowed with attribution."
- **HEAD (2026-12-01):** local branch `phase2-paper` = `aa8a75e` (1 ahead of
  `origin/phase2-paper` = `5bcb15e`); `main` = `5bcb15e`.
- **Freeze snapshot `084334d` is 4 commits stale** (084334d → b76fb3a → 4fc6d0 →
  8cb7d10 → 5bcb15e → aa8a75e).
- **Worker tree (2026-12-01):** `index.ts` and `DESCRIPTION.md` carry uncommitted
  "Circuit→Paper"/"Papertrade→Paper Papertrade" diffs (phase2-paper branch work);
  `paper.toml` is untracked (new, never committed). All of the above is
  UNCOMMITTED — protected files (`paper.toml/index.ts/DESCRIPTION.md`) are
  unchanged at HEAD; nothing committed or pushed.
- **Last committed freeze set:**
  - `b7d3cbd` — Route B: pump.fun Phase 2 zero-burn calibrated paper run
  - `636c8d7` — adapter extension (`pumpfun_phase2_adapter_ext_run.py`) + comparison report (`PAPER_COMPARE_ROUTE_B_ADAPTER.md`)
- **New evidence appended (round 9, observation only):** `p2adapter_ext_20261115_181248.log` — 24 candidates screened, 0 gate-qualified, 0 paper fills, $0.00 P&L, 100% stand-down, exit 0.

## 2. Freeze-safe lanes (all complete)

| # | Lane | Deliverable | Verified |
|---|---|---|---|
| 1 | Freeze wrap | local freeze record | ✅ |
| 2 | Extend adapter path to real pump.fun candidates | `pumpfun_phase2_adapter_ext_run.py` (compile OK, run exit 0, **24 candidates**, 0 qualified, 0 fills, observation-only/zero-burn) | ✅ |
| 3 | Comparison report | `PAPER_COMPARE_ROUTE_B_ADAPTER.md` | ✅ |
| 4 | README/lock-in | this document | ✅ |

## 3. Observation-only / zero-burn declaration

- **This run is observation only. No trades executed.**
- Paper-only framing: no live capital, no live Grok Bot workshop execution, no live exchange writes.
- `PAPER_ROUTE_B_FINAL.md` — 6 candidates screened, 0 gate-qualified, 0 paper fills, $0.00 P&L, 0 stand-down reasons (beyond gate), zero-burn.
- Test gate: `python3 -m pytest tests/ -v --cache-clear` → exit 1 (28 passed, 3 failed — pre-existing Tightened-lock asserts on `lyta-grok-desk/paper.toml` / `paper-settings.d.ts`; **freeze: leave that lock, do not strip settings to go green**).
- Current check (2026-12-04): `make tests` → 3 failed / 96 passed (99 collected); same three Tightened-lock slots. `make tests-smoke` → 9 passed / 0 failed; `make research-x20` → 20 rows / 10 sources.

## 4. Variant filter decision (V0/V1/V2/V3), evidence from the verified engine
Probe: 24 frozen-candidate pool, gates V0=8/0.35 (frozen baseline), V1=7/0.25,
V2=6/0.20 (loosened), V3=8/0.50.
- V0, V3 → 0 qualified (baseline holds: 100% stand-down).
- V1 (7/0.25) → ApeCoin/Etherion/Ovation reach 7/8 buy votes with |score| 0.24–0.28;
  loosening the vote floor from 8 to 7 lets 3 green candidates into the qualified
  set — every one still tagged `hidden_liquidity` (liq < vol×2).
- V2 (6/0.20) → same 3 candidates remain the only qualified rows; all carry the
  `hidden_liquidity` stand-down tag.
- Structural ceiling: no candidate in this pump.dev-format pool can ever reach
  8 buy votes (max observed = 7), so under the frozen **consensus_min=8 floor
  the pool is structurally stand-down**, independent of the score floor.
Conclusion: the "different filter" that can at all qualify rows on this pool is a
loosened vote floor (V2: CONSENSUS_MIN=6, SIGNAL_GATE=0.20), and even then
it is 20 qualified candidates carrying an unresolved hidden-liquidity tag (V1
loose 7/0.25 → 15 qualified; V3 tight 8/0.50 → 0).

- **Decision gate status (2026-11-15, user-approved):** commit `b76fb3a`
  (Phase 2 simulator + Paper Builder prompt) pushed to origin/main; freeze
  record corrected to the verified frozen probe log (V0 0/60, V1 15/45, V2 20/40,
  V3 0/60).
- **No further commits/pushes** until the user approves.
- Next trigger (if approved): reopen the freeze and run additional paper rounds
  (20+ positions) before any fine-tuning; MIN_LIQ revisit ($50k→$20k) only if
  more trades are desired.
- Pattern status: **NOT yet established** — 100% stand-down across all scored
  candidates (consensus_min + signal_gate + hidden_liquidity); no tradable
  pattern emerged during the paper window.

## 7. Extended rounds — cumulative evidence (zero-burn, no trade executed)

| Round | Pool size | Gate | Qualified | Stand-down | Fills | P&L |
|---|---|---|---|---|---|---|
| 9 | 45 | V0 frozen (8/0.35) | 0 | 45 | 0 | $0.00 |
| 10 | 24 | V2 looser (6/0.20) | 3 | 21 | 0 | $0.00 |
| 11 | 45 | V2 looser (6/0.20) | 14 | 31 | 0 | $0.00 |
| 12 | 60 | V0 frozen (8/0.35) | 0 | 60 | 0 | $0.00 |
| 12 | 60 | V1 loose (7/0.25) | 15 | 45 | 0 | $0.00 |
| 12 | 60 | V2 looser (6/0.20) | 20 | 40 | 0 | $0.00 |
| 12 | 60 | V3 tight (8/0.50) | 0 | 60 | 0 | $0.00 |

Logs: `round10_v2_20261115.log`, `round11_v2_20261115.log`,
`round11_baseline_20261115.log`, `round12_v2_20261115.log`,
`round12_baseline_20261115.log`.

### 7a. 2026-12-05 extended adapter run (Round 13) — 60-candidate pool

Log: `p2adapter_ext_20261205_173213.log` (exit 0; observation only, zero-burn).
Cross-check: `pumpfun_phase2b_filterprobe.py` reproduces V0=0/60, V1=0/60,
V2=18/60 (log `p2filterprobe_20261205.log`, exit 0).
Gate: 8 distinct A3b votes; `CONSENSUS_MIN=7`; `SIGNAL_GATE=0.35`.
Result: `candidates=60 gate_qualified=0 paper_executed=0 paper_pnl=+0.0000 paper_trades=0`.
Stand-down: `consensus_min:31, consensus_min; signal_gate:2,
consensus_min; signal_gate; tag:27` (27 rows carry `hidden_liquidity`).
Consent ceiling: 6/7; 20 candidates reach 6/7. No candidate reaches 7/8.
At 6/0.20, 18 of the 20 qualify and all 18 are untagged (scores +0.485 to
+0.562); the other two 6/7 rows are `hidden_liquidity` and below the 0.20
gate (Obfus/OBF +0.160, Alchem/ALM +0.174). The only floor that qualifies
anything is 6-of-8, not 7-of-8.

Superseded note: the 2026-11-15 §7 rows (V1 15/45, V2 20/40) are not
reproducible with the current build (V1=0, V2=18). Do not use those older
rows for the current decision. The structural finding is unchanged: at the
desk's 7-of-8 floor this pool is a stand-down; a loosened 6-of-8 floor is a
separate gate decision, not a calibration of the frozen 7/8 baseline.

Round 13 status: decision gate OPEN (2026-12-05). The Round 12 closure
further below is historical. Evidence: 0/60 at the frozen 7/8 floor; 20
candidates reach 6/7; 18 clear 6/0.20 and are untagged. No commit/push;
local evidence only.

- **Round 13 lever note:** the binding constraint is the 7/8 consent floor,
  not MIN_LIQ. At 6/0.20 the pool admits 18 untagged candidates; a MIN_LIQ
  revisit would not change that. Any 7→6 change is a separate gate decision,
  not a calibration.
- **Round 13 recommendation:** C — STOP at the frozen 7/8 floor. The 6/0.20
  18-row set is not a substitute for the frozen gate; admitting it is a gate
  decision, not a paper experiment. A (20+ more rounds) remains the only
  path to a new sample; B (MIN_LIQ) is not the lever.

**Structured finding (2026-11-15; historical — superseded for the
60-candidate pool by §7a above):** under the frozen V0 baseline
the pool is structurally stand-down (max consent 7/8 vs required 8). Under
the loosened V2 floor the qualified set GROWS with sample size (15/45 under
V1 loose; 20/40 under V2 looser; both on the frozen 60-candidate pool), but every
qualified row sits at the consent ceiling (7 vs 6/7 floor) AND carries
`hidden_liquidity` (liquidity < 2× vol24h). The loose floor does not find healthy
liquidity — it finds green-ish candidates with thin depth. No tradable pattern
established from paper evidence; zero trades executed across 200+ candidate
screenings.

- **Round 12 decision gate — final (historical):** CLOSED after approval. Commit
  `b76fb3a` (+ freeze lock update) is on origin/main. Zero trades executed;
  no tradable pattern; repo stays private pending further user approval.
- **Recommended: Option C — STOP.** Close the paper freeze with the
  documented conclusion (no tradable pattern; flexible floor confirms the
  vote-ceiling + hidden-liquidity finding). This matches "private until
  flawless": keep the artifacts local and clean; do not commit/push anything.
- MIN_LIQ revisit ($50k→$20k) is not recommended: liquidity tags are hidden
  at every size; a lower floor does not change the pattern.
- If the user still wants more work: a *third* independent pool (new
  generator, not the same fixture) is the only remaining evidence path;
  propose and wait for approval.

*End of freeze lock. Observation only — no trade executed.*
