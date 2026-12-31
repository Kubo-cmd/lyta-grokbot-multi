# GET_STARTED — Run a paper-only trading agent

> Freeze-locked. All runs below are **paper-only**: no real trades, no wallet import,
> no signing, no capital. See `GOVERNANCE.md` and `FREEZE_LOCK.md`.  
> Platforms checked: **Circuit** (`app.circuit.org`) · **TrenchersAI** (`trenchers.ai/ai-agent`).

---

## Part A — Ready-to-paste Circuit AI Builder prompt

Paste this into the **Circuit AI agents** builder (`https://app.circuit.org/agents` → **Build your own** →
"describe a strategy and confirm the plan"). It sets the agent to run **paper-first**, mirroring the
Lyta Desk's 12-bot consensus discipline, then promotes only on your go-live confirm.

> **Agent config prompt (paste into Circuit "Build your own"):**
>
> ```
> You are a paper-only trading agent on Circuit.
> Paper-first mode: NO real orders, NO wallet, NO signing, NO capital. Paper trades only.
>
> Strategy (mirror the LYTA Trading Desk):
> - 12-agent consensus desk (SCOUT/FILTER/ANALYST/DEV_WATCH/CONVICTION/MOMENTUM/SCALPER/
>   CONTRARIAN/TREND/RESEARCHER/PORTFOLIO/EXECUTOR).
> - Buy only when at least 7 of 12 bots vote LONG.
> - Micro sizing: $0.20–$0.85 risk per launch, ~3% per-trade risk.
> - Paper-first: prove on simulated SOL (zero risk) before any go-live confirm.
> - Go-live only on your confirm; each agent gets its own paper wallet and trades within that wallet's fund.
>
> Paper-trading gates (Circuit "paper" mode):
> 1. Scan every launch (new tokens, the moment they appear).
> 2. Check every gate: holders, liquidity, dev wallet, snipers.
> 3. Buy only when all gates pass.
>
> Exits (checked first, every run):
> - Stop loss: sell whole position at -35% from entry
> - Take profit: sell whole position at +50% from entry
> - Rig spike, score collapse, 25% first-hour drop, time exit, contrarian
>
> Verbose logging: print every 12-bot vote and the stand-down reason when nothing qualifies.
> Risk guard: zero-burn / zero-capital account. Never execute on real money.
> ```

---

## Part B — Local paper-desk simulator (exact to the frozen `lyta-grok-desk-pumpfun` desk)

Run the local simulator on your machine. It is a **no-signing, paper-only** simulation — no real orders, no wallet, no capital. It runs the 12-bot consensus loop against simulated pump.fun markets.

```bash
# from the repo root
# Run the following commands from the repository root.

# continuous paper loop (default: verbose; one 60-second tick per loop)
python3 paper_desk_simulator.py --collateral 6

# quiet screen, same frozen rules
python3 paper_desk_simulator.py --collateral 6 --no-verbose
```

The loop is continuous, not a one-shot: it prints the frozen config and stand-down/evidence lines each tick, and prints a `[BUY]`/`[EXIT]` only when a position opens. It runs until you press Ctrl+C. It is **not** the legacy `pumpfun_desk_simulator.py` (the 100x/600-SOL adapter); do not use that one for the 7/12 Phase 2 quick start.

**What's included / respected (do not strip):**
- Buy only when ≥ 7 of 12 bots vote BUY.
- Liquidity gate: skip coins with liquidity < $50,000.
- Plenty: no coin up >100% in the past hour.
- Exits: stop-loss -35% / take-profit +50% (plus rug spike, score collapse, 25% first-hour drop, time exit, contrarian).
- Freeze-lock: `lyta-grok-desk/paper.toml` untouched; the Tightened-lock slots in `tests/test_tightened_gates.py` pass in the full suite (freeze: leave that lock, do not strip settings to go green).

> **Reconciliation note:** the frozen local desk uses 7/12 and a 0.05 SOL buy size. The Part A Circuit prompt uses $0.20–$0.85 sizing. They are both paper-only, but they are not byte-for-byte identical. Treat the frozen simulator as the local source of truth; do not describe the pair as exactly equal until the sizing is reconciled.

---

## Part C — x20 research target (read-only decision matrix)

This is the research lane: ten public X posts become a 20-row decision matrix
(`fit`/`status`/evidence). It is observation-only and paper-only — no trades,
wallets, or signing. The matrix is validated structurally before the report is generated.

