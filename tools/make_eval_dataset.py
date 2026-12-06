#!/usr/bin/env python3
"""Automatic evaluation dataset creator for the LYTA paper-only desk.

Reads the observation-only telemetry JSONL files written by
tools/telemetry.py (<repo>/telemetry/<run_id>.jsonl) and emits an eval
dataset: one JSONL row per decision window (sliding window over each run's
decisions), plus a manifest with a sha256 hash of the dataset.

Causality policy (learned from the Lopez de Prado / Marcos "one extra
input" talk, summarized in docs/CAUSAL-GUARD.md):

  * features contain ONLY pre-trade, decision-time signal and gate fields;
  * realized P&L, the budget verdict, pnl_ok, success, closed_trade, and
    feedback state such as paper_size are NEVER features -- they are
    target/metadata;
  * a window is emitted whether or not it contains a stand-down. Dropping
    stand-downs selects on the outcome and hides losing trades. Stand-downs
    are retained as incomplete or losing rows.
  * an incomplete window (some pnl_pct is null) has success=None, not 0.
    Treating "no trade yet" as "breakeven" inflates the test score.

The build calls validate_feature_set() on every row; if a future edit puts
an outcome field back into features, the build fails loudly instead of
silently teaching the model to memorize the answer.

Zero-burn: nothing here touches the network, reads keys, or places live
orders.  Paper bots run on simulated SOL -- safe for practice.

API:
    out = build_dataset(input_paths, output_dir, window, seed=42)
Outputs:
    output_dir/dataset.jsonl   one JSON object per decision window
    output_dir/manifest.json   schema + run summary + hash of the dataset
Return value (dict):
    schema_version, generated_at, input_files, window, seed,
    total_decisions, runs, total_rows, output, paper_only, zero_burn,
    note, hash, causal_guard, stand_down_windows, incomplete_windows
"""

from __future__ import annotations

import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

# tools/ is a flat script directory (not a package), so make the sibling
# guard module importable whether this file is run as a script or imported
# as a module from the repo root.
_TOOLS_DIR = Path(__file__).resolve().parent
if str(_TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(_TOOLS_DIR))

from causal_guard import CausalGuardError, validate_feature_set  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[1]
TELEMETRY_DIR = REPO_ROOT / "telemetry"

# Paper-trade guard: a window containing a stand-down verdict is a closed
# window and produces no eval row.
STAND_DOWN_VERDICTS = {"stand-down", "stand_down", "stand down"}


def _now_iso() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="milliseconds")


def _sha256_of_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _load_events(input_paths: List[Path]) -> List[Dict[str, Any]]:
    """Read every valid JSONL record; skip blank and malformed lines.

    The ordering of the source JSONL is preserved (each line is one
    record; real telemetry has unique timestamps, so records are never
    conflated).  Collections nested under the record's "payload" key are
    taken as the decision payload (tests write events with a payload
    wrapper).
    """
    events: List[Dict[str, Any]] = []
    for p in input_paths:
        if not p.is_file():
            continue
        for line in p.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
            except (json.JSONDecodeError, ValueError):
                continue
            if isinstance(rec, dict) and rec.get("event") is not None:
                events.append(rec)
    return events


