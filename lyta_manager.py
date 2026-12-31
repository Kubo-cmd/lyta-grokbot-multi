#!/usr/bin/env python3
"""Paper-only performance manager for the 12 LYTA voting agents.

Implements the Agent Performance Reward System in README.md. Pruning is
recorded as a recommendation; this module never deletes agents or places trades.
"""

from __future__ import annotations

import argparse
import calendar
import csv
import json
import math
import os
import tempfile
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
PROFILE_CANDIDATES = (HERE / "agent_profiles.json", HERE / "lyta-grok-desk" / "agent_profiles.json")
LOG_COLUMNS = ["agent_id", "date", "pnl_pct", "win", "drawdown_pct", "total_score", "status"]

REWARD_LEARNING_RATE = 0.05
PRUNE_WIN_RATE_MIN = 0.35
PRUNE_DRAWDOWN_MAX = 0.50
LOSS_AVERSION = 1.5


def load_voters() -> list[dict]:
    for path in PROFILE_CANDIDATES:
        if path.is_file():
            return [p for p in json.loads(path.read_text(encoding="utf-8")) if p["bot"]]
    raise FileNotFoundError("agent_profiles.json not found")


def score_day(pnl_pct: float, drawdown_pct: float) -> dict:
    """Use the written formula. Percentage inputs are points: 3 means 3%."""
    win = pnl_pct > 0
    daily_score = 100 if win else -100
    profit_score = pnl_pct * 2.0
    volatility_penalty = -drawdown_pct * 0.5
    return {
        "win": win,
        "total_score": daily_score + profit_score + volatility_penalty,
    }


def _number(raw: object, field: str) -> float:
    if raw is None or isinstance(raw, bool) or str(raw).strip() == "":
        raise ValueError(f"missing {field}")
    value = float(str(raw))
    if not math.isfinite(value):
        raise ValueError(f"{field} must be finite")
    return value


def _aliases(voters: list[dict]) -> dict[str, str]:
    aliases: dict[str, str] = {}
    for p in voters:
        for key in ("id", "bot", "name", "old", "slug"):
            if p.get(key):
                aliases[p[key].casefold()] = p["id"]
    return aliases


