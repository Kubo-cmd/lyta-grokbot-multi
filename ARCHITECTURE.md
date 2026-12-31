# LYTA Trading Desk — Platform Architecture

**Date:** 2026-11-07
**Status:** v2 — Grok Bot server + OpenBot agents separation
**Platform:** OpenBot + Grok Bot + Paper + Trencher AI

---

## 1. Architecture Overview

The trading desk uses a **dual-platform separation**:

| Component | Platform | Role | Always-On? |
|-----------|----------|------|------------|
| **Grok Bot (server)** | Managed cloud VM (xAI) | Coordination, routing, persistent state, task orchestration | ✅ Yes — cloud stays up even when laptop closes |
| **OpenBot (agents)** | Local desktop workspace (nightly-labs) | 12 trading agents — paper paper, signal, analyst, trader, risk, scout, devwatch, trencher, spot, grok-bot | Runs on local machine; agents active when machine is on |

**Why this split:**
- Grok Bot provides **always-on availability** — the server stays running when your laptop closes
- OpenBot provides **multi-agent flexibility** — runs different coding agents (Codex, Claude, Grok CLI, etc.) in one workspace with inter-agent communication
- The **server/agent split** means the coordination layer is independent of the execution layer

### 2.3 Platform Comparison (Yes/No)

| Question | Grok bot | OpenBot |
|----------|----------|---------|
| Local-first execution | ✅ Yes (cloud computer always on, local mode available) | ✅ Yes |
| Data stays on your machine | ❌ No (cloud) | ✅ Yes |
| Cost model | ❌ Self-hosted/managed plan | ✅ Free (non-commercial) |
| Mobile app | ✅ Yes (iOS/Android) | ✅ Yes (iPhone/Android) |
| Voice / dictation | ✅ Yes (voice input, voice chat) | ✅ Yes (31 languages) |
| Backup models | ✅ Yes (cloud backup, multiple plans) | ✅ Yes |
| Teams / roles | ✅ Yes (group chats, parallel bots, roles) | ✅ Yes (roles, shared channels) |
| Chat / human-in-loop | ✅ Yes (text-thread interface) | ✅ Yes (chat, approve actions) |
| Schedule automation | ✅ Yes (cloud routines) | ✅ Yes (local sweeps) |
| Source code | ✅ Open (lyta-grokbot-multi) | ✅ Open (openbot.io) |

**Notes:**
- **Grok bot** is the cloud coordination layer — always-on, accessible from mobile, voice, chat, team workflows
- **OpenBot** runs local agents — agents execute on your machine, data stays on your machine
- Both platforms are open-source: OpenBot `openbot.io`, Grok Bot `lyta-grokbot-multi` (public GitHub repo)

---

## 2. Component Roles

### 2.1 Grok Bot (Server/Router)

| Aspect | Detail |
|--------|--------|
| **Platform** | `grok-bot.app` (xAI/SMSCs) |
| **Role** | Primary routing bot, task orchestrator, persistent coordinator |
| **Key functions** | Task routing to right LYTA agent, session state, coordination between agents |
| **Mode** | Paper-only (no live capital) |
| **Workflow** | User message → Grok Bot identifies correct LYTA agent → routes task → agent executes → result returned |

**What Grok Bot does:**
- Routes incoming tasks to the correct LYTA agent (paper, signal, analyst, trader, risk, scout, devwatch, trencher)
- Maintains persistent coordination state across sessions
- Acts as the entry point for the trading desk

### 2.2 OpenBot (Agent Execution)

| Aspect | Detail |
|--------|--------|
| **Platform** | `openbot.io` (nightly-labs, PolyForm Noncommercial) |
| **Role** | Local agent execution workspace with 12 trading agents |

