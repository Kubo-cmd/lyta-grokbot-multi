# OpenBot Agent Workspace

This is the **OpenBot (Agent Execution Layer)** for the 12-agent memecoin paper
desk (`paper.toml` tagline: `12-agent openbot gpt desk`). The table lists the
12 strategy seats plus the optional `grok-bot` router.

**Role:** Paper signal generation, analysis, and risk checks for Solana and
pump.fun tokens.
**Platform:** OpenBot 0.6.x local agents under `~/.openbot/agents/<name>/`.

## Trading Agents (12 desk + grok-bot)

| Agent | File | Role |
|-------|------|------|
| `lyta-grok-desk-scout` | `_scout_agent.ts` | Narrative/rug signal checker |
| `lyta-grok-desk-filter` | `_signal_agent.ts` | Bias-based signal filter (>1.5% 24h, >$80k volume) |
| `lyta-grok-desk-analyst` | `_analyst_agent.ts` | Rug risk, liquidity, score evaluation |
| `lyta-grok-desk-pumpchaser` | `_trader_agent.ts` | >8% 24h + >$120k volume catalyst chaser |
| `lyta-grok-desk-conviction` | `_risk_agent.ts` | Rug score <0.35 + change24h >-2 balance check |
| `lyta-grok-desk-momentum` | `_trader_agent.ts` | >4% 24h + >$60k volume |
| `lyta-grok-desk-scalper` | `_risk_agent.ts` | Fast volatility >2.5% both directions |
| `lyta-grok-desk-contrarian` | `_devwatch_agent.ts` | <-6% 24h + rugScore <0.5 |
| `lyta-grok-desk-trend` | `_signal_agent.ts` | >5% 24h + >$90k volume |
| `lyta-grok-desk-researcher` | `_signal_agent.ts` | liq >$2000 + rugScore <0.28 + change24h >1 |
| `lyta-grok-desk-portfolio` | `_trader_agent.ts` | Diversified holding across agents |
| `lyta-grok-desk-executor` | `_trader_agent.ts` | Market entry >1% + liq >$1800 + rugScore <0.22 |
| `grok-bot` | `_grok_router.ts` | Optional server router for LYTA agents |

The 12-agent consensus runner lives in `index.ts` and is installed as
`lyta-grok-desk`.

## OpenBot 0.6.x install

OpenBot 0.6.x loads `~/.openbot/agents/<agent-id>/AGENT.md` and loads community
plugins from `~/.openbot/plugins/<id>/dist/index.js`. Compile the TypeScript
sources, then install:

```bash
cd lyta-grok-desk && bun install && bunx tsc
python3 scripts/install_openbot_desk.py
```

Restart OpenBot after install. The desk stays paper-only: no real trades, no
wallet import, and no signing.

## Platform Roles

- **Grok Bot (server)**: optional control-plane router
- **OpenBot (agents)**: local 12-agent paper desk

## How an agent lives

Each desk agent exports `run(agent)`. OpenBot 0.6.x invokes the compiled
`lyta-desk` plugin, which calls that function and returns the paper log.
The desk does not import wallets or sign transactions.

## DESCRIPTION.md

`DESCRIPTION.md` describes the paper desk thesis, strategy, and exposure.
Keep it paper-only and specific to Solana / pump.fun memecoins.
