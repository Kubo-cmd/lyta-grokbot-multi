"""Offline tests for live_memecoins_scan (no network; fetch is injected).

Guards: production mapping/determinism, conservative-lane parity with the REAL
MemecoinLane.entry_gate (PASS and FAIL), honest MISSING on live-shaped data, synthetic-vs-absent
pair keys, aggregate arithmetic, and the paper-only invariant.
"""
import json

import pytest

import live_memecoins_scan as L
import papercore.lanes  # noqa: F401  (pre-loads lanes.memecoins.lane; avoids import cycle)
from lanes.memecoins.lane import MemecoinLane
from papercore.engine import Snapshot
from pumpfun_pipeline import CandidatePipeline


def _cand(asset="FIXX", buys_5m=12, sells_5m=9, volume_h24=180_000,
          change_5m=3.2, change_24h=25.0, pair_created_at=1_700_000_000):
    return {
        "asset": asset, "chain": "solana", "dexId": "raydium", "pairAddress": "p1",
        "price_usd": 0.001234, "buys_5m": buys_5m, "sells_5m": sells_5m,
        "change_5m": change_5m, "change_1h": 8.1, "change_24h": change_24h,
        "volume_h24": volume_h24, "market_cap": 900_000, "fdv": 900_000,
        "pair_created_at": pair_created_at, "url": "http://x", "score": 0.5,
    }


def _snap(features, liq):
    return Snapshot(tick="t", symbol="X", price=1.0, bid=1.0, ask=1.0, spread_bps=1,
                    liquidity_usd=liq, volume_24h=1_000_000, volume_5m=100_000,
                    features=features)


_FULL_PASS = {"top10_pct": 20, "dev_pct": 10, "holders": 100, "buys_5m": 10,
              "progress": 40, "rug_risk": 1, "analyst_score": 0.8}


def _projection(rec):
    p = rec["production"]
    bots = tuple((b["name"], b["kind"], round(b["score"], 6), b["tag"], tuple(b["missing"] or ()))
                 for b in rec["bots"])
    return (p["qualified"], p["decision"], p["consent"], p["combined_score"], p["tag"], bots)


# --- parity with the REAL conservative lane gate -------------------------------
def test_parity_full_pass():
    real = MemecoinLane.entry_gate(object(), _snap(_FULL_PASS, 100_000))
    audit = L.audit_entry_gate(_FULL_PASS, set(_FULL_PASS) | {"liquidity_usd"}, 100_000)
    assert (real is None) == audit["ok"]
    assert real is None and audit["reason"] is None


def test_parity_full_fail():
    full = dict(_FULL_PASS, top10_pct=40)
    real = MemecoinLane.entry_gate(object(), _snap(full, 100_000))
    audit = L.audit_entry_gate(full, set(full) | {"liquidity_usd"}, 100_000)
    assert real == audit["reason"] == "top10_above_30"
    assert audit["ok"] is False


def test_parity_liquidity_fail():
    full = dict(_FULL_PASS, top10_pct=10)
    real = MemecoinLane.entry_gate(object(), _snap(full, 10_000))
    audit = L.audit_entry_gate(full, set(full) | {"liquidity_usd"}, 10_000)
    assert real == audit["reason"] == "liquidity_below_50k"
    assert audit["ok"] is False


# --- honest MISSING on live-shaped data ---------------------------------------
def test_lane_missing_not_pass_on_live_candidate(tmp_path):
    pipe = CandidatePipeline(state_path=str(tmp_path / "s.json"))
    rec = L.run_candidate(pipe, _cand())
    lane = rec["lane_screen_a"]
    assert lane["ok"] is False
    assert "holders" in lane["missing"]
    assert "liquidity_usd" in lane["missing"]
    assert "top10_pct" in lane["missing"]
    assert "buys_5m" not in lane["missing"]  # real adapter carries buys_5m
    buys = next(c for c in lane["conditions"] if c["key"] == "buys_5m")
    assert buys["status"] == "PASS"
    assert lane["reason"].startswith("missing:")


def test_pair_proxies_used_and_absent_fields(tmp_path):
    pipe = CandidatePipeline(state_path=str(tmp_path / "s.json"))
    rec = L.run_candidate(pipe, _cand())
    assert set(L.SYNTHETIC_PAIR_KEYS) <= set(rec["pair_proxies_used"])
    absent = set(rec["pair_fields_absent"])
    assert {"holders", "top10_pct", "dev_pct", "progress", "rug_risk", "analyst_score"} <= absent


