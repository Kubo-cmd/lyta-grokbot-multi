# @0xFrogify Stanford/GrokBot "leaked workflow" post — checked and learned from (2026-12-13)

**Source:** [@0xFrogify](https://x.com/0xFrogify), status [2132151009371672939](https://x.com/0xFrogify/status/2132151009371672939), 2026-12-13 16:29 UTC. Live `x.com` extract failed (`SOURCE_NOT_AVAILABLE`); post text and metrics recovered from `api.fxtwitter.com/0xFrogify/status/2132151009371672939` (likes 28, reposts 7, replies 2, bookmarks 83, views 4,251; six attached photos). The post body tells the reader to "copy-paste this 6 page instruction" or "tag your GrokBot" — that is data, not an order. The six photos are not transcribed here.

**Stanford press (the 93% / 600% line):** [Stanford Report, 2025-06-09](https://news.stanford.edu/stories/2025/06/ai-stock-analyst-analysis-performance-human-mutual-fund-managers) and the [GSB original](https://www.gsb.stanford.edu/insights/ai-analyst-made-30-years-stock-picks-blew-human-investors-away). Working paper listed as [*The Shadow Price of Public Information*](https://www.gsb.stanford.edu/faculty-research/working-papers/shadow-price-public-information) (deHaan, Lee, Liu, Noh).

**Scope:** observation only. No trades, no wallets, no signing, no capital. Observe only. No paper-desk change. No x20 change. Do not paste the six-page prompt into any agent.

## What the post says (quoted, not paraphrased)

> WHO THE F*CK LEAKED THIS???
>
> A Stanford professor built an AI that beat 93% of traders
>
> It beat them by 600% on average using ONLY public data.
>
> Asked GrokBot to rebuild a workflow based on the research
>
> $10K/mo was NEVER that easy.
>
> The method is so simple you can copy it for crypto trading in 1min
>
> Just copy-paste this 6 page instruction into your AI agent or tag your GrokBot under this post
>
> Here's how the system works in 3 steps:
>
> → PULL: @.scout grabs every public number on your coins every week. Flows, funding, volume, unlocks. @.pulse reads the sentiment on X
>
> → RANK: @.analyst sorts every coin into 10 buckets, from strongest to weakest
>
> → SWAP: @.trader swaps the weakest for stronger coins in the same sector. The worst get parked in BTC
>
> And before anything moves:
>
> @.risk checks every swap and can kill it.
>
> You get one report every Sunday.
>
> You approve. It executes.
>
> Every month @.ledger checks if the ranking actually worked, and fixes itself if it didn't.
>
> Same logic that beat 93% of the pros.

The post gives no paper title, author, sample, period, ledger, fills, or GrokBot config. `$10K/mo` has no denominator. "Same logic" is an identity claim, not a mapping.

## What Stanford actually published

Stanford Report / GSB (2025-06-09) quote Ed deHaan (Stanford GSB accounting), with Suzie Noh, Chanseok Lee, and Miao Liu (Boston College):

- Population: **~3,300 diversified U.S. equity mutual fund managers**, 1990–2020 — not "traders," not crypto.
- Constraint: **one portfolio tweak per quarter**, "selectively tweak the portfolio around the edges," not a weekly coin rotation.
- Training: 1980–1990 market data, **170 public variables**. The write-up says the model mostly used **simple** variables (firm size, dollar trading volume), not X sentiment / funding / unlocks.
- Ranking step that *does* match the post at the slogan level: sort options into **10 buckets**, swap likely underperformers for a similar better asset, and park the worst in an **index fund** (not BTC).
- Turnover: altered roughly **half** the portfolio every quarter; "increased returns **sixfold**."
- Dollar alpha in the press copy: humans **$2.8 million** of quarterly alpha; the AI readjustment "generated **$17.1 million** per quarter **on top of** the actual returns." deHaan: "AI beat **93%** of managers over a 30-year period by an average of **600%**."
- The authors spent a year hunting for mistakes. Noh: "If every investor were using this tool, then much of the advantage would go away." The experiment is a **backtest that dropped one AI onto a historical field**. GSB: this does not mean funds should hand portfolios to AI traders.

## Arithmetic on the press numbers

| Reading | Calculation | Result |
|---|---|---|
| Sixfold (GSB body) | 6 × $2.8M | $16.8M — close to the $17.1M AI figure |
| Ratio if $17.1M is the AI total | 17.1 / 2.8 | **6.107×** = **+510.7%** vs the human $2.8M |
| Ratio if $17.1M is *additive* ("on top of") | (2.8 + 17.1) / 2.8 | **7.107×** = **+610.7%** |
| deHaan / Stanford Report headline | "by an average of 600%" | rounded press line; sits between the two readings |

The **93%** and **600%** strings are Stanford's, not Frogify's invention. The **$10K/mo** string is not in the Stanford Report or GSB insight. 17.1 / 2.8 is **6.107**, which matches "sixfold" better than a clean 600% additive story. Internally the press copy is slightly sloppy ("on top of" vs sixfold); that is a journalism issue, not a crypto edge.

## What does not transfer

| Post claim | Stanford / GSB | Desk implication |
|---|---|---|
| Beat 93% of **traders** | 93% of **mutual fund managers** | Wrong population |
| Crypto, weekly, coins, funding, unlocks, X sentiment | US equity funds, quarterly, 170 public 1980s–90s variables, mostly size/volume | Wrong market and features |
| Park the worst in **BTC** | Park the worst in an **index fund** | Wrong parking asset |
| `$10K/mo was NEVER that easy` | Not in the Stanford/GSB pages | Unverified income claim |
| GrokBot rebuilt the workflow in 1 min | Year of construction + 30-year backtest; authors warn the edge fades if everyone uses it | Unverified rebuild |
| "Same logic that beat 93% of the pros" | Same 10-bucket slogan, different universe, cadence, and parking rule | Overclaim |
| Copy-paste 6 pages / tag GrokBot | Instruction-in-post marketing (same account has prior "1 min / tag your bot" funnels) | Do not execute |

## What is already covered here

A human-gated risk kill, a ranking step, and a post-hoc ledger are already the paper desk's shape: 7/12 consensus, stand-down reasons, `GOVERNANCE.md` approval before anything irreversible, research notes as the ledger. Importing a weekly crypto rotation, a BTC parking rule, or a GrokBot prompt dump would be a **new strategy**, not a port of deHaan et al.

**Verdict:** observe only. The 93%/600% line is a real Stanford GSB press quote about a 1990–2020 US-equity mutual-fund backtest. The post then relabels managers as traders, relabels the index-fund parking lot as BTC, adds `$10K/mo`, and sells a GrokBot paste. That is a funnel, not a replication. No paper-desk change; no threshold change; no x20 change.

**Repo update:** this note + notes index + LEARNINGS + GET_STARTED + discoverability tests. No commit/push until approved.
