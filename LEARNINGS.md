# LEARNINGS — what the recent research changed

**Status:** local update, observation only. No trades, no wallets, no signing. Repo update: #11 confirmed-tx ledger + #10 proof gates (committed 9d3214d); 4-lane runner (`run_paper.py` + `lanes/*/lane.json`) and `papercore/` added in 0e9262a, status note in 249789f; both pushed to `origin/phase2-paper`. 21 new tests (8 bonding-curve incl. pump.fun owner check, 8 analyst-score, 5 honest-feed) and venue-floor stand-down coverage added 2026-12-25. Current suite: `make tests` → 564 passed (546 + 18).
**Updated:** 2026-12-25
**Scope:** x20 research lane (20 rows / 10 sources) + the yuruyurau/sketch post + the agent-desktop external tool note + the Kaiju animation-repos list + the Athrix / ObsidianUI note + the @rgk_degen 12-agent post, its 7-day companion, and the 17-account 7-day loop + the @0xFrogify Stanford/GrokBot wrap + the @0xGenAi 8-juror and @Hrundel75 5-agent absorption pair.

## TL;DR

- The x20 lane produced **1 adopt, 7 adapt, 6 observe, 6 reject**. The single adopt is a process/harness pattern: package repeatable workflows, run them with the same verifier, and record evidence before marking a task done. None of the ten sources provides an audited P&L ledger, executable LYTA code, or a reproducible trading edge.
- The yuruyurau/sketch post is about a **p5.js sketch manager/CLI**, not a trading product. HEAD `de0221f` is a small UX patch (spinners and progress strings) after 20 commits / +1,588/-397 since `v0.1.14`, and 37 commits / +4,165/-2,501 since `v0.1.10`. Its transferable lesson is a clean local control plane, not a trading signal.
- The agent-desktop post is a Vercel Labs accessibility-tree computer-use CLI (`v1.0.1`, ~28.1k stars). It uses stable refs and re-snapshot verification — the same pattern as Hermes `computer-use` — and is an engineering reference only. No paper-desk change.
- The Kaiju post is a 20-entry list (19 unique repositories; `darkroomengineering/lenis` duplicated) of animation, 3D, video, and data-visualization libraries for AI coding agents. It is a general frontend/visualization reference, not a trading signal; no paper-desk change.
- The Athrix post is a one-line hype post about **ObsidianUI**, a React + TypeScript + Tailwind component library built by Atharva (@athrix_codes, 16). The "how is this even opensource?!" framing is unverified — the page shows no repo URL or license. It is a UI/component product with no market data or order path: observe only, no repo change.
- The @rgk_degen post is a self-reported 12-agent, zero-touch gain story: $1 → $24.31 → $949.12 → $40,937.09 in 72 hours, 105 flips, 60 "no," 11 red, 10/12 consent. The dollar levels are arithmetically consistent (day 1 is +2,331%, not the +2,431% label), but the companions fail internal checks: the 7-day post says 1,882/2,728 = 69.0%, not 90%, and 43B volume for 7 days is below the 110B 3-day figure; the 17-account table totals 0.269 SOL, not 44.82 SOL. "12 agents sit around one Grok" is one model with 12 role prompts, not an independent ensemble, and no ledger is public. The controlled Nof1 Alpha Arena result (Grok ~58% down on $10,000 over 14 days) is the counterweight. Observe only; no paper-desk or threshold change.
- The @0xFrogify post wraps a real Stanford GSB 93%/600% quote (deHaan/Noh/Lee/Liu; ~3,300 US equity mutual-fund managers, 1990–2020, quarterly edge tweaks, 10 buckets, park in an index fund) as a weekly crypto GrokBot paste with BTC parking and `$10K/mo`. 17.1/2.8 = 6.107×. The six-page instruction is not a replication. Observe only; no paper-desk change.
- The @0xGenAi post (43x / $2,604 / 46 trades / 31 wins / 15 losses / +$538.20) is a self-reported anecdote with no ledger, fills, slippage, or balance path; 31/46 is **67.39%**, and the -11% stop on a 20% position implies a 2.2%-of-balance stop, but the -$41.80 GRUBBLE example implies a ~$1,900 balance at 03:52 that the post never states. The @Hrundel75 post is a video-only summary of a 5-agent desk (LAUNCH CARTOGRAPHER, SUPPLY TRACKER, DEMAND METER, ABSORPTION JUDGE, TRADE CONDUCTOR) with a permanent journal, not a text spec. The 8-juror list maps onto `consensus_aggregator.py`'s 8 bots; the Hrundel roles map onto `SCOUT`/`ANALYST`/`EXIT RISK`/`CONVICTION`/`EXECUTOR`/`OBSERVER`. The ideas are good, but the data path is broken: `HolderConcentrationBot` reads only `fee`/`age_minutes` (5,000/10 and 12/95 both vote `buy +0.30`), and `RealMarketBuilder.from_pair` overwrites observed `age_minutes` 120→5, `holders` 12→200, `top10` 95→20, `dev_holdings` 45→3, `unique_wallets` 9→120, and empties `holder_addresses`/`buyer_wallets`; `dev_wallet_exit` is 64/64 false in the guardian results. Adopt the review rubric, sell-test gate, leave-one-out absorption veto, and journal; reject the 43x/67% as evidence and any quorum change. New note + index + LEARNINGS + GET_STARTED + `tests/test_juror_absorption_note_discoverability.py`; the 11a code batch is implemented and the full suite is 289 passed.
- Net effect on LYTA: keep the paper desk frozen and zero-burn. Adopt process habits (verify, evidence, spec reconciliation); do not change the 7/12 or 0.05 SOL paper rules from these posts.

## 1. x20 research lane

Ten public posts became a 20-row decision matrix. The validator enforces 20 rows, 10 unique sources, no duplicate ids, evidence length, and the fit/status domains. The report is generated from the matrix; `validator.py` is the structural gate.

| Bucket | Rows | What it means |
|---|---:|---|
| Adopt | 1 | `trn01` — `mattpocock/skills`: repeatable workflows, same verifier, evidence before done. |
| Adapt | 7 | Regime filter, quant/PolyMarket architecture, skill harness, daily rules, design/package/build/verify, quantleak index. |
| Observe | 6 | Shortlists, multi-model cards, StarTrail/PixelRAG, order-flow decay, parser-loss, forecast ensemble. |
| Reject | 6 | Kelly/turnover rank, six-engine free setup, learnsystem design, Hyperliquid hold-no-TP, Grok builds-itself, free-tool audit. |

**ADR-001** (`research/x20/ADR-001.md`) preserves the decision: adopt the process/harness pattern; do not adopt trading signals. The counts are **1 adopt / 7 adapt / 6 observe / 6 reject**.

**Frozen invariant:** 20 matrix rows / 10 unique sources. `research/x20/REPORT.md` is the artifact to read for the actual decisions. This update does not change that target or its validation results.

## 2. yuruyurau/sketch

**What it is:** a MIT-licensed CLI for managing and editing p5.js sketches — pick a sketch, open an editor/server, preview, record, build, or export a contact sheet. It is not a trading or market-data product. Modes: `today`, `fuzzy`, `exact`, `file`, `add`, `record`, `build`, `sheet`, `config`.

**How much changed** (single author `yuruyurau`; 63 commits, 19 tags, 50 tracked files, 230-line EN/JA READMEs):

| Range | Commits | Files | +/- |
|---|---:|---:|---:|
| `v0.1.14..v0.1.18` | 20 | 26 | +1,588 / -397 |
| `v0.1.10..v0.1.14` | 17 | 23 | +2,901 / -2,428 |
| `v0.1.10..v0.1.18` (combined) | 37 | 34 unique | +4,165 / -2,501 |

