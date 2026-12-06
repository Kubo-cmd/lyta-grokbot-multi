# Consensus-gate bench: what the numbers actually show

**Scope:** paper-only, deterministic, 80 steps per cell, 40 seeds (0-39), 12-bot
multi-grok desk (`grokbot_multi.py`). This is evidence for choosing
`PAPER_CONSENSUS_MIN` and `PAPER_SIGNAL_GATE`, not a profit claim.

The bench runs `grokbot_multi.py` in an isolated working directory per
`(seed, vote floor, score gate)` cell. Same 12 bots, same feed, same exit
model, same $6 paper capital; only the gate changes. `PAPER_FAST=1` removes
the 0.4 s/step demo cadence without changing the paper result.

The paper engine applies a 1.5% entry fee, a 1% exit fee, and 1-5% exit
slippage. "Win rate" is the share of closed round trips with positive net PnL
after those costs. The bench parses the paper summary; a cell with no summary
or a non-zero exit is a failure, and the bench exits non-zero.

## Table A - vote floor at the 0.35 score gate (40 seeds, 160 cells)

| votes | in 35-55% | median WR | pooled WR | trades | wins |
|---:|---:|---:|---:|---:|---:|
| 5 | 20/40 | 35.1% | 35.3% | 1,650 | 582 |
| 6 | 20/40 | 34.3% | 34.2% | 1,143 | 391 |
| 7 | **23/40** | **37.5%** | **37.4%** | 850 | 318 |
| 8 | 20/40 | 36.4% | 34.7% | 714 | 248 |

Seven votes is the best floor on every metric that matters: the most seeds
inside the band (23/40), the highest median (37.5%) and pooled (37.4%) win
rate, and fewer trades than 5 (1,650). It trades more than 8 (714), but 8's
pooled rate is 2.7 points lower. Five votes double the trade count (1,650 vs
850) without improving the pooled rate; eight trades fewer but drops the
pooled rate to 34.7%. Six ties 5 and 8 at 20/40 but has the lowest pooled
rate (34.2%) and trades 1,143 times.

## Table B - score gate at 7 votes (40 seeds, 120 cells)

| score gate | minimum buys to pass | in 35-55% | median WR | pooled WR | trades |
|---:|---:|---:|---:|---:|---:|
| 0.35 | 5 (5/12 = 0.417) | **23/40** | **37.5%** | **37.4%** | 850 |
| 0.60 | 8 (8/12 = 0.667) | 20/40 | 36.4% | 34.7% | 714 |
| 0.70 | 9 (9/12 = 0.750) | 13/40 | 31.0% | 33.3% | 463 |

The 0.35 gate is the best on all three metrics. Raising it to 0.60 cuts
trades by 16% but lowers the pooled rate by 2.7 points; 0.70 cuts trades by
46% and drops the median to 31.0%, below the 35% band. The score gate is a
throttle, not an edge booster: fewer trades, not better trades.

## Why the score gate is a vote-count knob

Votes are 1.0 for a buy and 0.0 for a pass, so the mean score is simply
`buys / 12`:

| buys | 5 | 6 | 7 | 8 | 9 |
|---:|---:|---:|---:|---:|---:|
| mean score | 0.417 | 0.500 | 0.583 | 0.667 | 0.750 |

At the 7-vote floor, 0.35 is satisfied by 5+ buys, so it never binds. It is
a cheap invariant and a guard if future bot profiles use conviction-weighted
scores, but it is not an active filter at 0/1 scoring. 0.60 requires 8 buys;
0.70 requires 9. That is why Table B looks like Table A with a one-vote step.

If you want fewer trades, set `PAPER_CONSENSUS_MIN` to 8 or 9 directly. That
is more readable and auditable than a score gate that only bites at 8 or 9
votes. Keep `PAPER_SIGNAL_GATE=0.35` as a documented floor, not as a tuning
lever.

## Findings

1. **7 is the best floor in this 40-seed sample.** It is the only floor
   with 23/40 seeds in the 35-55% band, the highest median (37.5%), and the
   highest pooled rate (37.4%). The next best on in-band is 5 and 8 at
   20/40, but 5 trades almost twice as often and 8 trades 16% less often with
   a lower pooled rate. 7 trades 850 times: more than 8 (714), far less than
   5 (1,650), and its pooled rate is 2.7 points above 8's 34.7%.
2. **The score gate is redundant at 0/1 scoring.** 0.35 is satisfied by 5 buys
   and cannot stop a 7-vote committee. 0.60 and 0.70 are effectively 8- and
   9-vote floors. Keep 0.35 as a safety invariant; use the vote floor for
   real throttling.
3. **Fewer trades did not improve selection.** 0.60 reduced trades from 850 to
   714 and 0.70 from 850 to 463, but the pooled rate fell from 37.4% to 34.7%
   and 33.3%. The bench is measuring gate friction, not a better edge.