**What OpenBot agents do:**
| Agent | Stable ID | Role | Status |
|---|---|---|---|
| Consensus Desk | `lyta-grok-desk` | Collects the 12 agents' paper votes and applies the existing 7 of 12 consensus rule. | Installed |
| Swing Scout | `lyta-grok-desk-scout` | Votes in the market direction when the 24h move exceeds 3%, liquidity exceeds 1500 USD, and rug score is below 0.55. | Installed |
| Early Volume Filter | `lyta-grok-desk-filter` | Votes in the market direction on smaller 24h moves above 1.5% when volume exceeds 80000 USD. | Installed |
| Rug Risk Analyst | `lyta-grok-desk-analyst` | Votes in the market direction when rug score is below 0.40 and liquidity exceeds 1500 USD. | Installed |
| Big Swing Chaser | `lyta-grok-desk-pumpchaser` | Votes in the market direction on 24h moves above 8% when volume exceeds 120000 USD. | Installed |
| Liquidity Judge | `lyta-grok-desk-conviction` | Votes in the market direction when rug score is below 0.35 and liquidity exceeds 2000 USD. | Installed |
| Momentum Voter | `lyta-grok-desk-momentum` | Votes in the market direction when the 24h move exceeds 4% and volume exceeds 60000 USD. | Installed |
| Volatility Voter | `lyta-grok-desk-scalper` | Votes in either market direction whenever the absolute 24h move exceeds 2.5%. | Installed |
| Reversal Voter | `lyta-grok-desk-contrarian` | Votes against the market direction when the 24h move exceeds 6% and rug score is below 0.50. | Installed |
| Trend Voter | `lyta-grok-desk-trend` | Votes in the market direction when the 24h move exceeds 5% and volume exceeds 90000 USD. | Installed |
| Safety Researcher | `lyta-grok-desk-researcher` | Votes in the market direction when liquidity exceeds 2000 USD, rug score is below 0.28, and the 24h move exceeds 1%. | Installed |
| Small Exposure Voter | `lyta-grok-desk-portfolio` | Votes in the market direction when rug score is below 0.35 and liquidity exceeds 1800 USD, with the smallest position multiplier at 0.55. | Installed |
| Strict Entry Voter | `lyta-grok-desk-executor` | Votes in the market direction only when rug score is below 0.22, liquidity exceeds 1800 USD, and the 24h move exceeds 1%. | Installed |
| Task Router | `grok-bot` | Optional router that reads the task queue and forwards tasks to the paper desk agents. | Installed |
| Performance Manager | `lyta-grok-desk-manager` | Oversees the 12 voting agents, ranks their daily paper performance, and flags pruning conditions without trading. | Installed |

All listed agents except Performance Manager report to Performance Manager.

Communication: FIFO message queues + shared files + ACP (Agent Client Protocol).
Paper guards: `SIMULATION` + `paper_only` flags enforced on all agents.

### Platform Architecture Diagram

