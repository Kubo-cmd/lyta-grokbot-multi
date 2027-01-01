# Results and verification — LYTA Trading Desk

> **Paper-only, observation-only.** This page records what was verified by
> running the repository's own checks. It is not a live-trading record, not
> investment advice, and not a performance claim. No real trades, wallets,
> signing, or capital are involved anywhere in this project.

## Verified locally (2026-12-25)

| Check | Command | Result |
|---|---|---|
| Smoke suite | `make tests-smoke` | Fast health check |
| Full suite | `make tests` | Full test run; integration tests skip when their dependencies are unavailable |
| 11a key suite | `python3 -m pytest tests/test_guardian_journal.py tests/test_guardian_cli.py tests/test_juror_absorption_note_discoverability.py tests/test_phase3_trade_spec.py -q` | The five production data-path fixes plus the note/trade-spec regressions |
| Paper ledger | `python3 -m pytest tests/test_paper_ledger.py -q` | OSTR/Fireball fixtures, counts/ratios, and negative validation |
| New tests (2026-12-25) | `tests/test_bonding_curve_progress.py`, `tests/test_analyst_score_enrichment.py`, `tests/test_paper_feeds_honest.py` | Real bonding-curve fixture + pump.fun owner check, real desk scorer enrichment, honest MISSING for absent sources |
| Research matrix | `make research-x20` | **OK** — 20 rows, 10 sources, 0 warnings (`adapt=7, adopt=1, observe=6, reject=6`) |
| Consensus gate demo | `python3 consensus_aggregator.py` | exit 0; qualified BUY only on scan #3 (`consent>=7` and `|score|>=0.35`), all others stand down with a logged reason |
| Proof gates | `make proof-gates` | ledger + golden replay + safety-module coverage floor |
| Repo-only checks | `make check-repo` | ruff, `tsc --noEmit`, `bun test`, and guard checks |
| Secret pattern scan | high-confidence token/key patterns (see `.github/workflows/ci.yml`) | no matches for the searched patterns in the current tree |

## What these results do and do not mean

- **They mean:** the code runs deterministically offline, the gate arithmetic
  matches the frozen spec, stand-down reasons are logged, and the research
  matrix is structurally valid.
- **They do not mean:** any token, strategy, or vendor claim is profitable.
  Paper simulations here use deterministic/synthetic or read-only spot data;
  they are not evidence of live edge.
- **Viral profit claims are checked, not copied.** See
  `research/notes/2026-12-06-rgk-degen-grokbot-gain.md` for a worked example:
  internal arithmetic and companion-post totals were reconciled before any
  conclusion was drawn, and the verdict stayed observe-only.

## Reproduce it yourself

```bash
python3 -m pip install -r requirements-dev.txt
make tests-smoke   # smoke suite
make tests         # full suite
make research-x20  # 20 rows / 10 sources / 0 warnings
python3 consensus_aggregator.py
```

> Note: `make check` / `bun run check` additionally requires the external
> Circuit `paper` CLI on PATH; it is not a repository dependency. The
> repo-only gates above are the portable verification path.

## Claim discipline for future results

Any future benchmark number added here must state: seed range (dev vs holdout),
trade count, pooled (count-weighted) rate, in-band count for the 35–55% pass
band, and the exact command/log it came from. A number without that context
does not belong on this page.

## Paper runner accounting change (2026-12-31)

Before this change, `paper_run.py` booked a fixed gain of about 1% of the whole
balance on the same tick a trade opened, and it traded at 5 of 12 votes. Those
numbers were model-priced, not the result of later price moves.

The runner now opens positions at the live DexScreener price, holds them, and
marks them to later observed prices. Fees are 100 bps each way plus
liquidity-scaled slippage. Exits are a -10% stop, a +20% take profit, a 2%
trailing stop, and a 160-tick max hold. Consensus is 7 of 12. Synthetic data
pauses trading.

No return is claimed here. Whether the agents have an edge can only be judged
from closed paper trades recorded under this accounting.
