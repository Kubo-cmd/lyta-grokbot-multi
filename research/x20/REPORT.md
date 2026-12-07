# LYTA x20 research report

- **Generated:** 2026-12-05 04:54 UTC
- **Target:** `lyta-x20-2026-12-04`
- **Objective:** decide which of ten public X posts (and linked repos/tools) are worth changing LYTA's paper-only desk, and which should be rejected or monitored only.
- **Scope:** zero-burn, read-only research. No live trading, no wallet keys, no execution. Public-post claims are labeled self-reported where relevant.

## Validation

- Matrix rows: **20**; sources: **10**; status counts: adapt=7, adopt=1, observe=6, reject=6.
- Errors: **0**; warnings: **0**.

The matrix passes the structural checks: 20 unique rows, 10 sources, every row covered, and no missing required fields.

**Adoption verdict:** `ADR-001.md` — 1 adopt, 7 adapt, 6 observe, 6 reject. Adopt the harness/process pattern, not a trading signal.

## Decision summary

| Status | Count | Use |
|---|---|---|
| adopt | 1 | Inspect closely; this is the strongest candidate. |
| adapt | 7 | Borrow the structure, then test it in the paper desk. |
| observe | 6 | Keep on the watchlist; no implementation yet. |
| accept | 0 | Use as-is. |
| reject | 6 | Do not use; keep as a no-signal or red-flag example. |

**Adopt/inspect:** `trn01` mattpocock/skills.

**Adapt:** `nav01` Regime filter plus probe-and-cut; `qnt01` polymarket-kalshi-weather-bot; `trn02` Skill-harness build and verify loop; `evn01` Six classic daily rules; `moj01` 26-skill package for Fable 5.2 and Opus 5.5; `moj02` Design, package, market, build, verify; `zst01` quantleak 187-entry index.

**Observe:** `evn02` Eight-repo execution and backtest shortlist; `zst02` Featured multi-model and research-only desk cards; `akx01` StarTrail-org/PixelRAG; `oct01` Order-flow lambda event decay; `akx02` Parser loss versus pixel-native retrieval; `qnt02` Forecast ensemble plus microstructure fusion.

**Reject:** `oct02` Kelly sizing plus turnover rank; `exp01` Six-engine free setup; `ish01` learnsystem.design; `nav02` Hyperliquid hold-no-TP short; `exp02` Grok Bot builds-itself prompt; `ish02` Free-tool launch audit.

## Top candidates (fit 7-8)

