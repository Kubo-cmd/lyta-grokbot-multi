# Paper AI Bots — 12-Agent Architecture (lyta-grok-desk)

Phase 2 of the Lyta trading desk: building **more Paper AI agents**
on the Paper platform (paper.org). This workspace runs a **12-agent
OpenBot layer + 1 coordination router + 1 performance manager** atop Paper's Papertrade SDK
(paper-only, no live wallet, no real capital).

## Workspace seats

The canonical 12-agent strategy roster lives in `lyta-grok-desk/AGENTS.md`.
This table lists handler files in this workspace, including the grok-bot router.

| # | Name | Stable ID | Role |
|---|---|---|---|
| 1 | Consensus Desk | `lyta-grok-desk` | Collects the 12 agents' paper votes and applies the existing 7 of 12 consensus rule. |
| 2 | Swing Scout | `lyta-grok-desk-scout` | Votes in the market direction when the 24h move exceeds 3%, liquidity exceeds 1500 USD, and rug score is below 0.55. |
| 3 | Early Volume Filter | `lyta-grok-desk-filter` | Votes in the market direction on smaller 24h moves above 1.5% when volume exceeds 80000 USD. |
| 4 | Rug Risk Analyst | `lyta-grok-desk-analyst` | Votes in the market direction when rug score is below 0.40 and liquidity exceeds 1500 USD. |
| 5 | Big Swing Chaser | `lyta-grok-desk-pumpchaser` | Votes in the market direction on 24h moves above 8% when volume exceeds 120000 USD. |
| 6 | Liquidity Judge | `lyta-grok-desk-conviction` | Votes in the market direction when rug score is below 0.35 and liquidity exceeds 2000 USD. |
| 7 | Momentum Voter | `lyta-grok-desk-momentum` | Votes in the market direction when the 24h move exceeds 4% and volume exceeds 60000 USD. |
| 8 | Volatility Voter | `lyta-grok-desk-scalper` | Votes in either market direction whenever the absolute 24h move exceeds 2.5%. |
| 9 | Reversal Voter | `lyta-grok-desk-contrarian` | Votes against the market direction when the 24h move exceeds 6% and rug score is below 0.50. |
| 10 | Trend Voter | `lyta-grok-desk-trend` | Votes in the market direction when the 24h move exceeds 5% and volume exceeds 90000 USD. |
| 11 | Safety Researcher | `lyta-grok-desk-researcher` | Votes in the market direction when liquidity exceeds 2000 USD, rug score is below 0.28, and the 24h move exceeds 1%. |
| 12 | Small Exposure Voter | `lyta-grok-desk-portfolio` | Votes in the market direction when rug score is below 0.35 and liquidity exceeds 1800 USD, with the smallest position multiplier at 0.55. |
| 13 | Strict Entry Voter | `lyta-grok-desk-executor` | Votes in the market direction only when rug score is below 0.22, liquidity exceeds 1800 USD, and the 24h move exceeds 1%. |
| 14 | Task Router | `grok-bot` | Optional router that reads the task queue and forwards tasks to the paper desk agents. |
| 15 | Performance Manager | `lyta-grok-desk-manager` | Oversees the 12 voting agents, ranks them by closed paper trades, and never deletes or trades. |

Each OpenBot voter reports its own vote from `index.ts`.

## Agent data flow

The 12 voting agents each report their own vote from `index.ts`.
Consensus Desk (`lyta-grok-desk`) tallies all 12 votes using the existing rules.
The optional Task Router (`grok-bot`) forwards queued tasks.
Performance Manager (`lyta-grok-desk-manager`) ranks the 12 voting agents by
closed paper trades and never deletes or trades.

## paper.toml

- `[[agents]]` blocks define each of the 12 agents with `name` + `file`.
- `[settings]` locks the key risk parameters.
- `startingAsset` = `papertrade` / `USDC` / `minimumAmount = "0.50"`.
- `paper_only = { type = "boolean", default = true }`.

## Key parameters (locked)

| Parameter | Default | Range |
|-----------|---------|-------|
| `max_leverage` | 5 | 1–5 |
| `desk_risk_pct` | 3% | 1–3% |
| `risk_per_trade` | 3% | 1–3% |
| `micro_size_min` | $0.20 | ≥0.20 |
| `micro_size_max` | $0.85 | 0.20–0.85 |
| `min_collateral` | $1.50 | 0.50–2.00 |
| `consensus_bar` | 7 | 7–12 |
| `trailing_multiple` | 2.5x | 1.0–5.0 |
| `trailing_drawdown` | 15% | 5–30% |
| `stop_loss_pct` | 35% | 35–50% |
| `take_profit_pct` | 50% | 50–100% |
| `min_liquidity_usd` | $50,000 | ≥50,000 |
| `max_h1_pump_pct` | 100% | 50–100% |
| `paper_only` | true | — |
| `reward_learning_rate` | 0.05 | 0.001–1 |
| `prune_win_rate_min` | 0.35 | 0–1 |
| `prune_drawdown_max` | 0.50 | 0–1 |
| `loss_aversion` | 2.0 | >1 (manager default, read from `LYTA_LOSS_AVERSION`) |

The manager reads only `loss_aversion` and `min_trades`; the pruning thresholds
above are platform settings and are not applied by the manager, which never
deletes agents or places trades.

## Execution model

This is **pure paper trading**. The paper desk uses Paper's Papertrade SDK
(synthetic perpetuals + PAPER stake) and never touches a real wallet, signs
real transactions, or trades with real capital. The 8-agent architecture
replicates the full openbot pipeline (scan → analyze → execute → risk —
stand down) in a single paper workspace.

## Relationship to the paper_desk_simulator.py

The Python `paper_desk_simulator.py` in the repo root is a **local offline
replica** of the 8-agent paper trading loop — used for backtesting, never for
live trading. It receives the same 8-agent pipeline
(signals → analyst → trader → risk) as its agent loop and outputs the same
position lifecycle logs (entry/exit/stand-down) that the Paper AI engines
produce live.
