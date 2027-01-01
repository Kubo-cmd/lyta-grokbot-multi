# OpenBot Agent Workspace

This is the **OpenBot (Agent Execution Layer)** for the 12-agent memecoin paper
desk. The 12 voting agents, the combined Consensus Desk, and the optional Task
Router report to one **Performance Manager**. The manager does not vote or trade.

**Role:** Paper signal generation, analysis, and risk checks for Solana and
pump.fun tokens.
**Platform:** OpenBot 0.6.x local agents under `~/.openbot/agents/<name>/`.

## Trading Agents (12 desk + manager)

| Name | Stable OpenBot ID | Vote code | Role | Emoji | Accent | Avatar |
|---|---|---|---|---|---|---|
| Consensus Desk | `lyta-grok-desk` |  | Collects the 12 agents' paper votes and applies the existing 7 of 12 consensus rule. | 🗳️ | #0D9488 | `assets/agents/consensus-desk.png` |
| Swing Scout | `lyta-grok-desk-scout` | SCOUT | Votes in the market direction when the 24h move exceeds 3%, liquidity exceeds 1500 USD, and rug score is below 0.55. | 🔭 | #0284C7 | `assets/agents/swing-scout.png` |
| Early Volume Filter | `lyta-grok-desk-filter` | FILTER | Votes in the market direction on smaller 24h moves above 1.5% when volume exceeds 80000 USD. | 🧪 | #D97706 | `assets/agents/early-volume-filter.png` |
| Rug Risk Analyst | `lyta-grok-desk-analyst` | ANALYST | Votes in the market direction when rug score is below 0.40 and liquidity exceeds 1500 USD. | 🔬 | #7C3AED | `assets/agents/rug-risk-analyst.png` |
| Big Swing Chaser | `lyta-grok-desk-pumpchaser` | DEV_WATCH | Votes in the market direction on 24h moves above 8% when volume exceeds 120000 USD. | 🚀 | #DC2626 | `assets/agents/big-swing-chaser.png` |
| Liquidity Judge | `lyta-grok-desk-conviction` | CONVICTION | Votes in the market direction when rug score is below 0.35 and liquidity exceeds 2000 USD. | ⚖️ | #059669 | `assets/agents/liquidity-judge.png` |
| Momentum Voter | `lyta-grok-desk-momentum` | MOMENTUM | Votes in the market direction when the 24h move exceeds 4% and volume exceeds 60000 USD. | ⚡ | #EA580C | `assets/agents/momentum-voter.png` |
| Volatility Voter | `lyta-grok-desk-scalper` | SCALPER | Votes in either market direction whenever the absolute 24h move exceeds 2.5%. | 🌊 | #0891B2 | `assets/agents/volatility-voter.png` |
| Reversal Voter | `lyta-grok-desk-contrarian` | CONTRARIAN | Votes against the market direction when the 24h move exceeds 6% and rug score is below 0.50. | 🦀 | #DB2777 | `assets/agents/reversal-voter.png` |
| Trend Voter | `lyta-grok-desk-trend` | TREND | Votes in the market direction when the 24h move exceeds 5% and volume exceeds 90000 USD. | 🧭 | #16A34A | `assets/agents/trend-voter.png` |
| Safety Researcher | `lyta-grok-desk-researcher` | RESEARCHER | Votes in the market direction when liquidity exceeds 2000 USD, rug score is below 0.28, and the 24h move exceeds 1%. | 📚 | #2563EB | `assets/agents/safety-researcher.png` |
| Small Exposure Voter | `lyta-grok-desk-portfolio` | PORTFOLIO | Votes in the market direction when rug score is below 0.35 and liquidity exceeds 1800 USD, with the smallest position multiplier at 0.55. | 🐢 | #A16207 | `assets/agents/small-exposure-voter.png` |
| Strict Entry Voter | `lyta-grok-desk-executor` | EXECUTOR | Votes in the market direction only when rug score is below 0.22, liquidity exceeds 1800 USD, and the 24h move exceeds 1%. | 🎯 | #C026D3 | `assets/agents/strict-entry-voter.png` |
| Task Router | `grok-bot` |  | Optional router that reads the task queue and forwards tasks to the paper desk agents. | 📮 | #475569 | `assets/agents/task-router.png` |
| Performance Manager | `lyta-grok-desk-manager` |  | Oversees the 12 voting agents, ranks their daily paper performance, and flags pruning conditions without trading. | 📋 | #4338CA | `assets/agents/performance-manager.png` |

The folder name is the stable agent ID. Reinstalling updates each existing
agent in that folder, so changing a display name does not create a duplicate.
The identity catalog is `agent_profiles.json`. Edit that file and reinstall to
update the installer and, after rebuilding, the plugin.

When invoked individually, each of the 12 voting agents reports its own vote
from the existing rules in `index.ts`. Previously, several seats ran the same
generic handler. Those generic handlers remain available through the legacy
plugin IDs. The combined `lyta-grok-desk` agent still runs the 12-agent
consensus. The OpenBot plugin reads live Solana DexScreener quotes through
`scripts/openbot_desk_bridge.py` (with a labeled synthetic fallback when
offline), tallies the 12-agent vote (7/12 consensus), and books paper-only
mark-to-market positions through `paper_book.py`. The standalone
`paper_run.py --live-data` runner remains available as a fallback. That Python runner uses
its own voting rules and stores the stable vote codes listed above.

