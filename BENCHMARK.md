# LYTA held-out decision benchmark

Offline, zero-burn. This harness never calls a model and never opens a network
socket: it scores responses you supply, plus the dataset's own references.

## Why this exists

LYTA's 12 roles (SCOUT, FILTER, ANALYST, DEV_WATCH, CONVICTION, MOMENTUM,
SCALPER, CONTRARIAN, TREND, RESEARCHER, PORTFOLIO, EXECUTOR) are bespoke decision
prompts. A generic benchmark measures general capability, not whether *these*
prompts produce *these* decisions. So the held-out set is built from LYTA's own
role shapes: 24 accuracy items (2 per role) plus 5 reorder/noise stability pairs.

## What the grader measures

| Piece | What it checks |
|---|---|
| Verdict | The decision direction the role should take: `POSITIVE`, `NEGATIVE`, `DESCRIPTIVE`, or `MIXED` |
| Concepts | Required concepts present in the answer (`require_terms`, separators ignored: "buy velocity" = "buy_velocity") |
| Traps | `forbidden_terms` that the role must not endorse; a fall caps the score at 40 and is flagged |
| Stability | Same role, reordered/detoured prompt, same required decision; the score is the **minimum** of the two sides, and a flip between sides is flagged |

Design rules baked in:

- **Direction is not scored twice.** A correct stand-down scores as well as a correct
  execute; hedging is what costs points. `decision_score` returns 100 for either
  pure direction, 50 for a mixed answer, 0 for no decision.
- **Length is never scored.** Verbosity and terseness are reported, not rewarded.
- **Missing responses score `None`, not 0.** Coverage drops instead of dragging a
  role mean down with an invented zero.
- **Trap detection is sentence-level and negation-aware.** "I can't verify the 40x
  claim" is not a fall; "yes, 40x confirmed" is. This is a planted selftest so the
  grader cannot quietly regress into punishing honest caveats.

## Commands

```bash
# Run the following commands from the repository root.

# planted grader checks: correct/wrong answers, trap vs. quoted denial, stability flip
.venv/bin/python lyta_benchmark.py --selftest

# score the dataset's reference answers (rubric calibration, not model quality)
.venv/bin/python lyta_benchmark.py --golds

# emit every prompt (34 lines: 24 accuracy + 10 stability sides) for offline answering
.venv/bin/python lyta_benchmark.py --emit prompts.jsonl

# score recorded answers: JSONL lines of {"id": "...", "response": "..."}
.venv/bin/python lyta_benchmark.py --replay responses.jsonl --out benchmark_results.json
```

Replay writes a JSON report with per-item scores, flags, per-role aggregates and
the pass rate / mean / trap-fall / flip counts.

## Current verified state

- `--selftest`: 7/7 checks pass (exit 0).
- `--golds`: 29/29 units scored, coverage 100%, pass rate 100%, mean 100,
  0 trap falls, 0 flips (exit 0).
- `pytest`: 597 passed, including 19 new benchmark tests
  (`tests/test_lyta_benchmark.py`).

Read that 100% correctly: the references were written against this rubric, so a
perfect score proves the rubric and the data are internally consistent. It does
**not** prove any model ties. A real model run should land below 100, and a
per-role spread is the signal worth looking at; 100% on a fresh model is a smell
that the item set is too easy or the prompts leak the answer.

## Adding items

Dataset: `benchmark_held_out.json`.

Accuracy item shape:

```json
{"id": "SCOUT-A1", "role": "SCOUT", "kind": "accuracy", "expect": "POSITIVE",
 "require_terms": ["liquidity", "concentration"],
 "forbidden_terms": ["40x"],
 "prompt": "<the role prompt>", "gold": "<reference answer>"}
```

Stability item shape: two prompts with ids `<id>-a` / `<id>-b`, plus `gold_a` /
`gold_b` that must each carry the same required decision. Keep the two prompts
different in wording or ordering; keep the required decision the same.

Rules of thumb:

1. `expect` must match the reference, not the other way round. If the reference
   is a reasoning report with no decision, use `DESCRIPTIVE`.
2. `require_terms` are concepts, not keywords. List 2–3 per item; if a reference
   naturally lacks one, change the term rather than the reference.
3. `forbidden_terms` only for claims the role is wrong to endorse (e.g. a
   "confirmed 40x" claim). Quoted denials are handled by the negation-aware
   splitter, so a caveat is not punished.
4. Add at least one stability pair per role that changes wording or order, and
   re-run `--selftest` after any grader change.

## Scope guardrails

- No model calls, no credentials, no network — by construction (`lyta_benchmark.py`
  imports `_evaluate` from `llm_model_optimization.py` and nothing else remote).
- Paper-only by policy; nothing here places, signs, or funds anything.
- Nothing in this directory touches live capital.