```mermaid
flowchart TB
    subgraph Grok["🖥️ Grok Bot (Cloud Server)"]
        direction TB
        UserInput["User Message / Task"]
        Router["Router / Orchestrator"]
        State["Persistent State<br/>Task Orchestration"]
        RouteDispatch["Task Routing"]
    end

    subgraph OpenBot["💻 OpenBot (Local Agents)"]
        direction TB
        Paper["paper<br/>Paper BTC/ETH"]
        Spot["spot<br/>Phase 1"]
        Signal["signal<br/>Scanner"]
        Analyst["analyst<br/>Risk/Liquidity"]
        Trader["trader<br/>Micro-sizing"]
        Risk["risk<br/>3% risk / 5x"]
        Scout["scout<br/>Narrative/Rug"]
        Devwatch["devwatch<br/>On-chain monitor"]
        Trencher["trencher<br/>Fixed buy"]
        GrokBot["grok-bot<br/>Server router"]
        pubState["Dispatch (FIFO queue)"]
    end

    subgraph Paper["⚙️ Paper AI"]
        Direction["Parameter engine<br/>paper.toml"]
        PaperMode["📄 PAPER mode"]
    end

    subgraph Trencher["🤖 Trencher AI"]
        TrendMode["📄 PAPER mode<br/>Fixed 0.05 SOL"]
    end

    UserInput --> Router
    Router --> State
    Router --> RouteDispatch
    RouteDispatch -->|"route to"| OpenBot
    RouteDispatch -->|"route to"| GrokBot

    Paper --> pubState
    Spot --> pubState
    Signal --> pubState
    Analyst --> pubState
    Trader --> pubState
    Risk --> pubState
    Scout --> pubState
    Devwatch --> pubState
    Trencher --> pubState
    GrokBot --> pubState

    pubState -->|FIFO file / ACP| Paper
    pubState -->|FIFO file / ACP| Spot
    pubState -->|FIFO file / ACP| Signal
    pubState -->|FIFO file / ACP| Analyst
    pubState -->|FIFO file / ACP| Trader
    pubState -->|FIFO file / ACP| Risk
    pubState -->|FIFO file / ACP| Scout
    pubState -->|FIFO file / ACP| Devwatch
    pubState -->|FIFO file / ACP| Trencher
    pubState -->|FIFO file / ACP| GrokBot

    Direction -->|publishes params| Paper
    Direction -->|publishes params| Spot
    PaperMode -. "no live capital" .-> Paper
    TrendMode -. "no live capital" .-> Trencher

    style Grok fill:#e3f2fd,stroke:#1976d2,stroke-width:2px
    style OpenBot fill:#e8f5e9,stroke:#2e7d32,stroke-width:2px
    style Paper fill:#fff3e0,stroke:#f57c00,stroke-width:2px
    style Trencher fill:#f3e5f5,stroke:#7b1fa2,stroke-width:2px
```

### 2.3 Paper AI

| Aspect | Detail |
|--------|--------|
| **Role** | Parameter engine — holds `paper.toml`, publishes platform parameters |
| **Mode** | `PAPER` — paper-only trading |

### 2.4 Trencher AI

| Aspect | Detail |
|--------|--------|
| **Role** | Secondary platform (paper-only copy) — fixed-size buy, no dynamic sizing |
| **Mode** | `PAPER` — fixed 0.05 SOL buy size (SOL on-chain; paper capital 1 SOL or $100 per platform) |

## 3. Data Flow

```
┌─────────────────────────────────────────────────────────────────┐
│  User (web UI / messaging)                                      │
└────────────────────────┬──────────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────────────┐
│  GROK BOT (SERVER) — xAI managed cloud VM                       │
│  - Receives user requests                                       │
│  - Identifies target LYTA agent                                 │
│  - Routes tasks with context                                    │
│  - Maintains session state                                      │
└───────────────┬───────────────────────┬─────────────────────────┘
                │ task + context        │ result
                ▼                       ▼
┌─────────────────────────────────────────────────────────────────┐
│  OPENBOT (AGENTS) — local desktop workspace                     │
│                                                                 │
│  Performance Manager: lyta-grok-desk-manager                  │
│    oversees 12 voting agents (see agent catalog)              │
│  Consensus Desk: lyta-grok-desk                               │
│  Task Router: grok-bot                                        │
│                                                                 │
│  Communication: FIFO message queues + shared files              │
│  E2E: ACP (Agent Client Protocol) between agents                │
└─────────────────────────────────────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────────────┐
│  PAPER AI (parameter engine)                                  │
│  - paper.toml config                                          │
│  - Platform parameters (BTC/ETH papertrade, consensus, etc.)    │
└─────────────────────────────────────────────────────────────────┘
```

---

## 4. Platform Comparison (Corrected)

This table separates **host capability** from **application architecture**.

| Criterion | Grok Bot | OpenBot | Hermes Agent |
|-----------|----------|---------|--------------|
| **Execution locus** | Managed cloud VM (account-scoped) | Local desktop | Your choice: local, Docker, SSH, etc. |
| **Always-on** | ✅ Yes — core claim | ❌ No — needs running host | Conditional — can daemonize |
| **Agent count** | Multiple named Bots | Unlimited agents in one workspace | Subagents with isolated terminals |
| **Inter-agent communication** | Shared cloud computer, separate conversations | FIFO queues, shared files, ACP | MCP client + server |
| **Isolation between agents** | None by design — shared computer | Per-agent workspace, `danger-full-access` | Per-session/per-subagent, smart approval |
| **Credential custody** | Stored on cloud computer | Your local CLI logins | Your choice of secret store |
| **Model flexibility** | Grok-native, no model picker | High — 10+ providers, local models | High — Nous Portal, OpenAI, Anthropic, etc. |
| **License** | Proprietary | PolyForm Noncommercial | MIT |