The latest commit is `de0221f` — "feat: add spinners to record and sheet modes" (`2026-12-05 00:19:30 +0900` = 16:19:30 UTC on 2026-12-04). It is small: 7 files, +134/-31. It adds `internal/util/spinner.go` (mutex-protected message, `-`/`\`/`|`/`/` frames, `sync.Once` stop) and wires it into record startup, canvas wait, frame advancement, frame progress, finalization, and sheet progress/montage waits. It also tightens progress strings across the Default/English/Japanese maps.

**Recent trend:** package split (`main` → `internal/*`), multi-select, back/quit navigation, fzf menu styling, i18n, and the latest spinner UX pass. The core workflow is the same; the change is depth, reliability, and polish.

**LYTA verdict:** reject for trading-desk changes; observe as an engineering/UX reference only. No market data, no order path, no execution, no evidence of a trading edge. The transferable pattern is a small local control plane: one binary, explicit `config.json`, fast `fzf` selection, multi-select, clear lifecycle keys (back/quit/Ctrl+Q), localized errors, and spinners for long operations. That is useful for internal tooling or demo capture; it is not a pump.fun or Circuit signal.

## 3. agent-desktop (Vercel Labs, 2026-12-04 post)

**What it is:** a Rust CLI + C library for computer use on macOS, Windows, and Linux. It reads the OS accessibility tree, returns a snapshot with a ref for every actionable element, and has the agent click/type on a ref and re-snapshot to verify. No pixel matching; the model loop stays outside the tool. Tag `v1.0.1`, ~28.1k stars / ~2.1k forks at inspection.

**What the post claims:** screenshot clicking is unreliable; agent-desktop numbers actionable elements and verifies by re-reading the UI; it runs in the background, supports multiple agents with separate cursors, and drops into Claude Code/Codex. The multi-agent/cursor claim is not benchmarked in the README; treat it as the post's claim.

**LYTA verdict:** observe; adapt only for internal agent tooling. No paper-desk change. No trading data, order path, or execution. The transferable pattern is already implemented by Hermes `computer-use` (cua-driver): snapshot → ref → act → re-snapshot verify → escalate only on a returned signal. The useful lesson is confirmation discipline, not a new trading signal. Keep the 7/12 and 0.05 SOL rules frozen. If a desktop-agent interface is ever in scope, add a separate lane with a pinned tag, a local mock-app probe, and a privacy check; do not add a model-in-the-loop helper to the trading path.

## 4. Kaiju animation repos (2026-12-04 post)

**What it is:** [@kaijucode](https://x.com/kaijucode) posted a "most CRACKED open-source animation repos for AI CODING agents, part 2" list on 2026-12-04 (status `2128890937497485341`, 16:35:27Z). The post gives 20 numbered entries; resolving the `t.co` links yields 19 unique repositories because `darkroomengineering/lenis` appears at 12 and 20. It gives no descriptions, licenses, commit dates, or benchmarks, so the table in `research/notes/2026-12-04-kaijucode-animation-repos.md` is a general classification, not a per-repo audit.

| # | Repository | General use |
|---:|---|---|
| 1 | pixijs/pixijs | fast 2D WebGL/WebGPU rendering |
| 2 | pmndrs/react-three-fiber | React renderer for three.js |
| 3 | pmndrs/drei | helper components for R3F |
| 4 | rive-app/rive-wasm | interactive animation runtime (WASM) |
| 5 | LottieFiles/dotlottie-web | Lottie animation playback |
| 6 | midrender/revideo | video generation from code |
| 7 | 3b1b/manim | mathematical animation (Python) |
| 8 | mojs/mojs | motion-graphics library |
| 9 | popmotion/popmotion | motion/animation toolkit |
| 10 | tweenjs/tween.js | tweening library |
| 11 | formkit/auto-animate | zero-config animation |
| 12 | darkroomengineering/lenis | smooth-scroll library |
| 13 | animate-css/animate.css | CSS animation utilities |
| 14 | processing/p5.js | creative-coding / 2D drawing |
| 15 | paperjs/paper.js | vector graphics scripting |
| 16 | fabricjs/fabric.js | object model on HTML5 canvas |
| 17 | svgdotjs/svg.js | SVG manipulation |
| 18 | d3/d3 | data-driven documents |
| 19 | playcanvas/engine | web game engine |
| 20 | darkroomengineering/lenis (duplicate of 12) | smooth-scroll library |

**LYTA verdict:** reject for trading-desk changes; observe as a general animation/3D/video/data-viz reference only. No market data, order path, or execution. The desk is a CLI/JSON paper simulator (`paper_desk_simulator.py --collateral 6`) with the 7/12 gate, 0.05 SOL paper size, and zero-burn/observation-only rules. None of these 19 repos adds market data, an order path, a simulator, or a trading edge. At inspection the post shows 105 likes, 7 reposts, and 2 replies; those are social counts, not market or desk evidence.

The only plausible future use is a separate UI/visualization workstream: D3 for charts, PixiJS/PlayCanvas/R3F/drei for 2D/3D, p5.js for creative coding, and Rive/Lottie/revideo for animation/video. That is a different project and a different decision; it does not belong in the paper-trading path. For an AI coding agent, the transferable lesson is use-case selection (2D canvas vs 3D/game vs video/UI animation vs data viz) plus checking license, activity, and commit data before adoption; the post does not provide that check. The visible text does not name the part 1 source; the separate 2026-11-27 Wasim list (18 repos) is a different source and is not merged here.

Next step: none for the paper desk. Repo update is research-lane docs only: this note, the notes index, `LEARNINGS.md`, `GET_STARTED.md`, and the onboarding test assertion. No x20 change (still 20 rows / 10 sources).

## 5. What this update changes in the repo

- `GET_STARTED.md` — adds a "What we learned" pointer to this file and the dated notes.
- `research/notes/yuruyurau-2026-12-05.md` — standalone source note with the post metadata, diffstats, spinner details, repo state, and verdict.
- `research/notes/agent-desktop-2026-12-04.md` — standalone external-tool note with the post text, `v1.0.1` facts, privacy caveats, and the "no paper-desk change" verdict.
- `research/notes/2026-12-04-kaijucode-animation-repos.md` — standalone note with the post text, the 20-entry list resolved to 19 unique repositories, the general animation/3D/video/data-viz classification, and the "no paper-desk change" verdict.
- `research/notes/README.md` — index and note-writing rules; now carries the agent-desktop, Kaiju, and Athrix rows.
- `research/notes/athrix-codes-2026-12-06.md` — standalone note for the Athrix/ObsidianUI post: React + Tailwind component library, open-source claim unverified (no repo/license on the page), and the explicit "observe only; no repo change" verdict.
- `research/x20/` — the full lane: `matrix.csv`, `sources.json`, `validator.py`, `build_report.py`, `REPORT.md`, `ADR-001.md`.

## 6. Open reconciliation (do not mix)

The repo has two simulator tracks:

- `paper_desk_simulator.py` — the active 7/12, 0.05 SOL paper observer per `GET_STARTED.md` and `lyta-grok-desk/paper.toml`.
- `pumpfun_desk_simulator.py` — the legacy 100x/600-SOL adapter; in the current tree it is still the file that defines `TelegramAlert`.

The docs mix them: the README Phase 2 status still names the legacy file, and the Telegram wiring block also names it. The ADR-001 reconciliation caveat already says the frozen local desk is 7/12, 0.05 SOL, 3% risk, -35%/+50%, while the Circuit prompt memory says 5+ consensus and $0.20–$0.85. Do not describe the platform prompt as byte-for-byte identical. Finish the migration and add a test that fails if the active config drifts.

---

## 7. PMetaTrader METEORA DLMM LP post (2026-12-06)

Source: PMetaTrader post `2129368341139865960` ("Meteora DLMM LP | 30 → 567 SOL in 83 days"). The lane is `research/notes/2026-12-06-pmetatrader-meteora-dlmm-lp/` with `POST.md`, `analysis.md`, `analysis.json`, `README.md`, and `card_raw_lp_agent.jpg`.

**Facts:** 2,075 positions = 2,074 closed + 1 open. 965 up / 942 down; 167 closed + 1 open unclassified. 965 / +126.6 / 0.66 / mean 0.131192; 942 / −4.8 / 0.39 / mean −0.005096; 1,907 / +121.8 / 52.6628%; 167 / +12.6 / 21.2073% closed (21.0811% total). Fee/price bridge: +1,208 / −1,074 / +134.0 / +0.4 / +134.4. Cost bridge: 134.4 − 31 − 22.4 = +81; 60.2679% retention. Profile: 30 → 567; 30 + 81 = 111; 456 gap; 80.4167% of 567; 202.5 implied base. The post's 50.13% is an overall/per-position win-rate KPI, not a per-position edge; the classified ladder is 52.6628% / 21.2073% / 21.0811%. The 120.0 / 14.5 / 134.5 row is internally consistent; 134.4 − 119 = 15.4 is the only residual, and 262 − 143 = 119 is the declared-fee case. Image: 113,110 / 918,035.36 = 0.123209; × 2,074 = 255.54, not 262 (+6.46). 2,880 / 918,035.36 = 0.003137, not 1.52; the 1.52 is 2,074 × 0.000733. The 2,880 figure is per-open-position allocation (0.7136 open positions per position, 13.05% of 2,075), not total swaps. The 90% / 80-pool / $6.61 card is rejected: 90% is a KPI/viability summary, 80 is the 80/20 ratio, and $6.61 is a conditional per-open-position figure.

**Reconciliation:** 262 vs 255.54 (+6.46) and 119 vs 134.4 (−15.4) are unreconciled; the 15.4 is a label mismatch (declared fees + gross mismatch), not a fee computation. The 567 is the profile headline; 30 + 81 = 111; 456 gap; 80.4167% of 567; 202.5 implied base.

**Adopt / adapt / observe / reject:** adopt the lane (position decomposition, bridge, profile-gap arithmetic, 80/20 and 6-second rotation as paper parameters); observe the 567 headline, the 456 gap, the 202.5 implied base, and the 83-day / 8-week gap; reject the 90% card, "80 pools," "$6.61," and 567 as a P&L expectation. No live-trading signal. The post's 2–13 SOL / 80–290 SOL deployment and 16.5-hour hold are paper-test parameters only.

**Repo update:** lane README + analysis + JSON + image; notes index row and directory-note rule; 13 new tests in `tests/test_meteora_lp_research.py` (12 arithmetic + 1 x20 guard); README two-track note and layout labels, README full-suite count 178 → 214; `docs/ROADMAP.md`, `docs/README.md`, `GOVERNANCE.md` `tests/` 192 → 205 and the lane row. `tests/` **205 passed** (192 pre-existing + 13 new); `make tests` **214 passed** (adds 9 paper-desk adapter tests); x20 unchanged at 20 rows / 10 sources, 0 warnings. No commit, no push, no capital. The active 7/12, 0.05 SOL, 3% risk, -35%/+50% paper rules are frozen **at that time**; the post's 50.13% is not a trading signal. Suite-growth note: by the 2026-12-06 RGK note the suite had grown to 231 pre-existing tests, so the final counts are `tests/` **234** (231 + 3 new) and `make tests` **243** (240 + 3 new); the PMetaTrader lane's own 205/214 figures remain accurate at its landing point.

## 8. @rgk_degen 12-agent "zero-touch" claim (2026-12-06)

Sources: `research/notes/2026-12-06-rgk-degen-grokbot-gain.md`; the @rgk_degen post `2129535724789629262` ("I GAVE GROK BOT $1 AND DIDN'T TOUCH IT FOR 72 HOURS"), the 7-day companion post `2126271880428396969` ($1 → $74,615; 2,728 trades; 1,882 wins; 43B volume; 90% win rate), the @MarkoCardoso2 17-account 7-day loop (`2129693287124164194`), and the aemdur/grok-bot-scam-analysis repo. The post text came from the cached X page and extraction cache; the live page was not reachable. Observation only.

**What the claim says:** one Grok with 12 role prompts ("smart money, dev check, rug filter, X sentiment, volume flow, liq hunter, TG scanner, migration, size calc, sniper, exit manager, risk gate") reviewed 105 flips. 10/12 yes is required; 60 coins got a no; 11 trades went red; the biggest win was +$5,127.68; the equity was $1 → $24.31 → $949.12 → $40,937.09 (+4,093,609%); the post says "full log, DM me."

**What checks say:**

| Check | Result |
|---|---|
| Day 1 arithmetic | $1 → $24.31 = ×24.31 / +2,331.00%, not +2,431%. The +2,431% label is 100 points high. |
| Day 2 | $24.31 → $949.12 = ×39.0423693953 / +3,804.24%. |
| Day 3 | $949.12 → $40,937.09 = ×43.1316271915 / +4,213.16%. |
| Total | ×40,937.09 / +4,093,609.00%. The dollar chain is internally consistent. |
| 60 no / 11 red / 105 flips | 60/105 = 57.14%; 11/105 = 10.48%. The post does not define whether the 60 no's are flips or coin votes. |
| 7-day companion win rate | 1,882 / 2,728 = 68.99% (69.0%), not 90%. A 90% rate would be 2,455 wins, not 1,882. |
| 7-day companion volume | 43,000,000,000 over 7 days is 39.09% of the 110,000,000,000 attributed to 72 hours. The week is less than 40% of the first three days. |
| 7-day companion size | $1 → $74,615 = ×74,615 / +7,461,400%. Fine arithmetically; not a ledger. |
| 17-account loop | 17 × 0.015 = 0.255 SOL start. 15 flat + 2 at 0.022 = 0.269 SOL end. The post's "44.82 SOL" is 166.6× the listed ending balance; the table and total cannot both be complete. |
| Ledger | No agent names/versions, prompts, vote records, fills, slippage, fees, or per-trade P&L. "12 agents sit around one Grok" = 12 role prompts over one model, not 12 independent voters. |
| Counterweight | aemdur/grok-bot-scam-analysis: Grok 4.6 down ~58% on $10,000 real capital over 14 days in a controlled Nof1 Alpha Arena; Gemini 2.5 Flash about +5%. Different setup, small sample, but the closest falsification of "Grok makes 40,937× on $1." |

**Verdict:** observe only. The post's own "full log, DM me" is not a public audit trail. The 10/12 threshold is a threshold, not evidence; the 40-seed bench swept 5-8 and found 7 best, and 9-10 is outside that measured range. Do not raise the paper gate from this post. The transferable rule: a consensus vote is only as good as voter independence and a fill/ledger. Ten yes's from twelve role prompts over one Grok is a correlated stack, not an ensemble. No paper-desk or threshold change; no x20 change.

**Repo update:** new `tests/test_rgk_degen_note_discoverability.py` (3 tests), note + notes index + LEARNINGS + GET_STARTED, and the repo's full-suite count updates to 234/243. `make tests` **243 passed**; `uv run pytest tests -q` **234 passed**. No commit/push.

## 9. @0xFrogify Stanford / GrokBot wrap (2026-12-13)

**What it is:** X post `2132151009371672939` selling a six-page GrokBot crypto workflow as "the same logic" as a Stanford professor AI that "beat 93% of traders by 600%."

**What checks say:** the 93%/600% line is a real Stanford Report / GSB quote about Ed deHaan et al.'s *Shadow Price of Public Information* write-up: ~3,300 diversified US equity mutual-fund managers, 1990–2020, one quarterly tweak, 10 buckets, park the worst in an **index fund**. Humans $2.8M quarterly alpha; AI $17.1M; 17.1/2.8 = **6.107×**. The post then swaps managers→traders, quarterly→weekly crypto, index fund→BTC, and adds `$10K/mo` plus "tag your GrokBot." That is a funnel. The 10-bucket / risk-kill / human-approve shape is already this desk.

**Verdict:** Observe only. Do not paste the six-page instruction. No paper-desk or threshold change; no x20 change.

**Repo update:** new `tests/test_frogify_stanford_note_discoverability.py` (3 tests), note + notes index + LEARNINGS + GET_STARTED. Suite `tests/` **237** / `make tests` **246**. Local commit; not pushed.

## 10. @0xGenAi 8 jurors + @Hrundel75 5-agent absorption desk (2026-12-14)

**What it is:** Two posts arrive together. `@0xGenAi` post `2131456227590705183` claims a Grok Bot jury of 8 agents with a 6-vote entry rule, spot-only, one coin at a time, ≤20% of balance, -11% stop, and a "sells what the wallets show it" exit. The only concrete anecdote is $60 → $2,604 in 9 hours (43x), 46 trades / 31 wins / 15 losses, best +$538.20, 2,041 watched / 1,987 voted out. `@Hrundel75` post `2132666155454095361` summarizes a video-only prompt for a five-agent desk: LAUNCH CARTOGRAPHER, SUPPLY TRACKER, DEMAND METER, ABSORPTION JUDGE, TRADE CONDUCTOR, plus a permanent journal. The distinctive ideas are liquidity-history reconstruction, earliest-buyer supply monitoring, wash/demand detection, a leave-one-out absorption test (remove the largest buyer), and a veto if one whale's removal destroys buying pressure. No code, no prompts, no data, no ledger.

**What checks say:**

| Claim | Check | Verdict |
|---|---|---|
| $60 → $2,604 = 43x | 2604/60 = 43.4x | self-reported; no ledger, fills, slippage, or balance path |
| 46 trades, 31 wins, 15 losses | 31/46 = 67.39%; 15/46 = 32.61%; 46 total | arithmetic is consistent; not a win-rate result |
| 2,041 watched, 1,987 voted out | 2041-1987 = 54; 1987/2041 = 97.35% | plausible filter, but no selection threshold |
| 6 votes of 8 | 6/8 = 75%; 8/8 = 100%; 6/7 = 85.71% | threshold stated; no evidence on base rate |
| -11% stop on ≤20% of balance | 11% × 20% = 2.2% of balance per loser | loss cap stated; it does not imply 11% account risk |
| -$41.80 stop | 41.80/0.11 = $1,900 balance (20% position ≈ $380) | implies a ~$1,900 balance the post never states |
| Best +$538.20 and PLONKO +$8.70 | 538.20+8.70-41.80 = +$505.10; 60+505.10 = $565.10 | $2,038.90 gap; 3,398% unexplained by the listed trades |
| TOOZY sell test failed / MARBO 31% snipers | no data, no timestamps, no fills | anecdote only |
| Deployer moved 18% in 40s; exit cost $63 | no tx, wallet, or balance data | anecdote only |
| 5-agent desk, journal, 6-minute paste | text summary only; no prompt/weights/exit rules | design template, not a spec |

The one arithmetic that survives is the -11% stop on a 20% position (2.2% of balance). The $41.80 and +$538.20 examples imply a ~$1,900 balance and a ~$1,900 position at the 03:52 stop, yet the post starts at $60. The listed trades net +$505.10, leaving a $2,038.90 gap. The post is an anecdote with a missing ledger, not a backtest.

**What maps onto this repo (re-read):**

| 0xGenAi juror | Repo module | Status |
|---|---|---|
| Deployer (history, dump) | `pumpfun_guardian.py` `dev_wallet_exit` | exists, but `dev_wallet_exit` is 64/64 false in `research/artifacts/pumpfun_guardian_results_20261127T224544Z.json`; no code path was demonstrated |
| Pool (locked, pullable) | `pumpfun_reverse_engineer.py` `still_works` / `check_and_reverse` | scoring exists; liquidity-lock check not enumerated |
| Sell test (can a buy be sold) | `pumpfun_reverse_engineer.py` `reverser` | direction/staleness/floor logic exists; a standalone sell-test gate is not named |
| Snipers (first block) | `pumpfun_reverse_engineer.py` | `age_minutes` and direction; no sniper concentration metric in the harness |
| Holders (new wallets vs 9 wallets passing) | `consensus_aggregator.py` `HolderConcentrationBot` (~line 115) | exists, but it reads only `fee`/`age_minutes`; it does not read holder count/top10/dev at all |
| Volume (real vs wash) | `consensus_aggregator.py` `VolumeMomentumBot` | momentum only; no wash/takeover detector |
| X posts (people vs bots) | `paper_run.py` / `paper_desk_simulator.py` narrative input | not a juror; narrative is an input, not an independent vote |
| Risk (size, stop, exit) | `pumpfun_phase2_reverse.py` `MIN_CAPITAL`/`MAX_CAPITAL`, `CONSENSUS_MIN_BOTS`, pass band | 5-bot gate, $2–$6 cap, band; no per-trade stop/size policy in the harness |

Hrundel roles map as: LAUNCH CARTOGRAPHER → `pumpfun_reverse_engineer.py` (3 questions); SUPPLY TRACKER / DEMAND METER → `pumpfun_guardian.py` + `consensus_aggregator` holder/volume signals (not welded); ABSORPTION JUDGE → no largest-buyer-removal test is wired; TRADE CONDUCTOR → `paper_trade_exec.RealMarketBuilder` / `paper_desk_simulator.py` sizing (no liquidity check in the phase-2 round). The permanent journal is absent: `paper_desk_simulator.py:10` has only a ledger comment; greps for `journal`/`ledger`/`rejected` find no decision log. The existing `lyta-grok-desk/paper_check_hrundel_dev_watch_prompt.txt` (5,073 chars) is a Hrundel-style prompt, not a journal.

**Adoption (paper only):** take the 8-question review rubric, a mandatory pre-trade sell-test gate, the leave-one-out absorption veto, and an append-only journal of every watch/reject/tx/decision. Fix the data path before wiring the juror: (1) `HolderConcentrationBot` must read observed `holders`, `top10_concentration`, `dev_holdings`, `holder_addresses`, `buyer_wallets`, `age_minutes`; (2) `RealMarketBuilder.from_pair` must stop overwriting observed fields with fabricated defaults; (3) the guardian needs a reproducible path to `dev_wallet_exit`; (4) add an append-only journal (JSONL or SQLite) with the same schema as `research/artifacts/pumpfun_guardian_results_*.json`. Do not change `CONSENSUS_MIN_BOTS` from 5: that is the freeze-lock target, and a 6-of-8 quorum change would alter the desk. Do not turn the paper harness into a paper execution engine; the post's "prepares the transaction for your approval" is an execution feature, not a paper observation.

**What I actually did:** wrote `research/notes/2026-12-14-0xgenai-hrundel75-jurors-absorption.md` (201 lines, both posts' text quoted, table, gaps, scope), added the index row, added LEARNINGS §10, added a GET_STARTED bullet, and added `tests/test_juror_absorption_note_discoverability.py` (4 tests). No paper-desk behavior, freeze-lock, threshold, or test matrix changed.

**Caveats:** The paper harness is a 125-line Python round with no on-chain data; a journal can record decisions, not fills. The consensus is deterministic weights, not an independent ensemble; 8 jurors is a rubric, not 8 independent samples. The post's 43x is not a result. The absorption veto is implementable in principle, but no largest-buyer-removal function exists, so it is a design proposal, not a measured edge.

**Status:** observation only. No trades, no wallets, no signing, no paper-desk change. New test + docs only. No commit/push.

**Repo update:** new `tests/test_juror_absorption_note_discoverability.py` (4 tests), note + notes index + LEARNINGS + GET_STARTED. Suite `tests/` **241** / `make tests` **250**. Uncommitted; no commit or push.

## 11. pumpfun phase-2 extension runner + consent denominator audit (2026-12-15)

**What it is:** `pumpfun_phase2_adapter_ext_run.py` is a zero-burn offline extension harness: 60 synthetic candidates, 8-source consensus aggregator, `to_engine_pair()` bridge, paper simulator, and a JSON/CSV trace log. It is not a live adapter and not an execution path.

**What checks say:** 60 candidates, 31 gate-qualified (51.7%), 31 paper closes, `+$0.7654` paper P&L. Exits: 28 `TARGET_GAIN`, 3 `STALL`. Paper notional total `$9.8073`, per-trade range `$0.2595-$0.3871`. Log/console reconciliation: 31 `CLOSE` rows, same sum/exit counts/31 unique pairs. Stand-down narratives: 13 `thin`, 8 `low_liq`, 6 `red`, 2 blank; engine tags: 27 `hidden_liquidity`, 2 `unrated`. All 31 green candidates closed.

**Fixes this pass:**
- An explicit `holder_count: 0` / empty holder and buyer lists is real topology now; it no longer triggers `_offline_holder_fixture()` in either the extension runner or the route-B runner. Regression tests: `test_empty_holder_topology_does_not_trigger_fixture()` and `test_empty_holder_topology_does_not_trigger_fixture_pumpfun_run()`.
- Gate prints `consent=N/roster` where roster is `len(agg.sources)` (8), not the 7-vote floor. The floor remains in the banner and is separately labeled. Regression test: `test_adapter_ext_gate_prints_roster_denominator()`.
- Summary now breaks stand-downs into `stand-down tags` (27 hidden_liquidity / 2 unrated) and `stand-down narratives` (13 thin / 8 low_liq / 6 red / 2 blank), both printed and written to the log.

**Live cross-check:** the canonical DexScreener runner remains 20/20 stand-down with zero fills because live holder/top10/buyer topology is absent; that is a data gap, not a calibrated pass rate. Do not quote the offline 31/60 as a live live-rate.

**Status:** observation only; no trades, no external publication. Suite `make tests` **289 passed** (`tests/` 280 + `test_paper_desk_simulator.py` 9). Changes uncommitted; no commit or push.

## 11a. Hrundel/0xGenAi adoption — four paper-only fixes implemented (2026-12-15)

All four "Adoption (paper only)" items from §10 are now in the tree, with regression coverage. Still paper-only: no execution engine, no `CONSENSUS_MIN_BOTS` change, no freeze-lock change.

1. `HolderConcentrationBot` now keys off observed holder topology (`holder_addresses`, `buyer_wallets`, `holders`) and only falls back to the offline fixture when topology is entirely missing. `pumpfun_phase2_adapter_ext_run.py` and `pumpfun_phase2_pumpfun_run.py` both treat explicit zero/empty topology as real, and both print the roster as `len(agg.sources)` (`8/8`), not the 7-vote floor.
2. `RealMarketBuilder.from_pair` no longer overwrites observed `holder_addresses` / `buyer_wallets` / `holders` / `top10_concentration` with synthetic values; the fixture path is explicit and only used when topology is absent.
3. `pumpfun_guardian.py` adds `dev_wallet_exit_from_observed()`: an explicit boolean wins, otherwise observed `dev_holdings == 0.0` kills, while missing/positive data does **not** fabricate a kill. Synthetic and frozen candidates now carry `dev_holdings: None` instead of a hardcoded `dev_wallet_exit: False`; K5 uses the derived flag and exposes `dev_holdings` / `dev_wallet_exit`.
4. `pumpfun_guardian.run(journal_path=...)` appends flat JSONL `guardian_decision` events (result fields at top level plus `event`/`ts`/`run_id`/`label`/`seed`/`guardian_version`/`paper_only`/`live_mode`). `--journal` / `--no-journal` are wired to the CLI; `--journal` creates parent directories and appends. The adapter does **not** import or call `pumpfun_guardian`, so it has no `--journal` flag by design — its own gate/paper simulator is separate.

**Verification:** `python3 -m pytest tests/ test_paper_desk_simulator.py -q` → **289 passed** (`tests/` 280 + 9); `make tests` → 289; `tests/test_guardian_journal.py` → 9 passed; `tests/test_guardian_cli.py` → 4 passed; `compileall` and `git diff --check` clean. Guardian CLI smoke: `--count 3 --seed 7` exit 0, one run id, seed 7, 3 journal lines, `dev_holdings` all `null`, `dev_wallet_exit` all `false` (no fabricated kill); `--no-journal` exits 0 and writes no journal; `--live` without keys exits 2 with a refusal; `Guardian(live=True)` without keys raises `SystemExit` under the new test; journal creation of nested parents is covered by both the unit test and the CLI test. Changes uncommitted; no commit or push.

## 12. Issues #11 and #10 — realized ledger and proof gates (2026-12-16)

#11 is a confirmed-transaction ledger, not a quote mark. Realized P&L is lamport deltas on pre/post balances; paper marks are labeled `PAPER_MARK — not realized` and cannot mix in. Hash-chained, append-only. Three recon levels: intent vs chain (mismatch kills), position round-trip (fees/rent = costs, remainder at cost), day vs wallet (external flows are flows). Fixtures: partial sell, ATA rent, failed tx, duplicate signature, out-of-order confirmation.

#10's original "no CI" premise is stale (tests/guard/secret-scan landed Dec 6–7). Remaining meaning: replay recorded evidence through consensus → safety → budget → kill with byte-identical goldens for five scenarios, a phase failure-path catalog, a CI proof-gates job, and a conjunctive go-live gate. Live bits (`probe_passed`, chain reader, #8/#9 real inputs, #7 observed accounting, devnet drills) stay **False**. `mainnet_conversation` stays False. No paper-desk threshold change.

**Verification (at that time):** `make tests` **369 passed** (360 in `tests/` + 9); `make proof-gates` goldens OK; safety-module coverage floor ≥80% (ledger 95.9%, replay 96.0%, go-live 100%). Local only; no commit or push until approved. Current suite: 398 passed (380 + 18).

## 13. @lumixsv "leaked Grok Bot prompt" $50 → $4,481.15 post (2026-12-20)

**What it is:** a note tweet claiming a GrokBot prompt said no to almost every coin, ran 8.5 hours on $50, made $4,481.15 by 6:30am, with 17 trades / 16 green / 1 red, 23,278 checks / 23,261 thrown out, 8 agents / 5 gates, a -12% stop / 30% trail after x2 / 60-minute time exit, and a launch carve-out that buys and parks a sell at x18. The post itemizes OSTR (00:45 entry, $124.13 on a $303.33 balance, x18 exit at 00:56, +$2,065.75 after fees, balance $2,369.08) and INSTAR (00:58 stop -$6.83, bought back 26 minutes later, sold 02:24, +$270.69). It also names NIKUMARU (dev rugged before) and EARTH (top 10 owned 72.1%) as no-buys. The linked article is "Grok Bot Trader, Beginner to Pro: 38 Prompts and 9 Lessons on Altcoin Perps" (X article `2129566712299200513`, 2026-12-07); the article page was not extractable. Metrics: 4,146 views / 2 replies / 8 reposts / 68 likes / 36 bookmarks.

**What checks say:**

| Claim | Check | Read |
|---|---|---|
| $50 → $4,481.15 | 4481.15 / 50 = **89.623×** = **+8,862.30%** | arithmetic consistent; no ledger |
| 17 trades / 16 green / 1 red | 16/17 = **94.1176%**; 1/17 = **5.8824%**; 16 + 1 = 17 | internally consistent; one win can dominate |
| 23,278 checks / 23,261 thrown out | 23,278 − 23,261 = **17 passes**; 23,261/23,278 = **99.927%** thrown out | matches trade count; "checks" undefined |
| OSTR $124.13 on $303.33 | 124.13 / 303.33 = **40.92%** of balance, not the stated 50% launch size | reserve/definition not explained |
| OSTR $124.13 × 18 | 124.13 × 18 = **$2,234.34**; gross profit **$2,110.21**; net +$2,065.75 implies **≈$44.46** costs | example reconciles exactly |
| OSTR balance path | $303.33 − $124.13 + ($2,234.34 − $44.46) = **$2,369.08** | exact |
| OSTR / INSTAR timelines | 00:45 → 00:56 = **11 min**; 00:58 stop → bought back 26 min → sold 02:24 = **60 min** on the second leg | consistent with the stated exits; the -6.83 stop is not reconcilable without size |
| 8.5 hours before 06:30 | implies a **~22:00** start | not stated |

The OSTR example is the strongest arithmetic in the post: the x18 target, position, starting balance, implied costs, and ending balance all reconcile. That does not audit the other 14 trades. "8 agents" is not defined as 8 independent models; "5 gates" are criteria, not 8 voters. The launch carve-out is ambiguous: the post says launches skip Trend/Volume and park a sell at x18, but the general exit list also says 30% trail after x2; it does not say whether x18 replaces the trail. The 50% launch sizing is not shown (the example is 40.92% of balance). The article is a "38 Prompts / 9 Lessons" template/funnel; do not paste it.

**What maps onto this repo:** pre-trade dev/holder gates and a launch exception are already the shape of `pumpfun_guardian.py` / `consensus_aggregator.py` / `pumpfun_reverse_engineer.py`. The post's five-gate sequence is a paper-filter idea, not a new edge. Do not change `CONSENSUS_MIN_BOTS` (5) or the freeze lock. The transferable part is a **fill ledger**: entry/exit timestamps, sizes, fees, and a fill path. The repo's guardian journal records decisions, not fills. The OSTR arithmetic can be a ledger test fixture; it does not prove the strategy.

**Verdict:** Observe only. No paper-desk change. Do not paste the article prompt. Do not adopt 16/17 or 89.623× as evidence. Any future "agent stack" note should require model/version, prompt set, vote records, entry/exit prices, sizes, fees, and a public/hashed ledger; without those, a 16/17 claim is a story.

**Repo update:** new `research/notes/2026-12-20-lumixsv-grokbot-prompt-claim.md` (with the exact post text, arithmetic table, gaps, and mapping), notes index row, LEARNINGS §13, GET_STARTED bullet, and `tests/test_lumixsv_note_discoverability.py` (3 tests). No paper code, threshold, freeze-lock, or x20 change.

**Verification:** new tests pass; full `make tests` **405 passed** (399 + 6 new tests across the two 2026-12-20 notes). `git diff --check` clean. Committed on `phase2-paper` and pushed after the suite was green.

## 14. @OLeksa_trader "mom's phone" $40 → $1,186.42 gift-bot post (2026-12-20)

**What it is:** a post claiming a Grok bot started with $40, protected the original stake, compounded free cash toward a phone, hit a $1,150 target, and closed at $1,186.42 with 14 trades / 12 green / 2 stopped at -18%. The first buy was Fireball at $24 / $490K MC; 30% was sold at x2.3; balance snapshots were $143.82 (9:28pm), $486.51 (12:03am), $871.36 (12:38am), then the $1,150 target at 1:12am and final $1,186.42. The post says FOMO has no API, so Pilot on a Mac controls FOMO Family through Chrome; a "Chief of Staff" prepared a command pasted into Blink as `caffeinate -i ./pilot.py -c gift.toml`. It links `http://fomo.family/r/OLEKSA` and an article titled "Trading memecoins + Grok AI = $127,340 (Full Tutorial)" (2026-12-15). Metrics: 1,778 views / 5 replies / 0 reposts / 30 likes / 9 bookmarks.

**What checks say:**

| Claim | Check | Read |
|---|---|---|
| $40 → $1,186.42 | 1186.42 / 40 = **29.6605×** = **+2,866.05%** | arithmetic consistent; no ledger |
| 14 trades / 12 green / 2 at -18% | 12/14 = **85.7143%**; 2/14 = **14.2857%**; 12 + 2 = 14 | internally consistent; sizes/per-trade P&L missing |
| $1,150 target / $40 | 1150 / 40 = **28.75×** = **+2,775.00%** | target is 28.75× the original stake |
| Final above target | 1186.42 − 1150 = **$36.42**; 1186.42 / 1150 = **1.03167×** | final is 3.167% above target; trigger/close sequence missing |
| Balance snapshots | 143.82 → 486.51 = **3.38277×** (+238.277%); 486.51 → 871.36 = **1.79104×** (+79.1042%); 871.36 → 1186.42 = **1.36157×** (+36.1573%) | monotone; intermediate fills missing |
| Fireball $24; 30% at x2.3 | 30% × $24 = **$7.20**; $7.20 × 2.3 = **$16.56**; gross profit **$9.36**; remaining 70% = **$16.80** | x2.3 is a multiple; no prices/fees |
| Biggest buy $621 / $40 | **15.525×** the original stake; a -18% stop on $621 would be **−$111.78** | stop sizes unknown |
| 60% of free cash / original $40 untouched | if only 60% is deployed, 40% stays cash; "compound everything else" is ambiguous | final balance not reconstructible from the rule alone |

The balance snapshots are monotone, but one itemized trade and three snapshots are not a 14-trade ledger. The visible timeline is about 5h11m from deposit to the 1:12am target, not an 8.5-hour run. The exact final exit time is not given. "Grok is the brain, my Mac is the hands" is a human-in-the-loop browser workflow, not a standalone API bot; the prompt, `pilot.py`, `gift.toml`, and Chief of Staff command are not shown. The 60%-of-free-cash rule conflicts with "compound everything else." The -18% stops have no sizes; a -18% stop on $621 is −$111.78, but the two stopped trades may have been smaller. The $1,150 target and $1,186.42 final are close but not identical. The article title's $127,340 and "$1,000 a day" are different marketing claims, not reconciled with this post. `fomo.family/r/OLEKSA` is a referral promo with no disclosed fee/rev-share arrangement.

**What maps onto this repo:** protect-original-capital / compound-excess / hard-target / auto-shutdown is a risk and exit policy, not a signal. The repo's frozen desk uses -35% / +50%; this post uses -18% and a $1,150 portfolio target. Do not change the freeze lock or `CONSENSUS_MIN_BOTS`. A human-in-the-loop browser agent is similar in shape to the repo's `computer-use` / `lyta-grok-desk` automation, but the post is a local pilot script, not the paper desk. The transferable part is a **ledger**: entry/exit times, sizes, fees, gas, and position-level P&L. The repo's guardian journal records decisions; `paper_run.py` / `run_paper.py` produce paper fills. "Dev dumps sold first" is a useful risk idea, but `dev_wallet_exit_from_observed()` only kills on explicit/zero dev holdings; it does not detect a live dump. That remains a research note, not a code change.

**Verdict:** Observe only. No paper-desk change. Do not adopt 12/14 or 29.6605× as evidence. Do not use the referral link or paste the article prompt. Any future "gift bot" / auto-target post should require a fill ledger with timestamps, sizes, entry/exit prices, fees, gas, and position-level P&L; without those, 12/14 is a story.

**Repo update:** new `research/notes/2026-12-20-oleksa-trader-gift-bot-claim.md`, notes index row, LEARNINGS §14, GET_STARTED bullet, and `tests/test_oleksa_trader_note_discoverability.py` (3 tests). No paper code, threshold, freeze-lock, or x20 change.

**Verification:** new tests pass; full `make tests` **405 passed** (399 + 6 new tests across the two 2026-12-20 notes). `git diff --check` clean. Committed on `phase2-paper` and pushed after the suite was green.

## 15. `paper_ledger.py` — paper-only fill reconciliation and claim arithmetic (2026-12-21)

**What it is:** a small pure-Python helper (`paper_ledger.py`) plus `tests/test_paper_ledger.py` (8 tests). It adds no trading logic, no network calls, no wallets, and no changes to the paper desk, consensus, exits, or freeze lock. It gives the repo a reusable way to reconcile paper fills against a reported balance and to mechanically check the arithmetic in a claim post.

**What it provides:**
- `Fill(ts, symbol, side, qty, price, fee, slippage, note)` and `fill_cash_flow()` — a buy is negative cash (`qty × price + fee + slippage`); a sell is positive (`qty × price − fee − slippage`).
- `reconstruct(start_balance, fills)` — rebuilds a cash balance from ordered fills using exact `Decimal` arithmetic, so the OSTR example does not suffer binary-float drift.
- `partial_exit(original_notional, fraction, multiple, fee)` — splits a position into sold basis, gross/net proceeds, gross profit, and remaining basis. It is claim arithmetic, not a fill.
- `claim_counts(trades, wins, losses, checks=None, rejected=None)` — requires `wins + losses == trades`, and if both are supplied requires `checks - rejected == trades`. It returns win/loss rates.
- `claim_ratio(start_balance, end_balance)` — returns the multiple and percentage return.

**Fixtures checked:**
- **Lumix OSTR:** buy `124.13` at `1.0`, sell `124.13` at `18.0` with `44.46` fee; `reconstruct(303.33, ...)` returns exactly `2369.08`. This matches the post’s `$303.33 → $2,369.08` path.
- **OLEKSA Fireball:** `partial_exit(24, 0.30, 2.3)` returns sold basis `7.20`, gross/net proceeds `16.56`, gross profit `9.36`, remaining basis `16.80`. The cash-only ledger `$40 − $24 + $16.56 = $32.56`; the post’s `$143.82` also includes a mark on the remaining position, so the helper does not claim that full balance.
- **Counts:** `17/16/1` with `23,278 − 23,261 = 17`; `14/12/2`; win rates `16/17` and `12/14`.
- **Ratios:** `4,481.15 / 50 = 89.623×` (`+8,862.30%`) and `1,186.42 / 40 = 29.6605×` (`+2,866.05%`).
- **Negative cases:** `16` wins + `2` losses for `17` trades raises; `23,278 − 23,262 != 17` raises; a bad `Fill` side raises.

**Why this is the right addition:** both posts are self-reported anecdotes with only one or two itemized trades. A fill ledger is the difference between “the story balances” and “the fills reconcile.” This helper does not adopt either strategy; it gives the repo a reusable audit fixture for the next viral claim. It also makes the missing ledger explicit: a claim with no fills still fails a reconciliation, and a claim with checks/rejections still has to add up.

**Repo update:** new `paper_ledger.py`, new `tests/test_paper_ledger.py`, and this LEARNINGS §15. No paper code, threshold, freeze-lock, or x20 change.

**Verification:** `tests/test_paper_ledger.py` → **8 passed**; full `make tests` → **413 passed in 2.09s**; `git diff --check` clean. Committed on `phase2-paper` and pushed after the suite was green.


## 16. `papercore/router.py` — multi/single lane dispatcher (2026-12-22)

**What it is:** a testable dispatcher (`papercore/router.py` + `tests/test_router.py`, 15 tests) that runs the 4 focus lanes as independent paper accounts — or exactly one `--focus` lane — and rolls the results up for observation. No trading logic, no network, no wallets, no changes to consensus, exits, or the freeze lock.

**What it provides:**
- `run_router(specs, mode="multi"|"single", focus=None, seed=7, iterations=160, verbose=False)` — `multi` runs every loaded lane; `single` runs one lane (requires `focus`, refuses unknown focuses). Lanes are never merged into one combined bot; each keeps its own 7/12 consensus (spot 5/12), sizing, and exits.
- `RouterResult` — per-lane `EngineResult`s plus totals (`total_trades/wins/losses/net_pnl`, `combined_win_rate`, `all_paper_only`).
- `router_summary(result)` — JSON-ready per-lane + totals roll-up.
- Paper-only guard: any spec that is not `paper_only=true`, `live_execution=false`, `mode=paper-only` is refused with `ValueError` before any engine runs. Zero-burn by construction.

**Usage:** `python -m papercore.router --mode multi` (all lanes) or `--mode single --focus memecoins` (one lane); `--iterations`, `--seed`, `--verbose`. Shares the same `seed`/`iterations` across lanes so a run reproduces exactly (matches `run_paper.py` per-lane output).

**Fixtures checked:** multi at seed 7 / 160 iters → memecoins 13/12/1 (+0.481037), perps 8/7/1 (+0.369562), prediction 1/1/0 (+0.182417), spot 6/5/1 (+0.254338); total 28/25/3, +1.287355, combined win-rate 0.8929. single memecoins → 13/12/1, identical to that lane in multi (consistency with `run_lane` asserted by test).

**Why this is the right addition:** `run_paper.py` already ran all four lanes ad hoc; the router makes the multi-vs-single decision an explicit, tested interface with a hard paper-only boundary, so the strict single-lane variants (memecoins-only, etc.) are one flag away and the roll-up can't silently mix a live lane into a paper run.

**Verification:** `tests/test_router.py` → **15 passed**; full `make tests` → **474 passed in 0.82s** (459 prior + 15 new); `git diff --check` clean. Committed on `phase2-paper` and pushed after the suite was green.


## 17. memecoins lane: 8-seed × 1000-iteration expectancy + exit variants (2026-12-22)

**What it is:** a measurement, not a change. Ran the existing memecoins lane at 1000 iterations across 8 seeds (7, 13, 21, 33, 44, 58, 71, 96) and re-ran it with the exit layer varied in memory (no file edits) to test whether the baseline's negative P&L is structural. Paper-only throughout: no orders, no wallets, no burns.

**Baseline (`lane.json` as committed: TP 8% / stop 20%):**
- 323 trades, 265 wins / 58 losses, **82.0% win rate**, total realized **−$3.2595**, only **2/8 seeds positive**.
- Per trade: avg win ≈ **+$0.062**, avg loss ≈ **−$0.34** (a loss ≈ 5.5× a win).
- The 160-iteration reads were too noisy (4–18 wins per run); 1000 iterations are needed for a stable read.

**Exit variants (same 8 seeds, 1000 iterations each):**

| variant | trades | wins/losses | win rate | total P&L | seeds positive |
|---|---|---|---|---|---|
| baseline 8%/20% | 323 | 265/58 | 82.0% | −3.2595 | 2/8 |
| TP20%/stop10% | 190 | 120/70 | 63.2% | +1.6107 | 5/8 |
| TP15%/stop15% | 219 | 160/59 | 73.1% | +0.8486 | 4/8 |
| TP12%/stop12% | 254 | 191/63 | 75.2% | +0.7451 | 3/8 |

**Diagnosis:** the baseline has a high win rate but a skewed payoff — an 8% TP against a 20% stop plus 2% round-trip fees makes a loss roughly 3.3× a gross win, so even 82% WR is negative expectancy. Tightening the stop or raising the TP flips the sign in every variant; the best read is TP20%/stop10% (+$1.61, 5/8 seeds). Variance is still large (per-seed swings of ±$2), so this is a directional result, not a proven edge.

**Caveats:** this is a synthetic simulation, not live data. No screening gates, consensus, freeze lock, or sizing changed. The 35–55% band does not appear to be this lane's trade win rate (measured 63–82%); if it is meant as trade win rate, the exit/sizing review is the fix — not loosening the 8 `SCREEN_A_GATES`.

**Recommendation:** keep paper-only. Next step is a confirmation run at 3000 iterations × 10 seeds with TP20%/stop10%; only if expectancy stays positive should `lanes/memecoins/lane.json` be edited. Do not adopt on one 8-seed read.

**Verification:** numbers produced by `run_lane` directly (1000 iters × 8 seeds, plus the four variants); no code or config changed by this entry; `make tests` still 511 passed. Committed on `phase2-paper` and pushed after the suite was green.


## 18. memecoins lane confirmation on fresh seeds + TP20%/stop10% adoption (2026-12-22)

**What it is:** the confirmation run recommended in §17, executed on **fresh seeds (101–110)** at **3000 iterations** each — the original 8 seeds were not reused, so the variant could not be selected on the data that chose it. Then, because the best variant held up, the exit layer in `lanes/memecoins/lane.json` was changed: `stop_pct` 0.20 → 0.10, `take_profit_pct` 0.08 → 0.20.

**Confirmation (fresh seeds 101–110, 3000 iterations each):**

| variant | trades | wins/losses | win rate | total P&L | seeds positive |
|---|---|---|---|---|---|
| baseline 8%/20% | 1026 | 831/195 | 81.0% | −16.1637 | 2/10 |
| TP20%/stop10% | 618 | 398/220 | 64.4% | **+7.2220** | 6/10 |
| TP15%/stop15% | 717 | 507/210 | 70.7% | −1.8197 | 5/10 |
| TP12%/stop12% | 802 | 591/211 | 73.7% | −5.5245 | 4/10 |

**Why this change:** on fresh data the baseline is strongly negative (−16.16, 2/10 seeds), while TP20%/stop10% is the only variant that is net positive (+7.22, 6/10 seeds). It also dominates on the tail — the worst seed is −3.29 vs −5.63 for baseline — and it trades less often (618 vs 1026), so it is not just more turnover. TP15/15 and TP12/12, which looked acceptable in §17, were negative on fresh seeds, which is why only the 20/10 variant was adopted.

**Honest limits:** the gain is directionally clear but not statistically strong — per-seed swings are ±$3–5 and the 10-seed mean (+$0.72) is only modestly separated from zero. Treat this as a better-spec, not a proven edge. It remains paper-only; no capital, no orders, no wallets.

**Changed:** `lanes/memecoins/lane.json` — `stop_pct` 0.20 → 0.10, `take_profit_pct` 0.08 → 0.20. Nothing else: sizing, consensus (7/12), risk_pct 3%, fees, freeze lock, and all 8 `SCREEN_A_GATES` untouched. The change is in git history and reversible with one revert.

**Verification:** `make tests` → **517 passed**; the edited lane reproduces the in-memory variant exactly (seed 7 → −0.3134, seed 13 → +2.0075 at 1000 iters); committed and pushed after the suite was green.

## 19 — Live memecoin scan: `--limit` actually honoured (2026-12-23)

**Finding:** `--limit 10` returned 39 records and `--limit 30` returned 71 (`n_actual > limit_requested`). The limit was not capping the candidate set, so the scan scored and emitted more rows than asked — and paid enrichment cost per row.

**Fix (same commit):**
- `pumpfun_reverse_engineer.fetch_real_candidates`: caps `real = real[:limit]` immediately after the adapter fetch and **before** enrichment, so runtime scales with the limit instead of with whatever the adapter returned.
- `live_memecoins_scan.scan()`: truncates at the scan boundary too, so any caller or fetch path cannot emit more than `--limit`.
- New `tests/test_fetch_limit.py` (3 tests; adapter/enrichment stubbed, no network): caps to limit, passes through fewer-than-limit, and asserts `scan(limit=4)` emits exactly 4 records.

**Verified (real runs, live adapter, no keys, paper-only):**
- `--limit 10` → `n_actual` 10 (was 39).
- `--limit 30` → `n_actual` 30 (was 71); `qualified_production` 0, `qualified_lane_a` 0.
- `lane_a_missing` (30): `dev_pct` 30, `progress` 30, `analyst_score` 30; `holders`/`top10_pct`/`rug_risk` 19.
- `lane_a_fails` (30): `liquidity_usd` 28, `buys_5m` 22, `top10_pct` 11, `rug_risk` 1.

**Interpretation, per the standing rule:** 0 qualified is a **data gap, not a threshold bug**. The live adapter never fetches `dev_pct` / `progress` / `analyst_score`; RugCheck/Birdeye/RPC-free supply holders/top10/rug only. The paper lane fabricates those three (`papercore/feeds.py` regime RNG), which is why paper results never exposed the gap. No gate was loosened — `SCREEN_A_GATES`, the freeze lock, `CONSENSUS_MIN_BOTS`, and `ORDER_EXECUTOR = None` are untouched.

**Next step needs a definition decision before any code:** what is `dev_pct` (creator share of supply via RPC? mint/freeze authority?), `progress` (pump.fun curve progress?), and `analyst_score` (which scorer?). Inventing definitions would silently change the lane contract, so the honest state is "live lane cannot qualify until those three have a defined, key-free source".

**Suite:** `make tests` → **520 passed** (3 new), `ruff check` clean on touched files.

## 20 — Trailing: less is more; adopted minimal trailing (2026-12-23)

**Finding:** the lane carried `trailing_pct` 0.15 / `trail_trigger_pct` 0.10, and trailing had never been tested. Four variants, fresh seeds 101–110 at 3000 iterations each:

| trail/trigger | mean | worst | pos | trades | W/L |
|---|---|---|---|---|---|
| 15/10 (was) | +0.722 | −3.293 | 6/10 | 618 | 398/220 |
| 10/05 | +1.053 | −2.934 | 7/10 | 621 | 412/209 |
| 25/20 | +0.505 | −3.323 | 6/10 | 616 | 398/218 |
| 02/02 (minimal) | +1.925 | −0.802 | 8/10 | 683 | 476/207 |

**Confirmation on fresh seeds 201–210** (never used for selection):

| trail/trigger | mean | worst | pos | trades | W/L |
|---|---|---|---|---|---|
| 15/10 | +2.698 | +0.621 | 10/10 | 704 | 487/217 |
| 10/05 | +3.021 | +0.904 | 10/10 | 705 | 508/197 |
| 02/02 | +3.745 | +1.913 | 10/10 | 763 | 550/213 |

**Adoption:** `trailing_pct` 0.15 → 0.02, `trail_trigger_pct` 0.10 → 0.02. The direction is monotone and large: less trailing wins on mean and on worst-case on both seed sets, so this is not one lucky seed. 0.02 is effectively minimal trailing (the spec requires > 0, so 0.02 is the smallest representable) — with a 20% TP and a 10% stop, trailing only matters on winners that would otherwise give back. The engine trails from the high-water mark and exits at the pullback price, so behaviour depends on tick granularity and the 160-tick hold cap.

**Honest limits:** this is paper data on synthesized feeds, one lane, two 10-seed sets. It is a single measured conclusion, not a robust curve. If a future run reverses it, revert this one knob — `lane.json` is the only file changed, and `git revert` undoes it exactly.

**Also in this commit:** docs drift fixed — `README.md` line 511 and `ARCHITECTURE.md` still said the old −20% stop / +8% TP after `6ac56ce`; both now read −10% / +20% with 15%/10% trailing. New `tests/test_lane_invariants.py` (5 tests) pins the paper-only rails (`PAPER_ONLY`, `ORDER_EXECUTOR is None`, `MAX_CAPITAL 0.85`, refusal when either is violated) and the adopted lane contract (stop 0.10 / TP 0.20 / trailing 0.02 / 0.02, consensus 7/12, capital $6, 3% risk, $0.20–$0.85 size).

## 21 — dev_pct sourced from RugCheck creator share; RugCheck verified live (2026-12-23)

**Finding:** `dev_pct` was the one field the lane still could not source, even though the RugCheck report returns `creatorBalance` and `token.supply` in the same payload that supplies holders/top10/rug_risk. `_enrich_rugcheck` mapped three of the four usable fields and left dev_pct MISSING, so the lane's dev gate (<15%) was blocked for every candidate regardless of actual creator concentration.

**Live check:** `api.rugcheck.xyz` is key-free and returns 200 with full reports. BONK mint → report ok; enrichment: holders 2,135,425, top10_pct 40.4225, rug_risk 0.7, dev_pct 0.0 (creatorBalance/supply ≈ 0). JUP returned HTTP 400 `decode: base58: invalid base58 character` from the server — a server-side 400 on that mint, so its RugCheck-derived fields stay MISSING. Treating that as MISSING is correct rather than guessing a value.

**Change:** `_enrich_rugcheck` now sets `dev_pct = creatorBalance / token.supply * 100`, clamped 0–100, only when both fields are numeric and supply > 0; otherwise it stays absent (honest MISSING). The units cancel because RugCheck reports both in raw token units. Docstring updated to name the field and its limits.

**Tests:** 2 new in `tests/test_live_memecoins_adapter_wiring.py` (maps creator share; clamps to 100 and leaves MISSING when creatorBalance or supply is absent). Also removed a pre-existing unused `import pytest` (ruff F401).

**Suite:** `make tests` → 527 passed in 2.63s; ruff clean on touched files.

**Honest limits:** this is the creator *wallet* balance, not the largest non-pool holder, and it is 0.0 for BONK because the creator sold down — real data, but not a full dev-holdings measure. Excluding the bonding curve/pool needs the pump.fun curve PDA, a later step. `progress` and `analyst_score` remain MISSING: there is no key-free source for either, and no gate was loosened. A token can now pass holders/top10/rug_risk/dev_pct and still be blocked on progress/analyst_score — e.g. live BONK has top10 40.42 > the 30 cap, so it is correctly excluded.

## 22 — Live lane: enrichment now reaches the lane and the production pair; missing liquidity is MISSING, not 0 (2026-12-23)

**Finding:** the live scan still reported `lane_a_missing` = 10/10 for holders/top10/dev_pct/rug_risk, and `pair_fields_absent` = 10/10, even though the adapter *did* supply holders/top10/rug/dev via RugCheck + key-free RPC. Two bridges were dropping real data:

1. `build_lane_features` mapped liquidity/holders/top10/rug_risk but **not** `dev_pct`/`progress`/`analyst_score` — the lane's own gates read those, so they were MISSING before the lane ever saw them.
2. `verdict_for(c)` rebuilt the reverse-engineer row with only `asset/dexId/signature/luck/still_works/opinion`, so `round_to_pair` never saw the enrichment. The 8-bot engine and `pair_fields_absent` were auditing a pair stripped of real holders/dev/rug — that is why `HolderConcentrationBot` stood down 10/10 for "holder data missing" and why `pair_fields_absent` claimed 10/10 absent.

Also found: the DexScreener adapter coerced a **missing** liquidity to `0.0`, and a live check showed the pump.fun pair for BITE has `"liquidity": null` — so every candidate read as `liquidity_usd 0.0`, which the lane interpreted as "no liquidity" (FAIL) rather than "not measured" (MISSING).

**Change:**
- `build_lane_features` now maps `dev_pct`, `progress`, `analyst_score` (only when supplied; otherwise MISSING — never defaulted).
- New `PAIR_ENVELOPE_KEYS` in `pumpfun_paper_gate.py` (the 8 keys), shared by `round_to_pair` and a new carry block in `verdict_for`, so production and the lane audit read the same real values. Absent keys stay absent.
- `DexScreenerDataAdapter` emits `liquidity_usd=None` when DexScreener omits it (0.0 only when it genuinely reports 0).

**Tests (5 new):** `build_lane_features` maps/absent for dev/progress/analyst; `round_to_pair` carries/absent via `PAIR_ENVELOPE_KEYS`; `verdict_for` carries/absent (internals stubbed); adapter missing-liquidity → `None` → lane MISSING. Suite **534 passed**, ruff clean.

**Live re-run (`live_memecoins_scan.py --limit 10`, current code), before → after:**

| metric | before | after |
|---|---|---|
| `pair_fields_absent` holders/top10/dev/rug | 10/10 | 4/10 |
| `lane_a_missing` holders/top10/dev/rug | 10/10 | 4/10 |
| `lane_a_fails` liquidity_usd | 10/10 | 5/10 |
| `lane_a_missing` liquidity_usd | 0/10 | 5/10 |

`qualified_production` / `qualified_lane_a` remain **0** — and that is a **data-availability result, not a threshold change**: `progress` and `analyst_score` are still 10/10 MISSING (RugCheck does not provide them; no key-free source chosen yet), `holder_addresses`/`buyer_wallets`/`wallets` are 10/10 (Birdeye holder detail is key-gated), and 5/10 have no liquidity from DexScreener. `top10_pct` still fails 6/10 and `buys_5m` 5/10 on real observed values. `SCREEN_A_GATES`, the freeze lock, `CONSENSUS_MIN_BOTS`, `PAPER_ONLY`, and `ORDER_EXECUTOR = None` were not touched.

**Honest limits:** the lane now reports *what is missing* instead of fabricating passing numbers, and the production pair carries what the adapter measured — but it still cannot qualify anything until the definition decisions for `progress` (pump.fun curve progress) and `analyst_score` (which scorer) are made and wired, and either a Birdeye key or another holder-detail source is supplied. That is the next step; it is a definition + source decision, not a code fix.

**Suite:** `make tests` → **534 passed** (5 new), `ruff check` clean on all touched files.

## 23 — Repo health check: docs/spec drift on the active lane exits (2026-12-23)

**Check run (user: "check my repo because its not working"):** `make tests` 534 passed, `ruff check .` clean, `compileall` clean, `make check-repo` green (26 guard tests + 5 TS consensus tests), `run_paper.py --iterations 100` runs paper-only and exits 0, `live_memecoins_scan.py --limit 5` exits 0 and writes its JSON (22 KB). No runtime breakage — but the check surfaced a **documentation/defaults drift**, not a failing test.

**What was actually wrong:**
1. `lanes/memecoins/lane.json` was correct — risk is **nested** (`risk.stop_pct` etc.), so a flat `lane["stop_pct"]` raises `KeyError`; that was a lookup mistake, not a repo bug. Values: stop 0.10, trailing 0.02, trigger 0.02, TP 0.20.
2. `README.md` (active lane configs) and `ARCHITECTURE.md` (same) still said **−20% stop / 15% trailing / 10% trigger / +8% TP** — the pre-adoption values. `README.md`'s summary table said 15%/10% trailing. Both contradicted `lane.json`.
3. `papercore/spec.py` loader defaults were still **0.20 / 0.15 / 0.10**, so a lane that omits risk keys would silently fall back to the old exits — the exact drift the lane.json change was meant to end.

**Fix:** spec defaults now 0.10 / 0.02 / 0.02; new test `test_spec_defaults_match_adopted_lane` builds a lane with an empty `risk` block and asserts the loaded spec matches the adopted values (so the fallback can't drift again); README/ARCHITECTURE active-lane lines now read −10% / 2% / 2% / +20%, and the ARCHITECTURE v10 row labels the old numbers as historical v10 with the current lane.json noted.

**Suite:** `make tests` → **535 passed** (1 new), `ruff check .` clean, tree clean and pushed.

## 24 — Live lane verdicts split: pending (data gap) vs failed (real gate), reason prefers fail (2026-12-23)

**Finding:** with the §22 fixes in place, a live run still couldn't tell "we don't have the data" from "this token failed a gate" in the table: `audit_entry_gate` set `reason` to the first MISSING key even when a real FAIL existed, so a token failing `top10_pct` could print `missing:liquidity_usd` and look like a data gap. The aggregate also folded missing+failed tokens into one bucket, hiding why 0 qualified.

**Live re-run (`--limit 5`, current code):**
- HEADCAT, Farmooor: real FAIL `top10_pct` (largest holders > 30%) plus MISSING `liquidity_usd` — failed, not pending.
- 3× SINGULARITY: real FAIL `liquidity_usd` ($4.4k/$10.8k/$4.4k, all < $50k) plus MISSING `progress`/`analyst_score`.
- `qualified_lane_a` 0, `lane_pending` 0, `lane_failed` 5. Correct: a token with a real fail must not be reported as pending.

**Change:**
- `audit_entry_gate` tracks `first_fail` and `first_missing` separately and returns `reason = first_fail or first_missing` — a real failure is the headline; a data gap is only the headline when nothing failed.
- `run_candidate` stamps `lane["pending"] = (not ok and not fails and missing)`; `aggregate` counts `lane_pending`/`lane_failed` separately (a record with any fail is `lane_failed`, never `lane_pending`).
- Verbose lane column shows `FAIL:<key>+MISSING` or `PENDING:<keys>` so the table matches the JSON.
- New tests: reason prefers fail over missing; aggregate pending vs failed. README gains a "Live memecoins observation scan" subsection defining qualified/failed/pending and the $50k pre-graduation liquidity behavior.

**Suite:** `make tests` → **537 passed** (3 new), `ruff check .` clean.

**Honest limits:** the live lane still cannot qualify anything without real `progress`/`analyst_score` sources and, for pump.fun bonds pre-graduation, a DEX pair; 0 qualified is the correct conservative output, not a bug to paper over. Do not lower the $50k floor or the 10–72 progress band to manufacture qualification.

## 25 — progress/analyst_score: spec + real availability probe (2026-12-23)

**Finding:** the lane ingests cross-chain DexScreener candidates (9 of 10 Solana, including pumpswap and pump.fun), not only pump.fun. `holders` is Birdeye-only (needs `BIRDEYE_API_KEY`). The key-free `top10`/`rug_risk` helpers exist and are unit-tested with mocked RPC, but the public mainnet endpoint returns HTTP 429 (and `-32601 Method not found` for getAccount), so live top10/rug are MISSING in this environment. `progress` and `analyst_score` have no source at all.

**Delivered (no gate change):**
- `docs/DATA_SOURCES.md` — per-field sources, MISSING rules, progress spec (pump.fun curve only; age/liquidity proxy rejected; PDA/formula must be confirmed before wiring), analyst spec (external option vs desk deterministic proposal; calibration mandatory; provisional field, never the gate input), implementation plan, decisions needed.
- `scripts/probe_data_sources.py` — read-only, prints LIVE/MISSING/NO_SOURCE per field, never prints keys, `--json` output. Returns exit 0 with honest gaps.

**Probe (real run):** XMAS (solana/pumpswap) — liquidity $23,905.40, buys_5m 929, volume_24h 202,657 LIVE; holders MISSING (no Birdeye key); top10_pct/rug_risk MISSING (public RPC 429 / method not found); progress/analyst NO_SOURCE; wallets MISSING. `qualified_lane_a` remains 0 — correct.

**Next:** your decisions: desk scorer vs external analyst service; Birdeye key yes/no; progress route (confirm PDA/layout/formula against a live curve) or defer. Until then the lane stays MISSING on `progress`/`analyst_score`, and the probe is the tool to re-check whenever keys/endpoints change.

## 26 — desk scorer relocated; RugCheck is key-free for holders/top10/rug_risk (2026-12-23)

**Finding (upgrades §25):** `scripts/probe_data_sources.py` now enriches via the key-free RugCheck adapter (`_enrich_rugcheck`), which populates `holders`, `top10_pct` and `rug_risk` — not just `dev_pct` as §22 implied. Real token KEKIUS (solana/pumpswap): holders 79, top10 99.9082, rug_risk 3.3 all LIVE with no `BIRDEYE_API_KEY`. So holders/top10/rug no longer need Birdeye; the only remaining NO_SOURCE is `progress` (no pump.fun curve reader wired) and `wallets`.

**Delivered (commit `62eaf17`):**
- Moved `_desk_analyst_score` from `lanes/memecoins/lane.py` to `pumpfun_desk_simulator.py` (single source of truth) so the probe can import it without the `papercore/__init__` → `lanes` → `lane.py` circular import. Lane imports it from there.
- Probe computes `analyst_score` via the desk scorer when all inputs exist; if `top10_pct`/`rug_risk` are missing it reports PENDING rather than defaulting them (defaults would fabricate score inputs).
- 4 new regression tests in `tests/test_live_memecoins_scan.py`: scorer identity (same object in lane+simulator), healthy 0.945 / weak 0.285 vs 0.60 threshold, bounds/clamping/3-decimal rounding, and lane fills analyst_score after gates pass.
- `make tests` 541 passed, `ruff check .` clean.

**Correction to §25's "holders Birdeye-only":** wrong — RugCheck key-free covers holders/top10/rug_risk. Birdeye is no longer required for the lane gates. `progress` remains the only true gap blocking qualification; `wallets` is not a gate.

**Next:** wire `progress` from the pump.fun bonding curve (PDA layout + formula must be confirmed against a live curve first), or defer and keep PENDING. No other blocker.

## 27 — production scan confirmed: RugCheck key-free fills holders/top10/rug live (2026-12-23)

`live_memecoins_scan.py` → `fetch_real_candidates()` → `_enrich_rugcheck` already wires key-free RugCheck. Verified on real pump.fun/pumpswap tokens (10-candidate run): holders 76, top10 99.9082, rug_risk 3.3 all LIVE from RugCheck (no Birdeye key), and the lane **correctly fails** bad tokens on real grounds — KEKIUS/COINMAS/POPCAT/BTCC fail `top10_pct`/`rug_risk`/`liquidity_usd`/`buys_5m`. EQUI shows holders MISSING only when RugCheck omits `totalHolders` — honest MISSING, not fabricated. `HolderConcentrationBot` stands down 10/10 in that run partly on EQUI's absent totalHolders.

**Genuine remaining gaps (NOT fabrication bugs):**
- `progress` — no source wired; needs pump.fun bonding-curve PDA + formula, confirmed against a live curve and a working RPC (public mainnet: HTTP 429 / `-32601 Method not found` for getAccount). Do NOT proxy age/liquidity.
- `analyst_score` — correctly MISSING when a token fails real gates before the analyst gate is reached (the lane computes it only after all real gates pass). This is intended ordering, not a bug.

**Tests added (commit `021bb63`, 543 total, ruff clean):** build_lane_features reads RugCheck holders/top10/rug and marks absent ones MISSING (never defaulted); progress/analyst_score never fabricated.
