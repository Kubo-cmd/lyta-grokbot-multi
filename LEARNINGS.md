# LEARNINGS — what the recent research changed

**Status:** local update, observation only. No trades, no wallets, no signing. Repo update: research lane committed to `phase2-paper`.
**Updated:** 2026-12-05
**Scope:** x20 research lane (20 rows / 10 sources) + the yuruyurau/sketch post + the agent-desktop external tool note + the Kaiju animation-repos list.

## TL;DR

- The x20 lane produced **1 adopt, 7 adapt, 6 observe, 6 reject**. The single adopt is a process/harness pattern: package repeatable workflows, run them with the same verifier, and record evidence before marking a task done. None of the ten sources provides an audited P&L ledger, executable LYTA code, or a reproducible trading edge.
- The yuruyurau/sketch post is about a **p5.js sketch manager/CLI**, not a trading product. HEAD `de0221f` is a small UX patch (spinners and progress strings) after 20 commits / +1,588/-397 since `v0.1.14`, and 37 commits / +4,165/-2,501 since `v0.1.10`. Its transferable lesson is a clean local control plane, not a trading signal.
- The agent-desktop post is a Vercel Labs accessibility-tree computer-use CLI (`v1.0.1`, ~28.1k stars). It uses stable refs and re-snapshot verification — the same pattern as Hermes `computer-use` — and is an engineering reference only. No paper-desk change.
- The Kaiju post is a 20-entry list (19 unique repositories; `darkroomengineering/lenis` duplicated) of animation, 3D, video, and data-visualization libraries for AI coding agents. It is a general frontend/visualization reference, not a trading signal; no paper-desk change.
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
- `research/notes/README.md` — index and note-writing rules; now carries the agent-desktop and Kaiju rows.
- `research/x20/` — the full lane: `matrix.csv`, `sources.json`, `validator.py`, `build_report.py`, `REPORT.md`, `ADR-001.md`.

## 6. Open reconciliation (do not mix)

The repo has two simulator tracks:

- `paper_desk_simulator.py` — the active 7/12, 0.05 SOL paper observer per `GET_STARTED.md` and `lyta-grok-desk/paper.toml`.
- `pumpfun_desk_simulator.py` — the legacy 100x/600-SOL adapter; in the current tree it is still the file that defines `TelegramAlert`.

The docs mix them: the README Phase 2 status still names the legacy file, and the Telegram wiring block also names it. The ADR-001 reconciliation caveat already says the frozen local desk is 7/12, 0.05 SOL, 3% risk, -35%/+50%, while the Circuit prompt memory says 5+ consensus and $0.20–$0.85. Do not describe the platform prompt as byte-for-byte identical. Finish the migration and add a test that fails if the active config drifts.