# External reference: RitOnchain/pitcall

> Reviewed 2026-12-17. **Reference only.** This repo does not vendor, import, or
> depend on `pitcall`. Paper-only throughout. No live capital, no wallet, no
> signing.

## What it is

- `RitOnchain/pitcall` — public, MIT, non-fork, single-agent **voice-first paper
  trading desk**.
- You speak orders such as “buy BTC, half a percent risk”; it parses the order,
  sizes it from your risk budget and stop distance, runs a risk gate, asks for
  your confirmation, fills it on a simulated paper account, journals it, and a
  co-pilot can narrate base rates and stops/targets while you are in a trade.
- Market data: public Binance data or a built-in simulator. Optional local or
  cloud LLM/STT. Basic phrase grammar works without a model.
- Cockpit runs locally on `127.0.0.1:8787` by default; the page loads nothing
  from the network.
- Repo metadata at review: 37 stars, 12 forks, 0 open issues, ~1.5 MB, single
  commit `68b8878` (“Pitcall 0.1.0: talk, it trades”), created 2026-12-16.
  No tags. One author/one commit: alpha, no audit, no release history.

## What it is not

- No exchange keys, no order-sending code, no wallet/private-key material. The
  README says it cannot move real money; the inspected code agrees.
- No live trading. Live trading, on-chain venues, perps/options/FX, and
  multi-account are listed as future work.
- Not a pump.fun launch/sniper/rug-detection tool; no on-chain data.
- The demo’s “85 past cases” are replayed from the simulated feed, where the
  prices are made up. They are demo/backtest numbers, not real performance.
- “Open source” here means readable/forkable/modifyable; it does not mean
  audited or production-safe.

## Why it is useful here

- **Human confirm gate.** The model can suggest/write an order, but it cannot
  confirm, resume, cancel, or send a second order — only the user can. That is
  the right default to borrow.
- **Fail-closed risk gate.** Checks risk per trade, max position, open risk,
  daily loss, hard drawdown, stops/targets, and refuses malformed or oversized
  orders. Defaults are around 0.5% risk per trade, 1% max per trade, 40% max
  position, 3% open risk, 2% daily loss, and a 15% hard drawdown.
- **Journal/cockpit pattern.** A simple, honest paper-desk UI and trail is useful
  as a UX benchmark.
- **Test/demo smoke pattern.** A small offline suite plus a `demo` health check
  is a good pattern for “does the thing still start and gate correctly?”

## What not to copy

- Demo statistics or the 85 simulated past cases as edge or performance proof.
- Single-seat scope or any “it trades for you” implication.
- Any implication that MIT/“open source” means audited or live-ready.

## Candidate mapping to lyta-grokbot-multi

| pitcall | lyta-grokbot-multi | Note |
|---|---|---|
| `src/pitcall/broker/paper.py` | `paper_desk_simulator.py` | paper fills/stops/targets |
| `src/pitcall/desk.py` + `copilot/` | `consensus_aggregator.py` + 12-agent OpenBot desk | pitcall is single-agent/co-pilot; this desk is multi-agent consensus |
| `RISK_LIMITS.example.yaml` | `config/bot_versions_config.json` / paper TOML | risk and position bounds |
| `src/pitcall/server/app.py` + cockpit | `web_dashboard.py` + `/trading_desk.html` | local UI/state API |
| `tests/` + `demo` | `tests/` + `make tests-smoke` | offline health check |

## Proposed reuse (not applied here)

- Adopt the confirm/resume/cancel restrictions and fail-closed risk gate as
  design rules.
- Adapt the voice grammar and order state machine to the 12-agent loop; keep the
  human confirm.
- Add an offline smoke test that starts the desk and asserts no order-sending or
  wallet/key paths are present.
- If ever vendoring, keep the MIT notice and attribution; do not copy the demo
  numbers as evidence.

## Verdict

Useful reference for the voice-first paper loop and the risk/confirm UX. Not a
pump.fun tool and not production-ready. Do not use its demo numbers as evidence.

This note is not financial advice.