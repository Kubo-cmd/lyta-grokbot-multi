#!/usr/bin/env python3
"""Line-coverage floor for safety modules only (not a repo-wide vanity %).

Stdlib trace — no extra test dependency. Paper-only.
"""

from __future__ import annotations

import ast
import sys
import trace
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

MODULES = (
    "lyta_realized_ledger.py",
    "lyta_proof_replay.py",
    "lyta_go_live_gate.py",
    "lyta_identity_consensus.py",
    "lyta_evidence_contract.py",
    "lyta_mint_safety.py",
    "lyta_kill_switch.py",
    "lyta_loss_budget.py",
)
FLOOR = 80.0


def countable_lines(path: Path) -> set[int]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    lines: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.stmt, ast.excepthandler)) and hasattr(node, "lineno"):
            lines.add(int(node.lineno))
    return lines


def main() -> int:
    tracer = trace.Trace(count=1, trace=0, ignoredirs=[sys.prefix, sys.exec_prefix])

    def run() -> None:
        import pytest

        rc = pytest.main(
            [
                "-q",
                str(ROOT / "tests" / "test_realized_pnl_ledger.py"),
                str(ROOT / "tests" / "test_proof_gates.py"),
                str(ROOT / "tests" / "test_identity_consensus.py"),
                str(ROOT / "tests" / "test_evidence_contract.py"),
                str(ROOT / "tests" / "test_mint_safety.py"),
                str(ROOT / "tests" / "test_kill_switch.py"),
                str(ROOT / "tests" / "test_loss_budget.py"),
                str(ROOT / "tests" / "test_standalone_gates_not_wired.py"),
            ]
        )
        if rc != 0:
            raise SystemExit(rc)

    tracer.runfunc(run)
    results = tracer.results()
    hit_by_file: dict[str, set[int]] = defaultdict(set)
    for (filename, lineno), count in results.counts.items():
        name = Path(filename).name
        if name in MODULES and count:
            hit_by_file[name].add(int(lineno))

    worst = 100.0
    for name in MODULES:
        path = ROOT / name
        countable = countable_lines(path)
        hit = hit_by_file.get(name, set()) & countable
        pct = (100.0 * len(hit) / len(countable)) if countable else 0.0
        worst = min(worst, pct)
        print(f"coverage {name}: {len(hit)}/{len(countable)} = {pct:.1f}%")
        if pct < FLOOR:
            print(f"COVERAGE_FLOOR_FAIL {name} {pct:.1f}% < {FLOOR:.1f}%")
    if worst < FLOOR:
        return 1
    print(f"coverage floor ok (>= {FLOOR:.1f}%)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
