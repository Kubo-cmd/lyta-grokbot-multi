# @lumixsv "leaked Grok Bot prompt" $50 → $4,481.15 post — checked and learned from (2026-12-20)

**Source:** [@lumixsv](https://x.com/lumixsv), status `2134629899507740854`, 2026-12-20 12:40:02 UTC. The live page was reachable through keyless Exa; exact text and counts were also read from `api.fxtwitter.com/lumixsv/status/2134629899507740854`. The post is a note tweet with a 20-second video; the video transcript is not available, so this note uses the post body only.

**Linked article:** X article `2129566712299200513`, quoted in the parent post `2129875175537533247` (2026-12-07), titled "Grok Bot Trader, Beginner to Pro: 38 Prompts and 9 Lessons on Altcoin Perps." The article page itself was not extractable; only the post body, the article title/date, and the parent post's metrics are sourced. Do not paste the article prompt.

**Reported metrics:** 4,146 views; 2 replies; 8 reposts; 68 likes; 36 bookmarks (fxtwitter). One extractor showed 4,145 views; the one-view difference is not material.

**Scope:** observation only. No trades, wallets, signing, or capital. No paper-desk, threshold, freeze-lock, or x20 change. Do not paste the article prompt.

## What the post says (quoted, not paraphrased)

> A dev leaked the Grok Bot prompt that says no to almost every coin
>
> Ran it on $50 before bed. $4,481.15 by 6:30am
>
> 8.5 hours, 17 trades, 16 green
>
> I picked nothing. It ran 23,278 checks and threw out 23,261
>
> 8 agents, 5 gates:
>
> 1. Dev: creator wallet with a past rug = dead coin
> 2. Holders: top 10 own more than 50%, no buy
> 3. Trend: EMA 9 above EMA 21, price above both, MACD over its signal
> 4. Volume: this minute needs 2x the 10-minute average
> 5. Launch: under 10 minutes old, $12-30K cap, still on the curve. Too new for 3 and 4, so it buys and parks a sell at x18
>
> Launches still have to pass 1 and 2. 20% per trade, 50% on launches, max 4 open
>
> Exits: -12% stop, 30% trail after x2, out after 60 minutes
>
> 00:45. OSTR, 2 minutes old, $15.3K market cap. $124.13 in. The x18 sell got hit at 00:56. +$2,065.75 after fees
>
> That one trade took the balance from $303.33 to $2,369.08
>
> By 5am OSTR had slid to $123K. The bot had sold hours before
>
> 00:58. INSTAR got stopped out, -$6.83. The bot bought back 26 minutes later and sold at 02:24. +$270.69
>
> NIKUMARU: the dev rugged before. EARTH: top 10 owned 72.1%. Neither got a buy
>
> Setup:
>
> 1. Give Grok Bot the prompt
> 2. Fund it with $50
> 3. Leave the -12% stop and the x18 sell alone
> 4. Go to sleep
>
> The full prompt is in the article below. Free, and almost nobody runs it yet
>
> Save this for tonight ↓

The post gives two itemized trades and a final balance. It does not give a per-trade ledger for the other 14 trades, the full prompt, model versions, agent definitions, vote records, or fills.

## Arithmetic checks

| Claim | Check | Read |
|---|---|---|
| $50 → $4,481.15 | 4481.15 / 50 = **89.623×** = **+8,862.30%** | arithmetic is consistent; no ledger |
| 17 trades, 16 green, 1 red | 16/17 = **94.1176%**; 1/17 = **5.8824%**; 16 + 1 = 17 | internally consistent, but one win can dominate the total |
| 23,278 checks, 23,261 thrown out | 23,278 − 23,261 = **17 passes**; 23,261/23,278 = **99.927%** thrown out | exactly matches the trade count; "checks" is not defined |
| OSTR: $124.13 position on a $303.33 balance | 124.13 / 303.33 = **40.92%** of balance, not the stated 50% launch size | the post does not explain the reserve or whether 50% is of free cash |
| OSTR: $124.13 × 18 | 124.13 × 18 = **$2,234.34**; gross profit = **$2,110.21** | the +$2,065.75 net implies **≈$44.46** in fees/costs |
| OSTR balance path | $303.33 − $124.13 + ($2,234.34 − $44.46) = **$2,369.08** | the example reconciles exactly |
| OSTR timeline | 00:45 → 00:56 = **11 minutes**; 2 minutes old at entry | consistent with a launch exit |
| INSTAR timeline | 00:58 stop → bought back 26 min later (01:24) → sold 02:24 = **60 minutes** on the second leg | consistent with the 60-minute time exit; the −$6.83 stop is not reconcilable without size |
| 8.5 hours before 06:30 | implies a **~22:00** start the previous day | the post does not state the start time |
| 16 green / 1 red | 16 + 1 = 17 | only OSTR and INSTAR are itemized; 14 trades are not |

The OSTR example is the strongest piece of internal arithmetic in the post: the x18 target, the $124.13 position, the $303.33 starting balance, the implied $44.46 costs, and the $2,369.08 ending balance all reconcile. That does not make the other 14 trades auditable.

## What does not reconcile / what is missing

- **No per-trade ledger.** Only OSTR and INSTAR are itemized. The other 14 trades have no entry/exit prices, sizes, fees, slippage, or timestamps. A final $4,481.15 cannot be reconstructed from two points.
- **"8 agents" is not an ensemble claim by itself.** The post does not say whether the 8 agents are 8 models, 8 role prompts, or 8 data feeds. "5 gates" are criteria, not 8 independent voters. A 16/17 green count is a win rate only if the 17 trades were selected by a pre-registered rule and the 23,278 checks had a meaningful base rate.
- **The launch carve-out is ambiguous.** The post says launches are "too new for 3 and 4," so they buy and "park a sell at x18." The general exit list also says "30% trail after x2." It does not say whether the x18 limit replaces the trail, runs alongside it, or is a separate limit order. The OSTR example shows the x18 hit, but not whether a trail was also active.
- **The 50% launch sizing is not shown in the example.** The OSTR position was 40.92% of the stated balance. That is plausible if 50% is of free cash after a reserve, but the post does not say. The "20% per trade, 50% on launches, max 4 open" rules are therefore not fully reproducible from the example.
- **The gates are heuristics, not proofs.** "Creator wallet with a past rug = dead coin" treats a past rug as a current kill; it does not define how a past rug is identified. "Top 10 own more than 50%" depends on whether the top 10 includes burns, locks, CEX inventory, and team wallets. "EMA 9 above EMA 21" and "MACD over its signal" are lagging trend filters. "This minute needs 2x the 10-minute average" is noisy and can favor low-liquidity spikes. These are plausible rules; none is a measured edge.
- **The article is the actual prompt.** It is titled "38 Prompts and 9 Lessons" and is described as free. That is a template/funnel shape. The article page was not extractable, so the prompt content, model versions, and exit logic are unknown. Do not paste it into an agent.
- **The 23,278/23,261 numbers are directionally plausible but not defined.** "Checks" could be token scans, agent votes, or gate evaluations. The 17 passes matching the trade count is a good consistency check, but it does not show that 23,261 unique tokens were screened or how many launches existed.

## What maps onto this repo

- **Pre-trade dev/holder gates and a launch exception** are already the shape of `pumpfun_guardian.py` / `consensus_aggregator.py` / `pumpfun_reverse_engineer.py`. The post's five-gate sequence is a paper-filter idea, not a new edge. The repo's 12-bot consensus is deterministic weights over a simulator, not 12 independent models; the post's "8 agents" is not evidence for changing that.
- **A launch carve-out** that skips Trend/Volume but still requires Dev+Holders is a rule, not a measured threshold. Do not change `CONSENSUS_MIN_BOTS` from 5, and do not change the freeze lock.
- **A time/price ledger** is the transferable part: entry/exit timestamps, sizes, fees, and a fill path. The repo already writes `pumpfun_guardian_journal.jsonl` and result JSONs; they record decisions, not fills. If this were adopted, add a paper-only fill ledger before any threshold change.
- **The example arithmetic is a useful test fixture.** The OSTR reconciliation can be used as a unit test for a paper ledger: position × target − implied fees = net proceeds; starting balance − position + net proceeds = ending balance. That tests the arithmetic, not the strategy.

## LYTA verdict

**Observe only. No paper-desk change. Do not paste the article prompt. Do not adopt 16/17 or 89.623× as evidence.**

What I would change, if anything, is a *record-keeping* requirement, not a threshold: any future "agent stack" post must include exact model/version, the full prompt set, vote records, entry/exit prices, sizes, fees, and a public or hashed ledger. Without those, a 16/17 claim is a story, not a reproducible result. The post's own "the full prompt is in the article" is the opposite of a public audit trail.

**Repo update:** new note + notes index row + LEARNINGS §13 + GET_STARTED bullet + `tests/test_lumixsv_note_discoverability.py` (3–4 tests). No paper code, threshold, freeze-lock, or x20 change. No commit/push in the note itself; the lane commit will record the suite result.

**Next step:** none for the paper desk. Keep the OSTR arithmetic as a ledger test fixture; do not add a launch carve-out or a 16/17 threshold without a fill ledger.