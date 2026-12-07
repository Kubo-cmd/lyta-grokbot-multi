# Post card — PMetaTrader, Meteora DLMM LP bot

**Lane:** `2026-12-06-pmetatrader-meteora-dlmm-lp`
**Status:** Research only. No live capital. No repo code changes from the source itself.

## Source metadata

| Field | Value |
|---|---|
| Post URL | `https://x.com/PMetaTrader/status/2129368341139865960` |
| Post ID | `2129368341139865960` |
| Author | PMetaTrader — profile bio: "Meteora DLMM LP \| 30 → 567 SOL in 83 days" |
| Post created (UTC) | `2026-12-06T00:12:28Z` |
| Engagement | 175 likes / 12 reposts / 15 replies (as extracted) |
| Media | One LP Agent dashboard screenshot, `card_raw_lp_agent.jpg` (sha256 `88244691ff3e67ae9b6498c53224bb0b0de7bc4585dcf591e6e51c3dfc66aba4`) |
| Lane created | 2026-12-06 (UTC) |

The post is a third-party breakdown of a private LP bot's performance. The
numbers below are the poster's claims. They are useful as a research hypothesis
and a reconciliation exercise; they are not independently verified on-chain here.

## Verbatim post text

> I found an LP bot running a strategy we haven't explored yet
>
> While SOL fell from $118 to $70 it made +134 SOL
>
> What the bot does:
>  - Provides liquidity in meme/SOL pools on Meteora DLMM: 275 pools, 199 tokens, 2,075 positions
> - Holds one position per pool. As soon as it closes, the next one opens 6 seconds later
> - Small positions: usually 2–13 SOL, with 80–290 SOL deployed
> - Spot shape, ~61 bins, mostly bin step 100, so the range is about 55% wide
> - No stop loss or take profit. A position is held 16.5 hours on average.
>
> The key trick is the flip. Where price went in the last position decides how it enters the next one:
>
> Price went up and it's holding SOL. The bot enters with 80% SOL and 20% token, range −40% to +14%. Most of the range sits below price, so it buys the dip and collects fees. 965 positions, +126.6 SOL, 66% profitable.
>
> Price broke down and it's stuck with the token. The bot enters with 80% token, range −10% to +64%. Most of the range sits above price, so it sells the token into the bounce. 942 positions, −4.8 SOL, 39% profitable
>
> It rebalances to 80/20 with swaps: 2,013 swaps that cost about 31 SOL
>
> Why it's profitable in a falling market: in 63% of positions the token was cheaper at exit than at entry, but a wide range in busy pools collects a lot of fees. The median position earned 8.8% of its size
>
> Result: +1,208 SOL in fees, −1,074 SOL from falling prices, +134.4 SOL on positions. After swaps and costs the wallet made +81 SOL, about +40% in SOL over 8 weeks.
>
> Would you like me to tell you about the downsides of his strategy?

## What the dashboard shows

The post's image is an "LP Agent" dashboard. The visible card values:

| Card | Value |
|---|---|
| Total Net Worth | $33.94 |
| Total Closed | 2,074 |
| Win Rate | 50.13% |
| Avg Invested | $442.64 |
| Fee Earned | $113.11k |
| Total Profit | $2.88k |
| Avg Monthly Profit | $574.48 |
| Expected Value | $1.52 |
| Positions (post text) | 2,075 total; 2,074 closed + 1 open |
| Classifiable split (post text) | 965 up/SOL + 942 down/token = 1,907 |
| Unclassified (post text residual) | 167 closed + 1 open = 168 |
| Curve peak | +262 SOL |
| Curve end | +134.4 SOL |
| Drawdown | −143 SOL in 4 days |
| Trough after drawdown | +119 SOL (262 − 143) |
| Recovery to end | +15.4 SOL (134.4 − 119) |
| October result | +120.0 SOL |
| November result | +14.5 SOL |
| Sum of month captions | +134.5 SOL (rounding vs. +134.4) |
| Chart caption | "Daily close of the LP result (fees plus price impact, by position close date) against the SOL daily close. October: +120.0 SOL. November: +14.5 SOL." |

The image's `Total Net Worth $33.94` and `Total Profit $2.88k` are USD labels on
the dashboard; they are not the SOL P&L bridge in the post. The lane keeps the
two views separate and does not convert one into the other.

## Source-internal discrepancies to preserve

1. **2,075 vs. 2,074.** The post says 2,075 positions. The dashboard says 2,074
   closed. The difference is exactly 1 open position. The lane treats the post
   as 2,075 total (2,074 closed + 1 open), not as an error.
2. **+134 vs. +134.4.** The headline says "+134 SOL"; the dashboard says
   "+134.4 SOL". The lane uses +134.4 for the arithmetic and notes the headline
   rounding.
3. **+1,208 − 1,074 = +134, not +134.4.** The +0.4 is a rounding residual. The
   lane records the bridge as +1,208 − 1,074 = +134.0, then +134.4 with the
   stated +0.4 rounding.
4. **+134.4 − 31 = +103.4, then +81.** The post says "after swaps and costs"
   made +81. The stated 31 SOL swap cost leaves +103.4; the additional +22.4
   is the residual "swaps and costs" (gas/other) needed to reach +81. The post
   does not itemize the 22.4.
5. **8 weeks vs. 83 days.** The post says "over 8 weeks" (56 days). The profile
   says "83 days" (11.86 weeks). The lane preserves both and flags the gap:
   83 − 56 = 27 days, or 83/7 = 11.86 weeks.
6. **30 → 567 vs. +81.** The profile headline says "30 → 567 SOL in 83 days".
   The post's detailed net is +81 SOL, which would put the ending balance at
   30 + 81 = 111 SOL, not 567. The gap is 456 SOL (80.42% of 567). The lane
   treats 567 as a profile-level/different-account headline and does not use
   it as a P&L expectation. See `analysis.md` §6.
7. **275 pools vs. "80".** The post says 275 pools. The "80" in the strategy is
   the 80/20 rebalance ratio (80% SOL / 20% token, or 80% token / 20% SOL),
   not a pool count. The lane does not use 80 as the pool count.
8. **Median 8.8% of size vs. a dollar median.** The post says "The median
   position earned 8.8% of its size." There is no dollar median in the post or
   the dashboard. The lane uses 8.8% of size, not a dollar figure.

## Artifacts

- `POST.md` — this source card.
- `analysis.md` — the arithmetic decomposition and the verdicts.
- `analysis.json` — machine-readable values and checks.
- `README.md` — lane index, headline, and what this lane is / is not.
- `card_raw_lp_agent.jpg` — the dashboard screenshot as received.