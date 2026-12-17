# 0xGenAi 8 jurors + Hrundel75 5-agent absorption desk — what transfers (2026-12-14)

**Sources:**
- [@0xGenAi](https://x.com/0xGenAi), status `2131456227590705183`, 2026-12-11 18:28:59 UTC — “I STILL DON'T GET WHY NOBODY IS RUNNING THIS…” (likes 10, reposts 3, replies 1). Text-only post; full body is in the context.
- [@Hrundel75](https://x.com/Hrundel75), status `2132666155454095361` — “SOMEONE DROPPED THE PROMPT FOR BUILDING A COMPLETE AI TRADING TEAM INSIDE GROK BOT…” (the full body is in the context). The post says the full prompt is in a **video**, not in the text.
- Repo inspected at commit `d0c9e8e` (`main`, public). No new commit or push was made for this note.

**Scope:** observation only. No trades, no wallets, no signing, no capital. This note is docs-only; it does not change the frozen paper desk, the phase-2 `CONSENSUS_MIN_BOTS = 5` gate, the 7/12 active desk, or the 0.35–0.55 pass band.

## What the 0xGenAi post says (quoted/paraphrased, not evidence)

> I went to bed with just $60. By 7am Grok Bot had grown it into $2,604. 43x in 9 hours, and I didn't pick a single coin.
>
> 46 trades, 31 wins, 15 losses. Best single trade +$538.20.
>
> It never buys on its own. It runs a jury of 8 agents, and a coin needs 6 votes before a single dollar goes in.
>
> 2,041 new memecoins watched overnight. 1,987 voted out.
>
> The 8 jurors, one question each:
> 1. **Deployer.** Has this wallet launched and dumped before.
> 2. **Pool.** Is the liquidity locked or can it be pulled.
> 3. **Sell test.** Can a buy actually be sold.
> 4. **Snipers.** How much went in the first block.
> 5. **Holders.** New wallets every minute or 9 wallets passing it around.
> 6. **Volume.** Real buyers or wash trades.
> 7. **X posts.** People or bot accounts.
> 8. **Risk.** Size, stop and the exit.
>
> Spot only, one coin at a time, never more than 20% of the balance, stop at -11%.
>
> 23:14 UTC. PLONKO, 380 new holders in 5 minutes. $12 in, out at 23:21. +$8.70.
>
> 03:52. GRUBBLE hits the -11% stop. -$41.80. 6 minutes later Grok buys the dip back and sells at 04:07. +$538.20.
>
> TOOZY never got a cent, the sell test failed. MARBO had snipers on 31% of supply. Both voted out.
>
> 05:31. the deployer of a coin we held moved 18% of supply to a fresh wallet. The Deployer juror flipped its vote in 40 seconds and Grok sold before the dump. The exit still cost $63, it took the loss and went back to watching.
>
> Most people buy what the chart shows them. Mine sells what the wallets show it.
>
> Setup: paste the prompt into Grok Bot, put $60 in a fresh wallet, keep the 6-vote rule and the -11% stop, go to sleep.

**Arithmetic on the post's own numbers:**

| Check | Math | Result |
|---|---|---|
| Win rate | 31 / 46 | **67.39%** (post doesn't state it) |
| Watched vs voted out | 2,041 − 1,987 | **54 acted-on** candidates |
| Trades vs acted-on | 46 trades / 54 acted-on | **8 acted-on but not traded** (unexplained; could be failed sell test, size filter, or human rejection) |
| $60 → $2,604 | 2,604 / 60 | **43.4×**, consistent with the “43x” headline |
| Best trade vs start | 538.20 / 60 | **8.97× the starting $60**; **20.7%** of the final $2,604. One winner dominates the story; the other 45 trades are not reconstructable. |
| -11% stop on a 20% position | 0.11 × 0.20 | **2.2% of balance per stop** |
| GRUBBLE −$41.80 | −41.80 / (0.11 × 0.20) | implies a balance of **≈$1,900** at 03:52 if it was a full 20% position at the -11% stop. The post never states the balance at that time. If the balance were still near $60, −$41.80 is **69.7%** of the start and contradicts the stated -11%/20% rules. |
| 05:31 exit cost $63 | 63 / (0.11 × 0.20) | implies **≈$2,864** if it was the same full 20%/-11% case, above the final $2,604. It may have been a partial exit or slippage; the post doesn't say. |

The examples are **not a ledger**. They are self-reported anecdotes with no fills, slippage, fees, position sizes, or balance path. The 43x and 67% are plausible arithmetic, not evidence of an edge. The strongest transferable item is the **8-question review list**, not the P&L.

## What the Hrundel75 post says (quoted/paraphrased)

> Someone dropped the prompt for building a complete AI trading team inside Grok Bot. You paste it into Grok Bot and it builds a five-agent trading desk that monitors new memecoins.
>
> The mistake that sinks most memecoin trading bots is buying a token the moment its price starts pumping. They see rising volume, assume demand is growing and enter right when the earliest buyers start dumping their bags.
>
> - **LAUNCH CARTOGRAPHER** tracks new token launches, identifies the first successful swaps and reconstructs the entire liquidity history of each memecoin.
> - **SUPPLY TRACKER** follows the earliest buyers and monitors exactly how many tokens they still hold, when they start selling and how much supply hits the market.
> - **DEMAND METER** tracks incoming buyers, measures their actual purchasing activity and checks whether a handful of wallets are artificially inflating demand.
> - **ABSORPTION JUDGE** calculates whether fresh buyers are absorbing the selling pressure. It even removes the largest buyer from the equation to see if the setup still holds.
> - **TRADE CONDUCTOR** calculates your position size, checks available liquidity and prepares the transaction for your approval. Once you're in, it monitors your exit conditions.
>
> Every launch, rejected opportunity, transaction and trading decision gets recorded in a permanent journal.
>
> Even a memecoin pumping 300% can fail the entry requirements. If early buyers are dumping faster than new buyers can absorb their tokens, the setup gets rejected. If removing a single whale destroys the buying pressure, the bot flags the opportunity before you risk your capital.
>
> Building this from scratch used to require blockchain analysts, custom tracking tools, thousands of lines of code and weeks of engineering. Now it starts with Ctrl+v and SWARM IT GOD.

The post is a **marketing summary**, not a spec. It does not include the actual prompt, the data fields, the vote weights, the exit formulas, or the journal schema. The full prompt is in a video. The repo cannot port a video; it can only adopt the **concepts**. The post's “6 minutes to paste” is a claim about paste time, not a build or validation estimate.

## Mapping the 8 jurors onto the repo's existing 8-bot aggregator

`consensus_aggregator.py` has exactly 8 `SignalSource` classes: `VolumeMomentumBot` (line 80), `LiquidityHealthBot` (101), `HolderConcentrationBot` (119), `VolatilityDiscordBot` (137), `SocialHypeBot` (149), `TrendChangeBot` (169), `AgeSniperRiskBot` (188), `ExitRiskBot` (206). That is a different 8 from the 12 names in `paper_run.py` (`SCOUT`, `FILTER`, `ANALYST`, `DEV_WATCH`, `CONVICTION`, `SCALPER`, `CONTRARIAN`, `RESEARCHER`, `PORTFOLIO`, `EXECUTOR`, `OBSERVER`, `RISK`). Do not merge the two lists by name.

| 0xGenAi juror | Closest repo component | Honest status |
|---|---|---|
| 1. Deployer | `pumpfun_guardian.py` K5 (`dev_wallet_exit`); `lyta-grok-desk/_devwatch_agent.js` paper check | **Partial / data gap.** Rule exists, but the feed never populates the flag: 64/64 candidates in `research/artifacts/pumpfun_guardian_results_20261127T224544Z.json` have `dev_wallet_exit: false`. `_devwatch_agent.js` is a paper check, not a production agent. |
| 2. Pool | `LiquidityHealthBot` (`consensus_aggregator.py:101-118`) | **Partial.** Liquidity, fee and age only; no LP lock/unlock, no pool-state check. |
| 3. Sell test | `ExitRiskBot` (`consensus_aggregator.py:206-247`) | **Partial.** Slippage/wash/net-sells checks; no explicit pre-trade “can a buy be sold” test or fill simulation. |
| 4. Snipers | `AgeSniperRiskBot` (`consensus_aggregator.py:188-205`) | **Good.** Uses `sniper_suction_index`; this is the closest match to the 31%-of-supply example. |
| 5. Holders | `HolderConcentrationBot` (`consensus_aggregator.py:119-136`) | **Broken.** It is a fee/age bot. It reads only `fee` and `age_minutes`; it ignores `holder_count`, `top10`, and `holder_addresses`. See below. |
| 6. Volume | `VolumeMomentumBot` (`consensus_aggregator.py:80-100`) | **Good.** Volume/momentum and wash/net-sell proxies. |
| 7. X posts | `SocialHypeBot` (`consensus_aggregator.py:149-168`) | **Partial.** Narrative/bot-farm proxy; no account authenticity, follower graphs, or paid-inflation check. |
| 8. Risk | `ExitRiskBot` + `AgeSniperRiskBot` + `LiquidityHealthBot` | **Split.** There is no single “Risk” juror; size/stop/exit are spread across bots. That is acceptable for a paper desk, but it is not the post's one-question Risk juror. |

The 8-bot aggregator is a good structural match for the 0xGenAi **list**, but not for the post's **behavior**. The post says 6 of 8 votes; the repo's `pumpfun_phase2_reverse.py` uses `CONSENSUS_MIN_BOTS = 5` and a 0.35–0.55 score band. The active paper desk uses 7/12 and the aggregator uses 7/8. Quorum is policy, not evidence; changing it from this post would be a new experiment, not a port.

## Mapping the 5 Hrundel75 agents onto the repo's roles

| Hrundel75 agent | Closest repo role | Honest status |
|---|---|---|
| LAUNCH CARTOGRAPHER | `trading_desk.py` `SCOUT`/`FILTER` + `pumpfun_reverse_engineer.py` liquidity history | **Partial.** Launch detection and 3-question reverser exist; a full reconstructed liquidity history (first swap, LP adds/removes, liquidity curve) does not. |
| SUPPLY TRACKER | `ANALYST`/`DEV_WATCH` + wallet flow | **Partial.** No buyer-wallet flow, earliest-buyer holdings, or supply-release tracking in the paper feed. |
| DEMAND METER | `SCOUT` + `SocialHypeBot` | **Partial.** Wash/net-sell proxy; no buyer wallets or purchase-activity counts. |
| ABSORPTION JUDGE | `EXIT RISK` + `CONVICTION` | **Missing.** No leave-one-out / largest-buyer-removal test is wired. This is the post's most distinctive idea and the repo's biggest gap. |
| TRADE CONDUCTOR | `EXECUTOR` + `PORTFOLIO` | **Partial.** Sizing and exit logic exist; no tx preparation/approval flow, which is appropriate for zero-burn paper mode. |
| Permanent journal | `OBSERVER` + round JSON | **Missing.** No append-only log of every launch, rejection, transaction and decision. |

## What transfers

1. **The 8-question list is a better review rubric than the current bot names.** It forces the desk to ask about deployer history, pool pullability, sellability, early-block snipers, holder behavior, wash volume, X authenticity, and risk/exit. Use it as a checklist when auditing new feeds and new bot roles.
2. **The “sell test” belongs before the entry vote, not after.** A pre-trade gate that requires positive liquidity, positive volume, and a simulated exit with slippage would catch the TOOZY failure mode. It should be a gate that can stand down a candidate; it should not become a 9th voter or lower the quorum.
3. **The absorption judge is a leave-one-out veto, not a vote.** Recompute the buying-pressure estimate after removing the largest buyer; if it flips or collapses, stand down. It needs `buyer_wallets` and recent trades. When those are absent, the correct behavior is “stand down: absorption_data_missing,” not a fabricated pass.
4. **The permanent journal is an audit artifact.** Log every candidate, every vote, every stand-down reason, and every “no execution” decision in append-only JSONL. The round JSON in `pumpfun_phase2_reverse.py` is a start, but it does not record every rejection/decision or reason code.
5. **The “sells what the wallets show it” thesis supports wallet-led exits.** The repo already has `_devwatch_agent.js` and `pumpfun_guardian.py` K5. The gap is data exposure, not concept. The 05:31 anecdote is the use case: a deployer transfer visible in the wallet feed should trigger a paper exit review.

## What does not transfer

- **The 43x / $2,604 / 67% win rate / 46 trades.** No ledger, no fills, no slippage, no position sizes, no balance path. One account, one day, one winner. The best trade is 20.7% of final equity; the other 45 trades are not reconstructable. Do not use it to tune thresholds.
- **“It never buys on its own.”** Ambiguous. If six votes trigger execution, it does buy on its own; the human may only set the rules. For zero-burn/paper-only and future live use, require human approval for the first live path. Treat “never buys on its own” as a UI/permission claim, not a control claim.
- **The 5-agent prompt as a spec.** It is in a video, not text. The post gives role names and high-level behavior. Do not paste it into an agent as if it were a tested prompt.
- **“6 minutes to paste.”** That is a paste-time claim. The real work is data exposure, wallet attribution, fill simulation, and audit logging.
- **“You just need this prompt and Grok Bot.”** It ignores the data feeds, wallet risk, and audit trail. The post's own examples depend on wallet data that the repo does not currently expose.
- **The 8-bot or 12-bot quorum as evidence.** More bots is not more independent evidence. The post's 6-of-8 and the repo's 5/8 or 7/12 are policy choices. A correlated stack of role prompts over one model is not an ensemble.
- **The deployer 18% / 40-second flip as a universal rule.** It is one event. Do not overfit a 40-second flip threshold to it; use it as a test case for the data gap.

## The repo gaps that matter most (with reproducible evidence)

### 1. `HolderConcentrationBot` is not a holder bot

`consensus_aggregator.py:119-136` reads only `fee` and `age_minutes`. It never reads `holder_count`, `top10`, or `holder_addresses`. A synthetic pair with 5,000 holders / top-10 10% and another with 12 holders / top-10 95% produce the **same** signal:

```
HolderConcentrationBot: buy +0.30 tag=fresh_low_fee evidence={'fee_bps': 30, 'age_min': 30}
```

All other 7 votes were identical in both cases (`VolumeMomentumBot +0.33`, `LiquidityHealthBot +0.20`, `VolatilityDiscordBot +0.10`, `SocialHypeBot +0.20`, `TrendChangeBot +0.15`, `AgeSniperRiskBot +0.10`, `ExitRiskBot +0.10`), so the full-desk sum was **0.3375** for both 5,000/10 and 12/95.

The bot's name promises holder concentration; its behavior is a fresh-low-fee score. The 0xGenAi “Holders” juror is therefore not implemented, and the Hrundel “SUPPLY TRACKER”/“ABSORPTION JUDGE” have no holder/wallet input to consume.

### 2. `RealMarketBuilder` overwrites observed fields with fabricated defaults

`paper_trade_exec.py:98-158` has a docstring saying “No hidden 'guessing'; every proxy is labeled with a comment.” The code still overwrites even when the input carries the fields:

- `augmented["age_minutes"] = 5` (line 118) — always 5, even if the input says 120.
- `augmented["holders"] = max(1, min(200, int(liq / 50.0)))` (line 120) — computed from liquidity, not the input.
- `augmented["top10_concentration"] = 20.0` (line 119) and `dev_holdings = 3.0` (line 121) — constants.
- `Market(... holders=holders, top10_concentration=20.0, dev_holdings=3.0, unique_wallets=unique_wallets, holder_addresses=[], buyer_wallets=[])` (lines 140-157) — the `Market` gets synthesized holders/top10/dev and **empty wallet lists**, discarding `pair["holder_addresses"]` and `pair["buyer_wallets"]`.

Synthetic test with input `age_minutes=120`, `holders=12`, `top10_concentration=95.0`, `dev_holdings=45.0`, `unique_wallets=9`, `holder_addresses=["h1"]`, `buyer_wallets=["b1"]`:

```
age_minutes in -> 120 | out: 5
holders out: 200 | top10 out: 20.0 | dev out: 3.0
Market holders/top10/dev/unique: 200 20.0 3.0 120
Market holder_addresses/buyer_wallets: [] []
```

This is not a proxy for missing data; it is a rewrite of data that was present. It also empties the exact fields the Hrundel Absorption Judge needs (`buyer_wallets`, `holder_addresses`) and the 0xGenAi Deployer juror needs (`dev_holdings`, holder concentration). A future implementation of either feature on this builder would read fabricated numbers. The docstring says “No hidden guessing,” but the code guesses/overwrites by default. This is a P0 bug for any wallet-aware feature.

### 3. `pumpfun_guardian.py` K5 is armed but cannot fire

`pumpfun_guardian.py` has a deployer-watch rule keyed on `dev_wallet_exit`, but the field is never produced by the feed. In `research/artifacts/pumpfun_guardian_results_20261127T224544Z.json`, all 64 candidates have `dev_wallet_exit: false`. The 0xGenAi 05:31 anecdote (deployer moves 18% of supply to a fresh wallet) is exactly this event. The rule exists; the data does not. A wallet/transfer feed is the missing piece, not another bot.

### 4. There is no append-only decision journal

`pumpfun_phase2_reverse.py:99-103` writes one round JSON with candidates, verdicts, stand-downs, and a pass band. It does not log every launch, rejection, vote, or “no execution” decision with a reason code. `paper_run.py:636-675` logs to stdout and writes `trading_desk.html` / `trading_desk_state.json`; it does not write a decision journal. The Hrundel “permanent journal” is an audit concept, not an implemented artifact. The paper desk's `$2–6` comment in `paper_desk_simulator.py:10` is a capital ledger, not a decision journal.

### 5. Naming collision: `DEV_WATCH` is not a deployer watcher

`paper_run.py:212-221` labels `DEV_WATCH` “Late momentum chaser”: it buys when `change24h > 10` and sells when `change24h < -15`. The existing `lyta-grok-desk/paper_check_hrundel_dev_watch_prompt.txt` is a check template. If someone maps Hrundel's DEPLOYER WATCH onto the 12-bot `DEV_WATCH`, they will think deployer risk is covered when it is a momentum chaser. Rename or document the mapping before adding a new deployer agent.

## What I would change (proposal; no code change in this note)

**P0 — fix the data path before adding wallet features**
1. `RealMarketBuilder.from_pair`: use `setdefault` for observed fields; only synthesize fields that are missing, and emit a `proxy_used` list per field. Preserve `holder_addresses`, `buyer_wallets`, `holders`, `top10_concentration`, `dev_holdings`, and `age_minutes` when present.
2. `HolderConcentrationBot`: read `holder_count`, `top10`, and `holder_addresses`. If they are absent, emit `hold`/`stand_down` with `missing=holders`, not a buy. If present, score concentration (top-10 share, unique-wallet count) and wash behavior separately.
3. Add a regression test that observed `age_minutes`, `holders`, `top10_concentration`, `dev_holdings`, `holder_addresses`, and `buyer_wallets` pass through unchanged. The current behavior would fail it.

**P1 — add the two concepts as gates/vetoes, not new voters**
4. **Sell-test gate:** require `liquidity_usd > 0`, `vol24_usd > 0`, and a simulated exit with slippage/fees. If missing, stand down with `sell_test_data_missing`. Keep it out of the 8-vote quorum.
5. **Absorption judge / leave-one-out:** when `buyer_wallets` and recent trades exist, recompute pressure after removing the largest buyer; if the setup flips or pressure collapses, stand down with `absorption_leave_one_out`. When data is missing, stand down with `absorption_data_missing`. Do not add a vote weight.
6. **Deployer feed:** expose `dev_wallet_exit` / dev transfer history from the wallet feed, and wire K5 to it. The 64/64 false result shows the flag is not produced today.

**P2 — add the audit journal**
7. Append-only JSONL per round: timestamp, pair, all 8/12 signals, consensus, stand-down reasons, “no execution,” and any proxy fields used. Add a test that every round writes exactly one journal line and that stand-downs carry a reason.

**P3 — benchmark before any threshold change**
8. Run 20 paper rounds before/after the data fixes. Compare pass rate to the 0.35–0.55 band. If outside, tune the filters or revert. Log the journal; do not change capital, wallet, or execution. The user's pass-rate constraint is a hard guard.

## Verdict

**Adopt:** the 8-question juror list as a review rubric; the sell-test gate concept; the leave-one-out absorption veto; the permanent journal as an audit artifact; the wallet-led exit thesis.

**Adapt:** map the 5 Hrundel roles onto existing `SCOUT`/`ANALYST`/`EXIT RISK`/`CONVICTION`/`EXECUTOR`/`OBSERVER` roles and the 8-bot aggregator. Do not add 5 new voters, do not lower the 5-bot or 7/12 quorum, and do not treat a correlated stack as independent evidence.

**Reject:** the 43x / $2,604 / 67% as evidence; “never buys on its own” as a control claim; the video-only 5-agent prompt as a spec; “6 minutes to paste” as a build estimate; the deployer 18%/40-second flip as a universal rule.

**Observe:** the 05:31 deployer move and the $63 exit cost — they are the right test cases, but the feed must expose the wallet/transfer data first.

**Repo update:** new note + `research/notes/README.md` index row + `LEARNINGS.md` section 10 + `GET_STARTED.md` pointer + `tests/test_juror_absorption_note_discoverability.py` (4 tests; suite 241/250). No paper code change, no x20 change, no commit/push until approved. If you want the P0 data-path fix, say **“patch the data path”** and I'll implement it with the regression test and a 20-round benchmark; it should stay zero-burn and paper-only.

**Bottom line:** the posts give two good ideas — a disciplined juror checklist and a leave-one-out absorption veto — but the repo currently has a data-fabrication bug (`RealMarketBuilder`) and a holder bot that ignores holders (`HolderConcentrationBot`), so the absorption judge would read invented wallets. The highest-value help is fixing that path and adding the journal, not adding five more agents.
