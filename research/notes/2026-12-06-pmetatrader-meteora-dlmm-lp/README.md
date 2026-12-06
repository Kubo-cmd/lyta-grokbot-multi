# 2026-12-06 — PMetaTrader / Meteora DLMM LP bot

**Source:** [PMetaTrader post `2129368341139865960`](https://x.com/PMetaTrader/status/2129368341139865960) — "Meteora DLMM LP | 30 → 567 SOL in 83 days"
**Status:** Research / paper-only hypothesis. No live capital. No repo strategy code changes from the source.
**Version:** v1 (2026-12-06 UTC)

## Headline

A private Meteora DLMM LP bot ran **2,075 positions** (2,074 closed + 1 open) across **275 pools / 199 tokens** while SOL fell from $118 to $70. The post reports **+1,208 SOL fees, −1,074 SOL from falling prices, +134.4 SOL on positions**, then **2,013 swaps costing ~31 SOL** and a **22.4 SOL residual "swaps and costs"**, netting **+81 SOL** — about **+40%** on an implied **202.5 SOL** base, over **8 weeks** (the profile says **83 days**). The dashboard shows **50.13%** overall closed win rate; the post's buckets are **965 up/SOL positions at +126.6 SOL / 66%** and **942 down/token positions at −4.8 SOL / 39%**, leaving **167 unclassified closed + 1 open = 168 unclassified total** with an implied **21.21%** closed rate.

The post is **not** a 90%-win-rate / 80-pool / median-$6.61 card. The 80 is the 80/20 rebalance ratio; the median is **8.8% of size**; the overall win rate is **50.13%**. The profile's **30 → 567** headline is **not reconciled** to the detailed **+81** net: 30 + 81 = 111, leaving a **456 SOL gap** (80.42% of 567). Treat 567 as a profile-level / different-account headline, not a P&L expectation.

## Decomposition

| Layer | Values |
|---|---|
| Positions | 2,075 total = 2,074 closed + 1 open |
| Pools / tokens | 275 / 199 |
| Classified | 965 up/SOL + 942 down/token = 1,907 (91.9% of closed) |
| Unclassified closed | 167 (8.1% of closed) |
| Unclassified total | 168 (incl. 1 open) |
| Up/SOL | +126.6 SOL, 66% profitable, mean +0.131192 / position |
| Down/token | −4.8 SOL, 39% profitable, mean −0.005096 / position |
| Classified total | +121.8 SOL, 52.66% weighted |
| Unclassified closed residual | +12.6 SOL, 21.21% implied closed / 21.08% total |
| Position P&L | +134.4 SOL |
| Fees | +1,208 SOL |
| Price impact | −1,074 SOL |
| Fees − price | +134.0 SOL (+0.4 rounding to +134.4) |
| Swaps | 2,013 swaps, ~31 SOL, 0.0154 SOL / swap |
| Residual costs | 22.4 SOL |
| Net wallet | +81 SOL |
| Net / position P&L | 60.27% |
| Implied base for +40% | 81 / 0.40 = 202.5 SOL |
| Profile | 30 → 567 in 83 days; 30 + 81 = 111; 456 unexplained gap |

**Win-rate ladder:** 50.13% overall closed → 52.66% classified → 66% up/SOL / 39% down/token → 21.21% implied unclassified closed (21.08% incl. open).

**Image reconciliation:** $442.64 avg invested × 2,074 = $918,035.36 deployed; $113.11k fees = 12.32% of deployed; $2.88k profit = 0.3137% of deployed; $1.52 EV × 2,074 = $3,152.48, $272.48 above the $2.88k card. Curve: +262 peak → −143 drawdown / 4 days → +119 trough → +134.4 end (+15.4 recovery). October +120.0 + November +14.5 = +134.5 (−0.1 rounding vs. +134.4).

## Files

- `POST.md` — source card, verbatim post, dashboard values, source-internal discrepancies.
- `analysis.md` — full arithmetic decomposition, win-rate ladder, 567 gap, time reconciliation, verdict.
- `analysis.json` — machine-readable values, checks, verdict.
- `README.md` — this lane index.
- `card_raw_lp_agent.jpg` — dashboard screenshot as received.

## What the lane is / is not

**Is:** a third-party LP-bot research lane; a decomposition and reconciliation exercise; a set of paper-trading hypotheses (80/20 flip, range width, rotation, hold time, position scaling, swap cost) for a future `paper_desk_simulator.py` experiment.

**Is not:** a live signal, a strategy code change, a proof of the bot's on-chain behavior, or a new x20 matrix row. The x20 lane remains 20 rows / 10 sources and is untouched. No commit/push from this lane.

## Tests

`tests/test_meteora_lp_research.py` — 13 tests (12 lane tests + 1 x20 guard):

1. position counts: 2,075 total = 2,074 closed + 1 open
2. classified = 965 up + 942 down; unclassified = 167 closed + 1 open
3. up/SOL: 965 / +126.6 / 0.66 / mean 0.131192
4. down/token: 942 / −4.8 / 0.39 / mean −0.005096
5. classified total: 1,907 / +121.8 / 52.6628%
6. unclassified residual: 167 / +12.6 / 21.2073% closed (21.0811% total)
7. fee/price bridge: +1,208 / −1,074 / +134.0 / +0.4 / +134.4
8. cost bridge: 134.4 − 31 − 22.4 = +81; 60.2679% retention
9. win-rate ladder: 50.13% overall, 52.6628% classified, 21.2073% implied unclassified closed, 21.0811% total
10. profile: 30 → 567; 30 + 81 = 111; 456 gap; 80.4167% of 567; 202.5 implied base
11. image reconciliation: 2,074; 50.13%; 442.64 × 2,074; 113,110 / 918,035.36; 2,880 / 918,035.36; 1.52 × 2,074; 262 − 143 = 119; 134.4 − 119 = 15.4; 120.0 + 14.5 = 134.5
12. rejection assertions: not 90% / 80 pools / $6.61 / 567 expectation; the 80 is the 80/20 ratio; the median is 8.8% of size
13. x20 guard: the x20 lane is still 20 rows / 10 sources and is not added to this lane.

`pytest tests/` = **205 passed** (13 new lane tests + 192 pre-existing); `pytest test_paper_desk_simulator.py` = 9 passed; `make tests` = **214 passed**. The x20 validator still reports `rows: 20 / sources: 10 / warnings: 0`.

Later suite growth (2026-12-06, RGK note): `pytest tests/` **234 passed** and `make tests` **243 passed**; the 205/214 above is this lane's landing-point count, with 3 new RGK note/linkage tests added.

## Next

- Read `analysis.md` §9 before any paper test; it separates adopt / adapt / observe / reject.
- Do not add the 567 or the 90% card to the repo.
- If the repo later uses the 80/20 flip, run it as a paper-only parameter sweep with explicit swap and cost assumptions.