# PMetaTrader / Meteora DLMM LP bot — analysis and reconciliation

**Lane:** `2026-12-06-pmetatrader-meteora-dlmm-lp`
**Source:** `https://x.com/PMetaTrader/status/2129368341139865960` (post `2129368341139865960`, created `2026-12-06T00:12:28Z`)
**Scope:** Read-only research on a third-party LP bot. Paper-trading hypotheses only. No live capital, no strategy code changes from the source, no commit/push.

---

## 1. TL;DR

The post is not a 90%-win-rate card. It is a mixed-strategy LP bot with:

- **2,075 total positions** (2,074 closed + 1 open) across **275 pools / 199 tokens**.
- **50.13% overall win rate** on the dashboard's 2,074 closed positions.
- **965 up/SOL flip positions**: +126.6 SOL, 66% profitable.
- **942 down/token flip positions**: −4.8 SOL, 39% profitable.
- **1,907 classified positions**; **167 unclassified closed + 1 open = 168 unclassified total**.
- The classified buckets contribute **+121.8 SOL**; the unclassified closed residual is **+12.6 SOL**; total **+134.4 SOL** position P&L.
- **+1,208 SOL fees − 1,074 SOL from falling prices = +134.0 SOL**, with a +0.4 rounding residual to the stated +134.4.
- **2,013 swaps costing ~31 SOL**; after that and a **22.4 SOL residual "swaps and costs"**, the wallet is **+81 SOL**.
- **+81 / 134.4 = 60.27%** of position P&L survives swaps and costs. The net is **60.27%** of the +134.4, not a separate 40% return on the same base.
- The **30 → 567 SOL** profile headline is **not reproducible** from the detailed +81 net. 30 + 81 = 111 SOL, leaving a **456 SOL unexplained gap** (80.42% of 567). Treat 567 as a profile-level / different-account headline, not a P&L expectation.
- The "90% win rate / 80 pools / median $6.61" card is **not in the source**. The 80 is the 80/20 rebalance ratio; the median is **8.8% of size**; the overall win rate is **50.13%**.

**Verdict:** Adopt the decomposition and the up/SOL flip as a paper-trading hypothesis; adapt the position size / hold time / range parameters to the repo's paper simulator; observe the 2,075 / 2,013 / 50.13% / 66 / 39 / 21.21 numbers; reject the 567 ending-P&L reading and the 90% card.

---

## 2. Source and scope

The post is a third-party on-chain-style breakdown of a private LP bot. The dashboard is an "LP Agent" screenshot. The lane uses the post's own numbers as the source of record and reconciles the arithmetic and the dashboard labels. It does **not** claim to have replicated the strategy on-chain, does not have the bot's code, and does not treat the poster's "downside" follow-up as available (the post ends with an open question: "Would you like me to tell you about the downsides of his strategy?").

The lane is deliberately separate from the frozen `research/x20/` lane. This is not a new x20 source, not a 21st or 22nd matrix row, and not a change to the 20/10 invariant.

---

## 3. The post's claims

| Claim | Value | Lane treatment |
|---|---|---|
| Pools / tokens / positions | 275 pools / 199 tokens / 2,075 positions | 2,075 total = 2,074 closed + 1 open |
| Rotation | one position per pool; next opens 6 seconds after close | observation; not implemented |
| Position size | usually 2–13 SOL; 80–290 SOL deployed | observation; scale to paper liquidity |
| Spot shape | ~61 bins, mostly bin step 100, ~55% wide | observation; a parameter to paper-test |
| Stop loss / take profit | none; average hold 16.5 hours | observation; a parameter to paper-test |
| Flip rule | up/SOL: 80/20, range −40% to +14%, 965 positions, +126.6 SOL, 66% | adopt as hypothesis; paper-test |
| Flip rule | down/token: 80/20, range −10% to +64%, 942 positions, −4.8 SOL, 39% | adapt; the bucket is roughly break-even |
| Rebalance | 80/20 with swaps; 2,013 swaps, ~31 SOL | observation; 0.0154 SOL per swap |
| Cheaper-at-exit | 63% of positions; wide ranges in busy pools collect fees | observation; not the same as win rate |
| Median position | 8.8% of size | benchmark, not a dollar median |
| Fees / price / positions | +1,208 / −1,074 / +134.4 SOL | +134.0 + 0.4 rounding |
| Net after swaps/costs | +81 SOL, about +40% in SOL over 8 weeks | 81/134.4 = 60.27% of position P&L; 40% implies a 202.5 SOL base |
| Profile headline | 30 → 567 SOL in 83 days | 30 + 81 = 111; 456 unexplained gap; treat 567 as profile-level |

