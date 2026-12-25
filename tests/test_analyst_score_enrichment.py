"""Tests for REAL analyst_score enrichment in the live lane.

The live lane must carry a real desk analyst_score (computed by the pure
_desk_analyst_score from real adapter fields) instead of a fabricated value or
an unearned MISSING. These tests are offline: they never hit the network and
use the real build_lane_features/audit_entry_gate so the wiring is genuine.
"""

import pytest

from live_memecoins_scan import audit_entry_gate, build_lane_features
from pumpfun_desk_simulator import _desk_analyst_score, _enrich_analyst


def _cand(**over):
    base = {
        "token_address": "B7ohau8jhjyhiUrWovippfexKk9TbNCYYiYDdMnGQLHw",
        "asset": "TEST",
        "chain": "solana",
        "liquidity_usd": 500_000.0,
        "buys_5m": 800,
        "volume_h24": 300_000.0,
        "top10_pct": 25.0,
        "rug_risk": 0.4,
    }
    base.update(over)
    return base


def _healthy(**over):
    return _cand(**over)


def _weak():
    return _cand(
        liquidity_usd=2_000.0,
        buys_5m=3,
        volume_h24=1_500.0,
        top10_pct=95.0,
        rug_risk=9.5,
    )


def test_enrich_analyst_matches_desk_scorer():
    c = _healthy()
    n = _enrich_analyst([c])
    assert n == 1
    assert c["analyst_score"] == pytest.approx(
        _desk_analyst_score(500_000.0, 800, 300_000.0, 25.0, 0.4), abs=1e-9
    )
    assert 0.0 <= c["analyst_score"] <= 1.0


def test_enrich_analyst_pure_deterministic():
    a = _healthy()
    b = _healthy()
    _enrich_analyst([a, b])
    assert a["analyst_score"] == b["analyst_score"]


def test_enrich_analyst_missing_any_input_stays_missing():
    # missing rug_risk
    c = _healthy()
    del c["rug_risk"]
    _enrich_analyst([c])
    assert "analyst_score" not in c

    # non-numeric liquidity
    c2 = _healthy(liquidity_usd="not-a-number")
    _enrich_analyst([c2])
    assert "analyst_score" not in c2

    # None top10
    c3 = _healthy(top10_pct=None)
    _enrich_analyst([c3])
    assert "analyst_score" not in c3


def test_enrich_analyst_never_overwrites_known_score():
    c = _healthy(analyst_score=0.42)
    n = _enrich_analyst([c])
    assert n == 0
    assert c["analyst_score"] == 0.42


def test_lane_wiring_healthy_analyst_passes_gate_offline():
    c = _healthy()
    _enrich_analyst([c])
    feats, present, missing = build_lane_features(c)
    assert "analyst_score" in present
    assert feats["analyst_score"] == pytest.approx(c["analyst_score"], abs=1e-9)
    gate = audit_entry_gate(
        feats, present, liquidity_usd=c["liquidity_usd"], missing_extra=missing
    )
    cond = next(x for x in gate["conditions"] if x["key"] == "analyst_score")
    assert cond["status"] == "PASS"
    assert cond["value"] == pytest.approx(
        _desk_analyst_score(500_000.0, 800, 300_000.0, 25.0, 0.4), abs=1e-9
    )
    assert c["analyst_score"] > 0.60


def test_lane_wiring_weak_analyst_fails_gate_offline():
    c = _weak()
    _enrich_analyst([c])
    feats, present, missing = build_lane_features(c)
    gate = audit_entry_gate(
        feats, present, liquidity_usd=c["liquidity_usd"], missing_extra=missing
    )
    cond = next(x for x in gate["conditions"] if x["key"] == "analyst_score")
    assert cond["status"] == "FAIL"
    assert c["analyst_score"] < 0.60
    assert gate["ok"] is False


def test_lane_wiring_missing_inputs_reports_missing_not_pass():
    c = _healthy()
    del c["rug_risk"]  # no enrichment -> analyst_score absent
    feats, present, missing = build_lane_features(c)
    assert "analyst_score" not in feats
    gate = audit_entry_gate(
        feats, present, liquidity_usd=c.get("liquidity_usd"), missing_extra=missing
    )
    cond = next(x for x in gate["conditions"] if x["key"] == "analyst_score")
    assert cond["status"] == "MISSING"
    assert "analyst_score" in gate["missing"]
    assert gate["ok"] is False  # a data gap blocks, it does not pass


def test_scan_wires_analyst_enrichment_offline(monkeypatch):
    """scan() must call the real _enrich_analyst on the fetched candidates."""
    import live_memecoins_scan as lms
    import pumpfun_desk_simulator as pds

    c = _healthy()
    monkeypatch.setattr(lms, "fetch_candidates", lambda limit: [c])
    # skip the on-chain RPC enrichment in this offline test
    monkeypatch.setattr(pds, "_enrich_curve_progress", lambda cands, timeout=5: 0)

    lms.scan(limit=1, verbose=False, json_out=None)

    assert "analyst_score" in c
    assert c["analyst_score"] == pytest.approx(
        _desk_analyst_score(500_000.0, 800, 300_000.0, 25.0, 0.4), abs=1e-9
    )