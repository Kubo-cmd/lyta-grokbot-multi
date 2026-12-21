#!/usr/bin/env python3
"""Build the human-readable x20 research report from the validated matrix.

The report is a decision log, not a trade instruction. It keeps the evidence,
the fit score, the risk, and the next step visible for every candidate.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import validator

STATUS_ORDER = {"adopt": 0, "adapt": 1, "observe": 2, "accept": 3, "reject": 4}
STATUS_LABELS = {
    "adopt": "Adopt / inspect closely",
    "adapt": "Adapt into paper design",
    "observe": "Observe / track only",
    "accept": "Accept as-is",
    "reject": "Reject / do not use",
}


def load_rows(matrix_path: Path) -> list[dict[str, str]]:
    with matrix_path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def load_sources(sources_path: Path) -> dict[str, dict[str, Any]]:
    with sources_path.open(encoding="utf-8") as handle:
        data = json.load(handle)
    return {str(item["post_id"]): item for item in data["sources"]}


def _sort_key(row: dict[str, str]) -> tuple[int, int, str]:
    return (
        STATUS_ORDER.get(row.get("status", ""), 99),
        -int(row.get("fit_score", "0")),
        row.get("id", ""),
    )


def _md_table(headers: list[str], rows: list[list[Any]]) -> str:
    lines = ["| " + " | ".join(headers) + " |", "|" + "|".join("---" for _ in headers) + "|"]
    for row in rows:
        lines.append("| " + " | ".join(str(cell).replace("|", "\\|") for cell in row) + " |")
    return "\n".join(lines)


def build_report(
    matrix_path: Path,
    sources_path: Path,
    out_path: Path,
    now: datetime | None = None,
) -> dict[str, Any]:
    rows = load_rows(matrix_path)
    sources = load_sources(sources_path)
    validation = validator.validate(matrix_path, sources_path)
    now = now or datetime.now(UTC)
    generated = now.astimezone(UTC).strftime("%Y-%m-%d %H:%M UTC")

    status_counts = Counter(row["status"] for row in rows)
    sorted_rows = sorted(rows, key=_sort_key)
    top_rows = [row for row in sorted_rows if int(row["fit_score"]) >= 7]
    rejects = [row for row in sorted_rows if row["status"] == "reject"]
    adopted = [row for row in sorted_rows if row["status"] == "adopt"]
    adapted = [row for row in sorted_rows if row["status"] == "adapt"]
    observed = [row for row in sorted_rows if row["status"] == "observe"]

    lines: list[str] = []
    lines.append("# LYTA x20 research report")
    lines.append("")
    lines.append(f"- **Generated:** {generated}")
    lines.append("- **Target:** `lyta-x20-2026-12-04`")
    lines.append(
        "- **Objective:** decide which of ten public X posts (and linked repos/tools) are worth changing LYTA's paper-only desk, and which should be rejected or monitored only."
    )
    lines.append(
        "- **Scope:** zero-burn, read-only research. No live trading, no wallet keys, no execution. Public-post claims are labeled self-reported where relevant."
    )
    lines.append("")
    lines.append("## Validation")
    lines.append("")
    lines.append(
        f"- Matrix rows: **{validation['matrix_rows']}**; sources: **{validation['source_count']}**; "
        f"status counts: {', '.join(f'{k}={v}' for k, v in sorted(validation['status_counts'].items()))}."
    )
    lines.append(
        f"- Errors: **{len(validation['errors'])}**; warnings: **{len(validation['warnings'])}**."
    )
    if validation["errors"]:
        lines.append("")
        lines.append("Validation errors:")
        lines.append("")
        for error in validation["errors"]:
            lines.append(f"- {error}")
    else:
        lines.append("")
        lines.append(
            "The matrix passes the structural checks: 20 unique rows, 10 sources, every row covered, and no missing required fields."
        )
    lines.append("")
    lines.append(
        f"**Adoption verdict:** `ADR-001.md` — "
        f"{status_counts.get('adopt', 0)} adopt, {status_counts.get('adapt', 0)} adapt, "
        f"{status_counts.get('observe', 0)} observe, {status_counts.get('reject', 0)} reject. "
        "Adopt the harness/process pattern, not a trading signal."
    )
    lines.append("")
    lines.append("## Decision summary")
    lines.append("")
    lines.append(
        _md_table(
            ["Status", "Count", "Use"],
            [
                [
                    "adopt",
                    status_counts.get("adopt", 0),
                    "Inspect closely; this is the strongest candidate.",
                ],
                [
                    "adapt",
                    status_counts.get("adapt", 0),
                    "Borrow the structure, then test it in the paper desk.",
                ],
                [
                    "observe",
                    status_counts.get("observe", 0),
                    "Keep on the watchlist; no implementation yet.",
                ],
                ["accept", status_counts.get("accept", 0), "Use as-is."],
                [
                    "reject",
                    status_counts.get("reject", 0),
                    "Do not use; keep as a no-signal or red-flag example.",
                ],
            ],
        )
    )
    lines.append("")
    if adopted:
        lines.append(
            "**Adopt/inspect:** "
            + ", ".join(f"`{row['id']}` {row['name']}" for row in adopted)
            + "."
        )
    if adapted:
        lines.append("")
        lines.append(
            "**Adapt:** " + "; ".join(f"`{row['id']}` {row['name']}" for row in adapted) + "."
        )
    if observed:
        lines.append("")
        lines.append(
            "**Observe:** " + "; ".join(f"`{row['id']}` {row['name']}" for row in observed) + "."
        )
    if rejects:
        lines.append("")
        lines.append(
            "**Reject:** " + "; ".join(f"`{row['id']}` {row['name']}" for row in rejects) + "."
        )
    lines.append("")
    lines.append("## Top candidates (fit 7-8)")
    lines.append("")
    if top_rows:
        lines.append(
            _md_table(
                ["ID", "Fit", "Confidence", "Status", "Candidate", "Why it matters"],
                [
                    [
                        row["id"],
                        row["fit_score"],
                        row["confidence"],
                        row["status"],
                        row["name"],
                        row["lyta_take"][:220] + ("..." if len(row["lyta_take"]) > 220 else ""),
                    ]
                    for row in top_rows
                ],
            )
        )
    else:
        lines.append("No candidate scored 7 or above.")
    lines.append("")
    lines.append("## Full matrix")
    lines.append("")
    lines.append(
        _md_table(
            ["ID", "Status", "Fit", "Confidence", "Type", "Candidate", "Source", "Next step"],
            [
                [
                    row["id"],
                    row["status"],
                    row["fit_score"],
                    row["confidence"],
                    row["candidate_type"],
                    row["name"],
                    f"{row['source_handle']} / `{row['source_post_id']}`",
                    row["next_step"][:180] + ("..." if len(row["next_step"]) > 180 else ""),
                ]
                for row in sorted_rows
            ],
        )
    )
    lines.append("")
    lines.append("## Evidence ledger")
    lines.append("")
    for row in sorted_rows:
        lines.append(f"### `{row['id']}` — {row['name']}")
        lines.append("")
        lines.append(
            f"- **Status / fit / confidence:** `{row['status']}` / {row['fit_score']} / {row['confidence']}"
        )
        lines.append(f"- **Source:** {row['source_handle']} — {row['source_url']}")
        lines.append(f"- **Problem:** {row['problem']}")
        lines.append(f"- **LYTA take:** {row['lyta_take']}")
        lines.append(f"- **Evidence:** {row['evidence']}")
        lines.append(f"- **Risk:** {row['risk']}")
        lines.append(f"- **Next step:** {row['next_step']}")
        lines.append("")

    lines.append("## Source ledger")
    lines.append("")
    lines.append(
        _md_table(
            ["Post ID", "Handle", "Published (UTC)", "Title", "Notes"],
            [
                [
                    post_id,
                    source.get("handle", ""),
                    source.get("published_utc", ""),
                    source.get("post_title", ""),
                    source.get("notes", ""),
                ]
                for post_id, source in sources.items()
            ],
        )
    )
    lines.append("")
    lines.append("## What would change the decision")
    lines.append("")
    lines.append(
        "- A repo license appears for the prediction-market bot, or the repo shows an active maintainer and a paper-mode path."
    )
    lines.append(
        "- The order-flow post links code or a dataset; until then, the formulas are research prompts, not a signal."
    )
    lines.append(
        "- A public ledger or audited P&L appears for the Hyperliquid or 8no0x8 examples; self-reported numbers alone do not change the risk classification."
    )
    lines.append(
        "- The quant-leak page is re-checked and its count/license metadata is stable; the index remains discovery-only."
    )
    lines.append(
        "- A repository audit finds a paper path, explicit non-goals, and no wallet/signing capability before any candidate moves from observe/adapt to adopt."
    )
    lines.append("")
    lines.append("## Guardrails")
    lines.append("")
    lines.append(
        "- This report is observation-only and paper-only. It does not authorize an order, a wallet connection, or a signing key."
    )
    lines.append(
        "- Self-reported P&L, screenshots, and 'free' framing are evidence claims, not verified performance."
    )
    lines.append(
        "- Verify licenses, maintenance, dependencies, network calls, and paper-mode behavior before adopting a component."
    )
    lines.append("- Any go-live move requires explicit approval and a separate risk review.")
    lines.append("")
    lines.append("## Verification")
    lines.append("")
    lines.append("```bash")
    lines.append("make research-x20")
    lines.append("make research-x20-report")
    lines.append("python3 -m pytest tests/test_research_x20.py -q")
    lines.append("```")
    lines.append("")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(lines), encoding="utf-8")
    return {
        "ok": validation["ok"],
        "out": str(out_path),
        "rows": len(rows),
        "sources": len(sources),
        "errors": validation["errors"],
        "warnings": validation["warnings"],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--matrix", type=Path, default=Path("research/x20/matrix.csv"))
    parser.add_argument("--sources", type=Path, default=Path("research/x20/sources.json"))
    parser.add_argument("--out", type=Path, default=Path("research/x20/REPORT.md"))
    args = parser.parse_args()

    result = build_report(args.matrix, args.sources, args.out)
    if not result["ok"]:
        print("report build: validation failed", file=sys.stderr)
        for error in result["errors"]:
            print(f"  - {error}", file=sys.stderr)
        return 1
    print(f"report: {result['out']}")
    print(f"rows: {result['rows']}; sources: {result['sources']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
