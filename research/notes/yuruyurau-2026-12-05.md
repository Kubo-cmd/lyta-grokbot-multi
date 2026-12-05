# yuruyurau/sketch — change note (2026-12-05)

Source: [@yuruyurau](https://x.com/yuruyurau) / ア, post `2128883035777196286` (2026-12-04 16:04 JST).
Text: "https://t.co/LTrseyTGpf どれだけ変わったのか。" → `github.com/yuruyurau/sketch`.

This is a standalone observation. It does **not** change the frozen x20 target
(20 matrix rows / 10 sources) or its validation results.

## Repo state

- MIT license, single author `yuruyurau`, 63 commits, 19 tags, `main` only.
- Latest commit `de0221f` — "feat: add spinners to record and sheet modes"
  (`2026-12-05 00:19:30 +0900` = 16:19:30 UTC on 2026-12-04).
- 50 tracked files; README is 230 lines (English and Japanese).

## How much changed

| Range | Commits | Files | +/- |
|---|---:|---:|---:|
| `v0.1.14..v0.1.18` | 20 | 26 | +1,588 / -397 |
| `v0.1.10..v0.1.14` | 17 | 23 | +2,901 / -2,428 |
| `v0.1.10..v0.1.18` (combined) | 37 | 34 unique | +4,165 / -2,501 |

The latest commit alone is small: 7 files, +134/-31. It adds a reusable
`internal/util/spinner.go` with a mutex-protected message, `-`/`\`/`|`/`/` frames,
and a `sync.Once` stop; wires it into record startup, canvas wait, frame
advancement, frame progress, finalization, and sheet progress/montage waits.
It also tightens progress strings (`captured: %d/%d`, `%d/%d %s` instead of
`[%d/%d]`) across the Default/English/Japanese maps and converts a counter loop
to `for range 40`.

## What the tool is

A CLI for managing and editing p5.js sketches. It is not a trading or market-data
product. Modes: `today`, `fuzzy`, `exact`, `file`, `add`, `record`, `build`,
`sheet`, `config`.

- Local p5.js server with SSE live reload and fsnotify file watching.
- `record`: Chrome headless via chromedp + ffmpeg; config for fps, duration,
  start offset, CRF, codec, preset, pixel density, timeouts, retries.
- `build`: bundle a sketch into static HTML; Bun for `.mod.js`.
- `sheet`: capture frames and make an ImageMagick contact sheet.
- Search: `fd` for filenames, ripgrep for content lines, `fzf` for filtering and
  preview; respects `.gitignore`/`.ignore`; supports `fzfSort`
  (`mtime+`, `mtime-`, `name+`, `name-`).
- Multi-select and back/quit navigation for record/sheet/build; `Ctrl+Q` exits.
- Japanese/English UI strings; `lang` and `fzfSort` added to config/docs.

Recent trend: package split (`main` → `internal/*`), multi-select, back/quit
navigation, fzf menu styling, i18n, and this latest spinner UX pass. The core
workflow (pick sketch → open editor/server → preview → record/build/export) is
the same; the change is depth, reliability, and polish.

## LYTA verdict

**Reject for trading-desk changes; observe as an engineering/UX reference only.**

No market data, no order path, no execution, no evidence of a trading edge. The
transferable pattern is a small local control plane: one binary, explicit
`config.json`, fast `fzf`-based selection, multi-select, clear lifecycle keys
(back/quit/Ctrl+Q), localized errors, and spinners for long operations. That is
worth remembering for internal tooling or demo capture; it is not a pump.fun or
Circuit signal.

Next step: none for the paper desk. If the user wants this source inside a matrix,
add it as a separate lane or expand x20 to 22 rows / 11 sources with an explicit
decision — do not silently break the 20/10 invariant.