```bash
# from the repo root
# Run the following commands from the repository root.

# validate: 20 rows, 10 unique sources, no duplicate ids, evidence length, fit/status domains
make research-x20

# generate the report: research/x20/REPORT.md
make research-x20-report

# optional: the x20-specific tests
python3 -m pytest tests/test_research_x20.py -q
```

The validator exits non-zero on structural problems (duplicate row ids, missing source, short evidence, invalid fit/status values), so a failing `make research-x20` is a hard stop, not a warning. `research/x20/REPORT.md` is generated from the matrix and is the artifact to read for the actual decisions.

**Adoption verdict:** `research/x20/ADR-001.md` — adopt the harness/process pattern (1), adapt 7, observe 6, reject 6, and keep all findings observation-only.

### What we learned (repo research notes)

The current research is summarized in [`LEARNINGS.md`](LEARNINGS.md) and `research/notes/`:

- **x20:** 1 adopt / 7 adapt / 6 observe / 6 reject. Adopt the process/harness, not the trading signals; see `research/x20/ADR-001.md`.
- **yuruyurau/sketch:** a 63-commit, 19-tag p5.js sketch manager whose latest change is a spinner UX patch. It is a local control-plane reference, not a trading signal; see `research/notes/yuruyurau-2026-12-05.md`.
- **agent-desktop (Vercel Labs):** a ~28.1k-star accessibility-tree computer-use CLI at `v1.0.1`; it uses stable refs + re-snapshot verification, the same pattern as Hermes `computer-use`. Engineering reference only; no paper-desk change. See `research/notes/agent-desktop-2026-12-04.md`.
- **Kaiju animation repos (2026-12-04):** a 20-entry list (19 unique; Lenis duplicated) of PixiJS/R3F/drei/Rive/Lottie/revideo/Manim/mojs/Popmotion/tween.js/auto-animate/Lenis/Animate.css/p5.js/Paper.js/Fabric.js/SVG.js/D3/PlayCanvas. General animation/3D/video reference, not a trading signal; no paper-desk change. See `research/notes/2026-12-04-kaijucode-animation-repos.md`.
- **ObsidianUI / Athrix (2026-12-06):** a React + TypeScript + Tailwind component library by @athrix_codes ("Design less. Ship Better."). The post calls it open source, but the page shows no repo/license — treat that as unverified. UI product only, no market data or order path; observe only, no paper-desk change. See `research/notes/athrix-codes-2026-12-06.md`.
- **RGK Degen / Grok Bot 12-agent claim (2026-12-06):** `@rgk_degen` claims a 12-agent, zero-touch account went $1 → $24.31 → $949.12 → $40,937.09 in 72 hours with 105 flips, 60 "no," 11 red, and 10/12 agent consent. The arithmetic is consistent with $24.31, but the day-1 label is +2,331%, not +2,431%; the 7-day companion says 1,882/2,728 = 69.0%, not 90%, and 43B volume for 7 days is below the 110B 3-day figure; the 17-account table totals 0.269 SOL, not 44.82 SOL. The post also says "12 agents sit around one Grok" — that is 12 role prompts over one model, not an independent ensemble. Observe only; no paper-desk or threshold change. See `research/notes/2026-12-06-rgk-degen-grokbot-gain.md`.
- **Frogify / Stanford GrokBot wrap (2026-12-13):** `@0xFrogify` post `2132151009371672939` wraps a real Stanford GSB 93%/600% quote (deHaan et al., ~3,300 US equity mutual-fund managers, 1990–2020, quarterly edge tweaks, park in an index fund) as a weekly crypto GrokBot paste with BTC parking and `$10K/mo`. 17.1/2.8 = 6.107×. The 6-page instruction is marketing, not a replication. Observe only; do not paste it. See `research/notes/2026-12-13-0xfrogify-stanford-grokbot.md`.
- **0xGenAi 8 jurors + Hrundel75 5-agent absorption desk (2026-12-14):** `@0xGenAi` post `2131456227590705183` reports a $60→$2,604 43x anecdote (46 trades, 31 wins/15 losses, best +$538.20, 2,041 watched/1,987 voted out, 6-of-8 votes, -11% stop, ≤20% of balance) with no ledger or fills. `@Hrundel75` post `2132666155454095361` summarizes a video-only 5-agent prompt (LAUNCH CARTOGRAPHER, SUPPLY TRACKER, DEMAND METER, ABSORPTION JUDGE, TRADE CONDUCTOR) with a permanent journal; the absorption judge removes the largest buyer to test whether pressure survives. What transfers: the 8-question review rubric, a pre-trade sell-test gate, a leave-one-out absorption veto, and an append-only decision journal. What does not: the 43x/67% anecdote as evidence, the video-only prompt as a spec, and any quorum change. Repo gaps: `HolderConcentrationBot` reads only fee/age (5,000/10 and 12/95 both vote `buy +0.30`), `RealMarketBuilder.from_pair` overwrites observed `age_minutes` 120→5 / `holders` 12→200 / `top10` 95→20 / `dev_holdings` 45→3 / `unique_wallets` 9→120 and empties `holder_addresses`/`buyer_wallets`, `dev_wallet_exit` is 64/64 false, and there is no append-only journal. Adopt the review rubric/gates/journal; reject the P&L and quorum changes. The P0 data-path fixes and P1 journal/gates are implemented (see LEARNINGS 11a); still paper-only. See `research/notes/2026-12-14-0xgenai-hrundel75-jurors-absorption.md`.
- **Lumix "leaked Grok Bot prompt" $50 → $4,481.15 (2026-12-20):** `@lumixsv` post `2134629899507740854` claims 8.5 hours, 17 trades, 16 green, 23,278 checks / 23,261 thrown out, 8 agents / 5 gates, a -12% stop / 30% trail after x2 / 60-minute time exit, and a launch carve-out that buys with a parked x18 sell. The OSTR example reconciles exactly: $124.13 × 18 − ≈$44.46 fees = net proceeds; $303.33 − $124.13 + net = $2,369.08. But only OSTR and INSTAR are itemized, "8 agents" is not defined as independent models, the x18-vs-30%-trail carve-out is ambiguous, and the 50% launch sizing is not shown (the example is 40.92% of the stated balance). Observe only; do not paste the article prompt. See `research/notes/2026-12-20-lumixsv-grokbot-prompt-claim.md`.
- **OLeksa "mom's phone" $40 → $1,186.42 gift bot (2026-12-20):** `@OLeksa_trader` post `2134778031793140024` claims 14 trades / 12 green / 2 stopped at -18%, 60% of free cash into each buy, the original $40 untouched, a $1,150 target that auto-shuts the desk, and a final $1,186.42 withdrawal. The balance snapshots are monotone and 12 + 2 = 14, but only Fireball is itemized; the 60%-of-free-cash rule conflicts with "compound everything else"; the -18% stops have no sizes; the $1,150 target vs $1,186.42 final is not reconciled; the article title's $127,340 is a different marketing claim; and `fomo.family/r/OLEKSA` is a referral promo. Observe only; no paper change. See `research/notes/2026-12-20-oleksa-trader-gift-bot-claim.md`.

