#!/usr/bin/env python3
"""Verify logs/cycle_log.jsonl and the cycle driver's [CONSENSUS] parser.

Fail-closed: any structural, numeric, or zero-burn violation exits 1.

Usage:
  python3 tools/verify_cycle_log.py logs/cycle_log.jsonl
  python3 tools/verify_cycle_log.py logs/cycle_log.jsonl \
      --driver /path/to/lyta_run_batch.py
"""
from __future__ import annotations

import argparse
import ast
import json
import math
import os
import re
import sys
from pathlib import Path

BAND = [0.35, 0.55]
BAR = 7
NEAR_BAR = 5
CYCLE_RE = re.compile(r"^cycle_(\d+)$")
DEFAULT_DRIVER = Path(
    os.environ.get(
        "LYTA_CYCLE_DRIVER",
        str(Path(__file__).resolve().parent / "lyta_run_batch.py"),
    )
)


def load_rows(path: Path):
    rows, errors = [], []
    for lineno, line in enumerate(path.read_text().splitlines(), 1):
        if not line.strip():
            continue
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError as exc:
            errors.append(f"line {lineno}: invalid JSON ({exc.msg})")
    return rows, errors


def cycle_number(row):
    value = row.get("cycle")
    if not isinstance(value, str):
        return None
    match = CYCLE_RE.match(value)
    return int(match.group(1)) if match else None


def votes_of(row):
    votes = ((row.get("paper_run") or {}).get("votes")) or {}
    try:
        return int(votes.get("long", 0)), int(votes.get("short", 0)), int(votes.get("pass", 0))
    except (TypeError, ValueError):
        return None


def check_cycles(rows, errors):
    cycles = [(idx, row) for idx, row in enumerate(rows, 1) if "cycle" in row]
    band_missing = 0
    numbers = [cycle_number(row) for _, row in cycles]
    if any(n is None for n in numbers):
        errors.append("cycle row with unparseable cycle id")
        return cycles
    if len(set(numbers)) != len(numbers):
        errors.append("duplicate cycle ids")
    if numbers != list(range(1, len(numbers) + 1)):
        errors.append(
            f"cycle ids are not gap-free 1..{len(numbers)} "
            f"(first={numbers[:3]}, last={numbers[-3:]})"
        )

    for _, row in cycles:
        cid = row.get("cycle")
        for key in ("utc", "verdict", "pass_rate", "stand_downs", "declaration"):
            if key not in row:
                errors.append(f"{cid}: missing {key!r}")
        if row.get("verdict") not in {"PASS", "STAND-DOWN"}:
            errors.append(f"{cid}: unexpected verdict {row.get('verdict')!r}")
        if not isinstance(row.get("stand_downs"), list):
            errors.append(f"{cid}: stand_downs is not a list")

        pr = row.get("pass_rate")
        if not isinstance(pr, dict):
            errors.append(f"{cid}: pass_rate is not an object")
            continue
        for key in ("traded", "candidates", "rate", "in_band"):
            if key not in pr:
                errors.append(f"{cid}: pass_rate missing {key!r}")
        try:
            traded, candidates = int(pr["traded"]), int(pr["candidates"])
            rate = float(pr["rate"])
            raw_band = pr.get("band")
            if raw_band is None:
                band = list(BAND)
                band_missing += 1
            else:
                band = [float(x) for x in raw_band]
        except (KeyError, TypeError, ValueError):
            errors.append(f"{cid}: pass_rate has non-numeric fields")
            continue
        if len(band) != 2:
            errors.append(f"{cid}: band must have two entries")
            continue
        band = [float(x) for x in band]
        if band != BAND:
            errors.append(f"{cid}: band {band} != standing band {BAND}")
        if candidates == 0:
            if traded != 0 or rate != 0.0:
                errors.append(f"{cid}: zero candidates with traded={traded} rate={rate}")
        else:
            expected = traded / candidates
            if not math.isclose(rate, expected, rel_tol=0, abs_tol=1e-9):
                errors.append(f"{cid}: rate {rate} != traded/candidates {expected}")
        in_band = bool(pr["in_band"])
        expected_band = BAND[0] <= rate <= BAND[1]
        if in_band != expected_band:
            errors.append(f"{cid}: in_band={in_band} but rate={rate} in band={expected_band}")

        runs = row.get("paper_run") or {}
        executions = runs.get("executions")
        if executions is None:
            errors.append(f"{cid}: paper_run.executions missing")
        elif int(executions) != 0:
            errors.append(f"{cid}: executions={executions} (zero-burn invariant violated)")

        votes = votes_of(row)
        if votes is None:
            errors.append(f"{cid}: paper_run.votes missing/non-numeric")
        elif sum(votes) != 12:
            errors.append(f"{cid}: votes sum {sum(votes)} != 12")
    return cycles