---

## 4. Arithmetic decomposition

### 4.1 Position counts

```
2,075 total positions (post)
  − 1 open position (image: Total Closed 2,074)
= 2,074 closed positions (image)

2,074 closed
  − 1,907 classified (965 up/SOL + 942 down/token)
= 167 unclassified closed
  + 1 open
= 168 unclassified total
```

Check: 965 + 942 = 1,907; 1,907 + 167 = 2,074; 2,074 + 1 = 2,075.

Per-pool / per-token (closed): 2,074 / 275 = 7.5418 closed positions per pool; 2,074 / 199 = 10.4221 per token. The post's 2,075 total gives 7.5455 per pool and 10.4271 per token. These are not round numbers; they are consistent with a multi-pool, multi-token funnel, not a fixed 10-per-pool or 10-per-token cap.

### 4.2 Flip buckets

| Bucket | Entry | Range | Positions | P&L (SOL) | Profitable rate | Mean P&L / position |
|---|---|---|---:|---:|---:|---:|
| Up / holding SOL | 80% SOL / 20% token | −40% to +14% | 965 | +126.6 | 66% | +0.131192 |
| Down / holding token | 80% token / 20% SOL | −10% to +64% | 942 | −4.8 | 39% | −0.005096 |
| Classified total | — | — | 1,907 | +121.8 | 52.66% weighted | +0.063870 |
| Unclassified closed (residual) | — | — | 167 | +12.6 | 21.21% implied | +0.075449 |
| Unclassified total (including open) | — | — | 168 | +12.6 | 21.08% implied | +0.075000 |
| All positions (closed P&L) | — | — | 2,075 | +134.4 | 50.13% image (2,074) | +0.064771 total / +0.064802 closed |

The classified total's 52.66% is the position-weighted average of 66% (965) and 39% (942): (965 × 0.66 + 942 × 0.39) / 1,907 = 1,004.28 / 1,907 = 52.6628%. The 1,907 classified buckets are 91.9% of the 2,074 closed positions; the 167 unclassified closed are 8.1%.

The unclassified +12.6 SOL is a residual, not a separate claim: +134.4 − (+126.6 − 4.8) = +12.6. Its implied win count is derived from the dashboard's 50.13% overall rate: 2,074 × 0.5013 = 1,039.6962 total wins; 1,004.28 classified wins; 35.4162 unclassified closed wins; 35.4162 / 167 = 21.2073%, which rounds to 21.21%. Including the 1 open position (168 total), the implied rate is 35.4162 / 168 = 21.0811%, or 21.08%. The lane reports both and labels the closed rate as the one implied by the 2,074 card.

This is the key reconciliation: the 965 + 942 buckets are 91.9% of positions and 90.625% of position P&L; the 167 unclassified closed are 8.1% of positions and 9.375% of position P&L. The two buckets' weighted win rate (52.66%) is close to the overall 50.13%, so the unclassified bucket must be weaker than the classified average to pull the overall down. That is exactly what the 21.21% implies.

### 4.3 Fee / price / cost bridge

| Step | SOL | Note |
|---|---:|---|
| Fees earned | +1,208.0 | post |
| Falling-price impact | −1,074.0 | post |
| Net fees minus price | +134.0 | 1,208 − 1,074 |
| Stated rounding residual | +0.4 | post's +134.4 vs +134 |
| Stated position P&L | +134.4 | post / image end |
| Swap cost | −31.0 | 2,013 swaps, ~31 SOL |
| Residual "swaps and costs" | −22.4 | post's "after swaps and costs" |
| Net wallet | +81.0 | post |

