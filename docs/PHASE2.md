# Phase 2 Activation Recipe (pump.fun paper)

> **Scope:** paper-only simulation. No real trades, no wallet import, no signing,
> no live capital. Telegram is OFF for the active observer. Zero-burn.

## What Phase 2 is

The 12-agent OpenBot desk (SCOUT/FILTER/ANALYST/DEV_WATCH/CONVICTION/MOMENTUM/
SCALPER/CONTRARIAN/TREND/RESEARCHER/PORTFOLIO/EXECUTOR) plus the paper BTC/ETH
agent. Phase 2 is the pump.fun market surface; it stays offline until you say
`pumpfun`.

## Current implementation (2026-12-16)

There are three distinct tracks. They must not be treated as one config:

| Track | Consensus | Size | Exit rules | Notes |
|---|---|---|---|---|
| `paper_desk_simulator.py` (active v10) | 7/12 | 0.05 SOL buy, $6 default | −18% stop trigger / 15% trailing from peak | Tightened gates also require −35% SL / +50% TP validation |
| `run_paper.py` + `lanes/*/lane.json` (4-lane pass) | 7/12; spot 5/12 | $0.20–$0.85 per trade, $6.00 per lane | −20% stop / 15% trailing / 10% trail trigger / +8% TP | 160 ticks, 100 bps entry/exit + $0.001 flat, 3% risk, leverage 1–2 |
| OpenBot `paper.toml` + `_paper_agent.ts` | 7/12 | micro sizing, 3% risk | −35% SL / +50% TP | $100 paper pool; gate table, not the $0.05 simulator |
| Legacy `paper_run.py` | 5/12 | $6.00 | legacy rules | Phase 1 runner; `CONSENSUS_MIN=5`; not the current lane gate |

The `$0.20–$0.85` executor and the 7/8 Phase 3 gate are Circuit platform prompt
memory / a separate experiment. They are not byte-for-byte equivalent to any
repo track; see `research/x20/ADR-001.md`.

## Activation

1. Say `pumpfun` (Phase 2 is not active until that word is given).
2. Keep the active observer paper-only: no wallet import, no signing, no live trades.
3. Telegram stays OFF for the active lane. The legacy
   `pumpfun_desk_simulator.py` is the only file with TelegramAlert, and it is the
   100x/600-SOL comparison adapter. Do not wire it for the active observer.

## Commands

```bash
# Active v10 simulator (continuous; Ctrl+C to stop)
python3 paper_desk_simulator.py --collateral 6

# 4-lane paper pass (memecoins, perps, prediction, spot)
python3 run_paper.py --iterations 160 --verbose

# One lane only
python3 run_paper.py --lane memecoins --iterations 160 --verbose

# Legacy Phase 1 runner (5/12; keep off the lane gate)
python3 paper_run.py --minutes 30
```

`run_paper.py` reads `lanes/*/lane.json`; `paper_desk_simulator.py` uses its own
constants/CLI. `lyta-grok-desk/paper.toml` is the OpenBot gate table (7/12,
−35%/+50%, $50k liquidity floor, 3% risk); it does not set the 0.05 SOL size.

## What not to claim

- The repo is not a live pump.fun trader and has no wallet integration.
- The 0.82 stop in `paper_desk_simulator.py` is a trigger, not a guaranteed
  loss cap; thin liquidity or a rug can produce worse fills.
- `-35% / +50%` are the tightened OpenBot gate table, not the active lane exits
  (`−20% / +8%`) or the v10 simulator exits (`−18% / 15% trailing`).
- The 7/12 bar is the current lane/simulator default; the legacy `paper_run.py`
  is 5/12. Spot lane is 5/12 by design.
- Test count: `make tests` → 398 passed (380 + 18); `make tests-smoke` → 18 passed.