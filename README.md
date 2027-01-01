# LYTA Trading Desk

[![CI](https://github.com/Kubo-cmd/lyta-grokbot-multi/actions/workflows/ci.yml/badge.svg)](https://github.com/Kubo-cmd/lyta-grokbot-multi/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Mode: paper-only](https://img.shields.io/badge/mode-paper--only-success)](#-what-this-is)
[![Tests](https://img.shields.io/badge/tests-pytest-blue)](RESULTS.md)

---
## 📋 Contents
- [Trading Desk Parameters](#trading-desk-parameters)
- [Platform Comparison (Yes/No)](#platform-comparison-yesno)
- [Paper-Only Guard Gates (Verbatim)](#paper-only-guard-gates-verbatim)
- [Trailing Exit Logic](#trailing-exit-logic)
- [Agent Performance Reward System](#agent-performance-reward-system)
- [Repository Layout](#repository-layout)
- [Quick Start](#quick-start)
- [OpenBot 0.6.x install](#openbot-06x-install)
- [GitHub](https://github.com/Kubo-cmd/lyta-grokbot-multi)

---
> **Platform: Grok Bot (server) + OpenBot (agents) | Mode: Paper-only**

## 🎯 What This Is

LYTA Trading Desk is a 12-agent memecoin paper trader for Solana and pump.fun tokens, built on OpenBot with Grok Bot as an optional control-plane router. It simulates spot trades on real DEX data with virtual funds and does not place real trades, import wallets, or sign transactions. Some runs use synthetic data or fall back to it when an input is missing. Its results do not show that a token is safe or that a strategy is profitable.

## ✅ Start here — verify it yourself in 5 minutes (paper-only)

> **Python 3.12+ is required.** `uv.lock` pins `>=3.12`; the code uses `datetime.UTC`
> and other 3.12 features. Stock macOS/Linux `python3` (often 3.9) will fail. Create a
> 3.12 environment (or activate `.venv`) and use it for the commands below:
>
> ```bash
> python3.12 -m venv .venv
> .venv/bin/python -m pip install -r requirements-dev.txt
> ```
>
> The Makefile prefers `.venv/bin/python`, so `make tests`, `make tests-smoke`, and
> `make check-repo` use it automatically. No keys, no network, no capital.
>
> ```bash
> .venv/bin/python -m pip install -r requirements-dev.txt
> make tests-smoke            # fastest health check
> make tests                  # full test suite
> make research-x20           # OK — 20 rows / 10 sources / 0 warnings
> .venv/bin/python consensus_aggregator.py                         # gate demo: QUALIFIED BUY only on scan #3, rest stand down
> ```

What was actually verified, and what it does **not** claim, is recorded in [`RESULTS.md`](RESULTS.md). Safety and freeze rules: [`GOVERNANCE.md`](GOVERNANCE.md).

| Component | Platform | Role | Always-On? |
|---|---|---|---|
| **Grok Bot (Server)** | Managed cloud VM (xAI) | Task routing, coordination, persistent state | ✅ Yes — cloud stays up when laptop closes |
| **OpenBot (Agents)** | Local OpenBot 0.6.x workspace | 12-agent memecoin paper desk supervised by a Performance Manager, plus optional Task Router | Runs on local machine |
| **Grok CLI** | Grok Bot | Token analysis pipeline | Paper-only |

## Two ways in this repo

| Path | What it is | Cost | Runs now | Best for | Blocking |
|---|---|---|---|---|---|
| **(A) OpenBot** | Local 12-agent paper desk in `lyta-grok-desk/` | $0 | ✅ Yes | Test strategies today | None |
| **(B) Grok-Bot** | Cloud committee + OpenBot execution | Paid managed plan | ✅ (paper-only) | Always-on desk | Vault token + funding |

**Best option:** run **(A)** to start — it is free and returns results today. Keep **(B)** for the long-term desk (cloud stays up, real Grok-Bot advisory once a token is wired). Both read the same shared paper simulator, so switching costs nothing.

> **External reference (not a dependency):** [`pitcall`](https://github.com/RitOnchain/pitcall) is a MIT voice-first paper desk — useful for the confirm/risk-gate/UX pattern, not a pump.fun or live-trading tool. See [`docs/PITCALL_REFERENCE.md`](docs/PITCALL_REFERENCE.md).

## Route C — the paper-only pump.fun desk (what it trades)

`pumpfun_phase3_calibrated_run.py` is the Phase 3 paper harness. Its full contract is `TRADE_SPEC.md`; the one-line version. This is a **separate Phase 3 experiment** (7/8 consent, +3% target, $0.20–$0.85), not the frozen 7/12 / 0.05 SOL paper desk; do not treat its constants as the active gate. The active desk is `paper_desk_simulator.py` with the TOML bounds below.

- **Buys:** long-only, fresh pump.fun tokens that pass the quality screen (age ≥ 2 min, liquidity ≥ $50,000, 24h volume ≥ $500,000, rug risk ≤ 0.55, fee ≤ 1.2%) **and** the A3b gate (7 of 8 consent, |combined_score| ≥ 0.35, no blocking tag).
- **Sizes:** $0.20–$0.85 notional per paper position from $6.00 paper capital (5× $30 cap as a guard above the band).
- **Exits:** +3% target gain, −35% stop loss, −30% trailing, a 12-tick stall, or a 200-tick time cap.
- **Does not trade:** anything that fails either gate, shorts/leverage/perps/OTC, or real capital. No order is sent anywhere; no wallet, no signing.

Run it with `python3 pumpfun_phase3_calibrated_run.py` — it prints the per-pair results and writes a verbose `ROUTE_C_*.log` with every voter, stand-down reason, and closed-trade P&L. Verify the contract with `python3 -m pytest tests/test_phase3_trade_spec.py -q` (frozen constants, the 8-distinct-bot roster, the 13-candidate composition, the 5/13 qualification, the 2/5 win count, the micro-band sizing, exit triggers, the `MAX_TICKS` cap, the observation-only log declaration, roster-sized consent (`consent/8`), the absence of `bc_drop`, and the quality-screen rejects).

## 🚀 Quick start — how this repo is run (one canonical stack)

From a fresh clone, create the Python 3.12 environment, then start the dashboard.
The dashboard launches the paper runner itself, so one command is enough:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements-dev.txt
python3 web_dashboard.py --port 8080
```

On macOS, leave that terminal open and record `http://localhost:8080/`.
The dashboard opens the browser unless you pass `--no-open`.
Stop with Ctrl+C.

- **UI:** http://localhost:8080/ → live trading desk (also served at `/trading_desk.html`)
- **State API:** http://localhost:8080/api/state → JSON, rewritten every tick by `paper_run.py`
- **One paper tick:** `python3 paper_run.py --once`

The continuous runner starts with **$100 of virtual funds**. It keeps the shared
engine's $25 minimum-equity guard. To show a separately started continuous session:

```bash
# Terminal A: 12-agent paper runner using read-only DexScreener data
.venv/bin/python -u paper_run.py --continuous --interval 5 --live-data

# Terminal B: serve the dashboard for that session without starting a second runner
.venv/bin/python -u web_dashboard.py --port 8080 --attach --no-open
```

Omit `--live-data` to use synthetic data. If DexScreener is unreachable, the runner
falls back to synthetic data. The dashboard banner states which data it shows.
`python3 web_dashboard.py --live-data` starts the dashboard together with a live-data runner.


## 🤖 Multi-Bot A3b Consensus Aggregator (paper-only)

Replaces the single-source `signal_from_volume()` in `real_trade_feed.py` with a transparent multi-source consensus gate, applied to real DEX spot data (DexScreener + PumpDev). Fully paper-only — no live trades, no signing, no real capital.

### Gate spec (preserved verbatim)

    |signal| >= SIGNAL_GATE (0.35)  AND  consent >= CONSENSUS_MIN (7)
      -> qualifies: base change +1.0% BUY / -1.0% SELL

### Files

| File | Role |
|---|---|
| `paper_trade_exec.py` | **Paper-only execution layer** built from `paper_desk_simulator.py` (config v10). `run_live()` scans live pump pairs through the gate (all stand down, zero qualify); `run_realistic()` is a constructed qualifying-scenario lifecycle demo on paper money (entry → peak → trailing exit → +P&L). Zero real orders, zero real capital. |
| `consensus_aggregator.py` | The aggregator: 5 paper bots + 2 volume copies = 7 sources (A3b floor), `ConsensusAggregator.consensus(pair, narrative=...)`, gate stand-down + qualified BUY demo. |
| `pumpfun_phase2_paper_run.py` | Phase-2 paper-only scanner: fetches 30 live pump pairs via `RealTradeFeed`, runs each through the same `ConsensusAggregator`. 0 of 30 qualify tonight (observation only). Deprecated: aggregate-only table. |
| `pumpfun_phase2_verbose_run.py` | Phase-2 paper-only scanner: verbose per-pair rollup — per-bot A3b gate votes, consent out of 8, gate tag, decision, and one stand-down reason per pair. Zero trades, exit always 0. |
| `real_trade_feed.py` | Live DexScreener REST + PumpDev WS wrapper; `signal_from_volume()` REPLACEMENT NOTICE documents how the new aggregator plugs in. |

### Run

```bash
# Gate demo (qualifier + stand-down)
python3 consensus_aggregator.py

# Frozen 7/12 paper-desk simulator (continuous; Ctrl+C to stop)
python3 paper_desk_simulator.py --collateral 6

# Optional: legacy phase-2 aggregate scanner (zero trades, deprecated)
python3 pumpfun_phase2_paper_run.py
```

### Paper-only notes

- **Zero-burn:** no real trades, no signatures, no live exchange funding. All scores are deterministic paper proxies of the Grok-bot committee.
- **Real Grok-bot API plugs in later** via `GROK_BOT_SCORE(token) -> float` and `GROK_BOT_RISK(token) -> str` (placeholders, deliberately NOT wired here — paper-only).
- **Fork rule:** pump.fun metrics are not reliable through "trencher AI" or "paper AI" — we only get good feedback on spot trading. This aggregator stays on real DEX spot data.
- **Demo witnesses the gate:** scan #3 = qualified BUY (consent 8/8, score +0.425 ≥ 0.35); scans #1/#2/#4 stand down on weak/red/high-fee data.
- **Paper-only:** the OpenBot desk and the `paper_run.py`/`paper_desk_simulator.py` paths use paper capital only, with no wallet import, no signing, and no live trades

---

## 🧾 Paper Ledger & Claim Arithmetic (`paper_ledger.py`)

A small, pure-Python, paper-only helper for reconciling paper fills against a reported balance and checking the arithmetic in self-reported claim posts. It is not an execution engine, a strategy, or a live-trade ledger.

- **Paper-only by construction:** no network, no wallet, no signing, no order path. It uses `Decimal` so the OSTR example does not drift.
- **Reconcile fills:** `Fill` / `fill_cash_flow` / `reconstruct`. A buy is negative cash (`qty × price + fee + slippage`); a sell is positive (`qty × price − fee − slippage`).
- **Partial exits:** `partial_exit` separates sold basis, gross/net proceeds, gross profit, and remaining basis. It is claim arithmetic, not a fill.
- **Claim counts/ratios:** `claim_counts` requires `wins + losses == trades` (and `checks - rejected == trades` when supplied); `claim_ratio` returns the multiple and percentage return.
- **Fixtures:** Lumix OSTR (`$303.33 → $2,369.08` via `$124.13 × 18 − $44.46`) and OLEKSA Fireball (`$24`, 30% at `2.3×` → `$16.56` proceeds, `$9.36` gross profit, `$16.80` remaining basis).
- **Tests:** `python3 -m pytest tests/test_paper_ledger.py -q` — includes negative count/fill cases.

---

## 🔄 Live → Paper execution wiring (paper-only)

`paper_trade_exec.py` is the faithful real-data → paper-trade execution layer, built from the
`paper_desk_simulator.py` API (config v10). It has two runs and executes **nothing for real**:

| File | Role |
|---|---|
| `paper_trade_exec.py` | `GateAndTrade` aggregates `ConsensusAggregator` scores on real DEX spot pairs, then simulates paper fills through the paper-desk simulator. Entry 0.05 SOL (`PO_BNavy` paper buy size), paper-desk exit config (PO_STOP_LOSS=0.82 trigger-only, PO_TRAIL_DD=0.15, PO_STALE=90, PO_DEAD=240). |

### What runs, and what does not

- `run_live()` — scans the live pump pairs the real feed returns (30 pairs) through the
  `ConsensusAggregator`. All pairs classified `standby` (gate stand-down). **Zero trades because
  zero qualify.** All scores are deterministic paper proxies of the Grok-bot committee. No wallet
  import, no signing, no live capital.
- `run_realistic()` — a **constructed qualifying-scenario lifecycle** on paper money: 5 distinct
  sources + 2 momentum copies = 7 votes, gate opens, paper fill enters, then the simulator drifts the
  price through the paper-desk trailing rule. That run is a **documented paper construction**
  (reproducible per pair by pair_id hash) — it is *not* a live order and it spends no real capital.
  It demonstrates the full lifecycle: entry → peak → drawdown → trailing exit → P&L.

### Real-data → paper-trade execution steps (verbatim run)

```bash
# 1) Gate + aggregate the 30 live pairs (real DEX spot data; simulation only)
python3 paper_trade_exec.py

# 2) Simulated qualifying pair (construction only) — full paper-desk lifecycle
python3 -c "import paper_trade_exec; print('exec module ok')"  # import gate
```

### Live → Paper contract (what the paper desk must see)

- Real DEX spot pair (DexScreener + PumpDev) → feeder normalizes to `pair_id`, `price`, `liquidity`, fees.
- Aggregator returns `{qualified, signal, score, consent, reasons}`. Only `{qualified: true}` pairs become
  paper positions. `{qualified: false}` pairs are `standby` — the gate block is a design decision, not a
  failure: we follow real data, and tonight zero of thirty pairs meet the gate.
- Paper position = `{pair_id, asset, entry_price, peak_price, size: 0.05 SOL, ...}`. The paper-desk
  simulator drives exit, P&L and fees with zero real execution.

---

## 🔓 License & Visibility

| Item | Status |
|---|---|
| GitHub repo | `Kubo-cmd/lyta-grokbot-multi` — **PUBLIC** |
| License | MIT License (open-source, permitted) |
| OpenBot home | `~/.openbot` (agents in `~/.openbot/agents/<name>/`) |
| Grok Bot directory | `lyta-grok-desk/` (relative to repo root) |

---

## 📊 Trading Desk Parameters

> **Current focus (Tightened):** 7/12 consensus, skip >100% 1h pump and <$50k liquidity, −35% SL / +50% TP. The memecoin lane exits are −10% / 2% / 2% / +20% and the v10 simulator is −18% / 15% trailing. Paper observation only.

### Platform Comparison (Yes/No)

| Question | Grok bot | OpenBot |
|----------|----------|---------|
| Local-first execution | ✅ Yes (cloud computer always on, local mode available) | ✅ Yes |
|  Data stays on your machine | ❌ No (cloud) | ✅ Yes |
|  Cost model | Self-hosted/managed plan | Free (non-commercial) |
|  Mobile app | ✅ Yes (iOS/Android) | ✅ Yes (iPhone/Android) |
|  Voice / dictation | ✅ Yes (voice input, voice chat) | ✅ Yes (31 languages) |
|  Backup models | ✅ Yes (cloud backup, multiple plans) | ✅ Yes |
|  Teams / roles | ✅ Yes (group chats, parallel bots, roles) | ✅ Yes (roles, shared channels) |
|  Chat / human-in-loop | ✅ Yes (text-thread interface) | ✅ Yes (chat, approve actions) |
|  Schedule automation | ✅ Yes (cloud routines) | ✅ Yes (local sweeps) |
| Source code | ✅ Open (lyta-grokbot-multi) | ✅ Open (openbot.io) |

See [lyta-grok-desk/BOT-COMPARE.md](lyta-grok-desk/BOT-COMPARE.md) for the full contrast with the lean highlighted.

---



---

## 🔒 Paper-Only Guard Gates (Verbatim)

All trading agents enforce these paper-only guard gates:

| Guard Gate | Blocks |
|---|---|
| `no_wallet_import` | `import solana`, `sellers`, `web3`, `eth_account` |
| `no_signing_or_order_execution` | `send_transaction`, `sign_transaction`, `place_order`, `execute_swap` |
| `paper_label_present` | Requires `PAPER ONLY` + `SIMULATION` labels |
| `shared_state_paper_flag` | Requires `paper_only: true` in state |
| `spec_simulation_only` | Spec declares `SIMULATION` + `paper_only: true` |

### Deterministic Pre-Tool Guard (`guard/`)

The gates above are also enforced deterministically before a tool call executes, with no LLM and no network:

| File | Purpose |
|---|---|
| `guard/guard.py` | Pure policy engine (`Guard.check` / `run_guarded`), stdlib only |
| `guard/policy.json` | Reviewable rules; each rule carries `mode` = `shadow` / `warn` / `ask` / `enforce` |
| `guard/hook.py` | Pre-tool hook: reads `{"tool": ..., "args": ...}` on stdin, exits 0 allow / 2 block / 3 ask / 4 policy error |
| `guard/cli.py` | Same check from the shell: `python3 -m guard.cli --tool NAME --args 'JSON'` |

```bash
printf '%s' '{"tool":"shell","args":{"command":"import solana"}}' | python3 guard/hook.py  # exit 2
python3 -m pytest tests/test_guard.py tests/test_guard_wiring.py -q
make guard
```

`enforce` rules block before the action runs, `warn` rules log and continue, `ask` rules require an explicit approval, and unmatched calls fall back to the policy `default_mode` (`shadow`). Allow rules grant the operation but never override an `enforce` rule — a `paper_runner` allow entry cannot be used to smuggle `import solana` after the script path.

The dashboard gates the launch itself: `web_dashboard.py` builds the exact `python3 paper_run.py --minutes 60 --interval 10` command and passes it through `check_spawn()` (tool `subprocess`, `mode="enforce"`, so an unmatched command fails closed) before it reaches `subprocess.Popen`. A block prints the rule and exits 1 without starting the runner. Set `LYTA_GUARD_POLICY=/path/policy.json` to point the gate at a reviewable policy file (that is how `make guard` proves fail-closed behavior end to end); every decision is appended to `guard_audit.jsonl`.

Test coverage: `tests/test_guard.py` (policy-engine checks) and `tests/test_guard_wiring.py` (wiring checks — real launch allowed, wallet-import/signing smuggled after the script path blocked, unmatched commands blocked, missing/broken policy fails closed). `make guard` runs both suites plus the hook exit codes plus a real dashboard launch against a blocking policy, which must exit 1 with the block message.

### Trailing Exit Logic

| Setting | Value | Meaning |
|---|---|---|
| `PO_TRAIL_DD` | 15% | Trailing drawdown threshold from peak |
| Trail high | `peak_price` (running high) | Dynamic exit trigger |
| Trigger | `peak × 0.85` | Exit when price falls to 85% of running peak |

**Correct rule:** Exit when `current_price <= peak_price * (1 - PO_TRAIL_DD)`.
Previously the logic used an always-true condition with a 2.5x multiplier, causing immediate exit at entry. The fix compares against the running peak only.

### 12-Bot Consensus Architecture

| Bot group | Role |
|---|---|---|
| SCOUT | Narrative/rug signal checker |
| FILTER | Low-quality pump filter |
| ANALYST | Rug/liquidity/score analyst |
| DEV_WATCH | Momentum accumulation engine |
| CONVICTION | Trend/filter validator |
| MOMENTUM | Momentum collector |
| SCALPER | High-vol scalper |
| CONTRARIAN | Downtrend opportunity finder |
| TREND | Trend follower |
| RESEARCHER | On-chain research agent |
| PORTFOLIO | Position sizing manager |
| EXECUTOR | Final micro-sizing executor ($0.20–$0.85 in the Circuit platform-prompt memory; the repo lanes use $0.20–$0.85 and the active v10 simulator uses 0.05 SOL under 7/12 — see ADR-001) |

**Consensus bar:** Phase 2 frozen at 7/12 — a qualified majority on **one side** (not 7 active bots). The `paper_run.py` runner now also requires `CONSENSUS_MIN=7`; see `docs/PAPER_PARAMS.md`. Market state and risk state flow through the Grok Bot router to all agents.

### Autonomous Grok run + gate bench

`grokbot_multi.py` is the autonomous 12-bot path. It loads 10 survivors, votes on **one** current pair per tick, and opens **one** committee position per token — a single lead bot (highest conviction, then `position_mult`) owns the risk, while every voter is recorded. All execution paths are paper-only: no real order, no signing, no real capital.

```bash
# 80-step autonomous paper session (optional positional step count)
python3 grokbot_multi.py 80

# same run with a fixed seed: same steps + PAPER_SEED = same trade sequence
PAPER_SEED=0 python3 grokbot_multi.py 80
```

The same seed reproduces the trade CSV byte-for-byte; a different seed changes the sequence (verified: 20 steps, seed 0 = 6 trades, seed 1 = 9 trades).

Gate benchmark (paper-only, 40 seeds, 80 steps):

```bash
python3 tools/bench_paper_gate.py --seeds 0-39 --consensus 5 6 7 8 \
  --signal-gates 0.35 --steps 80 --workers 8
```

The paper engine defaults to 12 bots, a 7-vote floor and a 0.35 score gate; the bench CLI sweeps the vote floor from 5 to 8. The 40-seed result is in [`docs/GATE_BENCH.md`](docs/GATE_BENCH.md): **7 votes at 0.35 is the best floor** — 23/40 seeds in the 35-55% band, 37.6% pooled win rate, 851 trades. Five votes had 20/40 but 1,644 trades; eight had 20/40 and 714 trades with a 34.7% pooled rate. The score gate is a vote-count knob at 0/1 scoring: 0.35 is satisfied by 5+ buys, so it is a safety invariant, not an active filter. If you want fewer trades, raise `PAPER_CONSENSUS_MIN` to 8/9 directly; the bench shows 8/9 costs more than it gains in hit rate. See `docs/GATE_BENCH.md` for the 20-39 holdout and the raw JSONs.

---

## ⏱️ Latency & Volatility Spike Guidance

When running agents against Grok Bot during volatility spikes:

| Risk | Mitigation |
|------|------------|
| Rate limits / quota exhaustion | Scripts poll at 5–10s intervals; wake Grok agent only on real change (Routinizer) |
| Delayed API response | Pre-validate orders locally (price, size, fee, slippage) before sending |
| Stale data | Set max 10% slippage tolerance; skip trade if API returns worse price |
| Order validation failure | Validate all fields locally before transmission |
| 12-bot consensus lag | Cache consensus result for 30s; re-request only if stale |

### Grok Bot API Rules

- **Rate limit:** 1 request per 2 seconds (15 per minute per agent)
- **Timeout:** 10 seconds per request; retry once on network error only
- **Slippage:** Max 10% — if API price > validated price × 1.10, skip
- **Monitoring:** All requests logged to `api_calls.log` for spike analysis

### OpenBot Alternative

OpenBot runs on your own infrastructure (GitHub `de1lymoon` stack), so you bypass Grok's rate limits entirely. Use OpenBot for paper-only trading, with Grok Bot only as the control-plane router.

---

# Agent Performance Reward System

## How It Works

The Performance Manager ranks the 12 paper-voting agents from closed trades in
the OpenBot paper book (`run-logs/openbot_book_state.json`). It is read-only:
it never deletes agents, never places trades, and writes no files.

Only closed trades with `data_source == "dexscreener"` count. Synthetic and
missing-data trades are ignored, and open positions are ignored. Each stored
voter of a trade receives the trade's full realized `pnl_usd` (not split), and
a duplicate voter counts once. `pnl_usd` is already net of entry and exit fees
and slippage, so costs are not subtracted again. The book stores entry voters
for the executed side; exit votes are irrelevant because exits are automatic. For
each long paper trade, only agents that voted buy at entry are scored. Agents
that voted sell, short, or pass receive neither credit nor penalty from that
trade.

## Scoring Formula

For each agent:

```text
score = sum(win PnL) + loss_aversion * sum(loss PnL)
```

- A win is a closed trade with `pnl_usd > 0`; a loss is `pnl_usd < 0`.
- `loss_aversion` defaults to `2.0`, so losing PnL counts twice as much as
  winning PnL of the same size.
- A zero-PnL trade adds 0 but still counts as a trade.

Example: nine losses of -1.00 USD and one win of +10.00 USD score
`10.00 + 2.0 * (-9.00) = -8.00`.

## Ranking and the 10-Trade Cutoff

An agent is ranked only with at least `min_trades` qualifying closed trades
(default 10). Otherwise it is printed as `unranked (n/10)` and placed last
without a rank number. All 12 voting agents are included, even those with zero
trades. Ranked agents sort by score descending; ties break deterministically by
agent id.

## Configuration

`ScoringConfig` in `lyta_manager.py` reads two optional environment variables:

| Setting | Environment variable | Default | Valid range |
|---|---|---|---|
| `loss_aversion` | `LYTA_LOSS_AVERSION` | `2.0` | finite and `> 1` |
| `min_trades` | `LYTA_MIN_TRADES` | `10` | whole number and `>= 1` |

Non-numeric, non-finite, or out-of-range values fail the run with a clear error
instead of being silently defaulted.

## Performance Manager (OpenBot)

Invoke the manager in OpenBot, or run:

```bash
python3 lyta_manager.py --book run-logs/openbot_book_state.json
python3 lyta_manager.py --book run-logs/openbot_book_state.json --json
python3 lyta_manager.py --book run-logs/openbot_book_state.json --dry-run
```

`--dry-run` is accepted for compatibility; the manager never writes anything.

The default book path is `$LYTA_REPO_ROOT/run-logs/openbot_book_state.json`
when that variable is set, otherwise the `run-logs/openbot_book_state.json`
next to `lyta_manager.py`. A missing book reports every agent as
`unranked (0/10)`; malformed JSON fails with a clear error.

The old daily ±100 scoring and pruning recommendations are removed. There is
no performance log, and the manager does not delete agents or place trades.

## Parameters

| Setting | Default | Description |
|---|---|---|
| `loss_aversion` | `2.0` | Losing-PnL weight; read from `LYTA_LOSS_AVERSION` |
| `min_trades` | `10` | Qualifying closed trades required to rank; read from `LYTA_MIN_TRADES` |

> **Note:** The reward system is entirely paper-based. No real capital is ever
> risked, and the manager does not delete agents or place trades.

## 📁 Repository Layout

```text
lyta-grokbot-multi/
├── README.md                   # Overview, rules, spot trading desk
├── ARCHITECTURE.md             # Platform split (Grok Bot server / OpenBot agents)
├── SECURITY.md                 # Reporting & secrets policy (paper-only)
├── CONTRIBUTING.md             # How to add rules / agents
├── paper_run.py                # Continuous paper-trading runner (12-bot consensus, 7/12, mark-to-market paper book)
├── paper_ledger.py             # Paper-only fill reconciliation + claim arithmetic
├── run_paper.py                # Memecoin paper runner (7/12), $6 capital, 0.20-0.85 sizes
├── papercore/router.py         # Memecoin lane dispatcher (paper-only, zero-burn)
├── paper_desk_simulator.py     # Active 7/12, 0.05 SOL paper observer ($6 default; -18% stop trigger / 15% trailing; tightened gates 35%/50%)
├── pumpfun_desk_simulator.py   # Legacy/comparison adapter (100x / 600-SOL; only file with TelegramAlert)
├── pumpfun_prompt.txt          # Ready-to-paste Phase 2 pump.fun prompt
├── scripts/                    # Auxiliary scripts, including OpenBot 0.6.x install
├── config/                     # Local config (git-ignored; see .env.example)
│   └── pumpfun_desk_config.txt # Phase 2 pump.fun memecoin config
├── tests/                      # pytest suite for desk components
├── lyta-grok-desk/             # OpenBot agent workspace (12 memecoin bots)
│   ├── paper.toml              # Platform config + agent triggers
│   ├── AGENTS.md               # Agent catalog and OpenBot 0.6.x install notes
│   ├── index.ts                # 12-agent memecoin desk runner
│   ├── package.json            # TypeScript manifest and tsc build
│   ├── openbot/plugin.ts       # OpenBot 0.6.x runtime plugin source
│   ├── _signal_agent.ts        # Signal scanner
│   ├── _analyst_agent.ts       # Rug/liquidity/score analyst
│   ├── _trader_agent.ts        # Micro-sizing execution ($0.20-$0.85)
│   ├── _risk_agent.ts          # Risk gate (3% risk, 5x max, stand-down)
│   ├── _devwatch_agent.ts      # On-chain devwatch monitoring
│   ├── _scout_agent.ts         # Narrative/rug scout
│   ├── _trencher_agent.ts      # TrenchAI monitor
│   ├── _grok_router.ts         # Optional router to LYTA agents
│   ├── trading_desk.py         # TradingDesk class (state + terminal/HTML render)
│   ├── trading_desk_cli.py     # CLI entry point
│   └── SECURITY.md
└── docs/                       # Design and strategy documentation
    ├── PHASE2.md
    ├── REPO_MAP.md
    └── README.md
```

> **Spec note — three tracks, not one number:**
>
> | Track | Consensus | Size | Stop / trail | Notes |
> |---|---|---|---|---|
> | `paper_desk_simulator.py` (active v10) | 7/12 | 0.05 SOL buy | −18% trigger / 15% trailing from peak | Tightened gates also require −35% SL / +50% TP validation |
> | `lanes/memecoins/lane.json` (memecoin lane) | 7/12 | $0.20-$0.85 | -10% stop / 2% trailing / 2% trail trigger / +20% TP | $6.00 capital |
> | OpenBot `paper.toml` + `index.ts` | 7/12 | micro sizing (3% risk) | −35% SL / +50% TP | paper pool; gate table, not the $0.05 simulator |
>
> The `$0.20–$0.85` executor and the 7/8 Phase 3 gate are Circuit platform prompt
> memory / a separate Phase 3 experiment. They are not byte-for-byte equivalent
> to any repo track; see `research/x20/ADR-001.md`.

## ⚡ Quick Start

| Step | Command / Action |
|------|------------------|
| 1. Live dashboard + paper session | `python3 web_dashboard.py --port 8080` |
| 2. One-shot check | `python3 paper_run.py --once` |
| 3. Memecoin paper pass | `python3 run_paper.py --iterations 160 --verbose` |
| 4. Agent workspace | Install `lyta-grok-desk/` into OpenBot 0.6.x; see the OpenBot install section |

See `ARCHITECTURE.md` for the full platform split and `lyta-grok-desk/AGENTS.md` for the agent catalog.

- **Grok Bot directory:** `lyta-grok-desk/` (relative to repo root)
- All trading agents are **paper-only** — no real trades, no wallet import, no signing, no order execution.

---

## OpenBot 0.6.x install

OpenBot 0.6.x loads agents from `~/.openbot/agents/<name>/AGENT.md` and loads community plugins from compiled JavaScript at `~/.openbot/plugins/<id>/dist/index.js`. The desk keeps TypeScript sources in git and compiles them locally. It does not commit generated `.js` copies.

```bash
cd lyta-grok-desk && bun install && bunx tsc
python3 scripts/install_openbot_desk.py
```

Restart OpenBot after install. Then send a message to `lyta-grok-desk` or any of the 12 desk agents. The install updates paper-only `AGENT.md` files in place, adds the Performance Manager, and copies the compiled `lyta-desk` plugin. No wallet import, no signing, and no real trades.

## 🚀 Phase 2 — Pump.fun Memecoin Trading (SION PINNED)

The Phase 2 pump.fun Solana memecoin desk is **paper-only** and mirrors the existing
paper trading setup. It is fully simulated. The active `paper_desk_simulator.py`
observer has **no Telegram hook**; Telegram alerts exist only in the legacy
100x / 600-SOL adapter (`pumpfun_desk_simulator.py`), which is not the active
lane. Keep Telegram OFF for the active paper desk.

### Quick Start (Phase 2)

```bash
# 1. Run the frozen 7/12 paper-desk simulator (continuous; Ctrl+C to stop)
python3 paper_desk_simulator.py --collateral 6

# 2. Run the memecoin paper pass (7/12)
python3 run_paper.py --iterations 160 --verbose

# 3. Telegram: NOT wired in the active observer. The legacy
#    pumpfun_desk_simulator.py is the only file with TelegramAlert,
#    and it is the 100x/600-SOL comparison adapter. Keep it off for the
#    active 7/12, 0.05 SOL lane.

# 4. Check config
cat lyta-grok-desk/paper.toml   # frozen 7/12, -35%/+50%, $50k floor, 3% risk
```

`lanes/memecoins/lane.json` holds the memecoin lane config. `paper.toml` is the OpenBot
gate table (7/12, −35%/+50%, $50k liquidity floor, 3% risk); it does not set
the 0.05 SOL simulator size. The memecoin lane uses $6.00 capital and
$0.20-$0.85 per-trade sizes.

### Paper-Only Guarantees

- **No real capital** — paper-only; the frozen local simulator defaults to $6.00 collateral and a 0.05 SOL buy size.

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

### Telegram Alert Wiring (legacy adapter only)

The active `paper_desk_simulator.py` does not implement this. The legacy
`pumpfun_desk_simulator.py` is the only file with `TelegramAlert`; it is the
100x / 600-SOL comparison adapter, not the active 7/12 / 0.05 SOL lane. See the
main Telegram section at the end of this file for the same class API.

The legacy adapter's agents use `deps = ["telegram:alert"]` so any signal, entry, stop
loss, take profit, or stand-down emits a Telegram alert. The active lane keeps
Telegram OFF (`TELEGRAM_ALERTS = False` in `lyta-grok-desk/trading_desk.py`).

The `TelegramAlert` class in `pumpfun_desk_simulator.py` provides:
- `alert(message, level)` — general alert (logged locally, pushed to Telegram)
- `open(position, asset, entry, side, bots, collateral)` — entry alert
- `close(asset, side, price, pnl)` — exit alert
- `stand_down(reason)` — stand-down alert
- `vote_results(asset, votes)` — vote tally alert

When `TELEGRAM_BOT_TOKEN` is set, alerts push to Telegram. Otherwise, they are
logged locally only (paper mode), and the trading desk dashboard still renders
the same alerts for the overall summary view.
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
| EXECUTOR | Final micro-sizing executor ($0.20–$0.85 in the Circuit platform-prompt memory; the repo lanes use $0.20–$0.85 and the active v10 simulator uses 0.05 SOL under 7/12 — see ADR-001) |

### Trading Rules (Phase 2)

**Tightened gate table (OpenBot `paper.toml`; validation, not the live lane):**
- Buy only when ≥7 of 12 bots vote BUY (default 7; `consensus_bar` min 7, max 12)
- Skip coins up >100% in the past hour (`max_h1_pump_pct=100`)
- Skip coins with liquidity < $50,000 (`min_liquidity_usd=50000`)
- Stop loss −35% / take profit +50% (`stop_loss_pct=35`, `take_profit_pct=50`)
- 3% risk, max leverage 5, paper-only

**Active lane config (`lanes/memecoins/lane.json`; $6.00):**
- 7/12 consensus, $0.20-$0.85 per trade
- −10% stop, 2% trailing from peak, 2% trail trigger, +20% take profit, 160-tick cap
- 100 bps entry/exit fees + $0.001 flat, 3% risk, max leverage 1–2

**Active v10 simulator (`paper_desk_simulator.py`; $6 default, 0.05 SOL buys):**
- 7/12, entry 10–72% curve progress, min 15 wallets / 4 buys / 30 holders
- top 10 ≤ 30%, dev holdings ≤ 15%, −18% stop-loss trigger, 15% trailing from peak
- stale 90s / dead 240s, rebuys off; staggered ladder opt-in (50% @1.5x, remainder @2.5x)

**Execution checks:**
- Exit check first every 15min run (exits checked before any entry)
- Stand-down messages name the active buy filters when nothing qualifies


**Paper runner accounting (`paper_run.py`, since 2026-12-31):**
- Starts each session at 100 USD of virtual funds with no trade history.
- Opens a long paper position at the live DexScreener price when at least 7 of 12 agents vote buy and the 0.35 score gate passes.
- Holds the position and marks it to later observed prices every tick. Equity is cash plus open positions at market, after estimated exit costs.
- PnL scales with the position size (10% of equity by default). It is not a fixed percent of the whole balance.
- Costs: 100 bps fee each way, 0.001 USD flat fee, plus slippage of 0.1% plus position size divided by pool liquidity, capped at 5%. Override with `LYTA_PAPER_FEE_BPS`, `LYTA_PAPER_SLIPPAGE_BASE`, and `LYTA_PAPER_SLIPPAGE_IMPACT`.
- Exits: -10% stop, +20% take profit, 2% trailing stop after a 2% rise, and a 160-tick max hold, which is enforced.
- At most 4 open positions, one per token, and a 12-tick cooldown after a token closes.
- Synthetic fallback data never opens a trade. The dashboard shows trading paused.
- `/api/state` adds open positions, cash, equity, realized and unrealized PnL, an equity series, closed trades with exit reasons, win rate, expectancy, and max drawdown.
- These are paper results on observed prices. They are not evidence of profit.

**Paper runner (Phase 1) parameters** — see `docs/PAPER_PARAMS.md` (weights, trend
staleness, `CONSENSUS_MIN=7` since 2026-12-31, validation table for Ticks 1–358).

### Status

- Phase 1 (synthetic data, model-priced PnL, not a live result): paper session complete (Ticks 1–358, final capital $13.67, win-rate 34.2%,
  expectancy −0.94, 202 trades). Paper pool $100, Telegram OFF, no wallet, no signing.
- Phase 2: **activated only on the `pumpfun` trigger; paper-only until then.**

---

## 📐 Parameter reference (paper)

- `paper_run.py` — 12-bot runner, `CONSENSUS_MIN = 7`, trend staleness, state writer
- `run_paper.py`: memecoin runner; reads `lanes/memecoins/lane.json` (7/12, $6, $0.20-$0.85)
- `papercore/router.py` — multi/single dispatcher: runs every lane independently or one `--focus` lane; paper-only enforced per lane, zero-burn
- `lyta-grok-desk/trading_desk.py` — P&L metrics
- `docs/PAPER_PARAMS.md` — full table + validation (Ticks 1–358, win-rate 34.2%,
  expectancy −0.94, 202 trades, max drawdown 91.37%)
- Pump.fun perimeters do **not** transfer to Trencher AI or Circuit AI — they are
  Phase 2-specific and gated behind the `pumpfun` trigger.

## 📊 Phase 2 status

- **Ready, but not live.** Pump.fun adapter (`pumpfun_adapter.py`), config
  (`config/pumpfun_desk_config.txt`), docs (`docs/PHASE2.md`), the memecoin pass
  (`run_paper.py` + `lanes/memecoins/lane.json`), and the simulator
  (`paper_desk_simulator.py`) are all in place and verified.
- Say `pumpfun` to activate Phase 2 — it will stay **paper-only** until you give the
explicit go. No wallet import. No signing. No live trades. Telegram OFF.

### 📡 Live memecoins observation scan (paper-only)

`live_memecoins_scan.py --limit N` — observation only, no trades, no wallet.

- Qualified = all 8 lane A gates pass on real values (liquidity ≥ $50k, top10 ≤ 30%,
  dev ≤ 15%, holders ≥ 30, buys_5m ≥ 4, progress 10–72, rug ≤ 3, analyst ≥ 0.6).
- `lane_failed` = at least one real gate failed. `lane_pending` = no real failures
  but required data is missing (e.g. `progress`/`analyst_score` — RugCheck and
  Birdeye don't serve them). Pending is never qualified and never shown as a signal.
- The headline reason shows a real failure before a data gap, so a token can't look
  "pending" when it's actually failing a gate.
- Live candidates come from the DexScreener adapter; pump.fun bonding-curve tokens
  pre-graduation have no DEX pair and fail `liquidity_usd` by design.



### Telegram Alert Wiring (legacy adapter only)

The active `paper_desk_simulator.py` does not implement this. The legacy
`pumpfun_desk_simulator.py` is the only file with `TelegramAlert`; it is the
100x / 600-SOL comparison adapter, not the active 7/12 / 0.05 SOL lane.

The legacy adapter's agents use `deps = ["telegram:alert"]` so any signal, entry, stop
loss, take profit, or stand-down emits a Telegram alert. The active lane keeps
Telegram OFF (`TELEGRAM_ALERTS = False` in `lyta-grok-desk/trading_desk.py`).

The `TelegramAlert` class in `pumpfun_desk_simulator.py` provides:
- `alert(message, level)` — general alert (logged locally, pushed to Telegram)
- `open(position, asset, entry, side, bots, collateral)` — entry alert
- `close(asset, side, price, pnl)` — exit alert
- `stand_down(reason)` — stand-down alert
- `vote_results(asset, votes)` — vote tally alert

When `TELEGRAM_BOT_TOKEN` is set, alerts push to Telegram. Otherwise, they are
logged locally only (paper mode).

### Secrets & Credentials

- `TELEGRAM_BOT_TOKEN` — optional, for real Telegram push in Phase 3
- `PUMPFUN_API_KEY`, `BIRDEYE_API_KEY` — paper-only, keep blank
- Never commit real values. Use `.env.example` for the template.

