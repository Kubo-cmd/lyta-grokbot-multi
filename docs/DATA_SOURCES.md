# Data sources for the memecoins lane (progress, analyst_score, holders, wallets)

Status: **spec, not wired**. No gate changes. The live scan stays honest at
`qualified_lane_a = 0` until real sources exist. Missing data is MISSING/PENDING,
never a failure and never a qualification.

## Current live status (checked 2026-12-23, via `scripts/probe_data_sources.py`)

Sampled a real Solana candidate (XMAS, solana/pumpswap, liquidity $23,905):

- DexScreener fields LIVE: liquidity_usd, buys_5m, volume_24h.
- holders MISSING: no `BIRDEYE_API_KEY`.
- top10_pct / rug_risk MISSING: the key-free Solana RPC helpers exist and are
  unit-tested with mocked RPC, but the public mainnet endpoint returns HTTP 429
  (and `-32601 Method not found` for getAccount), so no live value this hour.
- progress / analyst_score / wallets: NO_SOURCE or MISSING, as documented below.

Implication: a working `SOLANA_RPC_URL` (provider with quota) would restore the
key-free top10/rug path; that is an endpoint/credential decision, not a code
change. No key guessing and no fabricated values.

## Principles

1. **No fabricated values.** If a field can't be sourced today, it is MISSING.
   A missing field is never backfilled with a plausible number.
2. **MISSING ≠ FAIL.** Missing data never counts as a lane failure; a real gate
   failure is a failure. The headline reason shows a real fail before a gap.
3. **Gates stay where they are.** $50k liquidity floor, top10 ≤ 30%, dev ≤ 15%,
   holders ≥ 30, buys_5m ≥ 4, progress 10–72, rug ≤ 3, analyst ≥ 0.60.
   Nothing is lowered to manufacture qualification.
4. **Zero-burn, read-only.** No wallet, no signing, no trades. Probes are GETs.
5. **Per-chain applicability.** The lane ingests DexScreener candidates across
   chains (currently Solana + EVM). Pump.fun bonding-curve progress only exists
   for pump.fun launches; for EVM/Robinhood pairs it is N/A, not 0.

## Where each field comes from today

| Field | Current source | Today | Notes |
|---|---|---|---|
| price, liquidity_usd, buys_5m, volume_24h, change_5m | DexScreener live candidate | LIVE | Real values when the adapter returns them |
| top10_pct | Birdeye (key) **or** Solana RPC `getTokenLargestAccounts` + `getTokenSupply` | LIVE when a source works | Key-free RPC path already exists; failure → MISSING |
| rug_risk | Birdeye **or** Solana mint/freeze-authority revocation via RPC | LIVE when a source works | Both authorities revoked → 0; any authority → 5; unreadable → MISSING |
| holders | Birdeye `token/holder` (needs `BIRDEYE_API_KEY`) | MISSING without key | No key → no holders, no invented count |
| progress | **none wired** | MISSING / NO_SOURCE | Only meaningful for pump.fun bonding-curve launches |
| analyst_score | **none wired** | MISSING / NO_SOURCE | No external analyst call and no desk scorer in the gate path |
| wallets | **none wired** | MISSING / NO_SOURCE | Not currently sourced for the live adapter |

## `progress` — definition and source (spec)

**Applicability.** Pump.fun bonding-curve launches on Solana only. EVM/Robinhood
pairs are N/A; the lane records MISSING, not 0, and does not treat N/A as pass.

**Definition.** Progress is the token's position along its bonding curve, not age
and not liquidity. The exact formula must be pinned against pump.fun's own
semantics before it can feed the 10–72 gate. Required on-chain inputs:
`virtual_sol_reserves`, `real_sol_reserves`, `complete` (and the documented
completion threshold, which must be verified, not assumed). Proposed relationship
is progress = f(real reserves, completion target), capped and monotone in the
curve's own state — but the formula is **TBD until cross-checked**; do not code a
guess into the gate.

