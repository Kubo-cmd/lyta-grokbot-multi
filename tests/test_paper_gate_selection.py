"""Regression: paper gate must pick reverse rounds, not guardian dumps."""

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import pumpfun_paper_gate as gate  # noqa: E402


def _write_round(path: Path) -> None:
    path.write_text(
        json.dumps(
            {
                "rows": [],
                "candidate_count": 0,
                "as_of": "2026-01-01T00:00:00Z",
            }
        ),
        encoding="utf-8",
    )


def test_gate_ignores_guardian_dumps(tmp_path, monkeypatch):
    round_path = tmp_path / "round_20260101T000000Z.json"
    guardian_path = tmp_path / "pumpfun_guardian_results_20260102T000000Z.json"
    _write_round(round_path)
    guardian_path.write_text(json.dumps({"candidates": [], "run_id": "smoke"}), encoding="utf-8")

    # Make the guardian dump newer: an unfiltered all-JSON scan would pick it.
    future = round_path.stat().st_mtime + 10
    os.utime(guardian_path, (future, future))

    monkeypatch.setattr(gate, "OUT_DIR", str(tmp_path))
    verdict = gate.run()

    assert verdict["reverse_engineer_input"] == round_path.name
