from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
X20 = ROOT / "research" / "x20"
sys.path.insert(0, str(X20))

import build_report  # noqa: E402
import validator  # noqa: E402


def _rows(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def _write_matrix(path: Path, rows: list[dict[str, str]]) -> None:
    if not rows:
        raise ValueError("no rows to write")
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def _sources(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _write_sources(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def test_matrix_and_sources_shape():
    rows = _rows(X20 / "matrix.csv")
    sources = _sources(X20 / "sources.json")["sources"]

    assert len(rows) == 20
    assert len(sources) == 10
    assert len({row["id"] for row in rows}) == 20
    assert len({source["post_id"] for source in sources}) == 10

    row_sources = {row["source_post_id"] for row in rows}
    source_ids = {source["post_id"] for source in sources}
    assert row_sources == source_ids


def test_validator_accepts_checked_matrix():
    result = validator.validate(X20 / "matrix.csv", X20 / "sources.json")

    assert result["ok"], result["errors"]
    assert result["matrix_rows"] == 20
    assert result["source_count"] == 10
    assert sum(result["status_counts"].values()) == 20
    assert not result["errors"]
    assert not result["warnings"]


def test_validator_rejects_duplicate_row_id(tmp_path):
    rows = _rows(X20 / "matrix.csv")
    rows[1]["id"] = rows[0]["id"]
    matrix = tmp_path / "matrix.csv"
    _write_matrix(matrix, rows)

    result = validator.validate(matrix, X20 / "sources.json")

    assert not result["ok"]
    assert any("duplicate row ids" in error for error in result["errors"])


def test_validator_rejects_missing_source(tmp_path):
    data = _sources(X20 / "sources.json")
    data["sources"] = [
        source for source in data["sources"] if source["post_id"] != "2128623133166817568"
    ]
    sources_path = tmp_path / "sources.json"
    _write_sources(sources_path, data)

    result = validator.validate(X20 / "matrix.csv", sources_path)

    assert not result["ok"]
    assert any("missing from sources.json" in error for error in result["errors"])


def test_validator_rejects_short_evidence(tmp_path):
    rows = _rows(X20 / "matrix.csv")
    rows[0]["evidence"] = "short"
    matrix = tmp_path / "matrix.csv"
    _write_matrix(matrix, rows)

    result = validator.validate(matrix, X20 / "sources.json")

    assert not result["ok"]
    assert any("evidence is too short" in error for error in result["errors"])


def test_report_contains_every_row_and_source(tmp_path):
    out_path = tmp_path / "REPORT.md"
    result = build_report.build_report(X20 / "matrix.csv", X20 / "sources.json", out_path)

    assert result["ok"]
    text = out_path.read_text(encoding="utf-8")
    rows = _rows(X20 / "matrix.csv")
    sources = _sources(X20 / "sources.json")["sources"]

    for row in rows:
        assert f"`{row['id']}`" in text
    for source in sources:
        assert source["post_id"] in text
    assert "Errors: **0**" in text
    assert "Matrix rows: **20**; sources: **10**" in text