**Acquisition.** `getAccount` on the pump.fun bonding-curve PDA via
`SOLANA_RPC_URL`. The PDA derivation (program id + seeds + account layout) must
be confirmed against a known curve first. If the PDA, program, or layout is not
confirmed, the field stays MISSING — a guessed PDA would silently read the wrong
account.

**MISSING when:** token is not a pump.fun curve; RPC fails/429s; account not
found; required fields absent; PDA/layout unconfirmed.

**Acceptance before gate use.**
- Cross-check the computed progress on a known mint against observed curve
  behavior (and, if available, pump.fun's own display).
- 20+ samples across ages/phases with a written calibration note.
- Shadow-log the value without gating; compare against any vendor value if one exists.
- Only then is it wired, and only with a test fixture from a live response.

**Explicitly rejected.** An age-based or liquidity-based proxy used to satisfy
10–72: it would manufacture qualification for every fresh token and is not curve
progress.

## `analyst_score` — definition and source (spec)

Two options; neither is wired.

**Option A — external analyst service.** Needs a key and costs per call.
Conflicts with the zero-burn preference and adds a vendor dependency. Not chosen
by default; would need the key and a cost/quality review.

**Option B — desk deterministic scorer (recommended).** A pure, transparent,
reproducible 0–1 score computed from lane features, labeled
**"desk heuristic — not an external analyst"**. Proposed inputs and direction
(all normalized with documented anchors; no randomness):

- rug_risk (negative), top10_pct (negative), dev_pct (negative), spread_bps (negative)
- holders (positive), buys_5m (positive), volume_24h (positive), price_change_5m (positive, capped)

Proposed aggregation: weighted average with fixed weights summing to 1, each
component clipped to [0,1] after normalization, with explicit tie-break/edge
behavior. The exact weights and anchors are a **proposal for your review**, not
a claim that they are calibrated.

**Calibration is mandatory before gate reliance.** Need labeled outcomes (e.g.
100+ observations with realized 24h moves) and a calibration report showing the
score tracks outcomes better than the current MISSING behavior. Without that,
the field stays provisional and the gate stays MISSING.

**Rollout.** Add `analyst_score_desk` as a separate provisional field, shadow-log
it, and do **not** replace `analyst_score` in the gate. The gate keeps requiring
an approved `analyst_score`; a provisional score cannot qualify a token.

**Explicitly rejected.** Silently backfilling `analyst_score` with a heuristic, or
inventing ≥0.60 to clear the gate.

## holders and wallets

- `holders`: Birdeye `token/holder` when `BIRDEYE_API_KEY` is set; otherwise
  MISSING. The key is read from the environment and never printed. No key
  guessing, no fabricated counts.
- `wallets`: not sourced yet. A real source (DexScreener activity or RPC token
  accounts) would need its own definition and tests; until then MISSING.

## Implementation plan (when you approve)

1. Add a source resolver per field with a single contract: value or `None`; never a
   default; log `LIVE`/`MISSING`/`NO_SOURCE` with the reason.
2. Progress: confirm pump.fun PDA/layout and formula with a live cross-check;
   implement in a dedicated module with unit tests on recorded fixtures
   (real responses saved, no synthetic values).
3. Analyst: implement the desk scorer as a pure function with tests on synthetic
   fixtures (tests may use synthetic inputs; production never does). Wire only
   after your approval, as `analyst_score_desk`, shadow-only.
4. Gate change: none until calibration and your sign-off.
5. Docs update: this file + LEARNINGS entry; keep the scan docs consistent.

## Decisions needed from you

1. `analyst_score`: desk deterministic scorer (Option B), or external service
   (Option A with key/cost approval)?
2. `BIRDEYE_API_KEY`: available, or accept holders as MISSING for now?
3. `progress`: proceed with the pump.fun curve route (PDA/layout confirmation
   first), or defer progress and keep the lane MISSING?

## Non-goals

No lowering of floors/bands, no counting pending as qualified, no trades, no
wallet use, no fabricated pass/fail.