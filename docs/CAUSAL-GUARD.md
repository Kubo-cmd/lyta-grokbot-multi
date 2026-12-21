# 🛡️ Causal Guard — the "one extra input" rule, enforced

> **The rule:** a model can predict perfectly and still be useless for trading if
> it found a pattern rather than a cause. A feature that raises your test score
> can be the feature that loses money live — especially when it is a *collider*
> or a *descendant of the target*.

This repo now enforces that policy at the dataset boundary. It does not try to
discover causality statistically (that needs a time-series design, instruments,
and assumptions); it rejects the specific leakage paths that are easy to get
wrong here.

## What the X post got right (and where it needs code, not vibes)

The X post by @helicerat0x summarizes a 72-minute talk by Marcos Lopez de Prado:

- 11:10 — perfect prediction is not a trading edge; pattern vs. cause.
- 15:05 — two models can make money on the same data, then one extra input flips one.
- 47:12 — the input that raises test score can lose money live.
- 50:35 — map what causes what before picking a feature.
- 52:11 — an algorithm can draw that map from data.
- 1:10:37 — the worse-scoring model can keep making money when the market changes.

The "one extra input" is the dangerous part. If the extra input is
`verdict` (the budget gate's post-trade label), the model learns *when the
gate said go*, not *when the market would have paid*. It can look great in
backtest and be live-blind.

## The leak in the old eval builder

`tools/make_eval_dataset.py` previously built each window row like this:

```python
"features": {
    ...
    "verdict": verdict,
    "pnl_pct": mean_pnl,
    "success": pnl_ok,
    "closed_trade": all(...),
}
```

That put the **target** and a **budget verdict** into the feature block. The
verdict is computed after realized P&L; it is a common effect of the outcome
and of other outcomes. A model fed it is partly memorizing the answer key.
Dropping windows that contained a stand-down was the second leak: it selected
on the outcome and hid exactly the losing/stand-down cases the desk cares about.

## The fix

### 1. `tools/causal_guard.py` — a fail-closed feature policy

```python
from causal_guard import CausalGuardError, validate_feature_set

validate_feature_set({"pair": "X/SOL", "combined_score": 0.5})  # ok
validate_feature_set({"pnl_pct": 0.5})  # raises CausalGuardError
```

`FORBIDDEN_FEATURES` names the rejected fields and the reason:

- realized P&L / return / P&L flags (`pnl_pct`, `pnl`, `pnl_sol`, `return`,
  `pnl_ok`, `success`, `closed_trade`, `win`, ...)
- budget-verdict fields (`verdict`, `budget_verdict`, `stand_down`,
  `stand_down_count`) — computed after realized P&L, so they are colliders
- feedback/state (`paper_size`, `position_size`, `size`) — from past verdicts

`validate_feature_set(features, target=...)` also rejects any key shared with
the target, so a future refactor cannot quietly alias a target into features.

### 2. `tools/make_eval_dataset.py` — features are pre-trade only

- Feature block: `pair`, `decision`, `consent`, `combined_score`, `qualified`,
  `latency_s`, `cost_tokens`, `latency_ok`, `cost_ok`.
- Target block: `pnl_pct` (mean only when every step in the window is
  closed), `success` (only when fully closed), `closed_trade`.
- Budget verdict, stand-down count, and paper-size aggregates live in
  `metadata`, never in `features`.
- `pnl_ok` is `false` when `pnl_pct` is null (an open trade is not a win).
- A window with a stand-down is **retained**, not dropped. It is `incomplete`
  (success `null`) or a losing row, depending on whether P&L exists.
- A run shorter than the configured window is emitted as one `partial_window`
  row with `window_size_used` set to the actual decision count and no realized
  outcome, so early stand-downs are not silently dropped before the first
  full window forms.

Manifest now carries `stand_down_windows`, `incomplete_windows`, `feature_policy`,
`target_policy`, and `causal_guard` so the dataset is self-describing.

### 3. Tests that would have caught it

`tests/test_telemetry.py` now asserts:

- exact feature-key set (no `verdict`, no `pnl_pct`);
- exact target-key set;
- the second window containing the open/stand-down decision is `incomplete`
  with `success=null`, not dropped;
- losing windows are kept and labeled `success=false`;
- a feature/target overlap and a forbidden `verdict` raise
  `CausalGuardError`;
- `pnl_ok` is false for an open (`pnl_pct=None`) decision.

## Use it

```bash
python3 tools/make_eval_dataset.py telemetry/<run>.jsonl eval/
python3 -m unittest tests.test_telemetry -v
```

Or in code:

```python
from make_eval_dataset import build_dataset

build_dataset([Path("telemetry/run.jsonl")], Path("eval"), window=2, seed=42)
```

The build calls `validate_feature_set()` on every row. If a future edit moves an
outcome field back into `features`, the build fails loudly instead of
silently teaching a model to memorize the answer.

## What this guard is not

- It is not a causal-discovery engine. It cannot prove a feature is exogenous;
  it only enforces the policy that this repo can verify.
- It does not fix a feature that is a *proxy* for the target without an exact
  name match (e.g. a renamed `post_pnl`). Keep the feature list explicit.
- It does not replace walk-forward validation, out-of-time splits, or the
  paper-only ledger. Use it together with those.

## Regression contract

The intended behavior is:

1. Every emitted row has only pre-trade features.
2. Every window is emitted, including stand-down/incomplete windows.
3. An incomplete window has `success=null`, never `0`/false-as-loss.
4. A fully closed losing window has `success=false`.
5. Adding a forbidden feature to the builder fails the build and the tests.