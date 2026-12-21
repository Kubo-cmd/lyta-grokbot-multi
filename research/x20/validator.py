#!/usr/bin/env python3
"""Validate the LYTA x20 research matrix.

The matrix is read-only research material. This script checks shape, source
coverage, and the fields that a report should not silently drop. It does not
fetch the web, execute anything, or interpret trading advice.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

REQUIRED_COLUMNS = {
    "id",
    "source_post_id",
    "source_handle",
    "source_url",
    "source_published_utc",
    "candidate_type",
    "name",
    "repo_or_url",
    "problem",
    "lyta_take",
    "evidence",
    "fit_score",
    "confidence",
    "status",
    "risk",
    "next_step",
}

ALLOWED_STATUS = {"observe", "adapt", "accept", "adopt", "reject"}
ALLOWED_CONFIDENCE = {"low", "low-medium", "medium", "medium-high", "high"}
ALLOWED_CANDIDATE_TYPES = {
    "catalog-index",
    "architecture-reference",
    "playbook",
    "case-study",
    "signal-hypothesis",
    "risk-model",
    "repo",
    "process",
    "strategy-baseline",
    "repo-shortlist",
    "skill-package",
    "product",
    "signal-quality-check",
    "research-note",
    "prompt-risk",
}
POST_ID_RE = re.compile(r"^\d{15,25}$")
SOURCE_URL_RE = re.compile(r"^https://x\.com/[^/]+/status/\d+$")
SECRET_RE = re.compile(
    r"(?i)\b(api[_-]?key|secret|password|private[_-]?key|mnemonic)\b"
    r"\s*[:=]\s*[\"'`]?[^\s\"'`]{8,}"
)


def _parse_utc(value: str) -> datetime | None:
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(UTC)
    except (TypeError, ValueError):
        return None


def load_matrix(path: Path) -> tuple[list[dict[str, str]], list[str]]:
    with path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames is None:
            return [], [f"{path}: missing header"]
        missing = REQUIRED_COLUMNS - set(reader.fieldnames)
        if missing:
            return [], [f"{path}: missing columns: {', '.join(sorted(missing))}"]
        return list(reader), []


def load_sources(path: Path) -> tuple[dict[str, dict[str, Any]], list[str]]:
    with path.open(encoding="utf-8") as handle:
        data = json.load(handle)
    sources = data.get("sources")
    if not isinstance(sources, list):
        return {}, [f"{path}: 'sources' must be a list"]
    index: dict[str, dict[str, Any]] = {}
    errors: list[str] = []
    for item in sources:
        post_id = str(item.get("post_id", "")).strip()
        if not POST_ID_RE.fullmatch(post_id):
            errors.append(f"{path}: invalid source post_id {post_id!r}")
            continue
        if post_id in index:
            errors.append(f"{path}: duplicate source post_id {post_id}")
            continue
        index[post_id] = item
    return index, errors


def validate(
    matrix_path: Path,
    sources_path: Path,
    expected_rows: int = 20,
    expected_sources: int = 10,
) -> dict[str, Any]:
    errors: list[str] = []
    warnings: list[str] = []
    matrix, load_errors = load_matrix(matrix_path)
    errors.extend(load_errors)
    sources, source_errors = load_sources(sources_path)
    errors.extend(source_errors)

    if matrix:
        ids = [row.get("id", "") for row in matrix]
        if len(ids) != len(set(ids)):
            dupes = sorted({row_id for row_id in ids if ids.count(row_id) > 1})
            errors.append(f"duplicate row ids: {', '.join(dupes)}")
        if len(matrix) != expected_rows:
            errors.append(f"expected {expected_rows} rows, found {len(matrix)}")

        source_ids = [row.get("source_post_id", "").strip() for row in matrix]
        unknown = sorted({sid for sid in source_ids if sid not in sources})
        if unknown:
            errors.append(
                f"matrix source_post_id(s) missing from sources.json: {', '.join(unknown)}"
            )
        missing_rows = sorted(set(sources) - set(source_ids))
        if missing_rows:
            errors.append(f"source(s) with no matrix row: {', '.join(missing_rows)}")

        row_counts = Counter(source_ids)
        for sid, count in sorted(row_counts.items()):
            if count > 2:
                warnings.append(f"source {sid} has {count} rows; the x20 target allows at most 2")

        for row in matrix:
            row_id = row.get("id", "<missing id>")
            for column in REQUIRED_COLUMNS:
                if not str(row.get(column, "")).strip():
                    errors.append(f"{row_id}: empty {column}")

            try:
                score = int(str(row.get("fit_score", "")).strip())
            except ValueError:
                errors.append(f"{row_id}: fit_score is not an integer")
                score = 0
            if not 1 <= score <= 8:
                errors.append(f"{row_id}: fit_score must be 1-8, got {score}")

            if row.get("status") not in ALLOWED_STATUS:
                errors.append(f"{row_id}: invalid status {row.get('status')!r}")
            if row.get("confidence") not in ALLOWED_CONFIDENCE:
                errors.append(f"{row_id}: invalid confidence {row.get('confidence')!r}")
            if row.get("candidate_type") not in ALLOWED_CANDIDATE_TYPES:
                errors.append(f"{row_id}: invalid candidate_type {row.get('candidate_type')!r}")

            if row.get("source_post_id") not in sources:
                # Already reported by the unknown-source check above.
                pass
            elif not _parse_utc(row.get("source_published_utc", "")):
                errors.append(
                    f"{row_id}: source_published_utc is not a valid ISO-8601 UTC timestamp"
                )
            if not SOURCE_URL_RE.match(row.get("source_url", "")):
                errors.append(f"{row_id}: source_url is not an x.com status URL")
            if len(row.get("evidence", "")) < 80:
                errors.append(f"{row_id}: evidence is too short to be auditable (<80 chars)")
            if len(row.get("lyta_take", "")) < 20:
                errors.append(f"{row_id}: lyta_take is too short to be actionable")
            if len(row.get("next_step", "")) < 15:
                errors.append(f"{row_id}: next_step is too short")
            if row.get("candidate_type") == "repo" and not row.get("repo_or_url", "").startswith(
                ("https://", "git@")
            ):
                errors.append(f"{row_id}: repo rows need a repo URL or git URL")

    if len(sources) != expected_sources:
        errors.append(f"expected {expected_sources} sources, found {len(sources)}")

    for post_id, source in sources.items():
        if not str(source.get("post_summary", "")).strip():
            errors.append(f"{post_id}: empty post_summary")
        if not str(source.get("post_title", "")).strip():
            errors.append(f"{post_id}: empty post_title")

    combined = " ".join(
        [
            str(row.get(column, ""))
            for row in matrix
            for column in ("name", "lyta_take", "evidence", "risk")
        ]
        + [
            str(source.get(key, ""))
            for source in sources.values()
            for key in ("post_summary", "notes")
        ]
    )
    if SECRET_RE.search(combined):
        warnings.append(
            "possible secret-like text found in matrix/source text; review before sharing"
        )

    status_counts = Counter(row.get("status", "") for row in matrix)
    confidence_counts = Counter(row.get("confidence", "") for row in matrix)
    return {
        "ok": not errors,
        "target_id": "lyta-x20-2026-12-04",
        "matrix_rows": len(matrix),
        "source_count": len(sources),
        "status_counts": dict(sorted(status_counts.items())),
        "confidence_counts": dict(sorted(confidence_counts.items())),
        "errors": errors,
        "warnings": warnings,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--matrix", type=Path, default=Path("research/x20/matrix.csv"))
    parser.add_argument("--sources", type=Path, default=Path("research/x20/sources.json"))
    parser.add_argument("--json-out", type=Path, default=None)
    args = parser.parse_args()

    result = validate(args.matrix, args.sources)
    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")

    if result["ok"]:
        print("x20 validation: OK")
        print(f"rows: {result['matrix_rows']}")
        print(f"sources: {result['source_count']}")
        print("status: " + ", ".join(f"{k}={v}" for k, v in result["status_counts"].items()))
        if result["warnings"]:
            print(f"warnings: {len(result['warnings'])}")
            for warning in result["warnings"]:
                print(f"  - {warning}")
        else:
            print("warnings: 0")
        return 0

    print("x20 validation: FAILED", file=sys.stderr)
    for error in result["errors"]:
        print(f"  - {error}", file=sys.stderr)
    if result["warnings"]:
        for warning in result["warnings"]:
            print(f"  warning: {warning}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
