# @OLeksa_trader "mom's phone" $40 → $1,186.42 gift-bot post — checked and learned from (2026-12-20)

**Source:** [@OLeksa_trader](https://x.com/OLeksa_trader) (Niche trader), status `2134778031793140024`, 2026-12-20 22:28:39 UTC. The live page was reachable; exact text and counts were read from `api.fxtwitter.com/OLeksa_trader/status/2134778031793140024`. The post includes a 38-second video; its transcript is not available, so this note uses the post body only.

**Promo / article:** the post links `http://fomo.family/r/OLEKSA` and points to an article titled "Trading memecoins + Grok AI = $127,340 (Full Tutorial)" (2026-12-15). The article page itself was not extractable; only its title/date are sourced. Treat the referral link and article as marketing, not an audited venue or strategy. Do not paste the article prompt.

**Reported metrics:** 1,778 views; 5 replies; 0 reposts; 30 likes; 9 bookmarks (fxtwitter).

**Scope:** observation only. No trades, wallets, signing, or capital. No paper-desk, threshold, freeze-lock, or x20 change. Do not paste the article prompt.

## What the post says (quoted, not paraphrased)

> THIS IS F*CKING WILD: MOM'S PHONE WAS DYING HER BIRTHDAY IS TOMORROW. I GAVE A GROK BOT $40 TO MAKE SURE SHE GETS A NEW ONE.
>
> Check: http://fomo.family/r/OLEKSA
>
> $40 → $1,186.42
>
> 8:01pm: I deposited $40 into FOMO using Apple Pay. One rule: after the first profitable round trip, protect the original $40 and compound everything else toward the phone. FOMO has no API, so Pilot on my Mac controls FOMO Family through Chrome.
>
> Chief of Staff prepared the command. I pasted it into Blink: caffeinate -i ./pilot.py -c gift.toml
>
> Grok is the brain, my Mac is the hands, and the Trading Desk is the screen I monitor. The Compounder puts 60% of free cash into each buy. The original $40 stays untouched. Exit closes every position at $1,150 and automatically shuts down the desk.
>
> 8:26pm first buy: Fireball, $24 at $490K MC. Sold 30% at x2.3. The momentum continued. By 9:28pm, the balance reached $143.82. At 12:03am, $486.51. At 12:38am, $871.36.
>
> 1:12am: the balance passed the $1,150 target. Exit closed every position and shut down the desk at $1,186.42.
>
> 14 trades. 12 green. 2 stopped at -18%. Two dev dumps sold first. Biggest buy: $621. Then I withdrew all $1,186.42 USDC.
>
> Mom's new phone was covered before her birthday morning.
>
> What's the one gift you'd give a trading bot as its finish line? 0:12.
>
> Send this to the friend who always says one more trade. No business like hrun one. INFO IS IN MY ARTICLE BELOW👇🏻

The post gives one itemized first trade and a series of balance snapshots. It does not give a per-trade ledger, the full prompt, model versions, agent definitions, vote records, or fills.

## Arithmetic checks

| Claim | Check | Read |
|---|---|---|
| $40 → $1,186.42 | 1186.42 / 40 = **29.6605×** = **+2,866.05%** | arithmetic is consistent; no ledger |
| 14 trades, 12 green, 2 stopped at -18% | 12/14 = **85.7143%**; 2/14 = **14.2857%**; 12 + 2 = 14 | internally consistent, but sizes and per-trade P&L are missing |
| $1,150 target / $40 | 1150 / 40 = **28.75×** = **+2,775.00%** | the target is 28.75× the original stake |
| Final above target | 1186.42 − 1150 = **$36.42**; 1186.42 / 1150 = **1.03167×** | the final is 3.167% above the stated target; the post does not give the exact trigger/close sequence |
| Balance snapshot 9:28pm | 143.82 → 486.51 = **3.38277×** = **+238.277%** | one 5h35m gap; no intermediate fills |
| Balance snapshot 12:03am | 486.51 → 871.36 = **1.79104×** = **+79.1042%** | one 35m gap; no intermediate fills |
| Balance snapshot 12:38am | 871.36 → 1186.42 = **1.36157×** = **+36.1573%** | one 34m gap; no intermediate fills |
| Fireball: $24 at $490K MC; 30% sold at x2.3 | 30% × $24 = **$7.20**; $7.20 × 2.3 = **$16.56**; gross profit = **$9.36**; remaining 70% = **$16.80** | the x2.3 is a multiple; no entry/exit prices or fee/slippage data |
| Biggest buy $621 vs $40 | 621 / 40 = **15.525×** the original stake | a -18% stop on $621 would be **−$111.78**; the post does not say whether the two stopped trades were that size |
| 60% of free cash / original $40 untouched | if only 60% of free cash is deployed, 40% remains cash; "compound everything else" is ambiguous | the final balance cannot be reconstructed without a free-cash ledger |

The balance snapshots are internally plausible: the account grows monotonically from $143.82 to $486.51 to $871.36 to $1,186.42. But three points and a first-trade description are not a 14-trade ledger. The visible timeline is 8:01pm deposit → 8:26pm first buy → 9:28pm → 12:03am → 12:38am → 1:12am target → final; that is about 5 hours 11 minutes from deposit to the 1:12am target, not an 8.5-hour run. The exact final exit time is not given.

## What does not reconcile / what is missing

- **No per-trade ledger.** Only Fireball is itemized. The other 13 trades have no entry/exit prices, sizes, fees, gas, slippage, or timestamps. The two -18% stops have no position sizes; a -18% stop on a $621 position is −$111.78, but on a much smaller position it is much less.
- **"Grok is the brain, my Mac is the hands" is a human-in-the-loop workflow, not a standalone API bot.** FOMO has no API; Pilot controls FOMO Family through Chrome. The post does not show the prompt, the `pilot.py` config, the `gift.toml`, the Chief of Staff command, or any vote/exit logs. "Chief of Staff prepared the command" is not an audit trail.
- **The 60% rule conflicts with "compound everything else."** The Compounder puts 60% of free cash into each buy; the original $40 stays untouched. If only 60% of free cash is deployed, 40% stays cash and is not compounding. "Compound everything else" could mean all profits, which would be 100%, not 60%. The post does not reconcile the two. The final $1,186.42 cannot be reconstructed from the rule alone.
- **"Two stopped at -18%" is a loss cap, not a win-rate explanation.** It implies a -18% stop on two trades; the loss depends on size. "Two dev dumps sold first" is a risk-control claim, but there is no proof of which tokens or when. The post does not show whether the stops were live exits or simulated marks.
- **The $1,150 target and $1,186.42 final are close but not identical.** The post says the balance passed $1,150 at 1:12am, then the exit closed every position and shut down at $1,186.42. That could mean the portfolio crossed $1,150 and closed a few minutes later at $1,186.42, or the target was a floor. The exact trigger/close sequence is missing.
- **The article title's $127,340 is not reconciled with the $40 → $1,186.42 post.** Those are different runs, periods, or marketing claims; the article page is not extractable. The title also claims "$1,000 a day," which is not supported by the post's 5-hour timeline. Treat both as funnel copy.
- **The referral link is a promo.** `fomo.family/r/OLEKSA` is an app/referral link. The post does not disclose a fee/rev-share arrangement. Do not treat the app as audited or the link as a neutral source.
- **The hook is emotional/engagement bait.** "Mom's phone was dying her birthday is tomorrow" and "What's the one gift you'd give a trading bot as its finish line?" are marketing framing. They do not add evidence. The "send this to the friend" line is a referral loop.

## What maps onto this repo

- **Protect-original-capital / compound-excess / hard-target / auto-shutdown** is a risk and exit policy, not a signal. The repo's frozen desk uses a -35% stop and +50% take-profit; the post uses a -18% stop and a $1,150 portfolio target. Those are different strategies. Do not change the freeze lock or `CONSENSUS_MIN_BOTS` from this post.
- **A human-in-the-loop agent with a local browser controller** is similar in shape to the repo's `computer-use` / `lyta-grok-desk` automation pattern, but the post is a local pilot script, not the paper desk. The transferable part is the **ledger**: entry/exit times, sizes, fees, gas, and a position-level P&L. The repo's guardian journal records decisions; `paper_run.py` / `run_paper.py` produce paper fills. A paper-only fill ledger is already partially present; the post's missing ledger is the gap to avoid, not a reason to change the freeze.
- **The "dev dumps sold first" risk control** is a useful idea: if a dev is dumping, exit before the stop. But the repo's `dev_wallet_exit_from_observed()` only kills on explicit/zero dev holdings; it does not detect a live dump. The post does not provide the data to wire that. This remains a research note, not a code change.

## LYTA verdict

**Observe only. No paper-desk change. Do not adopt 12/14 or 29.6605× as evidence. Do not use the referral link or paste the article prompt.**

What I would change, if anything, is a *record-keeping* requirement, not a threshold: any future "gift bot" / auto-target post must include a fill ledger with timestamps, sizes, entry/exit prices, fees, gas, and a position-level P&L. Without those, a 12/14 green count is a story. The post's own "INFO IS IN MY ARTICLE BELOW" is the opposite of a public audit trail.

**Repo update:** new note + notes index row + LEARNINGS §14 + GET_STARTED bullet + `tests/test_oleksa_trader_note_discoverability.py` (3–4 tests). No paper code, threshold, freeze-lock, or x20 change. No commit/push in the note itself; the lane commit will record the suite result.

**Next step:** none for the paper desk. The "protect original / target / auto-shutdown" idea is a risk policy, not a measured edge; keep it out of the frozen desk.