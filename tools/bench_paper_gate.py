#!/usr/bin/env python3
"""Reproducible bench for the multi-bot Grok desk consensus gate.

Runs `grokbot_multi.py` in isolated working directories, one isolated cwd per
(seed, consensus, signal-gate) cell, and prints the 35-55% win-rate band table.

The bench is paper-only and deterministic: same seed, same 80 steps, same
engine.  It does not use live data or real capital.  `PAPER_FAST=1` is set
internally because the 0.4 s/step cadence only exists for a live-feel demo.

Examples
--------
# Default evidence table: 5/6/7/8 votes x seeds 0-9 @ the 0.35 score gate
python3 tools/bench_paper_gate.py

# The 40-seed evidence table (the one quoted in docs/GATE_BENCH.md):
# run 0-19 and 20-39 separately, or point --out at one file and pass 0-39
python3 tools/bench_paper_gate.py --seeds 0-39 --consensus 5 6 7 8 \
  --signal-gates 0.35 --steps 80 --workers 8

# Signal-gate sensitivity at the default 7-vote floor
python3 tools/bench_paper_gate.py --consensus 7 --signal-gates 0.35 0.60 0.70

# Fewer seeds for a quick smoke test
python3 tools/bench_paper_gate.py --seeds 0 1 --consensus 7 --steps 40

Exit code is non-zero if any bench cell fails, so CI can gate on it.
"""

from __future__ import annotations

import argparse
import concurrent.futures as cf
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from statistics import median

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPT = REPO_ROOT / "grokbot_multi.py"

SUMMARY_RE = re.compile(
    r"Total paper trades:\s*(\d+)\s*\|\s*Wins:\s*(\d+)\s*\|\s*"
    r"Win rate:\s*([\d.]+)%"
)


@dataclass
class BenchCell:
    consensus: int
    signal_gate: float
    seed: int
    trades: int
    wins: int
    win_rate: float | None
    returncode: int
    tail: str = ""
    no_trades: bool = False

    @property
    def in_band(self) -> bool:
        return self.win_rate is not None and 35.0 <= self.win_rate <= 55.0


def parse_seeds(raw: str) -> list[int]:
    """Parse "0-9", "0,1,2", or "0-3,7" into sorted unique ints."""
    out: set[int] = set()
    for chunk in raw.replace(",", " ").split():
        if not chunk:
            continue
        if "-" in chunk:
            lo, hi = chunk.split("-", 1)
            out.update(range(int(lo), int(hi) + 1))
        else:
            out.add(int(chunk))
    return sorted(out)


def parse_int_list(raw_values: list[str]) -> list[int]:
    """Parse repeated, comma-separated, or quoted space-separated ints."""
    out: list[int] = []
    for raw in raw_values:
        for chunk in raw.replace(",", " ").split():
            out.append(int(chunk))
    return out


def parse_float_list(raw_values: list[str]) -> list[float]:
    """Parse repeated, comma-separated, or quoted space-separated floats."""
    out: list[float] = []
    for raw in raw_values:
        for chunk in raw.replace(",", " ").split():
            out.append(float(chunk))
    return out


