# GOVERNANCE — LYTA Trading Desk (pump.fun Phase 2)

> Public repo: `Kubo-cmd/lyta-grokbot-multi` · MIT · default branch `main`.

## Mode (hard guardrails, always on)
- **Paper-only / observation-only.** No real trades, no wallet import, no signing,
  no order execution. No capital is at risk.
- **Zero-burn.** The active paper desk runs a tiny 0.05 SOL micro-position at 3% risk under the frozen 7/12 gate. No live, no cron, no scheduled/capital-moving jobs.
- **Read-only, observation-first.** All token monitoring is simulation; logs are
  verbose; stand-down reasons are logged per vote.

## Freeze & commit posture
- `main` is the current default-branch baseline (Phase 2 promotion merged via
  PR #13); the pre-lane frozen snapshot `aa8a75e` remains an ancestor. Do **not**
  force-push or rebase either. Do not commit or push anything new without
  explicit approval — external mirror/publication is gated.
- In-progress phase-2 artifacts (e.g. `lyta-grok-desk/paper.toml`, generated
  `*.d.ts` SDK files, audit logs) are parked as untracked/ignored and never staged.

## Approval gate
Anything that could publish, schedule, sign, or move capital requires explicit
user approval first. Paper-sim runs do not.

## Verify before trusting
`make tests` → **243 passed** (234 in `tests/` + 9 paper-desk adapter). The pre-existing tight-lock slots in
`tests/test_tightened_gates.py` are passing; do not strip settings to force green.
`make tests-smoke` is the 9-test green
health check; `make research-x20` validates the 20-row / 10-source matrix.