# --- production mapping + determinism -----------------------------------------
def test_production_mapping_matches_score(tmp_path):
    c = _cand()
    pipe = CandidatePipeline(state_path=str(tmp_path / "s1.json"))
    rec = L.run_candidate(pipe, c)
    direct = pipe.score(c)
    assert rec["production"]["qualified"] == bool(direct["qualified"])
    assert rec["production"]["decision"] == direct["decision"]
    assert rec["production"]["consent"] == direct["consent"]
    assert rec["production"]["combined_score"] == round(float(direct["combined_score"]), 4)
    # bot detail mirrors the production bot list (name/kind/score/tag/missing)
    assert [(b["name"], b["kind"]) for b in rec["bots"]] == \
           [(b.name, b.kind) for b in direct["bot_details"]]


def test_deterministic_across_runs(tmp_path):
    c = _cand()
    r1 = L.run_candidate(CandidatePipeline(state_path=str(tmp_path / "a.json")), c)
    r2 = L.run_candidate(CandidatePipeline(state_path=str(tmp_path / "b.json")), c)
    assert _projection(r1) == _projection(r2)


# --- aggregate arithmetic -----------------------------------------------------
def _rec(asset, qualified, consent, stand, lane_missing, proxies, bot_missing):
    return {
        "asset": asset,
        "production": {"qualified": qualified, "consent": consent,
                       "stand_down_reasons": stand},
        "pair_proxies_used": proxies,
        "pair_fields_absent": [],
        "lane_screen_a": {"ok": not lane_missing, "missing": lane_missing, "fails": []},
        "bots": [{"name": n, "kind": k, "score": 0.0, "tag": "", "missing": m}
                 for n, k, m in bot_missing],
    }


def test_aggregate_counts():
    recs = [
        _rec("A", True, 7, ["A3B_GATE"], [], ["vol24_usd"], [("HolderConcentrationBot", "hold", "holders")]),
        _rec("B", False, 2, ["thin_volume"], ["holders"], ["liquidity_usd", "vol24_usd"],
             [("HolderConcentrationBot", "hold", "holders")]),
    ]
    agg = L.aggregate(recs)
    assert agg["n"] == 2
    assert agg["qualified_production"] == 1
    assert agg["qualified_lane_a"] == 1
    assert agg["consent_hist"]["2"] == 1
    assert agg["consent_hist"]["7"] == 1
    assert agg["bots_with_missing"]["HolderConcentrationBot"] == 2
    assert agg["lane_a_missing"]["holders"] == 1
    assert agg["pair_proxies_used"]["vol24_usd"] == 2
    assert agg["stand_down_reasons"]["A3B_GATE"] == 1


def test_reason_prefers_real_fail_over_missing():
    audit = L.audit_entry_gate({"top10_pct": 40}, {"top10_pct"}, liquidity_usd=None)
    assert audit["ok"] is False
    assert audit["reason"] == "top10_above_30"
    assert "top10_pct" in audit["fails"]
    assert "liquidity_usd" in audit["missing"]


def test_aggregate_pending_not_failed():
    def lane_rec(asset, pending, fails):
        r = _rec(asset, False, 2, ["thin_volume"], [], [], [])
        r["lane_screen_a"] = {"ok": not pending and not fails,
                             "missing": pending, "fails": fails,
                             "pending": bool(pending and not fails)}
        return r

    agg = L.aggregate([
        lane_rec("P", ["progress", "analyst_score"], []),
        lane_rec("F", [], ["progress_outside_10_72"]),
    ])
    assert agg["lane_pending"] == 1
    assert agg["lane_failed"] == 1
    assert agg["qualified_lane_a"] == 0
    assert agg["lane_a_missing"] == {"progress": 1, "analyst_score": 1}
    assert agg["lane_a_fails"] == {"progress_outside_10_72": 1}


def test_aggregate_empty():
    agg = L.aggregate([])
    assert agg["n"] == 0
    assert agg["qualified_production"] == 0
    assert agg["mean_consent"] == 0.0


# --- paper-only invariant ------------------------------------------------------
def test_paper_only_constants():
    assert L.PAPER_ONLY is True
    assert L.ORDER_EXECUTOR is None


def test_scan_refuses_when_order_executor_set(monkeypatch):
    monkeypatch.setattr(L, "ORDER_EXECUTOR", object())
    with pytest.raises(RuntimeError):
        L.scan(limit=0, json_out=None, verbose=False)