def read_rows(path: Path, voters: list[dict], *, required_columns=None) -> dict:
    aliases = _aliases(voters)
    records: dict[tuple[str, str], dict] = {}
    with path.open(newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        required = required_columns or ["agent_id", "date", "pnl_pct", "drawdown_pct"]
        missing = [c for c in required if c not in (reader.fieldnames or [])]
        if missing:
            raise ValueError(f"{path}: missing columns: {', '.join(missing)}")
        for line, row in enumerate(reader, start=2):
            try:
                raw_id = (row.get("agent_id") or "").strip()
                agent_id = aliases.get(raw_id.casefold())
                if agent_id is None:
                    raise ValueError(f"unknown voting agent {raw_id!r}")
                raw_date = (row.get("date") or "").strip()
                day = date.fromisoformat(raw_date)
                if day.isoformat() != raw_date:
                    raise ValueError("date must be YYYY-MM-DD")
                pnl = _number(row.get("pnl_pct"), "pnl_pct")
                dd = _number(row.get("drawdown_pct"), "drawdown_pct")
                if pnl < -100:
                    raise ValueError("pnl_pct cannot be below -100")
                if not 0 <= dd <= 100:
                    raise ValueError("drawdown_pct must be between 0 and 100")
                key = (agent_id, raw_date)
                if key in records:
                    raise ValueError(f"duplicate row for {agent_id} on {raw_date}")
                records[key] = {
                    "agent_id": agent_id,
                    "date": raw_date,
                    "pnl_pct": pnl,
                    "drawdown_pct": dd,
                }
            except (ValueError, TypeError) as exc:
                raise ValueError(f"{path}:{line}: {exc}") from exc
    return records


def _compound(rows: list[dict]) -> float:
    equity = 1.0
    for row in rows:
        equity *= 1.0 + row["pnl_pct"] / 100.0
    return (equity - 1.0) * 100.0


def _week_bounds(day: date) -> tuple[date, date]:
    start = day - timedelta(days=day.weekday())
    return start, start + timedelta(days=6)


def _month_bounds(day: date) -> tuple[date, date]:
    last = calendar.monthrange(day.year, day.month)[1]
    return day.replace(day=1), day.replace(day=last)


def _losing_periods(rows: list[dict], through: date, bounds) -> int:
    """Count consecutive losing calendar periods that ended on or before through."""
    groups: dict[date, list[dict]] = {}
    for row in rows:
        start, end = bounds(date.fromisoformat(row["date"]))
        if end <= through:
            groups.setdefault(start, []).append(row)
    current, end = bounds(through)
    if end > through:
        current = bounds(current - timedelta(days=1))[0]
    streak = 0
    while current in groups and _compound(groups[current]) < 0:
        streak += 1
        current = bounds(current - timedelta(days=1))[0]
    return streak


def evaluate(records: dict, voters: list[dict], as_of: date) -> tuple[list[dict], list[dict]]:
    output: list[dict] = []
    summaries: list[dict] = []
    for p in voters:
        rows = sorted(
            (r for (agent, _), r in records.items() if agent == p["id"]),
            key=lambda r: r["date"],
        )
        equity = 1.0
        peak = 1.0
        max_dd = 0.0
        losing_days = 0
        cumulative_score = 0.0
        prune_reasons: list[str] = []
        history: list[dict] = []
        for row in rows:
            day = date.fromisoformat(row["date"])
            if history:
                previous_day = date.fromisoformat(history[-1]["date"])
                for bounds, reason in (
                    (_week_bounds, "3 consecutive losing weeks"),
                    (_month_bounds, "3 consecutive losing months"),
                ):
                    end = bounds(previous_day)[1]
                    if end < day and _losing_periods(history, end, bounds) >= 3 and reason not in prune_reasons:
                        prune_reasons.append(reason)
            history.append(row)
            equity *= 1.0 + row["pnl_pct"] / 100.0
            peak = max(peak, equity)
            close_dd = (peak - equity) / peak if peak > 0 else 1.0
            max_dd = max(max_dd, close_dd, row["drawdown_pct"] / 100.0)
            if row["pnl_pct"] < 0:
                previous = date.fromisoformat(history[-2]["date"]) if len(history) > 1 else None
                losing_days = losing_days + 1 if previous == day - timedelta(days=1) else 1
            else:
                losing_days = 0

            triggered: list[str] = []
            if losing_days >= 5:
                triggered.append("5 consecutive losing days")
            if _losing_periods(history, day, _week_bounds) >= 3:
                triggered.append("3 consecutive losing weeks")
            if _losing_periods(history, day, _month_bounds) >= 3:
                triggered.append("3 consecutive losing months")
            if max_dd > PRUNE_DRAWDOWN_MAX + 1e-12:
                triggered.append("cumulative drawdown > 50%")
            first = date.fromisoformat(history[0]["date"])
            if (day - first).days >= 20:
                window = [
                    r
                    for r in history
                    if day - timedelta(days=20) <= date.fromisoformat(r["date"]) <= day
                ]
                if sum(r["pnl_pct"] > 0 for r in window) / len(window) < PRUNE_WIN_RATE_MIN:
                    triggered.append("3-week win rate < 35%")
            for reason in triggered:
                if reason not in prune_reasons:
                    prune_reasons.append(reason)

            scored = score_day(row["pnl_pct"], row["drawdown_pct"])
            cumulative_score += scored["total_score"]
            output.append(
                {
                    "agent_id": p["id"],
                    "date": row["date"],
                    "pnl_pct": _fmt(row["pnl_pct"]),
                    "win": "true" if scored["win"] else "false",
                    "drawdown_pct": _fmt(row["drawdown_pct"]),
                    "total_score": _fmt(scored["total_score"]),
                    "status": "prune" if prune_reasons else "retain",
                }
            )

        if history:
            last = date.fromisoformat(history[-1]["date"])
            for bounds, reason in (
                (_week_bounds, "3 consecutive losing weeks"),
                (_month_bounds, "3 consecutive losing months"),
            ):
                end = bounds(last)[1]
                if end <= as_of and _losing_periods(history, end, bounds) >= 3 and reason not in prune_reasons:
                    prune_reasons.append(reason)
            if prune_reasons:
                output[-1]["status"] = "prune"

        summaries.append(
            {
                "agent_id": p["id"],
                "name": p["name"],
                "days": len(rows),
                "cumulative_score": cumulative_score,
                "return_pct": (equity - 1.0) * 100.0,
                "max_drawdown_pct": max_dd * 100.0,
                "prune_reasons": prune_reasons,
            }
        )
    summaries.sort(key=lambda s: (s["days"] == 0, -s["cumulative_score"]))
    return sorted(output, key=lambda r: (r["date"], r["agent_id"])), summaries


def _fmt(value: float) -> str:
    return format(round(value, 10), ".10g")


def _write_log(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".performance-", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=LOG_COLUMNS)
            writer.writeheader()
            writer.writerows(rows)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def review(input_path: Path, log_path: Path, as_of: date | None = None, dry_run=False) -> str:
    voters = load_voters()
    if input_path.resolve() == log_path.resolve():
        raise ValueError("input and performance log must be different files")
    if as_of is None:
        as_of = datetime.now(ZoneInfo("America/Los_Angeles")).date()

    records = read_rows(log_path, voters, required_columns=LOG_COLUMNS) if log_path.exists() else {}
    if input_path.exists():
        records.update(read_rows(input_path, voters))
    for _, day in records:
        if date.fromisoformat(day) > as_of:
            raise ValueError(f"performance date {day} is after {as_of.isoformat()}")

    output, summaries = evaluate(records, voters, as_of)
    if output and not dry_run:
        _write_log(log_path, output)

    lines = ["[MANAGER] Performance Manager | paper-only review of 12 voting agents"]
    rank = 0
    for s in summaries:
        if not s["days"]:
            lines.append(f"  {s['name']} ({s['agent_id']}): no daily performance data")
            continue
        rank += 1
        status = (
            "PRUNE recommended: " + "; ".join(s["prune_reasons"])
            if s["prune_reasons"]
            else "retain"
        )
        lines.append(
            f"  {rank}. {s['name']} ({s['agent_id']}): score {s['cumulative_score']:.2f} | "
            f"{s['days']} day(s) | return {s['return_pct']:.2f}% | "
            f"max drawdown {s['max_drawdown_pct']:.2f}% | {status}"
        )
    if not output:
        lines.append(
            f"[MANAGER] No scores calculated. Add daily paper results to {input_path} "
            "with columns agent_id,date,pnl_pct,drawdown_pct."
        )
    elif dry_run:
        lines.append(f"[MANAGER] Dry run: {len(output)} daily score(s); no file written.")
    else:
        lines.append(f"[MANAGER] Saved {len(output)} daily score(s) to {log_path}.")
    lines.append("[MANAGER] No agents deleted. No trades placed.")
    return "\n".join(lines)


def main() -> int:
    default_dir = (
        Path(os.environ.get("OPENBOT_HOME", str(Path.home() / ".openbot")))
        / "agents"
        / "lyta-grok-desk-manager"
    )
    parser = argparse.ArgumentParser(description="Review LYTA paper-agent performance.")
    parser.add_argument("--input", type=Path, default=default_dir / "daily_input.csv")
    parser.add_argument("--log", type=Path, default=default_dir / "performance_log.csv")
    parser.add_argument("--as-of", type=date.fromisoformat)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    try:
        print(review(args.input, args.log, args.as_of, args.dry_run))
    except (OSError, ValueError) as exc:
        parser.exit(1, f"[MANAGER] Review failed: {exc}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