Checks:
- 1,208 − 1,074 = 134.0; 134.0 + 0.4 = 134.4.
- 134.4 − 31 = 103.4; 103.4 − 22.4 = 81.0.
- 2,013 swaps / 2,075 total = 0.9701 swaps per position; / 2,074 closed = 0.9706.
- 31 / 2,013 = 0.0154 SOL per swap.
- 81 / 134.4 = 0.602679, or 60.27%; 134.4 / 81 = 1.6593x.
- 134.4 / 2,074 = 0.064802 SOL per closed position; 134.4 / 2,075 = 0.064771 per total position.

The post's "after swaps and costs" is a two-step cost: the explicit 31 SOL swap cost plus an unitemized 22.4 SOL residual. The lane does not invent a breakdown for the 22.4; it records it as the residual needed to reconcile 134.4 to 81.

---

## 5. Win-rate reconciliation

| Group | Positions | Wins implied | Rate |
|---|---:|---:|---:|
| Up / holding SOL | 965 | 636.90 | 66.00% |
| Down / holding token | 942 | 367.38 | 39.00% |
| Classified total | 1,907 | 1,004.28 | 52.66% |
| Unclassified closed (implied residual) | 167 | 35.4162 | 21.21% |
| Closed total (image) | 2,074 | 1,039.6962 | 50.13% |
| Unclassified total (incl. open) | 168 | 35.4162 | 21.08% |

The image's 50.13% is the overall closed win rate. The 66% / 39% are the post's bucket rates. The 52.66% is the classified weighted rate. The 21.21% is the implied unclassified closed rate. The 21.08% is the same residual including the 1 open position. The 35.4162 wins is not an integer; it is the residual from the rounded 66% / 39% and 50.13%. The lane labels it "implied" and does not pretend the poster reported an unclassified bucket.

**What this means:** the strategy's win rate is not the edge. The up/SOL bucket is the profit driver (+126.6 of +134.4 = 94.20% of position P&L), while the down/token bucket is slightly negative (−4.8, −3.57% of position P&L). The unclassified residual is small in P&L (+12.6, +9.375%) but has a much lower implied win rate (21.21%). The median position earned 8.8% of size; the mean per-position P&L is +0.0648 SOL. The gap between the 8.8% median and the 0.0648 mean is consistent with a right-skewed distribution: a few large profitable positions carry the mean, while the median is a typical size-relative gain. The lane does not infer a distribution shape beyond that.

The post's "63% of positions the token was cheaper at exit than at entry" is a price/exit feature, not a win rate. It can coexist with 39% profitability in the down/token bucket: cheaper at exit can still mean a smaller exit than the entry cost. The lane keeps the 63% separate from the 50.13% / 66% / 39% win rates.

---

## 6. The 30 → 567 profile headline

The profile bio says "Meteora DLMM LP | 30 → 567 SOL in 83 days". The detailed post's net is +81 SOL. The two do not reconcile:

| Quantity | SOL |
|---|---:|
| Profile start | 30 |
| Profile end | 567 |
| Profile delta | +537 |
| Post net (detailed) | +81 |
| 30 + 81 | 111 |
| Unexplained gap (567 − 111) | +456 |
| Gap as % of 567 | 80.42% |
| Profile gain multiple (537 / 30) | 17.90x |
| Profile end multiple (567 / 30) | 18.90x |
| Profile delta / post net | 537 / 81 = 6.63x |
| Profile end / position P&L (567 / 134.4) | 4.2188x |
| Profile delta / position P&L (537 / 134.4) | 3.9955x |
| Implied base for +40% on +81 | 81 / 0.40 = 202.5 |

The 456 SOL gap is the lane's flag. The lane does not invent a reason. Possible explanations that the source does not rule out: the profile is a different account/period; the 567 is a peak or a cumulative figure that includes unrealized/deposited value; the +81 is a net-of-fees wallet figure that excludes some line; or the profile's "30 → 567" is a marketing headline. The lane's rule: use the detailed post's +81 for the P&L discussion; treat 567 as an unreconciled profile headline; do not use 567 as a return expectation or a target.