4. **The holdout does not overturn the ranking.** See below for the 20-39
   seeds.

## Holdout (20-39 seeds, 80 steps)

Vote floor at 0.35:

| votes | in 35-55% | median WR | pooled WR | trades |
|---:|---:|---:|---:|---:|
| 5 | 9/20 | 34.6% | 34.4% | 845 |
| 6 | 9/20 | 33.3% | 33.9% | 576 |
| 7 | 11/20 | 36.2% | 36.2% | 431 |
| 8 | 11/20 | 38.0% | 36.1% | 341 |

The holdout is noisier: 7 and 8 tie on in-band, and 8 has a higher median
(38.0 vs 36.2) but nearly the same pooled rate (36.1 vs 36.2) and fewer
trades. Combined 0-39, 7 is ahead on both in-band (23/40 vs 20/40) and pooled
(37.4% vs 34.7%). The holdout narrows the 7-vs-8 gap; it does not reverse it.

Score gate at 7 votes:

| gate | in 35-55% | median WR | pooled WR | trades |
|---:|---:|---:|---:|---:|
| 0.35 | 11/20 | 36.2% | 36.2% | 431 |
| 0.60 | 11/20 | 38.0% | 36.1% | 341 |
| 0.70 | 9/20 | 37.5% | 35.9% | 231 |

The holdout flatters 0.60 (11/20, 38.0% median), but combined with 0-19 the
ordering is 0.35 > 0.60 > 0.70 on in-band and pooled. A single 20-seed block
is noisy; the 40-seed table is the one to cite.

## Caveats

- **80 steps is short.** One pair per tick, one synthetic feed, one bot set.
  The bench isolates gate effects, not market alpha. It cannot prove
  profitability or future performance.
- **Win rate is not return.** The engine includes fees and slippage, but the
  bench's headline number is a closed-round-trip hit rate, not an equity
  return or a risk-adjusted figure.
- **The feed is the repo's feed.** Changing the bot definitions, the price
  model, or the feed changes every number. Record the git commit when citing
  a table.
- **40 seeds reduce seed noise, not regime risk.** The next validation is
  200+ seeds or live/paper data across regimes, out-of-sample, with the same
  cost model.
- **The 7-vs-8 gap is not decisive.** 23/40 vs 20/40 is a 3-seed difference
  on a 40-seed sample; the 95% interval on a proportion of that size spans
  both rankings. Treat 7 as the better default, not as a proven optimum.
- **The exit model is a simplification.** Ticks that gap through the stop or
  overshoot the target fill at the limit; a random 8% take-profit can close
  before a trailing stop. It is a deterministic paper model, not a market
  simulator.

## Reproduce

```bash
# 40-seed vote-floor table (0-19 and 20-39 are separate invocations)
python3 tools/bench_paper_gate.py --seeds 0-19 --consensus 5 6 7 8 \
  --signal-gates 0.35 --steps 80 --workers 8 \
  --out docs/bench_gate_consensus_20seed.json
python3 tools/bench_paper_gate.py --seeds 20-39 --consensus 5 6 7 8 \
  --signal-gates 0.35 --steps 80 --workers 8 \
  --out docs/bench_gate_holdout_20-39.json

# 40-seed score-gate table
python3 tools/bench_paper_gate.py --seeds 0-19 --consensus 7 \
  --signal-gates 0.35 0.60 0.70 --steps 80 --workers 8 \
  --out docs/bench_gate_signal_20seed.json
python3 tools/bench_paper_gate.py --seeds 20-39 --consensus 7 \
  --signal-gates 0.35 0.60 0.70 --steps 80 --workers 8 \
  --out docs/bench_gate_signal_holdout_20-39.json
```

The raw per-seed cells are in the JSON files; the tables above are the
aggregate rows. A single 0-39 invocation should reproduce the same per-seed
results and the same combined table.

**Determinism:** the bench is deterministic. The same seed, vote floor, and
gate produce identical per-seed results with `--workers 1` and `--workers 8`.
Position IDs come from a monotonic counter (`DeskState.next_pos_id` /
`PaperDesk.next_pos_id`), not a wall-clock timestamp, so a repeated run cannot
collide or reorder a position. Verify with a small cell, e.g.
`--seeds 12 --consensus 6` at 1 and 8 workers.

## Files

- `docs/bench_gate_consensus_20seed.json` - 0-19 seeds, 4 floors, 0.35.
- `docs/bench_gate_holdout_20-39.json` - 20-39 seeds, 4 floors, 0.35.
- `docs/bench_gate_signal_20seed.json` - 0-19 seeds, 3 gates, 7 votes, plus a 60-seed no-gate baseline.
- `docs/bench_gate_signal_holdout_20-39.json` - 20-39 seeds, 3 gates, 7 votes, plus a 60-seed no-gate baseline.