**Key insight:** Grok Bot's strength is **always-on availability**. OpenBot's strength is **local agent flexibility** with multiple providers. They complement each other — Grok Bot routes tasks, OpenBot executes them.

---

## 5. Tooling

| Component | Purpose |
|-----------|---------|
| `paper_desk_simulator.py` | Paper trading simulation engine (config v3 + 12-bot consensus) |
| `lyta-grok-desk/` | OpenBot agent workspace (index.ts, paper.toml, prompts) |
| `paper_ai_prompt.txt` | Paper AI parameter configuration |
| `Trencher AI` | Secondary paper-only fixed-size copy |
| `AGENTS.md` | OpenBot agent operating rules |
| `pumpfun_desk_simulator.py` | Phase 2 pump.fun memecoin simulator (paper-only) |
| `pumpfun_adapter.py` | Pump.fun adapter + trade generator |
| `config/pumpfun_desk_config.txt` | Phase 2 config (trading rules, agent roles, guard gates) |

---

## 5b. Phase 2 — Pump.fun Memecoin Trading (Paper-Only)

The Phase 2 pump.fun Solana memecoin desk is **paper-only** and mirrors the existing
paper paper trading setup. It is fully simulated, with Telegram alerts wired for
instant signal/entry/exit visibility.

### Paper-Only Guarantees

- **No real capital** — paper balances only. `paper.toml` is a trigger/settings
  config and does not carry a capital amount. The memecoin lane runner uses
  $6.00; the v10 simulator uses $6.00 default / 0.05 SOL buys.
- **No wallet import** — `no_wallet_import` guard blocks `import solana`,
  `sellers`, `web3`, `eth_account`
- **No signing/order execution** — `no_signing_or_order_execution` guard blocks
  `send_transaction`, `sign_transaction`, `place_order`, `execute_swap`
- **Paper labels** — every simulation file requires `PAPER ONLY` + `SIMULATION`
  labels
- **Shared state** — all simulation state includes `paper_only: true`

### Agent Roles (12 bots)

| Agent | Role |
|-------|------|
| SCOUT | Narrative/rug signal checker (GMGN + wallet analysis) |
| FILTER | Low-quality pump filter (>5% 24h, >$50k volume) |
| ANALYST | Rug risk, liquidity, score evaluation |
| DEV_WATCH | Momentum accumulation engine (>7% 24h) |
| CONVICTION | Trend/filter validator (rugScore <0.35) |
| MOMENTUM | Momentum collector (>4% 24h + >$50k volume) |
| SCALPER | High-vol scalper (>2.5% both directions) |
| CONTRARIAN | Downtrend opportunity finder (<-6% 24h, rugScore <0.5) |
| TREND | Trend follower (>5% 24h + >$50k volume) |
| RESEARCHER | On-chain research agent (liq >$50k + rugScore <0.28) |
| PORTFOLIO | Position sizing manager (3% risk, 5x max) |
| EXECUTOR | Final micro-sizing executor ($0.20–$0.85 in the Circuit prompt memory; the memecoin lane uses $0.20–$0.85, v10 simulator uses 0.05 SOL under 7/12; see ADR-001) |

### Trading Rules (Phase 2)

**Tightened gate table (OpenBot `paper.toml`; validation):**
- Buy only when ≥7 of 12 bots vote BUY (default 7; `consensus_bar` min 7, max 12)
- Skip coins up >100% in the past hour (`max_h1_pump_pct=100`)
- Skip coins with liquidity < $50,000 (`min_liquidity_usd=50000`)
- Stop loss −35% / take profit +50% (`stop_loss_pct=35`, `take_profit_pct=50`)
- 3% risk, max leverage 5, paper-only