The 202.5 SOL implied base is also important: the post's "+40%" is not +40% on the 30 SOL start (that would be +12 SOL) and not +40% on the 134.4 position P&L (that would be +53.76). +81 / 202.5 = 40%. The 202.5 base is an implied denominator from the two stated numbers. The lane reports it as an arithmetic implication, not as a source figure. If the actual starting base is 202.5 SOL, the "30" in the profile is not the same base; if the base is 30, the +40% is not consistent with +81.

The 83-day / 8-week issue is in the time section below. The 456 gap and the 202.5 base are the two profile-level inconsistencies the lane keeps visible.

---

## 7. Image reconciliation

### 7.1 Card values

| Card | Value | Lane note |
|---|---|---|
| Total Net Worth | $33.94 | USD label; not the SOL P&L bridge |
| Total Closed | 2,074 | matches 2,075 total − 1 open |
| Win Rate | 50.13% | matches the 2,074 closed / 1,039.6962 wins reconciliation |
| Avg Invested | $442.64 | 442.64 × 2,074 = $918,035.36 deployed |
| Fee Earned | $113.11k | 113,110 / 918,035.36 = 12.32% of deployed |
| Total Profit | $2.88k | 2,880 / 918,035.36 = 0.3137% of deployed |
| Avg Monthly Profit | $574.48 | × 12 = $6,893.76/year (USD, dashboard) |
| Expected Value | $1.52 | 2,074 × 1.52 = $3,152.48; $3,152.48 − $2,880 = $272.48 difference from the card's Total Profit |
| Curve peak | +262 SOL | annotation |
| Curve end | +134.4 SOL | annotation; matches post |
| Drawdown | −143 SOL in 4 days | annotation |
| Trough | +119 SOL | 262 − 143 |
| Recovery to end | +15.4 SOL | 134.4 − 119 |
| October | +120.0 SOL | caption |
| November | +14.5 SOL | caption |
| Month sum | +134.5 SOL | 120.0 + 14.5; −0.1 vs +134.4 (rounding) |

The dashboard's USD labels and the post's SOL P&L are different views. The lane does not convert one into the other. The USD card values are internally plausible: $442.64 average invested × 2,074 positions is ~$918k deployed; $113.11k fees is ~12.32% of deployed; $2.88k profit is ~0.31% of deployed. The $1.52 expected value × 2,074 = $3,152.48 is close to the $2.88k Total Profit but not exact (the $272.48 difference is 8.9% of the EV total). The lane records the difference rather than smoothing it.

### 7.2 Curve annotations and the trough

The curve's annotated points are consistent with a peak-to-end bridge:

```
+262 peak (annotation, ~Nov 15–16)
−143 drawdown in 4 days (annotation, ~Nov 17–19)
+119 trough (262 − 143; implied)
+15.4 recovery to +134.4 end (134.4 − 119)
```

The −143 is a peak-to-trough drawdown, not a peak-to-end change: 262 − 143 = 119, and the end is +134.4, which is +15.4 above the trough. The image's "recover slightly" language fits the +15.4. The lane does not use the −143 as a net loss; it is a drawdown within the +262 peak.

The month captions: October +120.0, November +14.5; sum +134.5; the curve end is +134.4; the −0.1 is a rounding artifact. The October +120.0 is 89.29% of the +134.4; the November +14.5 is 10.79%. The post's "over 8 weeks" and the profile's "83 days" are in §8.

---

## 8. Time reconciliation

| Statement | Value | Note |
|---|---|---|
| Profile "83 days" | 83 days | 83 / 7 = 11.8571 weeks |
| Post "over 8 weeks" | 56 days | 83 − 56 = 27 days difference |
| Net +81 over 83 days | +0.9759 SOL/day | 81 / 83 |
| Net +81 over 56 days | +1.4464 SOL/day | 81 / 56 |
| 83 days vs. 8 weeks | 27 days | The source does not reconcile them |

