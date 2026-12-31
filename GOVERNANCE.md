# GOVERNANCE — LYTA Trading Desk (pump.fun Phase 2)

> Public repo: `Kubo-cmd/lyta-grokbot-multi` · MIT · default branch `phase2-paper`.

## Mode (hard guardrails, always on)
- **Paper-only / observation-only.** No real trades, no wallet import, no signing,
  no order execution. No capital is at risk.
- **Zero-burn.** The active paper desk runs a tiny 0.05 SOL micro-position at 3% risk under the frozen 7/12 gate. No live, no cron, no scheduled/capital-moving jobs.
- **Read-only, observation-first.** All token monitoring is simulation; logs are
  verbose; stand-down reasons are logged per vote.

## Freeze & commit posture
- `phase2-paper` is the current default branch; `main` remains the older pre-lane
  snapshot. The pre-lane frozen snapshot `aa8a75e` remains an ancestor. Do **not**
  force-push or rebase either. The lane/docs pass is committed (`0e9262a`, `249789f`)
  and pushed to `origin/phase2-paper`; any new commit still needs approval.
- Committed lane work lives in `lanes/` and `papercore/`; generated run logs,
  `*.d.ts` SDK artifacts, audit logs, and `.paper/` state remain parked/ignored
  and are never staged.

## Approval gate
Anything that could publish, schedule, sign, or move capital requires explicit
user approval first. Paper-sim runs do not.

## Verify before trusting
`make tests` runs the full suite. Integration tests that need solders or a live
Solana RPC skip when those dependencies are unavailable. The tight-lock slots in
`tests/test_tightened_gates.py` stay in place; do not strip settings to force green.
`make tests-smoke` is the simulator health check; `make research-x20` validates
the 20-row / 10-source matrix.