| ID | Fit | Confidence | Status | Candidate | Why it matters |
|---|---|---|---|---|---|
| trn01 | 8 | high | adopt | mattpocock/skills | Adopt the skill and agent-harness pattern: package repeatable workflows, run them with the same verifier, and record evidence before marking a task done. |
| nav01 | 7 | low-medium | adapt | Regime filter plus probe-and-cut | Take the sequence: regime filter, small probe, cut losers fast, add only on confirmation. Use a small risk budget and a hard stop. Do not copy 40x cross, no-TP hold, or the reported 20% win rate as a target. |
| qnt01 | 7 | medium | adapt | polymarket-kalshi-weather-bot | Adapt the architecture: 31-member GFS ensemble plus BTC 5-minute microstructure, signal calibration, Kelly sizing, and a React dashboard; run paper-only. Do not assume pump.fun behavior from weather markets. |
| trn02 | 7 | medium | adapt | Skill-harness build and verify loop | Use the 26-skill discipline as a release checklist: design, parallel subagents with review checkpoints, git worktrees, TDD, systematic debugging, code review, and verification before completion. |
| evn02 | 7 | medium | observe | Eight-repo execution and backtest shortlist | Use the eight repos as a choice menu by job: backtest engine (backtesting.py, vectorbt), strategy framework (freqtrade, jesse), pro engine (nautilus_trader), broad exchange (hummingbot, Lean), and agent debate (TradingAg... |
| zst02 | 7 | low | observe | Featured multi-model and research-only desk cards | Borrow the structure: several models read one launch from different briefs; a fifth is asked to talk them out of the trade. Keep the order path outside the model process and enforce it with permissions, not prompt wordin... |

## Full matrix

| ID | Status | Fit | Confidence | Type | Candidate | Source | Next step |
|---|---|---|---|---|---|---|---|
| trn01 | adopt | 8 | high | repo | mattpocock/skills | trending_repos / `2128823699214422133` | Pin a commit, inspect the verification, TDD, and review skills, and copy only the applicable workflows into LYTA's internal skill set. |
| nav01 | adapt | 7 | low-medium | playbook | Regime filter plus probe-and-cut | Naiivy9 / `2128623133166817568` | Convert to paper rules: regime filter, 0.1-0.3 percent initial risk, maximum two adds, hard stop, no leverage in paper; log every fill and reject reason. |
| qnt01 | adapt | 7 | medium | repo | polymarket-kalshi-weather-bot | quantscience_ / `2128898138333155594` | Read the calibration and sizing code, run the dry-run or paper path, replace the weather data source with a clearly licensed feed before any LYTA use, and record the license if it ... |
| trn02 | adapt | 7 | medium | process | Skill-harness build and verify loop | trending_repos / `2128823699214422133` | Add a make verify-change gate to the paper-desk workflow: schema test, simulator run, and a written evidence log before any live consideration. |
| evn01 | adapt | 6 | medium | strategy-baseline | Six classic daily rules | evanmori / `2128897506385760546` | Run the six rules on the same paper universe with identical fees and slippage; report win rate, maximum drawdown, and turnover. Do not compare to the post's claims. |
| moj01 | adapt | 6 | medium | skill-package | 26-skill package for Fable 5.2 and Opus 5.5 | mojunel / `2128601650042450011` | Read each candidate skill, copy the applicable text into LYTA's internal skills, and record the source URL and date. |
| moj02 | adapt | 6 | medium | process | Design, package, market, build, verify | mojunel / `2128601650042450011` | Map the five stages to the repository's PR and test workflow; add a hard no-evidence-no-done checklist. |
| zst01 | adapt | 6 | medium | catalog-index | quantleak 187-entry index | zostaff / `2128556047543509352` | Save a dated manifest (repo, license, stars, last commit) and re-check quarterly; treat the index as discovery only and verify any candidate before adopting it. |
| evn02 | observe | 7 | medium | repo-shortlist | Eight-repo execution and backtest shortlist | evanmori / `2128897506385760546` | Create a one-page fit card for each: data feed, order abstraction, paper mode, dependency weight, license, last commit, and known live risk. |
| zst02 | observe | 7 | low | architecture-reference | Featured multi-model and research-only desk cards | zostaff / `2128556047543509352` | If reused, run the multi-model dissent as a paper-only prompt harness with tool allowlists and no wallet or signing capability. |
| akx01 | observe | 6 | medium-high | repo | StarTrail-org/PixelRAG | akshay_pachaar / `2128835706965651752` | Run a small retrieval eval on 20 real pages with tables and charts; compare against a text-only baseline; measure cost per page. |
| oct01 | observe | 6 | low | signal-hypothesis | Order-flow lambda event decay | 8no0x8 / `2128934866381152750` | If testing, build a synthetic replay with signed order flow, explicit fees and slippage, and a pre-registered decay half-life; require out-of-sample PnL. |
| akx02 | observe | 5 | medium | research-note | Parser loss versus pixel-native retrieval | akshay_pachaar / `2128835706965651752` | Record the claim and run the retrieval eval; do not add PixelRAG output to the trading signal path without a separate evidence-quality gate. |
| qnt02 | observe | 5 | low | signal-hypothesis | Forecast ensemble plus microstructure fusion | quantscience_ / `2128898138333155594` | Write a pre-registered fusion experiment with data windows, disagreement threshold, fees and slippage, and a holdout period; do not trade while tuning. |
| oct02 | reject | 4 | low | risk-model | Kelly sizing plus turnover rank | 8no0x8 / `2128934866381152750` | Replace with fractional Kelly at or below 0.25 plus a hard maximum notional and a fee/slippage stress test; paper-only. |
| exp01 | reject | 2 | low | playbook | Six-engine free setup | explosss1ve / `2128933477907103992` | Do not run. If an author publishes a repo, audit dependencies, network calls, signing keys, and risk defaults; require a 14-day paper run before any live consideration. |
| ish01 | reject | 2 | low | product | learnsystem.design | ishanxtwt / `2128829280155259246` | No adoption. If a team member is interested, treat it as a learning lead and verify the curriculum independently. |
| nav02 | reject | 2 | low | case-study | Hyperliquid hold-no-TP short | Naiivy9 / `2128623133166817568` | No code changes. Add a liquidation-price calculator and a max-leverage check to the paper desk risk report. |
| exp02 | reject | 1 | high | prompt-risk | Grok Bot builds-itself prompt | explosss1ve / `2128933477907103992` | Add a prompt-review checklist to LYTA's agent template: explicit non-goals, tool allowlist, dry-run mode, human approval before any side effect, and a rollback plan. |
| ish02 | reject | 1 | high | signal-quality-check | Free-tool launch audit | ishanxtwt / `2128829280155259246` | Log as a no-signal source; revisit only if the author publishes independent benchmarks or code. |

## Evidence ledger

### `trn01` — mattpocock/skills

- **Status / fit / confidence:** `adopt` / 8 / high
- **Source:** trending_repos — https://x.com/trending_repos/status/2128823699214422133
- **Problem:** LYTA needs reusable agent skills for build, review, and verification, not just a prompt.
- **LYTA take:** Adopt the skill and agent-harness pattern: package repeatable workflows, run them with the same verifier, and record evidence before marking a task done.
- **Evidence:** Post: 743 stars in the last 24 hours; total 338,943 at 12:08 UTC. GitHub API checked 2026-12-04 23:12 UTC: 339,493 stars, 28,677 forks, MIT, Shell, updated 2026-12-04. Description: 'Skills for Real Engineers. Straight from my .agents directory.'
- **Risk:** Shell skill repo, not trading logic; skill contents can drift; no warranty. Verify each skill's scope and pin a commit.
- **Next step:** Pin a commit, inspect the verification, TDD, and review skills, and copy only the applicable workflows into LYTA's internal skill set.

### `nav01` — Regime filter plus probe-and-cut

- **Status / fit / confidence:** `adapt` / 7 / low-medium
- **Source:** Naiivy9 — https://x.com/Naiivy9/status/2128623133166817568
- **Problem:** LYTA needs an entry filter and a way to keep first losses small while letting one trend run.
- **LYTA take:** Take the sequence: regime filter, small probe, cut losers fast, add only on confirmation. Use a small risk budget and a hard stop. Do not copy 40x cross, no-TP hold, or the reported 20% win rate as a target.
- **Evidence:** Post: 1,112 of 1,296 BTC entries short; 137 small losses / 34 wins in October (-$17,866); later 20% win rate and +$220,805; 14.31 BTC short from $69,959 to $54,125, +$226,648 unrealized; 40x cross, liquidation at $68,474. Public wallet link included.
- **Risk:** Self-reported and unaudited; 40x cross and liquidation at $68,474 are tail risks; no-TP hold can reverse; not replicable at LYTA's micro size.
- **Next step:** Convert to paper rules: regime filter, 0.1-0.3 percent initial risk, maximum two adds, hard stop, no leverage in paper; log every fill and reject reason.

### `qnt01` — polymarket-kalshi-weather-bot

- **Status / fit / confidence:** `adapt` / 7 / medium
- **Source:** quantscience_ — https://x.com/quantscience_/status/2128898138333155594
- **Problem:** LYTA wants a paper-safe pattern for forecasts, calibration, sizing, and a dashboard, not just spot price signals.
- **LYTA take:** Adapt the architecture: 31-member GFS ensemble plus BTC 5-minute microstructure, signal calibration, Kelly sizing, and a React dashboard; run paper-only. Do not assume pump.fun behavior from weather markets.
- **Evidence:** Repo and post: multi-platform prediction-market bot, KXHIGH weather plus Polymarket, 31-member GFS ensemble, BTC 5-minute microstructure, Kelly sizing, calibration, React dashboard, highest profits $1.8k. GitHub checked 2026-12-04: 857 stars, 210 forks, Python, created 2026-02-10; license not shown on the repo page. README says 100% free to run, fractional Kelly 15%, and includes paper-trading mode.
- **Risk:** No license metadata; prediction-market rules and fees differ; $1.8k is a high-water claim, not a return record; 31-member ensemble data may not be freely available.
- **Next step:** Read the calibration and sizing code, run the dry-run or paper path, replace the weather data source with a clearly licensed feed before any LYTA use, and record the license if it is not present.

### `trn02` — Skill-harness build and verify loop

- **Status / fit / confidence:** `adapt` / 7 / medium
- **Source:** trending_repos — https://x.com/trending_repos/status/2128823699214422133
- **Problem:** LYTA's paper experiments need a repeatable build, test, and verify loop, especially when changing gates or prompts.
- **LYTA take:** Use the 26-skill discipline as a release checklist: design, parallel subagents with review checkpoints, git worktrees, TDD, systematic debugging, code review, and verification before completion.
- **Evidence:** Mojunel's post lists the 26-skill set: frontend/motion, docs/content, marketing, dev/tools, and testing/verification (Webapp Testing, Systematic Debugging, TDD, Requesting Code Review, Verification Before Completion). mattpocock/skills is the public repo.
- **Risk:** Process overhead can slow micro-experiments; skills may be model- or tool-specific; no guarantee of better trading outcomes.
- **Next step:** Add a make verify-change gate to the paper-desk workflow: schema test, simulator run, and a written evidence log before any live consideration.

### `evn01` — Six classic daily rules

- **Status / fit / confidence:** `adapt` / 6 / medium
- **Source:** evanmori — https://x.com/evanmori/status/2128897506385760546
- **Problem:** LYTA needs simple, auditable baselines before trying complex features.
- **LYTA take:** Use the six rules as a paper-only baseline: SMA 20/50 crossover, RSI 35/60 reversion, RSI dip 1 percent below close, trend pullback 1 percent, breakout 20-day high / 10-day low, and a 5 percent stop. Test daily, not hourly, to limit overfitting.
- **Evidence:** Post: six bots, each one classic rule, tested on 25 years of daily data; lists SMA, RSI reversion, RSI dip, trend pullback, breakout, and a 5 percent stop.
- **Risk:** Daily rules may not fit 1-second or 1-minute pump.fun data; 25-year daily data can hide regime changes; no live results or fee model are provided.
- **Next step:** Run the six rules on the same paper universe with identical fees and slippage; report win rate, maximum drawdown, and turnover. Do not compare to the post's claims.

### `moj01` — 26-skill package for Fable 5.2 and Opus 5.5

- **Status / fit / confidence:** `adapt` / 6 / medium
- **Source:** mojunel — https://x.com/mojunel/status/2128601650042450011
- **Problem:** LYTA's agents need reusable workflows for design, documents, marketing, dev tools, and verification.
- **LYTA take:** Extract the verification and engineering skills: Webapp Testing, Systematic Debugging, TDD, Requesting Code Review, and Verification Before Completion. Use the rest only if the task touches design, docs, or marketing.
- **Evidence:** Post lists 26 skills in five groups; five are testing/verification; links point to the individual skills.
- **Risk:** Skill contents and pricing or licensing may change; some are model-specific; a long list can create unnecessary work.
- **Next step:** Read each candidate skill, copy the applicable text into LYTA's internal skills, and record the source URL and date.

### `moj02` — Design, package, market, build, verify

- **Status / fit / confidence:** `adapt` / 6 / medium
- **Source:** mojunel — https://x.com/mojunel/status/2128601650042450011
- **Problem:** LYTA needs a release checklist for changing the paper desk, not just code changes.
- **LYTA take:** Use the five-stage process as a change gate: define the change, package a repeatable spec, describe it only with evidence, build it, and verify with tests and a real simulator run.
- **Evidence:** Post's five-stage framing; its final skill is 'Verification Before Completion: confirm the evidence before marking a task done.'
- **Risk:** Process can become bureaucratic; the marketing stage is irrelevant to a private paper experiment; do not publish before verification.
- **Next step:** Map the five stages to the repository's PR and test workflow; add a hard no-evidence-no-done checklist.

### `zst01` — quantleak 187-entry index

- **Status / fit / confidence:** `adapt` / 6 / medium
- **Source:** zostaff — https://x.com/zostaff/status/2128556047543509352
- **Problem:** LYTA needs a trustworthy shortlist of free trading engines, bots, and backtests without manually browsing GitHub.
- **LYTA take:** Use only as a discovery and metadata index; treat every repo independently. Do not infer safety, performance, or fit from catalog rank.
- **Evidence:** Public page title: 'Every free open-source trading system on the internet (187)'. Selected cards include Engine, Live bot, Backtest, Research, Prediction and On-chain categories. The post says 'top 100'; the index is broader and self-curated. Cards show stars, language, license, and recency. Checked 2026-12-04.
- **Risk:** Staleness and self-curation; links and licenses may drift; no performance or safety guarantee.
- **Next step:** Save a dated manifest (repo, license, stars, last commit) and re-check quarterly; treat the index as discovery only and verify any candidate before adopting it.

### `evn02` — Eight-repo execution and backtest shortlist

- **Status / fit / confidence:** `observe` / 7 / medium
- **Source:** evanmori — https://x.com/evanmori/status/2128897506385760546
- **Problem:** LYTA needs a shortlist of engines and bots to test, not a random pile of repositories.
- **LYTA take:** Use the eight repos as a choice menu by job: backtest engine (backtesting.py, vectorbt), strategy framework (freqtrade, jesse), pro engine (nautilus_trader), broad exchange (hummingbot, Lean), and agent debate (TradingAgents). Keep the zero-burn boundary explicit.
- **Evidence:** Post lists eight repos: freqtrade, hummingbot, jesse, nautilus_trader, backtesting.py, vectorbt, Lean, and TradingAgents; it says paper trade first and that good backtests do not guarantee live results. GitHub metadata checked 2026-12-04.
- **Risk:** Heavy dependencies, model changes, and different asset classes; some are not paper-first; license and maintenance must be checked per repo.
- **Next step:** Create a one-page fit card for each: data feed, order abstraction, paper mode, dependency weight, license, last commit, and known live risk.

### `zst02` — Featured multi-model and research-only desk cards

- **Status / fit / confidence:** `observe` / 7 / low
- **Source:** zostaff — https://x.com/zostaff/status/2128556047543509352
- **Problem:** LYTA wants a multi-model research layer with an adversarial dissenter and a hard no-order-path guard.
- **LYTA take:** Borrow the structure: several models read one launch from different briefs; a fifth is asked to talk them out of the trade. Keep the order path outside the model process and enforce it with permissions, not prompt wording.
- **Evidence:** Catalog card: four models read one launch from different briefs; a fifth model is asked to talk them out of the trade; 3 stars, 3 months old, MIT. The catalog also surfaces grok-agents (research-only, no order path, no trading key, sourced note) and vice-grok-desk (paper desk, no runtime deps).
- **Risk:** Low-star, small repos may be abandoned; model-only research can be fooled by bad data; 'no order path' must be enforced by tool permissions.
- **Next step:** If reused, run the multi-model dissent as a paper-only prompt harness with tool allowlists and no wallet or signing capability.

### `akx01` — StarTrail-org/PixelRAG

- **Status / fit / confidence:** `observe` / 6 / medium-high
- **Source:** akshay_pachaar — https://x.com/akshay_pachaar/status/2128835706965651752
- **Problem:** LYTA's research agent needs to read live pages and PDFs without losing tables, charts, and layout.
- **LYTA take:** Evaluate as a research-retrieval tool: render to image tiles, embed with a vision model, index with FAISS, and expose search. Use it for evidence gathering, not market data.
- **Evidence:** Post: pixel-native retrieval, screenshots instead of HTML parsing, 30M+ screenshots, beats text RAG by 18.1% on text-only QA, Apache-2.0, Claude Code plugin. GitHub: 11,387 stars, 1,033 forks, Python, updated 2026-12-04.
- **Risk:** Heavy vision and embedding infrastructure; benchmark is self-reported; not a trading signal; cost and latency may be high.
- **Next step:** Run a small retrieval eval on 20 real pages with tables and charts; compare against a text-only baseline; measure cost per page.

### `oct01` — Order-flow lambda event decay

- **Status / fit / confidence:** `observe` / 6 / low
- **Source:** 8no0x8 — https://x.com/8no0x8/status/2128934866381152750
- **Problem:** LYTA's pump.fun path needs a way to weight recent aggressive flow rather than a fixed snapshot.
- **LYTA take:** Use the formula as a research prompt: lambda(t)=mu+sum alpha*exp(-beta*(t-ti)). Test a flow-decay feature on paper data with a fixed lookback and fee-aware hold time. Do not claim a trading edge from one post.
- **Evidence:** Post: 174 trades/hour, average hold 3.7 min, 51 wins / 6 losses, +$6,621; calm +0.8% flow scores 0.43 vs bursty 0.77; lambda(t)=mu+sum alpha*exp(-beta*(t-ti)).
- **Risk:** No implementation or dataset; 174 trades/hour implies high fee and slippage sensitivity; small sample; possible selection bias in the four example trades.
- **Next step:** If testing, build a synthetic replay with signed order flow, explicit fees and slippage, and a pre-registered decay half-life; require out-of-sample PnL.

### `akx02` — Parser loss versus pixel-native retrieval

- **Status / fit / confidence:** `observe` / 5 / medium
- **Source:** akshay_pachaar — https://x.com/akshay_pachaar/status/2128835706965651752
- **Problem:** LYTA's research workflow should not treat scraped text as lossless.
- **LYTA take:** Use the parser-loss argument to justify preserving layout and tables in evidence notes; reject it as a trading input. Do not let retrieval quality stand in for market data accuracy.
- **Evidence:** Post: a single HTML-to-text parser can drop 40%+ of a page; tables and charts are flattened; a parser swap can move accuracy about 10 points; PixelRAG reports an 18.1% gain on text-only QA; Apache-2.0.
- **Risk:** Benchmark setup, corpus, and model version matter; 18.1% may not transfer; vision cost; no market relevance.
- **Next step:** Record the claim and run the retrieval eval; do not add PixelRAG output to the trading signal path without a separate evidence-quality gate.

### `qnt02` — Forecast ensemble plus microstructure fusion

- **Status / fit / confidence:** `observe` / 5 / low
- **Source:** quantscience_ — https://x.com/quantscience_/status/2128898138333155594
- **Problem:** LYTA may benefit from combining a slow consensus forecast with fast microstructure rather than using either alone.
- **LYTA take:** Test a two-layer signal: slow ensemble bias plus a fast flow and volatility overlay, gated on agreement. Use paper data and report calibration (Brier or log loss) separately from PnL.
- **Evidence:** Repo description: 31-member GFS ensemble forecasts plus BTC 5-minute microstructure signals; signal calibration and Kelly sizing; highest profits $1.8k.
- **Risk:** Ensemble data and market rules are domain-specific; calibration can drift; fusion can overfit if tuned on one regime.
- **Next step:** Write a pre-registered fusion experiment with data windows, disagreement threshold, fees and slippage, and a holdout period; do not trade while tuning.

### `oct02` — Kelly sizing plus turnover rank

- **Status / fit / confidence:** `reject` / 4 / low
- **Source:** 8no0x8 — https://x.com/8no0x8/status/2128934866381152750
- **Problem:** LYTA needs a size and rank rule that favors capital turnover and cuts size when volatility spikes.
- **LYTA take:** Borrow the concepts only: f*=(p*b-q)/b, rank=f*sqrt(S)/tau, and sigma2_t=omega+alpha*epsilon2_t-1+beta*sigma2_t-1. Treat f* as a cap, not a target; include fees and funding; cap rank turnover.
- **Evidence:** Post: f*=(p*b-q)/b; rank=f*sqrt(S)/tau; sigma2_t=omega+alpha*epsilon2_t-1+beta*sigma2_t-1; an exit rule when edge dies under fees; a 34x wallet turnover in a day is claimed.
- **Risk:** Kelly on unverified p and b is explosive; 34x/day turnover implies extreme fee and funding exposure; no risk cap; a bad volatility estimate can size into a loss.
- **Next step:** Replace with fractional Kelly at or below 0.25 plus a hard maximum notional and a fee/slippage stress test; paper-only.

### `exp01` — Six-engine free setup

- **Status / fit / confidence:** `reject` / 2 / low
- **Source:** explosss1ve — https://x.com/explosss1ve/status/2128933477907103992
- **Problem:** LYTA is tempted by free, eleven-file, copy-paste automation.
- **LYTA take:** Use only as a component checklist: separate engines for research, risk, execution, monitoring, logging, and review, plus exit rules and a copy-paste config. Do not deploy 11 files from an unverified 'gold' post.
- **Evidence:** Post: 6 trading engines, 11 files, every line of code, exit rules, copy-paste config; 'people pay $5,000 in private alpha groups, I'm giving you the whole thing for free'; says paste into Grok Bot and it builds itself.
- **Risk:** Unverified code, possible malware or backdoor, license issues, hidden fees or subscription, and a 'gold' framing; free does not mean safe.
- **Next step:** Do not run. If an author publishes a repo, audit dependencies, network calls, signing keys, and risk defaults; require a 14-day paper run before any live consideration.

### `ish01` — learnsystem.design

- **Status / fit / confidence:** `reject` / 2 / low
- **Source:** ishanxtwt — https://x.com/ishanxtwt/status/2128829280155259246
- **Problem:** LYTA's team may need a system-design learning resource for model and agent architecture.
- **LYTA take:** Use only as a learning or reference product; no evidence it improves LYTA's trading or agent research. Do not treat a free launch as a technical signal.
- **Evidence:** Post: 'Introducing learnsystem.design. Free forever' by an AI/tech creator; no product details, pricing, or independent review in the post.
- **Risk:** Marketing launch; no evidence of quality, accuracy, or relevance; free-forever terms unknown.
- **Next step:** No adoption. If a team member is interested, treat it as a learning lead and verify the curriculum independently.

### `nav02` — Hyperliquid hold-no-TP short

- **Status / fit / confidence:** `reject` / 2 / low
- **Source:** Naiivy9 — https://x.com/Naiivy9/status/2128623133166817568
- **Problem:** Understanding what a large directional bet can look like and where it breaks.
- **LYTA take:** Use only as a tail-risk case study. Do not adopt the no-take-profit hold; map the liquidation price and cross-maintenance margin to LYTA's worst-case loss.
- **Evidence:** Post: 14.31 BTC short from $69,959; BTC at $54,125; +$226,648 unrealized; 40x cross; liquidation at $68,474; 20% win rate.
- **Risk:** 40x cross, liquidation at $68,474, no take-profit; a short squeeze or funding shock can wipe the account. Not a strategy to scale.
- **Next step:** No code changes. Add a liquidation-price calculator and a max-leverage check to the paper desk risk report.

### `exp02` — Grok Bot builds-itself prompt

- **Status / fit / confidence:** `reject` / 1 / high
- **Source:** explosss1ve — https://x.com/explosss1ve/status/2128933477907103992
- **Problem:** LYTA must avoid prompts that let an agent build and trade with minimal review.
- **LYTA take:** Treat 'paste and it builds itself' as a red flag. Any builder prompt needs a human-specified scope, allowed tools and commands, no wallet or signing, no network downloads, and a separate verifier.
- **Evidence:** Post explicitly says paste the 11-file setup into Grok Bot and it builds itself; no sandbox or approval details are given.
- **Risk:** Uncontrolled code execution, supply-chain risk, credential access, and unmanaged trade exposure; exactly the opposite of zero-burn.
- **Next step:** Add a prompt-review checklist to LYTA's agent template: explicit non-goals, tool allowlist, dry-run mode, human approval before any side effect, and a rollback plan.

### `ish02` — Free-tool launch audit

- **Status / fit / confidence:** `reject` / 1 / high
- **Source:** ishanxtwt — https://x.com/ishanxtwt/status/2128829280155259246
- **Problem:** LYTA needs a filter for 'free forever' launches that are actually distribution funnels.
- **LYTA take:** Apply a checklist: who benefits, what is the data or model, what is the license, what is the failure mode, and what would make it worse for the user. Reject if the post is only a launch.
- **Evidence:** Post is a short launch message with a video; no technical details, metrics, or independent evidence.
- **Risk:** No evidence of product quality; possible vendor or attention incentive; free terms may change.
- **Next step:** Log as a no-signal source; revisit only if the author publishes independent benchmarks or code.

## Source ledger

| Post ID | Handle | Published (UTC) | Title | Notes |
|---|---|---|---|---|
| 2128556047543509352 | zostaff | 2026-12-03T18:24:43Z | Top 100 free open-source quant & trading repos on GitHub (by stars) | Catalog is a discovery index, not a trading system. Post count (100/194) differs from the page title (187); use the page and verify each repo independently. Featured cards include multi-model trading desk and grok-agents. |
| 2128623133166817568 | Naiivy9 | 2026-12-03T22:51:17Z | Opus 5.5 Hyperliquid system: regime, probe, order flow | Self-reported public wallet; no audited ledger. 40x cross and no-TP hold are tail-risk features, not a template. |
| 2128934866381152750 | 8no0x8 | 2026-12-04T19:30:00Z | Order-flow and Kelly math for a 5.1-minute hold | Formulas are standard; the performance and 34x claims are unverified. No code or dataset is linked in the post. |
| 2128823699214422133 | trending_repos | 2026-12-04T12:08:16Z | Trending repository of the day: skills by mattpocockuk | Live repo metadata; strong operational/tooling relevance, no trading content. |
| 2128897506385760546 | evanmori | 2026-12-04T17:01:33Z | Six classic trading rules and eight repos to test them with | The post is sometimes summarized as 'nine repos', but the visible list has eight. Repo metadata checked 2026-12-04. Suitability is a judgment call; no independent backtest results are provided. |
| 2128601650042450011 | mojunel | 2026-12-03T21:25:55Z | 26 skills for Fable 5.2 and Opus 5.5 | Curated list; no repo or license visible in the post. Use as a checklist, not a validated benchmark. |
| 2128898138333155594 | quantscience_ | 2026-12-04T17:04:03Z | Prediction-market bot: GFS ensemble + BTC microstructure, Kelly sizing | No independent P&L; high-water claim. Prediction-market rules and data licensing differ from LYTA's desk. No license metadata was shown on the repo page, so treat reuse as legally unverified until confirmed. |
| 2128829280155259246 | ishanxtwt | 2026-12-04T12:30:26Z | Introducing learnsystem.design. Free forever | Promotional launch; treat as no-signal unless independent benchmarks or code appear. |
| 2128835706965651752 | akshay_pachaar | 2026-12-04T12:55:59Z | PixelRAG: one parser drops 40%+ of a page; pixel-native retrieval | Author's benchmark; independent replication not checked. Retrieval quality is not market data. |
| 2128933477907103992 | explosss1ve | 2026-12-04T19:24:29Z | Free 6-engine setup: paste into Grok Bot and it builds itself | Marketing framing with no audit. Unverified code execution is a supply-chain and risk-control red flag. |

## What would change the decision

- A repo license appears for the prediction-market bot, or the repo shows an active maintainer and a paper-mode path.
- The order-flow post links code or a dataset; until then, the formulas are research prompts, not a signal.
- A public ledger or audited P&L appears for the Hyperliquid or 8no0x8 examples; self-reported numbers alone do not change the risk classification.
- The quant-leak page is re-checked and its count/license metadata is stable; the index remains discovery-only.
- A repository audit finds a paper path, explicit non-goals, and no wallet/signing capability before any candidate moves from observe/adapt to adopt.

## Guardrails

- This report is observation-only and paper-only. It does not authorize an order, a wallet connection, or a signing key.
- Self-reported P&L, screenshots, and 'free' framing are evidence claims, not verified performance.
- Verify licenses, maintenance, dependencies, network calls, and paper-mode behavior before adopting a component.
- Any go-live move requires explicit approval and a separate risk review.

## Verification

```bash
make research-x20
make research-x20-report
python3 -m pytest tests/test_research_x20.py -q
```
