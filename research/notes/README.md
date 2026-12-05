# Research notes — index

Dated, source-anchored notes for observations that did **not** become a change to
the frozen paper target. For the x20 lane, use `research/x20/` and
`research/x20/ADR-001.md` instead; that lane is frozen at 20 matrix rows / 10
unique sources.

## Index

| Note | Date | Source | Why it matters | Status |
|---|---|---|---|---|
| [yuruyurau-2026-12-05.md](yuruyurau-2026-12-05.md) | 2026-12-05 | yuruyurau/sketch — p5.js sketch manager/CLI | Engineering/UX reference: local control plane, record/sheet spinners, package split. No trading data or order path. | Observed; docs link only |

## How to add a note

1. One note per source or one coherent observation. Name the file
   `YYYY-MM-DD-<slug>.md` and put the date in the front matter.
2. Record: source URL/post ID, observed UTC time, the exact text you used, and
   the commit/tag you inspected. If the source is a repo, pin the commit or tag.
3. Separate **facts** (diffstat, file counts, commit SHA) from **interpretation**
   (why it might matter to LYTA).
4. Give a verdict: adopt / adapt / observe / reject. If it is not actionable for
   the paper desk, say "no repo change" explicitly.
5. Keep the frozen x20 invariant. If you want a new source inside x20, add a
   separate lane or expand to an explicit 22/11 target with a validator change;
   do not silently break 20/10.

## Cross-links

- x20 lane: `research/x20/ADR-001.md`
- Weekly summary: `LEARNINGS.md`