def check_corrections(rows, errors, cycles_by_num):
    corrections = [r for r in rows if r.get("type") == "correction"]
    if not corrections:
        errors.append("no correction record (expected for the 106/107/119 regex fix)")
        return
    seen = set()
    for corr in corrections:
        key = corr.get("key")
        if key in seen:
            errors.append(f"duplicate correction key {key!r}")
        seen.add(key)
        supersedes = corr.get("supersedes") or []
        entries = corr.get("corrections") or []
        if not isinstance(supersedes, list) or not isinstance(entries, list):
            errors.append(f"correction {key}: supersedes/corrections must be lists")
            continue
        corr_index = next(i for i, r in enumerate(rows, 1) if r is corr)
        for entry in entries:
            cid = entry.get("cycle")
            num = cycle_number({"cycle": cid}) if isinstance(cid, str) else None
            if num is None or num not in cycles_by_num:
                errors.append(f"correction {key}: unknown cycle {cid!r}")
            if cid not in supersedes:
                errors.append(f"correction {key}: {cid!r} not listed in supersedes")
        for cid in supersedes:
            num = cycle_number({"cycle": cid}) if isinstance(cid, str) else None
            if num is None or num not in cycles_by_num:
                errors.append(f"correction {key}: supersedes unknown cycle {cid!r}")
                continue
            cycle_index = cycles_by_num[num][0]
            if corr_index <= cycle_index:
                errors.append(f"correction {key}: precedes cycle {cid} (not append-only)")


def check_notes(rows, errors):
    notes = [r for r in rows if "cycle" not in r and r.get("type") != "correction"]
    for note in notes:
        if "note" not in note:
            errors.append(f"non-cycle row {list(note)[:3]}: missing 'note'")
    return len(notes)


def metrics(cycles):
    n = len(cycles)
    consensus7 = consensus5 = executions = traded = candidates = 0
    reasons = {}
    for _, row in cycles:
        votes = votes_of(row) or (0, 0, 0)
        strong = max(votes[0], votes[1])
        if strong >= BAR:
            consensus7 += 1
        if strong >= NEAR_BAR:
            consensus5 += 1
        executions += int(((row.get("paper_run") or {}).get("executions")) or 0)
        pr = row.get("pass_rate") or {}
        traded += int(pr.get("traded") or 0)
        candidates += int(pr.get("candidates") or 0)
        for sd in (row.get("stand_downs") or []):
            reason = sd.get("reason") if isinstance(sd, dict) else str(sd)
            reasons[reason] = reasons.get(reason, 0) + 1
    return {
        "cycles": n,
        "consensus7": consensus7,
        "consensus5": consensus5,
        "executions": executions,
        "traded": traded,
        "candidates": candidates,
        "reasons": reasons,
    }


def extract_consensus_regex(driver_path: Path):
    tree = ast.parse(driver_path.read_text())
    for node in ast.walk(tree):
        if not isinstance(node, ast.Assign):
            continue
        if not any(isinstance(t, ast.Name) and t.id == "cons" for t in node.targets):
            continue
        call = node.value
        if not (
            isinstance(call, ast.Call)
            and isinstance(call.func, ast.Attribute)
            and call.func.attr == "search"
        ):
            continue
        if len(call.args) < 2:
            continue
        pattern = call.args[0]
        if isinstance(pattern, ast.Constant) and isinstance(pattern.value, str):
            return pattern.value
    return None


