# ADR-001 — LYTA paper desk: stand-down

- **Date:** 2026-12-26 (America/Los_Angeles)
- **Status:** STAND-DOWN (no further cycles; no bar/band/venue/envelope change)
- **Scope:** `lyta-grok-desk` 12-agent consensus gate, paper simulation only
- **Supersedes:** nothing (append-only record; original rows retained)

## Decision

Stand down the live paper-desk loop. Do not pad cycles, widen the 35–55% band,
lower the 7-of-12 bar, or move the venue minimum to force a pass.

## Why

- **123 cycles, 0 executions, 0/123 trades.** Every cycle ended `STAND-DOWN`.
- **Consensus 7+ reached in 28/123 (22.8%)** — below the 35% floor at the only
  permitted bar.
- **Stand-down reasons:** 98 insufficient consensus, 20 below Papertrade
  minimums, 5 below venue minimum size.
- **Venue floor vs. envelope:** the paper venue requires $10 margin / $10,000
  notional; the envelope allows $0.20–$0.85 per trade at 5x (≈$1.40 max
  notional). The gap is ≈2,300×, so no permitted size can clear both.
- **Degenerate cycles:** 12 zero/zero votes; 23 near-misses at 5–6 votes.
- **Data integrity:** 3 rows (`cycle_106`, `cycle_107`, `cycle_119`) were
  misclassified by a driver regex that expected `~~$` but the simulator emits
  `~$`. An append-only correction record was added; originals were not rewritten.

## What was run

- 20-cycle batch using real `bun simulation.ts` runs (`cycle_104`–`cycle_123`),
  0 executions, all `STAND-DOWN`.
- Read-only recomputation of the log, twice; counts stable.
- Append-only corrections for the 3 misclassified rows.
- `tools/verify_cycle_log.py` added: schema, contiguity, band, rate,
  zero-burn, correction ordering, and a driver-regex self-test.
- Benchmark harness: `--self«redacted:secret-source»` 7/7 grader checks;
  `--golds` 50/50 calibration at 100% (calibration, not model quality);
  `--emit` 62 prompts to scratch. No model replay (zero-burn).

## What would reopen it (explicit authorization required)

1. **Venue change** to a paper venue whose minimums fit the $0.20–$0.85
   envelope. Candidate path exists at
   `lyta-grok-desk/paper_ai_hyperliquid_prompt.txt:16` (Hyperliquid perps, not
   Papertrade) but was never run or priced.
2. **Per-trade cap raised** enough to clear the venue floor. This changes the
   risk envelope and needs explicit approval.
3. **Bar lowered below 7** or **band widened**. This changes the gate; it is not
   a permitted unilateral change.

None of these repairs the log — they change the experiment. Until then:
**STAND-DOWN.**

## Evidence

- `logs/cycle_log.jsonl`: 131 lines / 123 cycle rows / 1 correction / 7 notes;
  0 executions; consensus 28/123 (22.8%); traded/candidates 0/123.
- `tools/verify_cycle_log.py`: PASS (see run output).
- `lyta_run_batch.py`: driver regex now accepts `~+` before the notional.
- 102 cycle rows omit `pass_rate.band`; the verifier applies the standing
  35–55 band and reports that count rather than failing on the schema drift.