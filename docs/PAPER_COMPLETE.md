# PAPER_COMPLETE — v3 historical design doc

> **Historical v3 (2026-11-02).** Current v10 is paper-only and the repo is public
> on `phase2-paper`. Current exits are −18% trigger / 15% trailing in
> `paper_desk_simulator.py` and −20% / 15% / 10% / +8% in `lanes/*/lane.json`.
> The −35% / +50% below is the tightened OpenBot gate table, not the active lane
> exit. Treat this as architecture history, not a live configuration.

**This run is observation only. No trades executed.**

**Status at the time:** Local paper freeze, not live, not published. Current active
restore target is Tightened **7/12** (`stop_loss_pct` 35, `take_profit_pct` 50,
skip >100% 1h, liquidity ≥ $50k). The v3 freeze list below is historical.

## Council

- ALLOW: this paper freeze
- DENY: live capital, sniping, Pelosi/forex live, cron, git push / OSS publish, H03

## Frozen rules (Paper Observer v3 — the "bet" for the grokbot trading desk)

| Rule | v3 (historical) | Current v10 |
|---|---|---|
| Continuous screening | yes | yes |
| LONG-only | yes | yes |
| Entry window | 8%–70% curve progress | 10%–72% |
| Minimum activity | 15 wallets / 3 buys / 30 holders | 15 wallets / 4 buys / 30 holders |
| Concentration | top 10 ≤ 30% | top 10 ≤ 30% |
| Developer holdings | ≤ 15% | ≤ 15% |
| Rebuys | off | off |
| Exits | 50% at 2x, 100% remainder at 3x | staggered opt-in 50% @1.5x + remainder @2.5x |
| Trailing exit | 2.5x after 15% drawdown | 15% trailing from peak |
| Stop-loss | 0.10x (−90%) trigger only | 0.82x (−18%) trigger only |
| Stale/dead exits | 120s / 300s | 90s / 240s |
| Hold through graduation | yes | yes |
| Slippage | 15% entry / 5% exit | 15% entry / 5% exit |
| Mint/freeze authority revoked | required | required |
| Risky extensions | blocked | blocked |
| Max pool fee | 4% | 4% |
| Trading hours | 24/7 | 24/7 |
| Session P&L limits | off | off |
| User paper capital / risk / sizing | $6 · 3% · $0.20–$0.85 · 5x · paper-only | $6 default · 3% · 0.05 SOL (v10) or $0.20–$0.85 (lanes) · paper-only |

## What "done" was

The v3 desk was **paper-complete on this machine**:

- `paper_desk_simulator.py` — Paper Observer v3 simulator (continuous screening, long-only)
- `STRATEGY_FINALIZE.md` — the "bet" document
- Paper prompts under `lyta-grok-desk/` (Paper paper, paper/paper, paper exit prompts)

## What "done" is not

- Not a money-maker. Early v3 paper results: **2 closed positions, both losses,
  −0.030125731 SOL (−30.55%)** realized. Both closed on the `bc_drop` rule, not the
  0.10x stop-loss.
- At the time this doc was written, `origin` was private. The repository is now
  public (MIT) on `phase2-paper`; the MIT text is tracked and applicable.
- Not Pelosi copytrading. Not forex. Those remain **PARKED**.
- 2 positions is **below the 20-position evidence floor**. The v3 version was left
  unchanged while gathering a larger sample. Fine-tuning decisions were made later
  in v10/lanes.

## Next at the time

1. Extended paper run: gather 20+ positions before any fine-tuning
2. After paper window: compare rejection gates, exit reasons, and realized results
3. Then revisit MIN_LIQ $50k→$20k if needing more trades

Artifact: (experimental paper-run artifact — not part of the open-source repo)

artifact_sha256: `dfa1018366e516024f4cfd07d711a9f8528c04f7f645b9504c29e2cf9fe7e34c`

cost_usd: 0.00

EVIDENCE PENDING — PATTERN NOT YET ESTABLISHED (historical v3)