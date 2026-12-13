# LEARNINGS — what the recent research changed

**Status:** local update, observation only. No trades, no wallets, no signing. Repo update: research-lane docs + discoverability tests (local commit; not pushed).
**Updated:** 2026-12-13
**Scope:** x20 research lane (20 rows / 10 sources) + the yuruyurau/sketch post + the agent-desktop external tool note + the Kaiju animation-repos list + the Athrix / ObsidianUI note + the @rgk_degen 12-agent post, its 7-day companion, and the 17-account 7-day loop + the @0xFrogify Stanford/GrokBot wrap.

## TL;DR

- The x20 lane produced **1 adopt, 7 adapt, 6 observe, 6 reject**. The single adopt is a process/harness pattern: package repeatable workflows, run them with the same verifier, and record evidence before marking a task done. None of the ten sources provides an audited P&L ledger, executable LYTA code, or a reproducible trading edge.
- The yuruyurau/sketch post is about a **p5.js sketch manager/CLI**, not a trading product. HEAD `de0221f` is a small UX patch (spinners and progress strings) after 20 commits / +1,588/-397 since `v0.1.14`, and 37 commits / +4,165/-2,501 since `v0.1.10`. Its transferable lesson is a clean local control plane, not a trading signal.
- The agent-desktop post is a Vercel Labs accessibility-tree computer-use CLI (`v1.0.1`, ~28.1k stars). It uses stable refs and re-snapshot verification — the same pattern as Hermes `computer-use` — and is an engineering reference only. No paper-desk change.
- The Kaiju post is a 20-entry list (19 unique repositories; `darkroomengineering/lenis` duplicated) of animation, 3D, video, and data-visualization libraries for AI coding agents. It is a general frontend/visualization reference, not a trading signal; no paper-desk change.
- The Athrix post is a one-line hype post about **ObsidianUI**, a React + TypeScript + Tailwind component library built by Atharva (@athrix_codes, 16). The "how is this even opensource?!" framing is unverified — the page shows no repo URL or license. It is a UI/component product with no market data or order path: observe only, no repo change.
- The @rgk_degen post is a self-reported 12-agent, zero-touch gain story: $1 → $24.31 → $949.12 → $40,937.09 in 72 hours, 105 flips, 60 "no," 11 red, 10/12 consent. The dollar levels are arithmetically consistent (day 1 is +2,331%, not the +2,431% label), but the companions fail internal checks: the 7-day post says 1,882/2,728 = 69.0%, not 90%, and 43B volume for 7 days is below the 110B 3-day figure; the 17-account table totals 0.269 SOL, not 44.82 SOL. "12 agents sit around one Grok" is one model with 12 role prompts, not an independent ensemble, and no ledger is public. The controlled Nof1 Alpha Arena result (Grok ~58% down on $10,000 over 14 days) is the counterweight. Observe only; no paper-desk or threshold change.
- The @0xFrogify post wraps a real Stanford GSB 93%/600% quote (deHaan/Noh/Lee/Liu; ~3,300 US equity mutual-fund managers, 1990–2020, quarterly edge tweaks, 10 buckets, park in an index fund) as a weekly crypto GrokBot paste with BTC parking and `$10K/mo`. 17.1/2.8 = 6.107×. The six-page instruction is not a replication. Observe only; no paper-desk change.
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

**Repo update:** lane README + analysis + JSON + image; notes index row and directory-note rule; 13 new tests in `tests/test_meteora_lp_research.py` (12 arithmetic + 1 x20 guard); README two-track note and layout labels, README full-suite count 178 → 214; `docs/ROADMAP.md`, `docs/README.md`, `GOVERNANCE.md` `tests/` 192 → 205 and the lane row. `tests/` **205 passed** (192 pre-existing + 13 new); `make tests` **214 passed** (adds 9 paper-desk adapter tests); x20 unchanged at 20 rows / 10 sources, 0 warnings. No commit, no push, no capital. The active 7/12, 0.05 SOL, 3% risk, -35%/+50% paper rules are frozen; the post's 50.13% is not a trading signal. Suite-growth note: by the 2026-12-06 RGK note the suite had grown to 231 pre-existing tests, so the final counts are `tests/` **234** (231 + 3 new) and `make tests` **243** (240 + 3 new); the PMetaTrader lane's own 205/214 figures remain accurate at its landing point.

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

## 8. @0xFrogify Stanford / GrokBot wrap (2026-12-13)

**What it is:** X post `2132151009371672939` selling a six-page GrokBot crypto workflow as "the same logic" as a Stanford professor AI that "beat 93% of traders by 600%."

**What checks say:** the 93%/600% line is a real Stanford Report / GSB quote about Ed deHaan et al.'s *Shadow Price of Public Information* write-up: ~3,300 diversified US equity mutual-fund managers, 1990–2020, one quarterly tweak, 10 buckets, park the worst in an **index fund**. Humans $2.8M quarterly alpha; AI $17.1M; 17.1/2.8 = **6.107×**. The post then swaps managers→traders, quarterly→weekly crypto, index fund→BTC, and adds `$10K/mo` plus "tag your GrokBot." That is a funnel. The 10-bucket / risk-kill / human-approve shape is already this desk.

**Verdict:** Observe only. Do not paste the six-page instruction. No paper-desk or threshold change; no x20 change.

**Repo update:** new `tests/test_frogify_stanford_note_discoverability.py` (3 tests), note + notes index + LEARNINGS + GET_STARTED. Suite grows to `tests/` **237** / `make tests` **246**. Local commit; not pushed.
