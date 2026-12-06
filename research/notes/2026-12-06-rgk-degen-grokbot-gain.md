# @rgk_degen 12-agent "zero-touch" gain post — checked and learned from (2026-12-06)

**Source:** [@rgk_degen](https://x.com/rgk_degen), status [2129535724789629262](https://x.com/rgk_degen/status/2129535724789629262), 2026-12-06 11:17 AM (PST). The live page was not reachable (keyless Exa returned `SOURCE_NOT_AVAILABLE`); the post text was recovered from the cached X page and the extraction cache. The same page carries a separate Grok 4.6 pricing/allowance post; it is not part of the 12-agent claim.

**Linked 7-day companion:** [@rgk_degen](https://x.com/rgk_degen), status [2126271880428396969](https://x.com/rgk_degen/status/2126271880428396969), 2026-12-07. The search description quotes: "$1 → $74,615, 2,728 trades, 1,882 wins, 43,000,000,000 volume, 90% win rate." The companion post itself was not reachable for direct extraction; treat its numbers as quoted, not independently verified.

**Related third-party observation:** [@MarkoCardoso2](https://x.com/MarkoCardoso2), status [2129693287124164194](https://x.com/MarkoCardoso2/status/2129693287124164194), "17 accounts that started with 0.015 SOL at exactly the same timestamp and followed the same 12-agent flow, 7 days later." The post lists 15 accounts ending at 0.015 and 2 at 0.022, then says "Total: 44.82 SOL from 17 accounts. Most accounts ended near flat."

**Scope:** observation only. No trades, no wallets, no signing, no capital. No paper-desk or frozen-spec change.

## What the post says (quoted, not paraphrased)

> I GAVE GROK BOT $1 AND DIDN'T TOUCH IT FOR 72 HOURS
> day 1: $1 → $24.31
> day 2: $24.31 → $949.12
> day 3: $949.12 → $40,937.09
> 105 flips. none of them mine
> 12 agents sit around one Grok. every coin goes to a vote:
> smart money, dev check, rug filter, X sentiment, volume flow, liq hunter, TG scanner, migration
> size calc picks the bag
> sniper takes the entry
> exit manager takes the profit
> risk gate can stop all of it
> the rule is simple. 10 out of 12 have to say yes or nothing happens
> 60 coins got a no. most of them rugged within the hour
> 11 trades went red. the biggest win was +$5,127.68
> $1 is all it needed
> would you trust 12 agents with your dollar?
> built by RGK

The post gives no agent names, model versions, prompts, vote records, fill prices, slippage assumptions, fee schedule, or per-trade P&L. "10 out of 12" is a threshold, not a log. "none of them mine" means the account owner did not click; it does not show what the agents were told, how the exits were triggered, or whether the $1 was actually the full bankroll.

## The arithmetic checks

The dollar levels are internally consistent:

| Step | Calculation | Multiple | Return |
|---|---|---:|---:|
| Day 1 | $1 → $24.31 | ×24.31 | +2,331.00% |
| Day 2 | $24.31 → $949.12 | ×39.0423693953 | +3,804.24% |
| Day 3 | $949.12 → $40,937.09 | ×43.1316271915 | +4,213.16% |
| Total | $1 → $40,937.09 | ×40,937.09 | +4,093,609.00% |

The one arithmetic caveat I can verify is day 1: **$1 → $24.31 is +2,331%, not +2,431%**. An alternate extraction of the same post shows a day-1 label of +2,431%; that is 100 points above the arithmetic. Day 2 and day 3 labels in that extraction match the arithmetic. The cached page text has no percentage labels, so treat the label-level claim as a separate unverified detail — but if the post shows +2,431%, it is the only number in the chain that does not reconcile. The equity curve itself is not the problem.

The post's other counts are directionally plausible but not checkable: 60 "no" answers and 11 red trades out of 105 flips are 57.1% and 10.5% respectively; the post does not say whether the 60 no's are 60 flips, 60 coin votes, or 60 rejected signals. The +$5,127.68 biggest win is small relative to the $40,937.09 final balance, which is consistent with a long tail of gains, but one large win does not demonstrate the 10/12 rule is doing the work.

## The 7-day companion does not reconcile

The quoted companion claims **$1 → $74,615, 2,728 trades, 1,882 wins, 43,000,000,000 volume, 90% win rate**. Three things do not fit:

1. **Win rate:** 1,882 / 2,728 = **69.0%**, not 90%. A 90% win rate on 2,728 trades would require 2,455 wins, not 1,882.
2. **Volume:** 43,000,000,000 for 7 days is less than the 110,000,000,000 the 3-day post attributes to 72 hours. A week's volume that is 39% of a 3-day volume is a red flag unless the two numbers use different definitions (e.g. one is gross notional, the other is net, or one includes a different venue).
3. **No ledger:** 2,728 trades and 1,882 wins are not a fill ledger. Without timestamps, sizes, fees, and exit prices, the win rate cannot be separated from survivorship, cherry-picking, or a different starting bankroll.

The companion's $74,615 / $1 = ×74,615 (+7,461,400%) is arithmetically fine, but the internal counts are not.

## The 17-account loop contradicts its own total

The third-party post lists 17 accounts that started at 0.015 SOL each. Fifteen end at 0.015 and two end at 0.022. That is:

- Starting bankroll: 17 × 0.015 = **0.255 SOL**
- Ending bankroll from the listed table: 15 × 0.015 + 2 × 0.022 = 0.225 + 0.044 = **0.269 SOL**
- The post's stated total: **44.82 SOL**

44.82 SOL is not 0.269 SOL; it is 166.6× the listed ending balance. Even if all 17 accounts ended at 0.022, the total would be 0.374 SOL. The table and the total cannot both be complete. Either the 44.82 figure is a different unit/metric, the table is a sample, or the total is wrong. This is the strongest reason to treat the loop as marketing rather than evidence: it is not just unverified, it is internally inconsistent.

## The central issue: 12 agents around one Grok is not an ensemble

The post says it in one line: **"12 agents sit around one Grok."** That is one model, twelve role prompts, sharing the same market state and the same context. It is not twelve independent models or twelve independent data feeds. A 10/12 vote can still be useful as a prompt-level filter, but the consensus is correlated by construction. If the "risk gate" is one of the twelve, the other eleven are not a separate risk architecture; they are one risk architecture with eleven names.

The post also does not say whether the 10 yes-votes include the risk gate, how ties are handled, whether the 10/12 rule was applied in real time, or whether the same 10 yes's would have approved a rug. "Most of them rugged within the hour" is a post-hoc result, not a proof that the vote would have rejected them before the entry. Without the vote records and the order/fill ledger, the 10/12 rule cannot be tested.

## The counterweight: a controlled Grok 4.6 result lost

The [aemdur/grok-bot-scam-analysis](https://github.com/aemdur/grok-bot-scam-analysis) repo includes a controlled **Nof1 Alpha Arena** comparison in its results: Grok 4.6 **down about 58% on $10,000 real capital over 14 days**, versus Gemini 2.5 Flash about +5% (quote: "Grok 4.6: down about 58% on $10,000 real capital over 14 days in a controlled Nof1 Alpha Arena comparison; Gemini 2.5 Flash about +5%"). That is a different setup from the 12-agent flow, and it is a small controlled sample, but it is the closest thing to a falsification of the "Grok can do 40,937× on $1" story: a real-capital Grok run in a controlled arena lost badly. It does not disprove a lucky 72-hour run; it does make the 40,937× claim look like a tail event, not a repeatable edge.

## Why the pattern repeats

The same shape appears in the 7-day companion ($1 → $74,615, 2,728 trades), the 17-account 7-day loop (0.015 → 0.022 for two accounts, "44.82 SOL" total), and the separate 6-month/60-40 account. That is one family of claims: a tiny bankroll, a dramatic multiple, a 10/12 or 12-agent consent narrative, a "zero-touch" story, and no wallet/ledger. They are not independent confirmations of one another. Treat them as one marketing template with different numbers.

The transferable lesson is not "the 12-agent stack is bad." It is: **a consensus vote is only as good as the independence of the voters and the transparency of the ledger.** Ten yes's from twelve role prompts over one Grok, with no per-trade log, is not a 10/12 independent check. The current desk's 7/12 paper gate is a simulator convention, not evidence of a real-money edge; the post's 10/12 is higher, but the 40-seed bench swept 5-8 and found 7 best. Do not raise the paper threshold to 10/12 from this post; 9-10 is outside the measured range.

## LYTA verdict

**Observe only. No paper-desk change. Do not adopt the 10/12 threshold or the 40,937× result as evidence.**

What I would change, if anything, is a *record-keeping* requirement, not a threshold: any future "agent stack" note must include the exact model/version, the full prompt set, the vote records, the entry/exit prices, fees, and a public or hashed ledger. Without those, a 10/12 consensus is a story, not a reproducible result. The post's own "full log, DM me" is the opposite of a public audit trail.

Next step: none for the paper desk. Repo update is research-lane docs only: this note, the notes index, `LEARNINGS.md`, `GET_STARTED.md`, and the onboarding test assertion. No x20 change (still 20 rows / 10 sources). No commit or push.