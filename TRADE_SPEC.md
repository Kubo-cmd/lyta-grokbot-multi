# Route C — What It Trades (Pump.fun Phase 3)

**Status: paper-only, observation-only.** No real capital, no wallet, no signing, no orders. Every run prints:

> No real trades, no wallet, no signing. All paper.

This is the trade definition for `pumpfun_phase3_calibrated_run.py`. If the code and this document disagree, stop and reconcile them; the document is the contract.

**One-line definition:** It buys **long-only, fresh pump.fun tokens** that clear a five-field quality screen (age ≥ 2 minutes, liquidity ≥ $50,000, 24h volume ≥ $500,000, rug risk ≤ 0.55, fee ≤ 1.2%) **and** the 7-of-8 consent / |combined_score| ≥ 0.35 A3b gate; it sizes each paper position at **$0.20–$0.85 notional** from **$6.00 paper capital** and exits on **+3% target gain, −35% stop loss, −30% trailing, a 12-tick stall, or a 200-tick cap**. It trades nothing else.

---

## 1. The trade object

| Field | Definition |
|---|---|
| Venue | Solana **pump.fun** tokens (DEX quote SOL in the live scan) |
| Direction | **Long-only.** No shorts, no leverage, no perps, no real-money execution |
| Asset class | Fresh / early pump.fun tokens with a public pool and a 24h volume screen |
| Accounting | **USD per base token.** The paper harness prices each token in USD (`price` = USD per base token); `cap`, `position_val`, and P&L are USD. The live venue quotes SOL, so the feed normalizer must convert the SOL quote to USD before this harness sees it. This is a paper accounting convention, not a live SOL quote execution. |
| Size | Base units (`size`), derived from a USD target value divided by the entry price |
| Capital | **$6.00 paper capital**, never real money |
| Tick | 2.5 simulated seconds per price tick; 200-tick cap ≈ 8m20s |
| Run mode | Observation-only by default: scan, vote, size, simulate. No order is sent anywhere. |

**The unit trap:** the code's `price` is a USD price per base token, not a SOL quote. If the live feed hands it SOL per token, sizing and P&L will be wrong by the SOL/USD rate. Fix the normalizer before any live-capability claim.

---

## 2. Entry funnel — what must be true to buy

A candidate must pass **both** the quality screen and the A3b gate.

### 2.1 Quality screen (`screen_pair`)

| Check | Floor / ceiling | Rejected when |
|---|---|---|
| Age | ≥ 2 minutes | `too_new` |
| Liquidity | ≥ $50,000 | `thin_liquidity` |
| 24h volume | ≥ $500,000 | `low_vol24` |
| Rug risk | ≤ 0.55 | `high_rug_risk` |
| Fee | ≤ 1.2% | `high_fee` |

A pair can fail on more than one check; every failed check is logged as a reason. These are **entry** floors, not promises of safety. A pass still means "not obviously bad on these five fields."

### 2.2 A3b consensus gate

- **8 distinct bots** vote on every candidate: 5 heuristic modules (volume, liquidity, holder concentration, volatility, social hype) + 3 independent axes (trend change, age/sniper risk, exit risk). No duplicate volume copies count twice.
- **Consent floor: 7 of 8 BUY votes.** This is the calibrated A3b floor, not the Phase 2 frozen 8-of-8 baseline. The Phase 2 8/8 baseline was structurally unreachable on the 24-candidate pool (max observed 7/8); 7/8 is the minimum floor that produced a 35–55% pass band on the 13-candidate calibration pool.
- **Score floor:** `|combined_score| >= 0.35`.
- **No blocking tags:** `hidden_liquidity`, `rug`, or any other stand-down tag must be empty.
- If any of the above fails, the pair stands down and is logged with the exact missing vote / score / tag. No partial trade.

The roster is eight distinct implementations. The gate is not "8 bots where three are volume copies"; the copy bug is fixed in `build_voters()`.

---

## 3. Sizing — how much one paper position can be

```
risk_usd        = CAPITAL × 3%                     = $0.18
base_value      = clamp(risk / max(|combined_score|, 0.35), $0.20, $0.85)
size            = base_value / entry_price
position_val    = size × entry_price
cap             = $6.00
max_value       = cap × 5 = $30.00
if position_val > max_value: size = max_value / entry_price
```

- The micro band **$0.20–$0.85** is the binding constraint for the calibrated constants. The 5× $30 cap is a guard above the band; it is not the reason positions stay small.
- `size` is rounded to 6 decimals.
- No token may be bought at a size outside the micro band or above the 5× cap. The calibration run confirms every closed position value is inside $0.20–$0.85.

---

## 4. Exit rules — what makes a trade close

The position is marked every tick. On each tick, in this order:

1. **Target gain:** price ≥ entry × (1 + 3%) → close at the mark. Reason: `TARGET_GAIN`.
2. **Stop loss:** price ≤ entry × (1 − 35%) → close at the mark. Reason: `STOP_LOSS`.
3. **Trailing:** price ≤ high-water mark × (1 − 30%) → close at the mark. Reason: `TRAILING_LOSS`.
4. **Stall:** no new high for 12 ticks (30s at 2.5s/tick) → close at the mark. Reason: `STALL`.
5. **Time cap:** 200 ticks (about 8m20s) → close at the mark. Reason: `TIME_OUT`.

