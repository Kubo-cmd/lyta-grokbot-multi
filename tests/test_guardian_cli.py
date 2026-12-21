"""CLI contract tests for the paper-only guardian.

The unit tests cover the Guardian API; these cover the actual subprocess flags
(--live refusal, --no-journal, and parent-directory journal creation) so the
manual smokes stay regressions.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
GUARDIAN = REPO / "pumpfun_guardian.py"
ARTIFACTS = REPO / "research/artifacts"
LIVE_KEYS = (
    "PUMPFUN_API_KEY",
    "DEXSCREENER_API_KEY",
    "GECKO_TERMINAL_API_KEY",
    "BIRDEYE_API_KEY",
)


def _clean_env(extra: dict[str, str] | None = None) -> dict[str, str]:
    env = os.environ.copy()
    for key in LIVE_KEYS:
        env.pop(key, None)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    if extra:
        env.update(extra)
    return env


def _run_cli(
    args: list[str], tmp_path: Path, extra_env: dict[str, str] | None = None
) -> subprocess.CompletedProcess[str]:
    """Run the guardian CLI and remove any results JSON it writes into the repo."""
    before = {p.name for p in ARTIFACTS.glob("pumpfun_guardian_results_*.json")}
    try:
        return subprocess.run(
            [sys.executable, str(GUARDIAN), *args],
            cwd=REPO,
            env=_clean_env(extra_env),
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
    finally:
        for name in {p.name for p in ARTIFACTS.glob("pumpfun_guardian_results_*.json")} - before:
            (ARTIFACTS / name).unlink(missing_ok=True)


def test_cli_live_refuses_without_keys(tmp_path: Path) -> None:
    proc = _run_cli(["--live", "--count", "1"], tmp_path)
    assert proc.returncode == 2
    assert "REFUSED live mode" in proc.stdout
    assert not list(tmp_path.glob("*.jsonl"))


def test_cli_live_refuses_with_partial_keys(tmp_path: Path) -> None:
    proc = _run_cli(
        ["--live", "--count", "1"],
        tmp_path,
        extra_env={"PUMPFUN_API_KEY": "dummy-not-a-real-key"},
    )
    assert proc.returncode == 2
    assert "REFUSED live mode" in proc.stdout
    assert not list(tmp_path.glob("*.jsonl"))


def test_cli_no_journal_writes_nothing(tmp_path: Path) -> None:
    journal = tmp_path / "should_not_exist.jsonl"
    proc = _run_cli(["--count", "1", "--no-journal", "--journal", str(journal)], tmp_path)
    assert proc.returncode == 0
    assert not journal.exists()
    assert "journal ->" not in proc.stdout
    assert "results ->" in proc.stdout


def test_cli_journal_creates_parent_directories(tmp_path: Path) -> None:
    journal = tmp_path / "nested" / "deep" / "guardian.jsonl"
    proc = _run_cli(["--count", "3", "--journal", str(journal)], tmp_path)
    assert proc.returncode == 0
    assert journal.exists()
    lines = [json.loads(line) for line in journal.read_text(encoding="utf-8").splitlines()]
    assert len(lines) >= 3
    assert len({line["run_id"] for line in lines}) == 1
    assert all(line["event"] == "guardian_decision" for line in lines)
    assert all(
        {"verdict", "reasons", "dev_holdings", "dev_wallet_exit"} <= set(line) for line in lines
    )
    assert all(line["paper_only"] is True for line in lines)
    assert all(line["live_mode"] is False for line in lines)
    assert all(
        line["dev_holdings"] is None or isinstance(line["dev_holdings"], (int, float))
        for line in lines
    )
    assert all(isinstance(line["dev_wallet_exit"], bool) for line in lines)