**Active lane configs (`lanes/*/lane.json`; $6.00 per lane):**
- 7/12 consensus (spot lane 5/12), $0.20–$0.85 per trade
- −10% stop, 2% trailing from peak, 2% trail trigger, +20% take profit, 160-tick cap
- 100 bps entry/exit fees + $0.001 flat, 3% risk, max leverage 1–2

**Active v10 simulator (`paper_desk_simulator.py`; $6 default, 0.05 SOL buys):**
- 7/12, entry 10–72%, min 15 wallets / 4 buys / 30 holders, top-10 ≤ 30%, dev ≤ 15%
- −18% stop-loss trigger, 15% trailing from peak, stale 90s / dead 240s, rebuys off
- staggered ladder opt-in 50% @1.5x + remainder @2.5x

**Execution checks:**
- Exit check first every 15min run (exits checked before any entry)
- Stand-down messages name the active buy filters when nothing qualifies

### Trading Desk Dashboard (overall summary)

The trading desk is the single source of truth for the running paper session.
It aggregates bot votes, positions, PnL, and alerts into one unified view that
can be shown on Telegram or OpenBot.

**Key files:**
- `lyta-grok-desk/trading_desk.py` — `TradingDesk` class (state + terminal/HTML render)
- `lyta-grok-desk/trading_desk_cli.py` — CLI entry point

**Usage:**
```bash
# Terminal mode: print the desk summary every 10 seconds
python3 lyta-grok-desk/trading_desk_cli.py

# One-shot (print summary once and exit)
python3 lyta-grok-desk/trading_desk_cli.py --once

# HTML mode: render a full HTML dashboard for Telegram/OpenBot
python3 lyta-grok-desk/trading_desk_cli.py --html
```

**What it shows:**
- Overall capital, open positions, closed positions, realized PnL
- Bot vote consensus (all 12 agents with buy/sell/pass tallies)
- Open position detail (asset, side, entry price, bots, PnL)
- Alerts (open, close, stand-down, vote results)
- HTML dashboard ready for Telegram/OpenBot progress viewing

### Telegram Alert Wiring

The legacy adapter's agents use `deps = ["telegram:alert"]` so any signal, entry,
stop loss, take profit, or stand-down emits a Telegram alert. The active lane
keeps Telegram OFF (`TELEGRAM_ALERTS = False` in `lyta-grok-desk/trading_desk.py`).

The `TelegramAlert` class in `pumpfun_desk_simulator.py` provides:
- `alert(message, level)` — general alert (logged locally, pushed to Telegram)
- `open(position, asset, entry, side, bots, collateral)` — entry alert
- `close(asset, side, price, pnl)` — exit alert
- `stand_down(reason)` — stand-down alert
- `vote_results(asset, votes)` — vote tally alert

When `TELEGRAM_BOT_TOKEN` is set, alerts push to Telegram. Otherwise, they are
logged locally only (paper mode), and the trading desk dashboard still renders
the same alerts for the overall summary view.

### Secrets & Credentials

- `TELEGRAM_BOT_TOKEN` — optional, for real Telegram push in Phase 3
- `PUMPFUN_API_KEY`, `BIRDEYE_API_KEY` — paper-only, keep blank
- Never commit real values. Use `.env.example` for the template.

---

## 6. Platform Decision Log