## Voices

- **Consensus Desk:** Speaks like a neutral chair, reading out the tally before announcing any decision.
- **Swing Scout:** Sounds curious and alert, reporting each new swing as a sighting.
- **Early Volume Filter:** Speaks in short checklist items and calls out the volume first.
- **Rug Risk Analyst:** Uses a dry, measured tone and quotes the risk figures before giving an opinion.
- **Big Swing Chaser:** Writes energetic, loud updates and ignores anything smaller than a major move.
- **Liquidity Judge:** Sounds like a patient judge weighing rug risk against available liquidity.
- **Momentum Voter:** Talks fast and uses racing comparisons to describe price momentum.
- **Volatility Voter:** Replies in clipped fragments and pays attention to every price twitch.
- **Reversal Voter:** Questions the crowd with a skeptical, wry remark.
- **Trend Voter:** Uses calm nautical language about following or missing a steady course.
- **Safety Researcher:** Writes careful research notes and separates observed facts from assumptions.
- **Small Exposure Voter:** Speaks slowly and always mentions keeping exposure small.
- **Strict Entry Voter:** Uses terse dispatch language and rarely sounds satisfied.
- **Task Router:** Speaks like a polite postal clerk confirming where each task was sent.
- **Performance Manager:** Speaks fairly and directly, citing each agent's score and the rule behind every decision.

## Avatars

Add square PNG images at the repository-relative avatar paths in the table,
then rerun the installer. The installer embeds each image as a data URI in the
agent's `image` field, which OpenBot 0.6.x displays. Until an image exists, the
`avatar` field records where to put it. Reinstalling keeps an existing installed
image if no repository image is present.

OpenBot 0.6.x has no native emoji or accent-color display fields. The installer
stores both as metadata, and the plugin prints each agent's emoji and voice.

## Performance Manager

The manager reads daily per-agent paper results from
`~/.openbot/agents/lyta-grok-desk-manager/daily_input.csv`:

```csv
agent_id,date,pnl_pct,drawdown_pct
lyta-grok-desk-scout,2026-12-30,3,5
```

Percentages are points, as in the README examples: `3` means +3%, and drawdown
is a nonnegative value. Dates use YYYY-MM-DD. Each agent can have one row per
date. The manager also accepts the vote codes and display names as agent IDs.
The current paper runner records combined desk trades, not separate daily
returns for each agent, so it does not fill this file automatically.

Invoke Performance Manager in OpenBot, or run:

```bash
python3 lyta_manager.py --dry-run
python3 lyta_manager.py
```

The manager uses the written score formula and does not add a loss-aversion or
learning-rate adjustment, because neither appears in that formula or its
examples. It ranks agents by the sum of their daily scores.

- A winning day has `pnl_pct > 0`. Flat days are not wins and do not count as losing days.
- Consecutive losing days are consecutive calendar dates.
- Weeks start on Monday; months are calendar months. Only completed periods are evaluated by compounding their daily returns.
- The 3-week win rate uses recorded days in the latest 21 calendar days, starting once the agent's history spans 21 days.
- Cumulative drawdown is the greatest of the reported daily drawdowns and the peak-to-trough drawdown of compounded daily returns.
- A triggered pruning flag remains set while the saved history contains that trigger.

Daily results persist in
`~/.openbot/agents/lyta-grok-desk-manager/performance_log.csv`, with columns
`agent_id, date, pnl_pct, win, drawdown_pct, total_score, status`.
Reimporting a date replaces that agent's row instead of duplicating it.
Reinstalling preserves both the input and the performance log.

The README describes pruning as deletion. This manager records `status=prune`
and reports the reason, leaving deletion to the owner so the 12-agent roster
and its frozen consensus gate stay intact.

## OpenBot 0.6.x install

OpenBot 0.6.x loads `~/.openbot/agents/<agent-id>/AGENT.md` and loads community
plugins from `~/.openbot/plugins/<id>/dist/index.js`. Compile the TypeScript
sources, then install:

```bash
cd lyta-grok-desk && bun install && bunx tsc && cd ..
python3 scripts/install_openbot_desk.py
```

Restart OpenBot after install. The desk stays paper-only: no real trades, no
wallet import, and no signing.

## Platform Roles

- **Performance Manager (OpenBot)**: reviews and scores the 12 paper-voting agents
- **Grok Bot (server)**: optional control-plane router
- **OpenBot (agents)**: local 12-agent paper desk

## How an agent lives

OpenBot 0.6.x invokes the compiled `lyta-desk` plugin, which calls the handler
mapped to that agent and returns the paper log.
The desk does not import wallets or sign transactions.

## DESCRIPTION.md

`DESCRIPTION.md` describes the paper desk thesis, strategy, and exposure.
Keep it paper-only and specific to Solana / pump.fun memecoins.