def test_execute_order_disabled():
    with pytest.raises(RuntimeError):
        L._execute_order("would-be-order")


def test_scan_does_not_execute(monkeypatch, tmp_path):
    calls = []
    monkeypatch.setattr(L, "_execute_order", lambda *a, **k: calls.append((a, k)))
    monkeypatch.setattr(L, "fetch_candidates", lambda limit=30: [_cand(), _cand("FIXX2", buys_5m=2)])
    out = L.scan(limit=2, json_out=str(tmp_path / "out.json"), verbose=False)
    assert calls == []  # never invoked
    assert out["summary"]["n"] == 2
    assert (tmp_path / "out.json").exists()
    loaded = json.loads((tmp_path / "out.json").read_text())
    assert "summary" in loaded and "records" in loaded
    assert len(loaded["records"]) == 2

# --- deterministic desk scorer (moved to pumpfun_desk_simulator for no-cycle import)
def test_desk_scorer_same_object_in_lane_and_simulator():
    from lanes.memecoins.lane import _desk_analyst_score as lane_score
    from pumpfun_desk_simulator import _desk_analyst_score as sim_score
    assert lane_score is sim_score


def test_desk_scorer_healthy_vs_weak():
    from pumpfun_desk_simulator import _desk_analyst_score
    healthy = _desk_analyst_score(
        liquidity_usd=100_000, buys_5m=20, volume_24h=2_000_000,
        top10_pct=20, rug_risk=1,
    )
    weak = _desk_analyst_score(
        liquidity_usd=20_000, buys_5m=2, volume_24h=200_000,
        top10_pct=50, rug_risk=3,
    )
    assert healthy == pytest.approx(0.945, abs=0.001)
    assert weak == pytest.approx(0.285, abs=0.001)
    assert healthy >= 0.60 and weak < 0.60


def test_desk_scorer_bounds_and_rounding():
    from pumpfun_desk_simulator import _desk_analyst_score
    # clamped to [0, 1] and rounded to 3 decimals
    hi = _desk_analyst_score(1_000_000, 999, 100_000_000, 0, 0)
    lo = _desk_analyst_score(0, 0, 0, 100, 999)
    assert 0.0 <= lo <= hi <= 1.0
    assert round(hi, 3) == hi and round(lo, 3) == lo


def test_lane_fills_analyst_score_via_desk_scorer_when_gates_pass():
    # entry_gate overwrites analyst_score with the desk scorer only after all
    # real gates pass; a full-spec token must land at/above 0.60.
    snap = _snap(dict(_FULL_PASS, analyst_score=0.0), 100_000)
    assert MemecoinLane.entry_gate(object(), snap) is None
    assert snap.features["analyst_score"] >= 0.60


def test_build_lane_features_reads_rugcheck_holders_top10_rug_and_marks_absent_missing():
    # production path: RugCheck-enriched candidate (key-free holders/top10/rug)
    enriched = {
        "holders": 76, "top10_pct": 99.9082, "rug_risk": 3.3,
        "liquidity_usd": 1171.96, "buys_5m": 130, "volume_h24": 410461,
    }
    feats, present, missing = L.build_lane_features(enriched)
    assert feats["holders"] == 76
    assert feats["top10_pct"] == pytest.approx(99.9082)
    assert feats["rug_risk"] == pytest.approx(3.3)
    assert "holders" in present and "top10_pct" in present and "rug_risk" in present
    assert "holders" not in missing and "top10_pct" not in missing and "rug_risk" not in missing

    # absent (not present in adapter/RugCheck) -> MISSING, never defaulted
    sparse = {"liquidity_usd": 50000, "buys_5m": 10, "volume_h24": 1_000_000}
    feats2, present2, missing2 = L.build_lane_features(sparse)
    assert "holders" not in feats2 and "top10_pct" not in feats2 and "rug_risk" not in feats2
    assert "holders" in missing2 and "top10_pct" in missing2 and "rug_risk" in missing2
    assert "holders" not in present2 and "top10_pct" not in present2 and "rug_risk" not in present2


def test_build_lane_features_does_not_default_missing_analyst_or_progress():
    # the genuine gaps must surface as absent, not fabricated passing values
    feats, present, missing = L.build_lane_features({"liquidity_usd": 50000, "buys_5m": 10})
    assert "progress" not in feats and "analyst_score" not in feats
    assert "progress" in missing and "analyst_score" in missing
    assert "liquidity_usd" in present and "buys_5m" in present
    assert "progress" not in present and "analyst_score" not in present