def run_cell(consensus: int, signal_gate: float, seed: int, steps: int, root: Path) -> BenchCell:
    cfg = root / f"c{consensus}_g{signal_gate}_s{seed}"
    cfg.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    env.update(
        {
            "PAPER_FAST": "1",
            "PAPER_SEED": str(seed),
            "PAPER_CONSENSUS_MIN": str(consensus),
            "PAPER_SIGNAL_GATE": f"{signal_gate:g}",
        }
    )
    proc = subprocess.run(
        [sys.executable, str(SCRIPT), str(steps)],
        cwd=cfg,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        timeout=300,
        check=False,
    )
    match = SUMMARY_RE.search(proc.stdout or "")
    if not match:
        tail = (proc.stdout or "")[-1200:]
        if proc.returncode == 0 and "No trades" in (proc.stdout or ""):
            # A short run can end before any closed round trip; that is a
            # zero-trade cell, not a crash. Report it so the bench can count
            # it as a failed gate instead of silently dropping the seed.
            return BenchCell(
                consensus=consensus,
                signal_gate=signal_gate,
                seed=seed,
                trades=0,
                wins=0,
                win_rate=None,
                returncode=0,
                tail=tail,
                no_trades=True,
            )
        raise RuntimeError(
            f"no summary for c{consensus} g{signal_gate:g} s{seed} (rc={proc.returncode})\n{tail}"
        )
    trades, wins, win_rate = (int(match.group(1)), int(match.group(2)), float(match.group(3)))
    return BenchCell(
        consensus=consensus,
        signal_gate=signal_gate,
        seed=seed,
        trades=trades,
        wins=wins,
        win_rate=win_rate,
        returncode=proc.returncode,
        tail=proc.stdout or "",
    )


def summarize(cells: list[BenchCell], include_rollup: bool = True) -> list[dict]:
    """Aggregate per (consensus, signal_gate) and add a pooled row."""
    groups: dict[tuple[int, float], list[BenchCell]] = {}
    for cell in cells:
        groups.setdefault((cell.consensus, cell.signal_gate), []).append(cell)

    rows: list[dict] = []
    for (consensus, gate), group in sorted(groups.items()):
        trades = sum(c.trades for c in group)
        wins = sum(c.wins for c in group)
        rates = [c.win_rate for c in group if c.win_rate is not None]
        rows.append(
            {
                "consensus": consensus,
                "signal_gate": gate,
                "seeds": len(group),
                "in_band": sum(1 for r in rates if 35.0 <= r <= 55.0),
                "median_win_rate": round(median(rates), 1) if rates else None,
                "pooled_win_rate": round(100.0 * wins / trades, 1) if trades else None,
                "trades": trades,
                "wins": wins,
                "failures": sum(1 for c in group if c.returncode != 0 or c.no_trades),
            }
        )

    # Pooled across every cell in this invocation, plus a per-consensus rollup
    # so a 2D signal-gate sweep still has one readable row per floor.
    if include_rollup:
        for consensus in sorted({r["consensus"] for r in rows}):
            group = [c for c in cells if c.consensus == consensus]
            trades = sum(c.trades for c in group)
            wins = sum(c.wins for c in group)
            rates = [c.win_rate for c in group if c.win_rate is not None]
            rows.append(
                {
                    "consensus": consensus,
                    "signal_gate": None,
                    "seeds": len(group),
                    "in_band": sum(1 for r in rates if 35.0 <= r <= 55.0),
                    "median_win_rate": round(median(rates), 1) if rates else None,
                    "pooled_win_rate": round(100.0 * wins / trades, 1) if trades else None,
                    "trades": trades,
                    "wins": wins,
                    "failures": sum(1 for c in group if c.returncode != 0 or c.no_trades),
                }
            )
    return rows