There is **no `bc_drop` / break-even close rule in Route C.** The legacy phase-2 clean-up rule is removed from the trade definition and the run header; if you see `bc_drop` in a new log, the code and the spec have diverged.

The stop is a **trigger**, not a guaranteed loss cap: gaps, slippage, and failed fills can realize more than −35%. The target is a trigger, not a guaranteed +3% fill.

---

## 5. The calibration pool — what the 13 candidates actually are

`simulated_candidates(seed=2)` is a fixed 13-candidate exercise pool: **8 green spot tapes, 3 red tapes, and 2 empty-narrative dry runs**. It is not a live market sample and it is not a backtest.

### 5.1 The 5 trades (frozen seed 2)

| Pair | Entry (USD/base) | Size (base units) | Position value | Exit | P&L (USD) |
|---|---:|---:|---:|---|---:|
| NIGHT | 0.00000067 | 559,701.492537 | $0.375000 | STALL | −$0.0143 |
| MOON | 0.00003300 | 10,519.856229 | $0.347155 | STALL | −$0.0021 |
| TITAN | 0.00000096 | 392,670.157068 | $0.376963 | TARGET_GAIN | +$0.0135 |
| JADECLAW | 0.00001800 | 20,661.157025 | $0.371901 | TARGET_GAIN | +$0.0113 |
| GOBLIN | 0.00042000 | 1,014.370245 | $0.426036 | STALL | −$0.0131 |

Totals: **5 trades, 2 won, 3 stalls; P&L −$0.0047; avg/trade −$0.0009; win rate 40%.** All five position values are inside the $0.20–$0.85 micro band.

### 5.2 The other 8 candidates (stand-downs)

- **NEWFEE**, **GOLD**, **FIVE**, **PUMP**, **NEON**, **RUGGY** — failed the A3b consensus gate (consent/score/tag) and stood down. The log prints the exact missing vote/score/tag for each; for example NEWFEE is 5/8 consent, score +0.022 < 0.35, tag `hidden_liquidity`.
- **THIN**, **DRY** — failed the quality screen (`low_vol24`); DRY also had $150k liquidity.
- The full per-candidate reason list is in the verbose `ROUTE_C_*.log`.

The pool deliberately includes rejects so the run exercises the stand-down path, not just the five winners. A "5 trades" result is only meaningful with the 8 stand-downs in the same log.

---

## 6. What it does **not** trade

- No real money, no wallet connection, no signing, no live order placement.
- No BTC/ETH Circuit pairs, no altquote pairs, no cross-venue arbitrage.
- No shorts, no leverage, no perps, no OTC.
- No token below the 2-minute age floor, $50k liquidity floor, $500k 24h volume floor, 0.55 rug-risk ceiling, or 1.2% fee ceiling.
- No token without 7 of 8 BUY votes and a |score| ≥ 0.35.
- No `bc_drop` close rule.
- No claim that the 13-candidate pool is statistically representative. It is a deterministic calibration draw, chosen to exercise the funnel and the stand-downs.

---

## 7. Reproduce and verify

```bash
# Run the following commands from the repository root.
python3 pumpfun_phase3_calibrated_run.py
```

Expected tail:

```
live   : 30 scanned, 0 qualified, 0 trades, 0 won
sim    : 13 scanned, 5 qualified, 5 trades, 2 won
realized P&L : $-0.0047  | avg/trade $-0.0009
exit reasons : {'STALL': 3, 'TARGET_GAIN': 2}
win rate     : 40% (simulated pool)
(zero-burn: no real trades executed, no capital moved)
```

The live scan is read-only observation; it may print 30 candidates and 0 qualified depending on feed availability. The simulated pool is deterministic and must produce the numbers above on every run.

Regression test:

```bash
python3 -m pytest tests/test_phase3_trade_spec.py -q
```

The test is 14 checks: frozen constants, the 8-distinct-bot roster, the 13-candidate composition, the 5/13 qualification, the 2/5 win count, the micro-band sizing, exit triggers, the `MAX_TICKS` cap, the verbose log, the absence of `bc_drop`, and the quality-screen rejects. The verbose log's header carries the observation-only declaration (*This run is observation only. No trades executed.*), and every consent is printed over the full 8-bot roster (`consent/8`), never over the vote floor or a signal count. `PER-PAIR RESULTS (CLOSED)` prints entry, exit, notional, size, signed P&L, exit reason, tick count, score, and consent/denominator for every closed trade.

---

## 8. Known limits / honest caveats

- The 8-bot vote is a **paper** consensus. It is not a live order routing or execution guarantee.
- The 35% score floor and 7/8 consent floor are calibrated on one 13-candidate pool. They are not proven live-edge filters.
- The exit triggers are mark-to-market simulations. Real fills, fees, slippage, and MEV can change realized P&L.
- The `price` USD convention is a harness choice. Any live SOL-denominated feed must normalize it first.
- The calibration result is 40% win / 5 trades. It is not a promise of profitability; it is evidence that the funnel, sizing, exits, and stand-down logging all execute as specified.