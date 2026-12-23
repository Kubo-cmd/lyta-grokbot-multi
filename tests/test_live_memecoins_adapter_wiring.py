"""Regression tests: real-data wiring for the memecoins live lane.

Proves the adapter surfaces real DexScreener liquidity/mint/timestamp, does NOT
fabricate holders/top10/dev/progress, the Birdeye holder enrichment is gated and
only adds holders/top10 (never dev_pct/progress), and the lane treats real
liquidity as evaluable while still refusing to pass when dev_pct/progress are absent.
"""
import time

import pytest

import live_memecoins_scan as L
import pumpfun_desk_simulator as sim


def _fake_dex_payload(mint="MINT1", liq_usd="1500000", pair_created_at=1700000000000):
    return [
        {"tokenAddress": mint, "chainId": "solana"},
    ], [
        {
            "dexId": "raydium",
            "priceUsd": "0.0001",
            "liquidity": {"usd": liq_usd},
            "baseToken": {"address": mint, "symbol": "TEST"},
            "pairCreatedAt": pair_created_at,
            "txns": {"m5": {"buys": 42, "sells": 3}},
            "volume": {"h24": 100000},
            "priceChange": {"m5": 1.5, "h1": 5.0, "h24": 20.0},
            "marketCap": 5000000,
            "fdv": 5000000,
            "url": "https://dexscreener.com/x",
        }
    ]


def test_adapter_maps_real_liquidity_mint_int_ts_no_fabricated_holders(monkeypatch):
    profiles, pairs = _fake_dex_payload()
    calls = {"profiles": 0, "pairs": 0}

    def fake_fetch(path, timeout=15):
        if path == "/token-profiles/latest/v1":
            calls["profiles"] += 1
            return profiles
        calls["pairs"] += 1
        return pairs

    monkeypatch.setattr(sim.DexScreenerDataAdapter, "_fetch_json", staticmethod(fake_fetch))
    monkeypatch.delenv("BIRDEYE_API_KEY", raising=False)

    cands = sim.DexScreenerDataAdapter(chain="solana", limit=5).fetch_candidates()
    assert len(cands) == 1
    c = cands[0]

    # Real observations surfaced:
    assert c["liquidity_usd"] == 1_500_000
    assert c["token_address"] == "MINT1"
    assert c["pair_created_at"] == 1700000000000  # int ms, not str
    # buys/sells/volume are real too:
    assert c["buys_5m"] == 42
    assert c["sells_5m"] == 3

    # DexScreener does NOT serve these -> must be absent (never fabricated):
    for k in ("holders", "top10_pct", "dev_pct", "progress", "rug_risk", "analyst_score"):
        assert k not in c, f"{k} must not be fabricated by the DexScreener adapter"

    assert calls["profiles"] == 1 and calls["pairs"] == 1


def test_birdeye_no_key_returns_empty_and_enrich_noops(monkeypatch):
    monkeypatch.delenv("BIRDEYE_API_KEY", raising=False)
    assert sim._birdeye_holders("MINT1") == {}
    out = sim.enrich_with_birdeye_holders({"token_address": "MINT1", "asset": "X"})
    assert out == {"token_address": "MINT1", "asset": "X"}


def test_birdeye_enrichment_adds_holders_top10_only(monkeypatch):
    monkeypatch.setenv("BIRDEYE_API_KEY", "test-key")
    monkeypatch.setattr(
        sim, "_birdeye_holders", lambda mint, timeout=8: {"holders": 42, "top10_pct": 12.5}
    )
    out = sim.enrich_with_birdeye_holders({"token_address": "MINT1", "asset": "X"})
    assert out["holders"] == 42
    assert out["top10_pct"] == 12.5
    # Birdeye holder endpoint does not serve dev/progress -> still absent:
    assert "dev_pct" not in out and "progress" not in out
    # original not mutated:
    base = {"token_address": "MINT1", "asset": "X"}
    sim.enrich_with_birdeye_holders(base)
    assert "holders" not in base


def test_birdeye_enrichment_no_mint_noop():
    assert sim.enrich_with_birdeye_holders({"asset": "X"}) == {"asset": "X"}


def _cand_with_real_fields():
    return {
        "asset": "TEST",
        "chain": "solana",
        "dexId": "raydium",
        "pairAddress": "p1",
        "price_usd": 0.0001,
        "buys_5m": 50,
        "sells_5m": 5,
        "change_5m": 1.0,
        "change_1h": 5.0,
        "change_24h": 20.0,
        "volume_h24": 100000,
        "market_cap": 5e6,
        "fdv": 5e6,
        "pair_created_at": int(time.time() * 1000) - 3600_000,  # ms, ~1h old
        "liquidity_usd": 1_500_000,
        "holders": 1200,
        "top10_pct": 8.5,
        "token_address": "MINT1",
    }


def test_build_lane_features_maps_real_liquidity_and_holders():
    c = _cand_with_real_fields()
    features, present, missing_extra = L.build_lane_features(c)
    for k in ("liquidity_usd", "holders", "top10_pct"):
        assert k in present, k
        assert k not in missing_extra, k
    lane = L.audit_entry_gate(
        features, present, liquidity_usd=c["liquidity_usd"], missing_extra=missing_extra
    )
    # Real liquidity/holders/top10 are evaluable, not MISSING:
    for k in ("liquidity_usd", "holders", "top10_pct"):
        assert k not in lane["missing"], k


def test_lane_still_refuses_when_dev_progress_missing():
    # Real liquidity/holders/top10/buys, but dev_pct/progress still unknown -> no pass.
    c = _cand_with_real_fields()
    features, present, missing_extra = L.build_lane_features(c)
    lane = L.audit_entry_gate(
        features, present, liquidity_usd=c["liquidity_usd"], missing_extra=missing_extra
    )
    assert lane["ok"] is False
    assert "dev_pct" in lane["missing"]
    assert "progress" in lane["missing"]