"""Fail-loud and no-false-clean checks for the paper desk.

These tests cover the review findings: missing budget gates stand down,
synthetic fallbacks are labeled, incomplete governance checks do not PASS,
and the CI secret scan cannot print matching secret lines.
"""

from __future__ import annotations

import builtins
import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def _load_grok_team():
    module_path = ROOT / "lyta-grok-desk" / "grok_team.py"
    spec = importlib.util.spec_from_file_location("lyta_grok_desk.grok_team_fail_loud", module_path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_budget_import_failure_stands_down(monkeypatch, capsys):
    gt = _load_grok_team()
    real_import = builtins.__import__

    def guarded_import(name, *args, **kwargs):
        if name == "lyta_budget":
            raise ImportError("lyta_budget blocked for test")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", guarded_import)
    router = gt.DelegationRouter(gt.TeamContext(paper_only=True, size=0.5))
    verdict = router.approve_envelope(size=0.5, pnl_pct=0.5, latency_s=1e-3, cost_tokens=0)
    captured = capsys.readouterr()
    assert verdict == "stand_down"
    assert "Budget gate unavailable" in captured.err


def test_grokbot_missing_monitor_log_is_labeled_synthetic(monkeypatch, capsys, tmp_path):
    import grokbot_multi as gbm

    missing = tmp_path / "monitor_log.csv"
    monkeypatch.setattr(gbm.os.path, "dirname", lambda _p: str(tmp_path))
    monkeypatch.setattr(gbm.os.path, "abspath", lambda _p: str(tmp_path / "grokbot_multi.py"))
    rows = gbm.load_survivors(3)
    captured = capsys.readouterr()
    assert rows
    assert all(row.get("synthetic") is True for row in rows)
    assert all(row.get("source") == "SYNTHETIC" for row in rows)
    assert "SYNTHETIC" in captured.err
    assert not missing.exists()


def test_grokbot_unfiltered_rows_are_not_treated_as_survivors(tmp_path, monkeypatch, capsys):
    import grokbot_multi as gbm

    log = tmp_path / "monitor_log.csv"
    log.write_text("symbol,filter_passed\nAAA,false\nBBB,no\n", encoding="utf-8")
    monkeypatch.setattr(gbm.os.path, "dirname", lambda _p: str(tmp_path))
    monkeypatch.setattr(gbm.os.path, "abspath", lambda _p: str(tmp_path / "grokbot_multi.py"))
    rows = gbm.load_survivors(5)
    captured = capsys.readouterr()
    assert rows == []
    assert "no filter_passed rows" in captured.err


def test_pipeline_corrupt_state_raises(tmp_path):
    from pumpfun_pipeline import CandidatePipeline

    state = tmp_path / "state.json"
    state.write_text("{not-json", encoding="utf-8")
    with pytest.raises(RuntimeError, match="Cannot read pipeline state"):
        CandidatePipeline(state_path=str(state))


def test_governance_missing_env_is_not_pass(monkeypatch):
    import governance_enforcer as ge

    monkeypatch.delenv("HERMES_HOME", raising=False)
    for key in ("GROK_BOT_TOKEN", "OPENROUTER_API_KEY", "OPENAI_API_KEY", "ANTHROPIC_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    result = ge.check_device_resources()
    assert result["details"]["model_check"].startswith("UNKNOWN")
    assert result["status"] != "PASS"


def _write_min_cycle_log(path: Path) -> None:
    row = {
        "cycle": "cycle_1",
        "utc": "2026-12-31T00:00:00Z",
        "verdict": "STAND-DOWN",
        "pass_rate": {
            "traded": 0,
            "candidates": 1,
            "rate": 0.0,
            "in_band": False,
            "band": [0.35, 0.55],
        },
        "stand_downs": [],
        "declaration": "paper-only",
        "paper_run": {"executions": 0, "votes": {"long": 0, "short": 0, "pass": 12}},
    }
    correction = {
        "type": "correction",
        "key": "regex",
        "supersedes": [],
        "corrections": [],
    }
    path.write_text(json.dumps(row) + "\n" + json.dumps(correction) + "\n", encoding="utf-8")


def test_cycle_log_missing_driver_fails(tmp_path):
    log = tmp_path / "cycle_log.jsonl"
    _write_min_cycle_log(log)
    proc = subprocess.run(
        [sys.executable, str(ROOT / "tools" / "verify_cycle_log.py"), str(log)],
        capture_output=True,
        text=True,
        cwd=str(ROOT),
    )
    assert proc.returncode != 0
    assert "driver not found" in proc.stdout


def test_cycle_log_skip_driver_is_explicit(tmp_path):
    log = tmp_path / "cycle_log.jsonl"
    _write_min_cycle_log(log)
    proc = subprocess.run(
        [
            sys.executable,
            str(ROOT / "tools" / "verify_cycle_log.py"),
            str(log),
            "--skip-driver",
        ],
        capture_output=True,
        text=True,
        cwd=str(ROOT),
    )
    assert "DRIVER CHECK SKIPPED" in proc.stdout


def test_live_scan_records_enrichment_errors(monkeypatch):
    import live_memecoins_scan as scan_mod
    import pumpfun_desk_simulator as desk

    monkeypatch.setattr(scan_mod, "fetch_candidates", lambda limit=30: [])
    monkeypatch.setattr(
        desk,
        "_enrich_curve_progress",
        lambda *a, **k: (_ for _ in ()).throw(RuntimeError("curve down")),
    )
    monkeypatch.setattr(
        desk,
        "_enrich_analyst",
        lambda *a, **k: (_ for _ in ()).throw(RuntimeError("analyst down")),
    )
    out = scan_mod.scan(limit=0, verbose=False)
    assert out["summary"]["source"] == "live_incomplete"
    assert out["summary"]["enrichment_errors"] == ["curve_progress", "analyst_score"]


def test_ci_secret_scan_does_not_print_matches_or_claim_clean():
    workflow = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    assert "Secret scan clean." not in workflow
    assert "grep -RInE" not in workflow
    assert "grep -RIlE" in workflow
    assert ">/dev/null" in workflow


def test_readme_intro_matches_paper_simulation():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert (
        "LYTA Trading Desk is a 12-agent memecoin paper trader for Solana and pump.fun tokens, "
        "built on OpenBot with Grok Bot as an optional control-plane router."
    ) in readme
    assert "does not place real trades, import wallets, or sign transactions" in readme
    assert "Some runs use synthetic data or fall back to it when an input is missing" in readme
    intro = readme.split("## 🎯 What This Is", 1)[1].split("\n## ", 1)[0].split("###", 1)[0]
    assert "—" not in intro
    assert "–" not in intro


def test_guard_audit_write_failure_is_loud(tmp_path, capsys):
    from guard.guard import Guard

    blocked_parent = tmp_path / "not-a-dir"
    blocked_parent.write_text("x", encoding="utf-8")
    g = Guard(ROOT / "guard" / "policy.json", audit_path=blocked_parent / "audit.jsonl")
    with pytest.raises(OSError):
        g._record(g.check("shell", {"command": "echo hi"}))
    captured = capsys.readouterr()
    assert "could not write guard audit log" in captured.err


def test_hardcoded_users_test_paths_are_gone():
    skip_dirs = {".git", "node_modules", ".venv", "__pycache__", ".pytest_cache"}
    offenders = []
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames if d not in skip_dirs]
        for name in filenames:
            path = Path(dirpath) / name
            if path.suffix.lower() not in {".py", ".md", ".sh", ".json", ".txt", ".ts", ".js", ".yml"}:
                continue
            text = path.read_text(encoding="utf-8", errors="ignore")
            needle = "/Users/" + "test"
            if needle in text:
                offenders.append(str(path.relative_to(ROOT)))
    assert offenders == []