def _dedupe_events(events: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Drop fully-identical consecutive records (real streams are unique)."""
    out: List[Dict[str, Any]] = []
    for ev in events:
        if not out or out[-1] != ev:
            out.append(ev)
    return out


def _run_order_and_by_run(events: List[Dict[str, Any]]) -> tuple[List[str], Dict[str, List[Dict[str, Any]]]]:
    """Runs sorted by earliest decision time (oldest = rank 0)."""
    by_run: Dict[str, List[Dict[str, Any]]] = {}
    for ev in events:
        rid = str(ev.get("run_id") or "unknown")
        by_run.setdefault(rid, []).append(ev)
    run_order = sorted(by_run.keys(), key=lambda r: next(
        (e["ts"] for e in by_run[r] if e.get("ts")), ""), reverse=False)
    return run_order, by_run


def _mode(values: List[Any]) -> Any:
    """Most frequent value; ties keep first-encountered order."""
    counts: Dict[Any, int] = {}
    order: List[Any] = []
    for v in values:
        if v not in counts:
            counts[v] = 0
            order.append(v)
        counts[v] += 1
    return max(order, key=lambda v: counts[v])


def _as_float(value: Any, default: float = 0.0) -> float:
    if value is None:
        return default
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _is_true(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    return str(value).strip().lower() in {"1", "true", "yes", "on"}


def _field(d: Dict[str, Any], name: str, default: Any = None) -> Any:
    """Read a field from a decision payload (tests write nested payloads)."""
    return d.get("payload", {}).get(name, default)


def _make_row(decisions: List[Dict[str, Any]], window: int, *, partial: bool = False,
              step: int = 0) -> Dict[str, Any]:
    """Build one eval row from one window (or the whole short run if partial).

    A run shorter than the configured window would otherwise leave every
    decision unrepresented.  That would drop stand-downs and early exits
    before they could be counted, so a short run is retained as one partial
    incomplete window with no realized outcome.
    """
    n = len(decisions)
    if n == 0:
        return {}
    denom = n if partial else window
    pnl_values = [_field(d, "pnl_pct") for d in decisions]
    all_closed = (not partial) and all(v is not None for v in pnl_values)
    if all_closed:
        mean_pnl: Optional[float] = round(
            sum(float(v) for v in pnl_values) / denom, 4
        )
        success: Optional[bool] = all(float(v) >= 0.0 for v in pnl_values)
    else:
        mean_pnl = None
        success = None

    stand_down_count = sum(
        1 for d in decisions
        if str(_field(d, "verdict", "")).strip().lower() in STAND_DOWN_VERDICTS
    )

    features = {
        "pair": "_".join(sorted({str(_field(d, "pair", "")) for d in decisions})),
        "decision": _mode([_field(d, "decision") for d in decisions]),
        "consent": round(
            sum(_as_float(_field(d, "consent"), 0.0) for d in decisions), 6
        ),
        "combined_score": round(
            sum(_as_float(_field(d, "combined_score")) for d in decisions) / denom, 4
        ),
        "qualified": all(_is_true(_field(d, "qualified")) for d in decisions),
        "latency_s": round(
            sum(_as_float(_field(d, "latency_s")) for d in decisions) / denom, 6
        ),
        "cost_tokens": round(
            sum(_as_float(_field(d, "cost_tokens")) for d in decisions), 6
        ),
        "latency_ok": all(_is_true(_field(d, "latency_ok")) for d in decisions),
        "cost_ok": all(_is_true(_field(d, "cost_ok")) for d in decisions),
    }
    # Causal guard: fail the build if an outcome/feedback field leaks in.
    validate_feature_set(features)

    return {
        "event": "decision",
        "run_id": decisions[0].get("run_id"),
        "ts": decisions[0].get("ts"),
        "features": features,
        "target": {
            "pnl_pct": mean_pnl,
            "success": success,
            "closed_trade": all_closed,
        },
        "metadata": {
            "window": window,
            "window_size_used": denom,
            "partial_window": partial,
            "steps": 1 if partial else n - window + 1,
            "step": step,
            "run_rank": 0,  # set by caller per run
            "window_status": "incomplete" if (partial or not all_closed) else "complete",
            "stand_down_count": stand_down_count,
            "budget_verdict": _mode(
                [_field(d, "verdict") for d in decisions]
            ),
            "paper_size_max": max(
                _as_float(_field(d, "paper_size")) for d in decisions
            ),
            "paper_size_sum": round(
                sum(_as_float(_field(d, "paper_size")) for d in decisions), 6
            ),
        },
    }


def _build_rows(chunk: List[Dict[str, Any]], window: int) -> List[Dict[str, Any]]:
    """One eval row per sliding window; short runs become one partial row."""
    n = len(chunk)
    if n == 0:
        return []
    if n < window:
        return [_make_row(chunk, window, partial=True)]
    return [_make_row(chunk[i:i + window], window, step=i)
            for i in range(n - window + 1)]


def build_dataset(input_paths: List[Path] = None,
                  output_dir: Path = None,
                  window: int = 2,
                  seed: int = 42) -> Dict[str, Any]:
    """Build the paper eval dataset (observation only)."""
    if input_paths is None:
        input_paths = []
    if output_dir is None:
        output_dir = REPO_ROOT / "eval"
    if window < 1:
        raise ValueError("window must be a positive integer >= 1")

    events = _dedupe_events(_load_events([Path(p) for p in input_paths]))
    decisions = [ev for ev in events if ev.get("event") == "decision"]

    run_order, by_run = _run_order_and_by_run(events)
    run_rank = {rid: i for i, rid in enumerate(run_order)}

    all_rows: List[Dict[str, Any]] = []
    for rid in run_order:
        chunk = sorted(by_run[rid], key=lambda d: d.get("ts", ""))
        chunk = [d for d in chunk if d.get("event") == "decision"]
        for row in _build_rows(chunk, window):
            row["metadata"]["run_rank"] = run_rank[rid]
            all_rows.append(row)

    stand_down_windows = sum(
        1 for row in all_rows if row["metadata"].get("stand_down_count", 0) > 0
    )
    incomplete_windows = sum(
        1 for row in all_rows if not row["target"].get("closed_trade", False)
    )

    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    dataset_text = "".join(
        json.dumps(row, sort_keys=True) + "\n" for row in all_rows)
    dataset_path = out_dir / "dataset.jsonl"
    manifest_path = out_dir / "manifest.json"

    dataset_path.write_text(dataset_text, encoding="utf-8")

    manifest = {
        "schema_version": 1,
        "generated_at": _now_iso(),
        "input_files": [str(Path(p)) for p in input_paths],
        "window": window,
        "seed": seed,
        "total_decisions": len(decisions),
        "runs": len(run_order),
        "total_rows": len(all_rows),
        "stand_down_windows": stand_down_windows,
        "incomplete_windows": incomplete_windows,
        "output": str(dataset_path),
        "paper_only": True,
        "zero_burn": True,
        "feature_policy": (
            "pre_trade_only: pair, decision, consent, combined_score, qualified, "
            "latency_s, cost_tokens, latency_ok, cost_ok"
        ),
        "target_policy": (
            "realized_outcome_only: pnl_pct, success, closed_trade. "
            "No budget verdict or feedback state is a feature."
        ),
        "causal_guard": (
            "pass: validate_feature_set() runs on every row and rejects any "
            "realized-outcome or feedback field in features"
        ),
        "note": (
            "Paper-only eval dataset: simulated SOL, no real capital, no network. "
            "Stand-down and incomplete windows are retained as losing/incomplete "
            "outcomes; only fully closed windows get a success boolean."
        ),
        "hash": _sha256_of_text(dataset_text),
    }
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n",
                             encoding="utf-8")

    return {
        "schema_version": 1,
        "generated_at": manifest["generated_at"],
        "input_files": manifest["input_files"],
        "window": window,
        "seed": seed,
        "total_decisions": manifest["total_decisions"],
        "runs": manifest["runs"],
        "total_rows": manifest["total_rows"],
        "output": str(dataset_path),
        "paper_only": True,
        "zero_burn": True,
        "note": manifest["note"],
        "hash": manifest["hash"],
        "causal_guard": manifest["causal_guard"],
        "stand_down_windows": manifest["stand_down_windows"],
        "incomplete_windows": manifest["incomplete_windows"],
    }


if __name__ == "__main__":
    # CLI (still observation-only): python3 tools/make_eval_dataset.py <file.jsonl> [out_dir]
    in_paths = [Path(a) for a in sys.argv[1:-1]]
    out_dir = Path(sys.argv[-1])
    result = build_dataset(in_paths, out_dir, window=2, seed=42)
    print(json.dumps(result, indent=2, sort_keys=True))
    print("dataset rows:", result["total_rows"])
