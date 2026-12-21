# Research notes — index

Dated, source-anchored notes for observations that did **not** become a change to
the frozen paper target. For the x20 lane, use `research/x20/` and
`research/x20/ADR-001.md` instead; that lane is frozen at 20 matrix rows / 10
unique sources.

## Index

| Note | Date | Source | Why it matters | Status |
|---|---|---|---|---|
| [yuruyurau-2026-12-05.md](yuruyurau-2026-12-05.md) | 2026-12-05 | yuruyurau/sketch — p5.js sketch manager/CLI | Engineering/UX reference: local control plane, record/sheet spinners, package split. No trading data or order path. | Observed; docs link only |
| [agent-desktop-2026-12-04.md](agent-desktop-2026-12-04.md) | 2026-12-04 | 0xzouzou / Vercel Labs agent-desktop — v1.0.1 | Engineering reference: accessibility-tree snapshot, stable refs, re-snapshot verification, no model inside. Same pattern as Hermes computer-use; no trading data or order path. | Observed; docs/LEARNINGS + onboarding guard |
| [2026-12-04-kaijucode-animation-repos.md](2026-12-04-kaijucode-animation-repos.md) | 2026-12-04 | kaijucode — 20-entry animation/3D/video library list for AI coding agents (19 unique; Lenis duplicated) | General animation/visualization reference; no trading data or order path. | Observed; docs/LEARNINGS + onboarding guard |
| [2026-12-06-pmetatrader-meteora-dlmm-lp/README.md](2026-12-06-pmetatrader-meteora-dlmm-lp/README.md) | 2026-12-06 | PMetaTrader post `2129368341139865960` — "Meteora DLMM LP \| 30 → 567 SOL in 83 days" | Third-party LP-bot decomposition: 2,075 positions, +1,208 fees / −1,074 price / +134.4 position P&L / ~31 swap costs / +81 net; 50.13% win rate; 456 SOL profile gap; the 90% / 80-pool / $6.61 card is rejected. | Observed; 13 lane tests + x20 guard; LEARNINGS.md + analysis; no x20 change |
| [athrix-codes-2026-12-06.md](athrix-codes-2026-12-06.md) | 2026-12-06 | Athrix ☄️ (@athrix_codes) post `2129528247784481018` — "holy f\*ck how is this even opensource!?" → obsidianui.dev | React + Tailwind component library (ObsidianUI); poster calls it open source, but the page shows no repo/license. UI/component product only — no market data or order path. | Observed; no repo change |
| [2026-12-06-rgk-degen-grokbot-gain.md](2026-12-06-rgk-degen-grokbot-gain.md) | 2026-12-06 | @rgk_degen post `2129535724789629262` — "I GAVE GROK BOT $1 AND DIDN'T TOUCH IT FOR 72 HOURS" ($1 → $24.31 → $949.12 → $40,937.09, 105 flips, 10/12 consent) | 12 role prompts around one Grok, not 12 independent models; no agent/prompt/ledger evidence. Day-1 arithmetic is +2,331%, not the +2,431% label; the 7-day companion says 1,882/2,728 = 69.0%, not 90%, and 43B volume for 7 days is below the 110B 3-day figure; the 17-account table totals 0.269 SOL, not 44.82 SOL. Observe only; no paper threshold change. | Observed; docs/LEARNINGS + onboarding guard; no paper change |
| [2026-12-13-0xfrogify-stanford-grokbot.md](2026-12-13-0xfrogify-stanford-grokbot.md) | 2026-12-13 | @0xFrogify post `2132151009371672939` — "Stanford professor AI beat 93% of traders by 600%" + GrokBot 6-page crypto paste | 93%/600% is a real Stanford GSB quote about ~3,300 US equity mutual-fund managers, 1990–2020, quarterly tweaks, park in an index fund. The post relabels managers as traders, weekly crypto, BTC parking, and $10K/mo. 17.1/2.8 = 6.107×. Observe only; do not paste the prompt. | Observed; docs/LEARNINGS + onboarding guard; no paper change |
| [2026-12-14-0xgenai-hrundel75-jurors-absorption.md](2026-12-14-0xgenai-hrundel75-jurors-absorption.md) | 2026-12-14 | @0xGenAi post `2131456227590705183` (8 jurors, 6/8, -11% stop, $60→$2,604 anecdote) + @Hrundel75 post `2132666155454095361` (5-agent desk, leave-one-out absorption, permanent journal) | What transfers: juror review rubric, sell-test gate, absorption veto, journal. What does not: 43x/67% anecdote, video-only prompt, quorum changes. Repo gaps: `HolderConcentrationBot` ignores holder fields; `RealMarketBuilder` overwrites observed holders/top10/dev/age with fabricated defaults; `dev_wallet_exit` is 64/64 false; no append-only journal. Proposed P0 data-path fix + P1 gates/journal; no paper code change today. | Observed; docs/LEARNINGS + note; no paper change |
| [2026-12-20-lumixsv-grokbot-prompt-claim.md](2026-12-20-lumixsv-grokbot-prompt-claim.md) | 2026-12-20 | @lumixsv post `2134629899507740854` — "$50 → $4,481.15 by 6:30am," 17 trades/16 green, 23,278 checks/23,261 thrown out, 8 agents/5 gates, -12% stop/30% trail/x18 launch exit | The OSTR example reconciles exactly: $124.13 × 18 − ≈$44.46 fees = net proceeds; $303.33 − $124.13 + net = $2,369.08. But only two trades are itemized, "8 agents" is not defined as independent models, the launch carve-out (x18 vs 30% trail) is ambiguous, and the 50% sizing is not shown (the example is 40.92% of balance). Observe only; do not paste the article prompt. | Observed; docs/LEARNINGS + onboarding guard; no paper change |
| [2026-12-20-oleksa-trader-gift-bot-claim.md](2026-12-20-oleksa-trader-gift-bot-claim.md) | 2026-12-20 | @OLeksa_trader post `2134778031793140024` — "$40 → $1,186.42," 14 trades/12 green/2 at -18%, 60% of free cash, original $40 protected, $1,150 target auto-shutdown, FOMO controlled through Chrome | The balance snapshots are monotone and the 14/12/2 counts add up, but only Fireball is itemized; the 60%-of-free-cash rule conflicts with "compound everything else"; the -18% stops have no sizes; the $1,150 target vs $1,186.42 final is not reconciled; the article title's $127,340 is a different marketing claim; the referral link is a promo. Observe only; no paper change. | Observed; docs/LEARNINGS + onboarding guard; no paper change |