The lane keeps both statements. The +81 / 202.5 = 40% is a return on an implied base, not a daily figure. The 83-day profile and the 8-week post are not the same window; the lane does not average them or pick one silently. If the repo later uses this as a parameter, the first question is which window the 2,075 positions and the 2,013 swaps cover.

---

## 9. What is actionable for the repo (and what is not)

The lane is research. It does not change `lyta-grok-desk` paper parameters, `paper_desk_simulator.py`, or the 12-bot consensus. The following are hypotheses for a future paper-only experiment, not instructions to copy.

**Adopt as decomposition:**
- The 2,075 / 2,074 / 1-open count reconciliation and the 965 + 942 + 167 = 2,074 split.
- The +1,208 / −1,074 / +134.4 / −31 / −22.4 / +81 bridge.
- The 66% / 39% / 52.66% / 21.21% / 50.13% win-rate ladder.

**Adapt for a paper test (parameter, not code change):**
- The 80/20 flip: 80% of the position in the asset the price action favors, 20% in the other; range −40% to +14% after an up/SOL flip and −10% to +64% after a down/token flip. Paper-test the range width and the rebalance trigger before using it.
- The 6-second rotation and 16.5-hour average hold: these are operational timings, not economic edges. Paper-test with a queue/fill model; a 6-second rotation is not realistic for a SOL memecoin pool without a fast path.
- The 2–13 SOL position size / 80–290 SOL deployed: scale to the repo's $0.20–$0.85 micro-sizing only if the paper liquidity and fee model can absorb it. Do not assume the 80–290 SOL deployment maps to 1x capital.
- The 61-bin / 55%-wide spot shape: use as a scenario, not a fixed grid. The repo's paper simulator should test range width and bin step sensitivity.
- The 8.8% median-of-size benchmark: use as a scenario target, not a guarantee. The 50.13% overall / 66% up / 39% down / 21.21% unclassified ladder is a better expectation framing.

**Observe, do not adopt:**
- The 2,013 swaps / 31 SOL / 0.0154 SOL per swap: the swap cost is a real drag. The 22.4 residual is the additional drag the post does not itemize.
- The 63% cheaper-at-exit: a price feature, not a win-rate claim.
- The 2,074 / 50.13% dashboard: a view of the poster's account, not the repo's simulator.

