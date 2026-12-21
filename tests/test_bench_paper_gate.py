"""Tests for the paper gate bench driver.

The bench is a measurement tool, so its own parsing and aggregation are worth
pinning down: a silent dropped seed or a missed zero-trade cell would make
the evidence table look better than the engine actually produced.
"""

import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "tools"))

import bench_paper_gate as bench  # noqa: E402


class TestParseSeeds:
    def test_ranges_commas_spaces_and_mixed(self):
        assert bench.parse_seeds("0-9") == list(range(10))
        assert bench.parse_seeds("0,1,2") == [0, 1, 2]
        assert bench.parse_seeds("0-3,7") == [0, 1, 2, 3, 7]
        assert bench.parse_seeds("0 1 2") == [0, 1, 2]
        assert bench.parse_seeds("0-3 7") == [0, 1, 2, 3, 7]
        assert bench.parse_seeds("  0-1 , 2  ") == [0, 1, 2]

    def test_empty_and_duplicates(self):
        assert bench.parse_seeds("") == []
        assert bench.parse_seeds("3,1,3") == [1, 3]


class TestSummarize:
    def test_no_trade_cells_are_failures_not_silent(self):
        cells = [
            bench.BenchCell(
                consensus=7,
                signal_gate=0.35,
                seed=0,
                trades=10,
                wins=4,
                win_rate=40.0,
                returncode=0,
            ),
            bench.BenchCell(
                consensus=7,
                signal_gate=0.35,
                seed=1,
                trades=0,
                wins=0,
                win_rate=None,
                returncode=0,
                no_trades=True,
            ),
        ]
        rows = bench.summarize(cells, include_rollup=False)
        assert len(rows) == 1
        row = rows[0]
        assert row["trades"] == 10
        assert row["wins"] == 4
        assert row["in_band"] == 1  # seed 0 at 40%; no-trade seed 1 is not in band
        assert row["failures"] == 1

    def test_pooled_row_rolls_up_across_consensus_values(self):
        cells = [
            bench.BenchCell(5, 0.35, 0, 4, 2, 50.0, 0),
            bench.BenchCell(7, 0.35, 1, 6, 2, 33.3, 0),
        ]
        rows = bench.summarize(cells, include_rollup=True)
        by_consensus = {r["consensus"]: r for r in rows if r["signal_gate"] is None}
        assert set(by_consensus) == {5, 7}
        assert by_consensus[5]["trades"] == 4
        assert by_consensus[7]["trades"] == 6
        assert rows[-1]["signal_gate"] is None


class TestBenchCli:
    def test_one_step_is_reported_as_no_trade_exit_one(self, tmp_path, capsys):
        rc = bench.main(
            [
                "--seeds",
                "0",
                "1",
                "--consensus",
                "7",
                "--steps",
                "1",
                "--workers",
                "2",
                "--out",
                str(tmp_path / "out.json"),
            ]
        )
        assert rc == 1
        captured = capsys.readouterr()
        assert "no closed trades" in captured.err.lower()
        assert "0/2" in captured.out
        payload = json.loads((tmp_path / "out.json").read_text())
        assert len(payload["cells"]) == 2
        assert all(c["no_trades"] for c in payload["cells"])

    def test_quoted_multi_values_are_accepted(self, tmp_path):
        rc = bench.main(
            [
                "--seeds",
                "0",
                "--consensus",
                "7 8",
                "--signal-gates",
                "0.35 0.60",
                "--steps",
                "1",
                "--workers",
                "2",
                "--out",
                str(tmp_path / "out.json"),
            ]
        )
        assert rc == 1
        payload = json.loads((tmp_path / "out.json").read_text())
        assert len(payload["cells"]) == 4
        assert {c["consensus"] for c in payload["cells"]} == {7, 8}
        assert {c["signal_gate"] for c in payload["cells"]} == {0.35, 0.6}
        assert payload["consensus"] == [7, 8]
        assert payload["signal_gates"] == [0.35, 0.6]
