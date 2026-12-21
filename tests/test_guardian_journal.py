"""Guardian K5 derivation and append-only decision journal tests."""

from __future__ import annotations

import json

import pytest

import pumpfun_guardian as guardian


def _candidate(**overrides) -> dict:
    cand = {
        "name": "CryptoX001",
        "symbol": "CTX001",
        "token_address": "0xdemo0000deadbeef",
        "pair": "CryptoX001/CTX001",
        "price": 0.00001,
        "is_pump": True,
        "is_new_launch": True,
        "on_bonding_curve": True,
        "analyst_score": 0.8,
        "rug_risk": 0.1,
        "liquidity": 100_000.0,
        "liquidity_usd": 100_000.0,
        "buys_5m": 20,
        "sells_5m": 1,
        "buys_total": 80,
        "change_5m": 2.0,
        "change_1h": 3.0,
        "change_6h": 4.0,
        "change_24h": 6.0,
        "unique_buyers": 40,
        "has_metadata": True,
        "vol24h": 1_000.0,
        "xray_verdict": "hold",
        "consent": 8,
        "score": 0.9,
        "tag": "",
    }
    cand.update(overrides)
    return cand


def test_guardian_k5_derived_from_zero_dev_holdings():
    guard = guardian.Guardian(seed=3)
    result = guard.judge(_candidate(dev_holdings=0.0))

    assert result["verdict"] == "KILL"
    assert result["dev_holdings"] == 0.0
    assert result["dev_wallet_exit"] is True
    assert any("dev_watch" in reason for reason in result["reasons"])


def test_guardian_k5_requires_observed_zero_not_missing_or_positive():
    guard = guardian.Guardian(seed=4)

    missing = guard.judge(_candidate(dev_holdings=None))
    positive = guard.judge(_candidate(dev_holdings=0.05))

    assert missing["verdict"] == "KEEPER"
    assert positive["verdict"] == "KEEPER"
    assert missing["dev_wallet_exit"] is False
    assert positive["dev_wallet_exit"] is False


def test_guardian_k5_explicit_flag_wins_over_holdings():
    guard = guardian.Guardian(seed=5)

    explicit_kill = guard.judge(
        _candidate(
            dev_wallet_exit=True,
            dev_holdings=0.05,
        )
    )
    explicit_keep = guard.judge(
        _candidate(
            dev_wallet_exit=False,
            dev_holdings=0.0,
        )
    )

    assert explicit_kill["verdict"] == "KILL"
    assert any("exit-flag" in reason for reason in explicit_kill["reasons"])
    assert explicit_keep["verdict"] == "KEEPER"


def test_guardian_run_kills_zero_dev_candidate(tmp_path):
    guard = guardian.Guardian(seed=17)
    path = tmp_path / "kill.jsonl"
    out = guard.run(
        [_candidate(name="Z", pair="Z/ZZZ", dev_holdings=0.0)],
        label="kill",
        journal_path=str(path),
    )

    assert out["counts"]["KILL"] == 1
    assert out["candidates"][0]["verdict"] == "KILL"
    line = json.loads(path.read_text(encoding="utf-8").splitlines()[0])
    assert line["verdict"] == "KILL"
    assert line["dev_holdings"] == 0.0
    assert line["dev_wallet_exit"] is True


def test_guardian_journal_is_append_only_and_records_seed(tmp_path):
    path = tmp_path / "guardian.jsonl"
    guard = guardian.Guardian(seed=7)

    first = guard.run(
        [_candidate(name="A", pair="A/AAA"), _candidate(name="B", pair="B/BBB")],
        label="first",
        journal_path=str(path),
    )
    lines = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]

    assert len(lines) == 2
    assert all(line["event"] == "guardian_decision" for line in lines)
    assert all(line["run_id"] == first["run_id"] for line in lines)
    assert all(line["seed"] == 7 for line in lines)
    assert all(line["paper_only"] is True for line in lines)
    assert all(line["live_mode"] is False for line in lines)
    assert all(
        {"verdict", "reasons", "dev_holdings", "dev_wallet_exit"} <= set(line) for line in lines
    )

    second = guard.run(
        [_candidate(name="C", pair="C/CCC")],
        label="second",
        journal_path=str(path),
    )
    lines = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]

    assert len(lines) == 3
    assert lines[-1]["run_id"] == second["run_id"]
    assert lines[-1]["label"] == "second"
    assert lines[-1]["seed"] == 7
    assert first["seed"] == 7
    assert second["seed"] == 7


def test_guardian_journal_creates_parent_directories(tmp_path):
    path = tmp_path / "nested" / "deep" / "guardian.jsonl"
    guard = guardian.Guardian(seed=21)

    out = guard.run([_candidate(name="D", pair="D/DDD")], label="nested", journal_path=str(path))

    assert path.exists()
    lines = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    assert len(lines) == 1
    assert lines[0]["run_id"] == out["run_id"]


def test_guardian_live_refuses_without_keys(monkeypatch):
    for key in (
        "PUMPFUN_API_KEY",
        "DEXSCREENER_API_KEY",
        "GECKO_TERMINAL_API_KEY",
        "BIRDEYE_API_KEY",
    ):
        monkeypatch.delenv(key, raising=False)
    with pytest.raises(SystemExit):
        guardian.Guardian(seed=1, live=True)


def test_guardian_paper_mode_ok_without_keys(monkeypatch):
    for key in (
        "PUMPFUN_API_KEY",
        "DEXSCREENER_API_KEY",
        "GECKO_TERMINAL_API_KEY",
        "BIRDEYE_API_KEY",
    ):
        monkeypatch.delenv(key, raising=False)
    guard = guardian.Guardian(seed=1)
    assert guard.live is False


def test_synthetic_and_frozen_candidates_do_not_hardcode_dev_exit():
    synthetic = guardian.Guardian._synthetic_candidate(0, 1)
    frozen = guardian.Guardian._rebuild_frozen_candidate("A/AAA", 8, 90.0, "")

    assert synthetic["dev_holdings"] is None
    assert "dev_wallet_exit" not in synthetic
    assert guardian.dev_wallet_exit_from_observed(synthetic) is False

    assert frozen["dev_holdings"] is None
    assert "dev_wallet_exit" not in frozen
    assert guardian.dev_wallet_exit_from_observed(frozen) is False