**Reject:**
- The 90% win-rate card (not in the source).
- "80 pools" as a pool count (80 is the 80/20 ratio).
- "Median $6.61" (not in the source; the median is 8.8% of size).
- 567 as an ending-P&L expectation (30 + 81 = 111; 456 unexplained).
- The 30 → 567 "17.9x" as a compounding claim (537 / 30 = 17.90x is the profile delta multiple; it is not the post's +81 and it is not reconciled).

**No repo change from the source:** the source is a third-party post. The lane's repo changes are documentation and tests, not strategy code.

---

## 10. Corrections to the "90% card"

The working hypothesis before this lane was a 90% win-rate / 80-pool / median-$6.61 card. The source does not support it. The corrected record:

| Working hypothesis | Source record |
|---|---|
| 90% win rate | 50.13% overall closed; 66% up/SOL; 39% down/token; 21.21% implied unclassified closed |
| 80 pools | 275 pools; "80" is the 80/20 rebalance ratio |
| Median $6.61 | Median 8.8% of size; no dollar median in the post or dashboard |
| 2,075 positions | 2,075 total = 2,074 closed + 1 open; 1,907 classified + 167 unclassified closed |
| +134 SOL | +134.4 SOL; +134.0 after fees minus price, +0.4 rounding |
| +81 net | +81 after 31 swap cost + 22.4 residual costs; 60.27% of +134.4 |
| 30 → 567 | Profile headline; 30 + 81 = 111; 456 unexplained gap; 202.5 implied base for +40% |

This correction is the lane's main "fix": it prevents the repo from inheriting a card that the source does not contain.

---

## 11. Verdict

**Adopt**
- The position-count decomposition and the 965 + 942 + 167 split.
- The fee/price/cost bridge and the 60.27% retention.
- The up/SOL flip as a paper-trading hypothesis (80/20, range −40% to +14%).
- The 8.8%-of-size median as a benchmark, with the 50.13% / 66 / 39 / 21.21 ladder as the expectation frame.

**Adapt**
- The 80/20 rebalance, the 6-second rotation, the 16.5-hour hold, the 61-bin / 55%-wide shape, and the 2–13 SOL / 80–290 SOL deployment as paper-test parameters. Scale to the repo's paper liquidity and micro-sizing; do not assume the original deployment maps to 1x capital.
- The 2,013 swaps / 31 SOL / 0.0154 per swap as a cost assumption; the 22.4 residual as an unmodeled drag.

**Observe**
- 2,075 / 2,074 / 1,907 / 167 / 168; 965 / 942; +126.6 / −4.8 / +12.6; +1,208 / −1,074 / +134.4; 2,013 / 31 / 22.4 / +81; 50.13 / 66 / 39 / 52.66 / 21.21 / 21.08.
- The 30 → 567 profile headline; the 456 gap; the 202.5 implied base; the 83-day / 8-week gap.

**Reject**
- The 90% win-rate card, "80 pools," "median $6.61," and 567 as a P&L expectation.
- Any reading that treats the post as a live-trading signal. It is a third-party LP bot breakdown; the lane's use is paper-only research.

**No repo change from the source:** the source itself needs no code change. The lane's repo changes are: this lane (POST/analysis/JSON/README/image), 13 new tests (12 arithmetic + 1 x20 guard), docs test counts 192 → 205 in `tests/`, the README active-simulator/two-track note, and the README test-count updates. No commit, no push, no live capital.

---

## 12. Test / docs changes

- New lane: `research/notes/2026-12-06-pmetatrader-meteora-dlmm-lp/` with `POST.md`, `analysis.md`, `analysis.json`, `README.md`, `card_raw_lp_agent.jpg`.
- New tests: `tests/test_meteora_lp_research.py` (13 tests). `tests/` goes from 192 passed to 205 passed; `make tests` (which also runs `test_paper_desk_simulator.py`, 9 tests) is 214 passed.
- `research/notes/README.md`: index row and directory-note rule.
- `LEARNINGS.md`: §7 with the reconciliation and the 90% correction.
- `README.md`: two-track paper-desk note, active/legacy simulator layout labels, Telegram wiring clarification, and the full-suite count 178 → 214.
- `docs/ROADMAP.md`, `docs/README.md`, `GOVERNANCE.md`: `tests/` 192 → 205 and `make tests` 214; HEAD `b4b829b`; lane row.
- No `x20` change: still 20 rows / 10 sources. The x20 validator and `tests/test_research_x20.py` are untouched.

The 13 tests are listed in the lane `README.md`: 12 arithmetic/rejection tests plus the x20 guard. The docs were checked by reading them; the drift lock for the active 7/12, 0.05 SOL configuration already exists in `tests/test_tightened_gates.py`.

### Repo status (2026-12-06, after implementation)

- Working tree: lane files are new/untracked; no commit and no push (GOVERNANCE approval gate).
- `pytest tests/` = **205 passed** (192 pre-existing + 13 lane).
- `pytest test_paper_desk_simulator.py` = **9 passed**.
- `make tests` = **214 passed** (both suites), 0 failed.
- x20 validator: **OK** — 20 rows, 10 sources, `adapt=7, adopt=1, observe=6, reject=6`, 0 warnings.
- The earlier `213/214` projection referred to `make tests`; the actual `make tests` gate is **214** (205 in `tests/` + 9 paper-desk adapter). The 567 and 90% figures are not added as claims — only as rejected reconciliation artifacts in the analysis.
- Later suite growth (2026-12-06, RGK note): `pytest tests/` **234 passed** and `make tests` **243 passed**; the 205/214 figures above remain this lane's landing-point counts, with 3 new RGK note/linkage tests added.