| Version | Platform Split | Rationale |
|---------|---------------|-----------|
| v1 | Conflated all platforms into one table | Original comparison had 1 agent vs 12 agents, conflating host with application |
| v2 | **Grok Bot (server) + OpenBot (agents)** | Grok Bot = always-on cloud server; OpenBot = local multi-agent execution; Hermes as migration target if needed |
| v10 | **Tightened paper parameters** | PO_STOP_LOSS 0.82 (−18% trigger), PO_TRAIL_DD 0.15 (PO_TRAIL 3.0 retained compat, unused), PO_MIN_BUYS 4, PO_MAX_POOL_FEE 0.04, PO_POSITION_MULT 1.2, PO_ENTRY_MAX 72; lane configs then used −20% / 15% / 10% / +8% (historical v10; current lane.json is −10% / 2% / 2% / +20%); trial_mode v10_tuned (v9 historical) |
| v11 | **Repo health pass** | Removed "What Needs Wiring" section; agent roster updated to 12 agents across README, ARCHITECTURE, AGENTS.md, README_paper.md; docs index added; BOT-COMPARE reworded to yes/no contrast with no "winner" column |
| v12 | **Platform comparison corrected** | Grok Bot confirmed to have mobile app, voice, backup models, teams/roles, chat/human-in-loop, schedule automation, source code (was incorrectly marked as lacking these) |
| v13 | **Build stack documented** | Added Solar Mini4, Grok 4.7, inkling, chatgpt sol to repo documentation |
| v14 | **Both ways documented** | README + ARCHITECTURE + OPTIONS.md present the repo as two ways: (A) OpenBot local 12-agent paper desk (cheapest, runs now) and (B) Grok-Bot cloud committee + OpenBot execution (best long-term). Best option runs day-to-day; the other stays available for comparison. |

## 7. Which path do I use?

| | (A) OpenBot | (B) Grok-Bot |
|---|---|---|
| **Runs now** | ✅ | ✅ (paper-only) |
| **Cost** | $0 | Paid managed plan |
| **Always-on** | No | Yes |
| **Best for** | Start here, test strategies | Long-term continuous desk |
| **Best option** | Run first | Keep for the desk you keep |

**Recommendation:** run **(A)** now — it is free and returns results today. Move to **(B)** when you want always-on Grok-Bot intelligence (cloud coordination + local 12-agent execution via the shared paper simulator). Both read the same `pumpfun_desk_simulator.py`, so switching is a command away.

---

## 8. Grok Bot team layer (paper-only)

Learned from the public workshop signals (gatsby / 0xg4tsby; Yarchi @undefinedKi) and implemented locally in `lyta-grok-desk/grok_team.py`. This is **not** a live Grok Bot workshop and **not** a capital path. The resume (paper rules) does not change; what can *run* does.

| Contract | LYTA mapping |
|----------|----------------|
| Grok Bot → Chief of Staff → Managers → Workers | `DelegationRouter.route()` ordered chain |
| 6 bots / 200+ agents (reference fleet) | `TEAM_BOTS = 6`, `TEAM_AGENTS = 200` (constants, not live spawn) |
| Every agent mistake becomes a lint rule, not a prompt | `DelegationRouter._LINT_RULES` + `verify()` |
| Workers verify with videos / screenshots / tests | `EvidencePacket.kind ∈ {video, screenshot, test, log, lint_rule, signal}` |
| Chief of Staff holds the budget envelope | `approve_envelope()` → shared `lyta_budget.evaluate_budget` |

Delegation order (managers before workers, documented):

1. `grok_bot` — decompose the paper task
2. `chief_of_staff` — budget envelope hold
3. Managers: narrative, liquidity, rug
4. Workers: launch monitor, pattern analyzer, evidence packet
5. `oversight_trencher` — lint rules + evidence verify
6. `chief_of_staff` — final envelope & verdict hold

Envelope (Grok Bot team contract, tightened gate — not the lane exit): size 0.20–0.85, 1h pump cap 100%, liquidity floor $50k, stop −35%, take-profit +50%. `approve_envelope` returns `compounding` or `stand_down`. Size outside the envelope, negative paper PnL, or a non-compounding budget verdict all stand down. The active lane's exit is −10% / +20% with 2% trailing / 2% trigger; the v10 simulator uses −18% / 15% trailing. The shared gate's hyphenated `stand-down` is normalized to `stand_down` at this layer so the team contract stays one spelling.

**Zero-burn:** `TeamContext.paper_only` is sticky. The team layer never places a DEX order, never reads a vault key, and never overrides Tightened 7/12. Tests: `tests/test_grok_team.py`.

---