def print_table(rows: list[dict]) -> None:
    header = (
        f"{'consensus':>9} {'gate':>5} {'seeds':>6} {'in35-55':>8} "
        f"{'medianWR':>9} {'pooledWR':>9} {'trades':>7} {'wins':>5} {'fail':>5}"
    )
    print(header)
    print("-" * len(header))
    for row in rows:
        gate = "rollup" if row["signal_gate"] is None else f"{row['signal_gate']:g}"
        median_wr = (
            f"{row['median_win_rate']:.1f}%" if row["median_win_rate"] is not None else "n/a"
        )
        pooled = f"{row['pooled_win_rate']:.1f}%" if row["pooled_win_rate"] is not None else "n/a"
        print(
            f"{row['consensus']:>9} {gate:>5} {row['seeds']:>6} "
            f"{row['in_band']:>2}/{row['seeds']:<5} {median_wr:>9} "
            f"{pooled:>9} {row['trades']:>7} {row['wins']:>5} "
            f"{row['failures']:>5}"
        )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Paper-only bench for the multi-bot Grok consensus gate."
    )
    parser.add_argument(
        "--consensus",
        type=str,
        nargs="+",
        default=["5", "6", "7", "8"],
        help="vote floors to test (default: 5 6 7 8); values may be quoted "
        "or comma separated, e.g. --consensus '5 6 7 8'",
    )
    parser.add_argument(
        "--signal-gates",
        type=str,
        nargs="+",
        default=["0.35"],
        help="score gates to test (default: 0.35); values may be quoted "
        "or comma separated, e.g. --signal-gates '0.35 0.60 0.70'",
    )
    parser.add_argument(
        "--seeds",
        nargs="+",
        default=["0-9"],
        type=str,
        help="seed ranges/commas, e.g. 0-9, 0 1 2 or 0,1,2 (default: 0-9)",
    )
    parser.add_argument("--steps", type=int, default=80, help="paper steps per run (default: 80)")
    parser.add_argument(
        "--workers",
        type=int,
        default=min(8, (os.cpu_count() or 4)),
        help="parallel bench cells (default: min(8, cpus))",
    )
    parser.add_argument(
        "--out", type=Path, default=None, help="optional path to write the raw bench JSON"
    )
    args = parser.parse_args(argv)

    if not SCRIPT.exists():
        print(f"error: {SCRIPT} not found", file=sys.stderr)
        return 2
    consensus_values = parse_int_list(args.consensus)
    gate_values = parse_float_list(args.signal_gates)
    seeds = parse_seeds(" ".join(args.seeds))
    if not seeds:
        print("error: no seeds parsed", file=sys.stderr)
        return 2
    if any(c < 0 for c in consensus_values) or any(g < 0 for g in gate_values):
        print("error: consensus and signal-gate values must be >= 0", file=sys.stderr)
        return 2

    jobs = [(c, g, s) for c in consensus_values for g in gate_values for s in seeds]
    tmp = Path(
        tempfile.mkdtemp(
            prefix="lyta_gate_bench_",
            dir=os.environ.get("TMPDIR") or None,
        )
    )
    print(f"bench: {len(jobs)} cells x {args.steps} steps -> {tmp}")
    try:
        cells: list[BenchCell] = []
        with cf.ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
            futures = {
                pool.submit(run_cell, c, g, s, args.steps, tmp): (c, g, s) for c, g, s in jobs
            }
            for future in cf.as_completed(futures):
                c, g, s = futures[future]
                try:
                    cells.append(future.result())
                except Exception as exc:  # keep the bench honest: fail loudly
                    print(f"cell c{c} g{g:g} s{s} failed: {exc}", file=sys.stderr)
                    return 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    rows = summarize(cells, include_rollup=len(gate_values) > 1)
    print_table(rows)

    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "script": str(SCRIPT),
            "steps": args.steps,
            "seeds": seeds,
            "consensus": consensus_values,
            "signal_gates": gate_values,
            "rows": rows,
            "cells": [
                {
                    "consensus": c.consensus,
                    "signal_gate": c.signal_gate,
                    "seed": c.seed,
                    "trades": c.trades,
                    "wins": c.wins,
                    "win_rate": c.win_rate,
                    "returncode": c.returncode,
                    "no_trades": c.no_trades,
                }
                for c in sorted(cells, key=lambda x: (x.consensus, x.signal_gate, x.seed))
            ],
        }
        args.out.write_text(json.dumps(payload, indent=2, sort_keys=False) + "\n", encoding="utf-8")
        print(f"\nwrote {args.out}")

    if any(c.returncode != 0 for c in cells):
        return 1
    if any(c.no_trades for c in cells):
        print(
            "bench: one or more cells produced no closed trades; "
            "raise --steps (1-step runs often have no round trip).",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