def self_test_driver(driver_path: Path, errors):
    if not driver_path.exists():
        errors.append(f"driver not found: {driver_path}")
        return
    pattern = extract_consensus_regex(driver_path)
    if pattern is None:
        errors.append(f"could not extract [CONSENSUS] regex from {driver_path}")
        return
    try:
        regex = re.compile(pattern)
    except re.error as exc:
        errors.append(f"driver regex invalid: {exc}")
        return

    single = (
        "[CONSENSUS] LONG | Conviction 0.59 | 4x | Margin $0.35 | Notional ~$1.40"
    )
    double = (
        "[CONSENSUS] SHORT | Conviction 0.71 | 3x | Margin $0.50 | "
        + "Notional "
        + "~~"
        + "$2.00"
    )
    truncated = "[CONSENSUS] LONG | Conviction 0.59 | 4x | Margin $0.35"

    for label, line in (("single-tilde", single), ("double-tilde", double)):
        match = regex.search(line)
        if not match or match.group(5) != line.split("Notional ")[-1].replace("~", "").replace("$", ""):
            errors.append(f"driver regex failed {label}: {line!r}")
    if regex.search(truncated):
        errors.append("driver regex matched a truncated [CONSENSUS] line")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log", nargs="?", default="logs/cycle_log.jsonl")
    parser.add_argument("--driver", default=None)
    parser.add_argument(
        "--skip-driver",
        action="store_true",
        help="Skip the driver self-test and report that the driver check was skipped.",
    )
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args(argv)

    errors = []
    log_path = Path(args.log)
    if not log_path.exists():
        print(f"FAIL: log not found: {log_path}")
        return 2

    rows, parse_errors = load_rows(log_path)
    errors.extend(parse_errors)
    cycles = check_cycles(rows, errors)
    cycles_by_num = {
        cycle_number(row): (idx, row)
        for idx, row in enumerate(rows, 1)
        if cycle_number(row) is not None
    }
    check_corrections(rows, errors, cycles_by_num)
    note_count = check_notes(rows, errors)

    driver_path = Path(args.driver) if args.driver else DEFAULT_DRIVER
    if args.skip_driver:
        print("DRIVER CHECK SKIPPED: --skip-driver was set; driver self-test was not run")
    elif driver_path.exists():
        self_test_driver(driver_path, errors)
    else:
        errors.append(f"driver not found: {driver_path}")

    stats = metrics(cycles)
    band_missing = sum(
        1 for _, row in cycles if "band" not in (row.get("pass_rate") or {})
    )
    print(f"log: {log_path}")
    print(f"cycles: {stats['cycles']}")
    print(f"corrections: {sum(1 for r in rows if r.get('type') == 'correction')}")
    print(f"notes: {note_count}")
    print(
        f"band: standing 35-55; absent (default applied) in {band_missing} row(s)"
    )
    print(f"executions: {stats['executions']} (zero-burn {'OK' if stats['executions'] == 0 else 'VIOLATION'})")
    print(
        f"consensus>={BAR}: {stats['consensus7']}/{stats['cycles']} "
        f"({stats['consensus7'] / stats['cycles']:.1%})"
    )
    print(
        f"consensus>={NEAR_BAR}: {stats['consensus5']}/{stats['cycles']} "
        f"({stats['consensus5'] / stats['cycles']:.1%})"
    )
    print(
        f"traded/candidates: {stats['traded']}/{stats['candidates']} "
        f"({stats['traded'] / stats['candidates']:.1%})"
        if stats["candidates"]
        else "traded/candidates: 0/0"
    )
    print("stand-down reasons: " + ", ".join(
        f"{reason}={count}" for reason, count in sorted(stats["reasons"].items())
    ))
    if errors:
        print("\nRESULT: FAIL")
        for error in errors:
            print(f"  - {error}")
        return 1
    print("\nRESULT: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())