## How to add a note

1. One note per source or one coherent observation. Name the file
   `YYYY-MM-DD-<slug>.md` and put the date in the filename and heading. If the
   lane needs several artifacts (source card, analysis, dashboard JSON/screenshot),
   use a directory named `YYYY-MM-DD-<slug>/` with a `README.md` index instead.
2. Record: source URL/post ID, observed UTC time, the exact text you used, and
   the commit/tag you inspected. If the source is a repo, pin the commit or tag.
3. Separate **facts** (diffstat, file counts, commit SHA) from **interpretation**
   (why it might matter to LYTA).
4. Give a verdict: adopt / adapt / observe / reject. If it is not actionable for
   the paper desk, say "no repo change" explicitly.

5. Keep the frozen x20 invariant. If you want a new source inside x20, add a
   separate lane or expand to an explicit 22/11 target with a validator change;
   do not silently break 20/10.

## Triage rule (learned 2026-12-06)

- A source's own claim is not a fact. If it says "opensource", "free money", or
  "proven edge", record it as a claim and mark it unverified unless the repo,
  license, or data proves it.
- If the observation cannot change the paper desk (no market data, no order
  path, no signal mapping), the verdict is **observe only** and the change is
  **docs only**: note + index + onboarding link + a regression test so it stays
  discoverable. Do not let an unverified "this is open source" framing promote
  it into an action.
- Every note must be reachable from `GET_STARTED.md`, `research/notes/README.md`,
  and `LEARNINGS.md`, or the discovery test fails.

## Cross-links

- x20 lane: `research/x20/ADR-001.md`
- Weekly summary: `LEARNINGS.md`