**Change to repo:** new `research/x20/` lane (matrix, sources, report, validator, ADR), a new `LEARNINGS.md`, `paper_ledger.py`, and `research/notes/` with the yuruyurau/sketch, agent-desktop, Kaiju animation-list, Athrix/ObsidianUI, RGK Degen/Grok Bot, Frogify/Stanford GrokBot, 0xGenAi/Hrundel75 juror/absorption, 2026-12-20 Lumix/OLeksa viral-claim, and paper-ledger write-ups, plus the discovery links and regression tests. The 11a batch is paper-only data-path/journal work; no execution engine, quorum, or freeze-lock change was made.

---

## Part D — Platform guardrails (what the two sites actually do)

| Platform | Paper-first | Go live | Wallet/cap |
|---|---|---|---|
| **Circuit** (`app.circuit.org`) | Agents → "Farm PAPER" / paper trade; Build-your-own agents | Manual confirm | Each agent's own paper wallet |
| **TrenchersAI** (`trenchers.ai/ai-agent`) | "Paper pool", scans launches, checks holders/liquidity/dev/snipers, buys when all pass | "Proof on paper" → "Go live on purpose" (one confirm clones it to a live agent) | Each bot gets its own wallet; trades only what you fund |

> Key: even on these platforms the model is **paper → confirm → live**, never "deposit then auto-trade." That's what keeps this desk zero-burn.
