# LEARNINGS — what the recent research changed

**Status:** local update, observation only. No trades, no wallets, no signing. Repo update: research lane committed to `phase2-paper`.
**Updated:** 2026-12-05
**Scope:** x20 research lane (20 rows / 10 sources) + the yuruyurau/sketch post.

## TL;DR

- The x20 lane produced **1 adopt, 7 adapt, 6 observe, 6 reject**. The single adopt is a process/harness pattern: package repeatable workflows, run them with the same verifier, and record evidence before marking a task done. None of the ten sources provides an audited P&L ledger, executable LYTA code, or a reproducible trading edge.
- The yuruyurau/sketch post is about a **p5.js sketch manager/CLI**, not a trading product. HEAD `de0221f` is a small UX patch (spinners and progress strings) after 20 commits / +1,588/-397 since `v0.1.14`, and 37 commits / +4,165/-2,501 since `v0.1.10`. Its transferable lesson is a clean local control plane, not a trading signal.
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

## 3. What this update changes in the repo

- `GET_STARTED.md` — adds a "What we learned" pointer to this file and the dated note.
- `research/notes/yuruyurau-2026-12-05.md` — standalone source note with the post metadata, diffstats, spinner details, repo state, and verdict.
- `research/notes/README.md` — index and note-writing rules.
- `research/x20/` — the full lane: `matrix.csv`, `sources.json`, `validator.py`, `build_report.py`, `REPORT.md`, `ADR-001.md`.

## 4. Open reconciliation (do not mix)

The repo has two simulator tracks:

- `paper_desk_simulator.py` — the active 7/12, 0.05 SOL paper observer per `GET_STARTED.md` and `lyta-grok-desk/paper.toml`.
- `pumpfun_desk_simulator.py` — the legacy 100x/600-SOL adapter; in the current tree it is still the file that defines `TelegramAlert`.

The docs mix them: the README Phase 2 status still names the legacy file, and the Telegram wiring block also names it. The ADR-001 reconciliation caveat already says the frozen local desk is 7/12, 0.05 SOL, 3% risk, -35%/+50%, while the Circuit prompt memory says 5+ consensus and $0.20–$0.85. Do not describe the platform prompt as byte-for-byte identical. Finish the migration and add a test that fails if the active config drifts.