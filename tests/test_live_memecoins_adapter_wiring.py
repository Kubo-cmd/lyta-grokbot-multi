"""Regression tests: real-data wiring for the memecoins live lane.

Proves the adapter surfaces real DexScreener liquidity/mint/timestamp, does NOT
fabricate holders/top10/dev/progress, the Birdeye holder enrichment is gated and
only adds holders/top10 (never dev_pct/progress), and the lane treats real
liquidity as evaluable while still refusing to pass when dev_pct/progress are absent.
"""
import time
import urllib.error
import urllib.request

import live_memecoins_scan as L
import pumpfun_desk_simulator as sim
import pumpfun_paper_gate as pg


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


def test_adapter_missing_liquidity_is_none_not_zero(monkeypatch):
    profiles, pairs = _fake_dex_payload()
    pairs[0]["liquidity"] = {}
    monkeypatch.setattr(
        sim.DexScreenerDataAdapter,
        "_fetch_json",
        staticmethod(
            lambda path, timeout=15: profiles
            if path.endswith("token-profiles/latest/v1")
            else pairs
        ),
    )
    monkeypatch.delenv("BIRDEYE_API_KEY", raising=False)
    c = sim.DexScreenerDataAdapter(chain="solana", limit=5).fetch_candidates()[0]
    # DexScreener omitted liquidity -> None (MISSING), not fabricated 0.0.
    assert c["liquidity_usd"] is None
    _features, present, missing_extra = L.build_lane_features(c)
    assert "liquidity_usd" not in present
    assert "liquidity_usd" in missing_extra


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


def _rpc_router(get_account=None, largest=None, supply=None):
    """Router for monkeypatching sim._solana_rpc by method."""
    def _rpc(method, params, timeout=8, retries=2):
        if method == "getAccount":
            return get_account
        if method == "getTokenLargestAccounts":
            return largest
        if method == "getTokenSupply":
            return supply
        return None
    return _rpc


def test_solana_rpc_none_on_transport_error(monkeypatch):
    def boom(*a, **k):
        raise OSError("no route")
    monkeypatch.setattr(urllib.request, "urlopen", boom)
    assert sim._solana_rpc("getTokenSupply", ["M"], retries=0) is None


def test_solana_rpc_429_backs_off_then_none(monkeypatch):
    def http429(*a, **k):
        raise urllib.error.HTTPError("u", 429, "Too Many Requests", {}, None)
    monkeypatch.setattr(urllib.request, "urlopen", http429)
    monkeypatch.setattr(sim.time, "sleep", lambda *a, **k: None)
    assert sim._solana_rpc("getTokenSupply", ["M"], retries=2) is None


def test_mint_rug_risk_derives_from_authorities(monkeypatch):
    revoked = {"value": {"data": {"parsed": {"info": {"mintAuthority": None, "freezeAuthority": None}}}}}
    one_live = {"value": {"data": {"parsed": {"info": {"mintAuthority": "D1", "freezeAuthority": None}}}}}
    monkeypatch.setattr(sim, "_solana_rpc", _rpc_router(get_account=revoked))
    assert sim._solana_mint_rug_risk("MINT") == 0.0
    monkeypatch.setattr(sim, "_solana_rpc", _rpc_router(get_account=one_live))
    assert sim._solana_mint_rug_risk("MINT") == 5.0
    monkeypatch.setattr(sim, "_solana_rpc", _rpc_router(get_account=None))
    assert sim._solana_mint_rug_risk("MINT") is None
    # not a readable mint account (value null) -> honest None
    monkeypatch.setattr(sim, "_solana_rpc", _rpc_router(get_account={"value": None}))
    assert sim._solana_mint_rug_risk("MINT") is None


def test_top10_pct_from_largest_and_supply(monkeypatch):
    largest = {"value": [
        {"amount": "300000000000"},
        {"amount": "200000000000"},
        {"amount": "150000000000"},
    ]}
    supply = {"value": {"amount": "1000000000000", "decimals": 6}}  # 1e6 tokens
    monkeypatch.setattr(sim, "_solana_rpc", _rpc_router(largest=largest, supply=supply))
    # (6.5e11 / 1e12) * 100 = 65.0
    assert sim._solana_top10_pct("MINT") == 65.0
    # zero supply -> None (no divide-by-zero fabrication)
    monkeypatch.setattr(sim, "_solana_rpc", _rpc_router(
        largest=largest, supply={"value": {"amount": "0", "decimals": 6}}))
    assert sim._solana_top10_pct("MINT") is None
    # RPC failure -> None (honest MISSING, not a guess)
    monkeypatch.setattr(sim, "_solana_rpc", _rpc_router(largest=None, supply=supply))
    assert sim._solana_top10_pct("MINT") is None


def test_enrich_rpc_free_adds_rug_top10_only(monkeypatch):
    revoked = {"value": {"data": {"parsed": {"info": {"mintAuthority": None, "freezeAuthority": None}}}}}
    largest = {"value": [{"amount": "1000"}, {"amount": "200"}]}
    supply = {"value": {"amount": "1000000", "decimals": 0}}
    monkeypatch.setattr(sim, "_solana_rpc", _rpc_router(
        get_account=revoked, largest=largest, supply=supply))
    base = {"token_address": "MINT", "asset": "X"}
    out = sim._enrich_rpc_free(base)
    assert out["rug_risk"] == 0.0
    # (1200 / 1000000) * 100 = 0.12
    assert out["top10_pct"] == 0.12
    # Never fabricates holders/dev/progress/analyst_score:
    for k in ("holders", "dev_pct", "progress", "analyst_score"):
        assert k not in out, f"{k} must not be fabricated by key-free RPC enrichment"
    # original not mutated:
    assert "rug_risk" not in base and "top10_pct" not in base


def test_enrich_rpc_free_failure_leaves_absent(monkeypatch):
    monkeypatch.setattr(sim, "_solana_rpc", _rpc_router(
        get_account=None, largest=None, supply=None))
    out = sim._enrich_rpc_free({"token_address": "MINT", "asset": "X"})
    assert "rug_risk" not in out and "top10_pct" not in out
    assert out == {"token_address": "MINT", "asset": "X"}


def test_enrich_rpc_free_no_mint_noop():
    base = {"asset": "X"}
    assert sim._enrich_rpc_free(base) == base


def test_build_lane_features_maps_rug_risk_and_lane_still_blocked():
    # Real rug_risk+top10 present, but holders/dev/progress/analyst still absent.
    c = _cand_with_real_fields()
    c["rug_risk"] = 0.0
    c.pop("holders")          # holders Birdeye-keyed (no key) -> absent
    c.pop("top10_pct")
    c["top10_pct"] = 12.0
    features, present, missing_extra = L.build_lane_features(c)
    assert "rug_risk" in present and "rug_risk" not in missing_extra
    lane = L.audit_entry_gate(
        features, present, liquidity_usd=c["liquidity_usd"], missing_extra=missing_extra
    )
    # rug_risk/top10/liquidity evaluable (not MISSING)...
    for k in ("rug_risk", "top10_pct", "liquidity_usd"):
        assert k not in lane["missing"], k
    # ...but lane still NOT ok: holders/dev_pct/progress/analyst_score absent.
    assert lane["ok"] is False
    for k in ("holders", "dev_pct", "progress", "analyst_score"):
        assert k in lane["missing"], k


# ---- RugCheck key-free rug/holder enrichment ----

def _rugcheck_fixture(*, total_holders=5000, top_pcts=None, normalised=55, rugged=False):
    if top_pcts is None:
        top_pcts = [5, 4, 3, 2.5, 2, 1.5, 1, 1, 0.5, 0.5, 0.5, 0.5]
    return {
        "mint": "MINT1",
        "totalHolders": total_holders,
        "topHolders": [{"pct": p} for p in top_pcts],
        "score_normalised": normalised,
        "rugged": rugged,
    }


def test_rugcheck_report_none_on_http_404(monkeypatch):
    def http404(*a, **k):
        raise urllib.error.HTTPError("u", 404, "Not Found", {}, None)
    monkeypatch.setattr(urllib.request, "urlopen", http404)
    assert sim._rugcheck_report("MINT", retries=1) is None


def test_rugcheck_report_none_on_429_then_exhausted(monkeypatch):
    def http429(*a, **k):
        raise urllib.error.HTTPError("u", 429, "Too Many", {}, None)
    monkeypatch.setattr(urllib.request, "urlopen", http429)
    monkeypatch.setattr(sim.time, "sleep", lambda *a, **k: None)
    assert sim._rugcheck_report("MINT", retries=1) is None


def test_rugcheck_report_none_on_transport_error(monkeypatch):
    def boom(*a, **k):
        raise OSError("no route")
    monkeypatch.setattr(urllib.request, "urlopen", boom)
    assert sim._rugcheck_report("MINT", retries=1) is None


def test_rugcheck_report_none_on_non_dict_json(monkeypatch):
    class _Resp:
        def __init__(self, payload): self._p = payload
        def read(self): return self._p
        def __enter__(self): return self
        def __exit__(self, *a): return False
    monkeypatch.setattr(urllib.request, "urlopen", lambda *a, **k: _Resp(b"[]"))
    assert sim._rugcheck_report("MINT") is None


def test_enrich_rugcheck_maps_holders_top10_rug_risk(monkeypatch):
    monkeypatch.setattr(sim, "_rugcheck_report", lambda mint: _rugcheck_fixture())
    base = {"token_address": "MINT1", "asset": "X"}
    out = sim._enrich_rugcheck(base)
    assert out["holders"] == 5000
    # first 10 pcts sum: 5+4+3+2.5+2+1.5+1+1+0.5+0.5 = 21.0
    assert out["top10_pct"] == 21.0
    # normalised 55 -> 5.5 (higher = riskier; empirically verified vs clean JUP 7 -> 0.7)
    assert out["rug_risk"] == 5.5
    # never fabricates dev/progress/analyst:
    for k in ("dev_pct", "progress", "analyst_score"):
        assert k not in out
    # original not mutated:
    assert "holders" not in base and "rug_risk" not in base


def test_enrich_rugcheck_rugged_forces_max(monkeypatch):
    monkeypatch.setattr(sim, "_rugcheck_report",
                        lambda mint: _rugcheck_fixture(normalised=3, rugged=True))
    out = sim._enrich_rugcheck({"token_address": "MINT1"})
    assert out["rug_risk"] == 10.0


def test_enrich_rugcheck_no_rug_basis_leaves_absent(monkeypatch):
    rep = _rugcheck_fixture()
    rep.pop("score_normalised")           # no rug score -> honest MISSING, not 0
    monkeypatch.setattr(sim, "_rugcheck_report", lambda mint: rep)
    out = sim._enrich_rugcheck({"token_address": "MINT1"})
    assert out["holders"] == 5000 and out["top10_pct"] == 21.0
    assert "rug_risk" not in out


def test_enrich_rugcheck_report_unavailable_noop(monkeypatch):
    monkeypatch.setattr(sim, "_rugcheck_report", lambda mint: None)
    base = {"token_address": "MINT1", "asset": "X"}
    assert sim._enrich_rugcheck(base) == base


def test_enrich_rugcheck_no_mint_noop():
    base = {"asset": "X"}
    assert sim._enrich_rugcheck(base) == base


def test_enrich_rugcheck_maps_dev_pct_from_creator_share(monkeypatch):
    rep = _rugcheck_fixture()
    rep["creatorBalance"] = 200_000
    rep["token"] = {"supply": 1_000_000_000}
    monkeypatch.setattr(sim, "_rugcheck_report", lambda mint: rep)
    out = sim._enrich_rugcheck({"token_address": "MINT1"})
    # 200k / 1e9 = 0.0002 -> 0.02%
    assert out["dev_pct"] == 0.02
    # other real fields still sourced from the same report
    assert out["holders"] == 5000 and out["top10_pct"] == 21.0


def test_enrich_rugcheck_dev_pct_clamps_and_missing_is_absent(monkeypatch):
    over = _rugcheck_fixture()
    over["creatorBalance"] = 5_000_000
    over["token"] = {"supply": 1_000_000}
    monkeypatch.setattr(sim, "_rugcheck_report", lambda mint: over)
    assert sim._enrich_rugcheck({"token_address": "MINT1"})["dev_pct"] == 100.0

    no_creator = _rugcheck_fixture()
    no_creator["token"] = {"supply": 1_000_000}
    monkeypatch.setattr(sim, "_rugcheck_report", lambda mint: no_creator)
    out = sim._enrich_rugcheck({"token_address": "MINT1"})
    assert "dev_pct" not in out

    no_supply = _rugcheck_fixture()
    no_supply["creatorBalance"] = 100
    monkeypatch.setattr(sim, "_rugcheck_report", lambda mint: no_supply)
    out = sim._enrich_rugcheck({"token_address": "MINT1"})
    assert "dev_pct" not in out


def test_rugcheck_enrichment_reaches_lane_and_still_blocks(monkeypatch):
    monkeypatch.setattr(sim, "_rugcheck_report", lambda mint: _rugcheck_fixture())
    base = {
        "asset": "TEST", "chain": "solana", "dexId": "raydium", "pairAddress": "p1",
        "price_usd": 0.0001, "buys_5m": 50, "sells_5m": 5, "change_5m": 1.0,
        "change_1h": 5.0, "change_24h": 20.0, "volume_h24": 100000,
        "market_cap": 5e6, "fdv": 5e6,
        "pair_created_at": int(time.time() * 1000) - 3600_000,
        "liquidity_usd": 1_500_000, "token_address": "MINT1",
    }
    enriched = sim._enrich_rugcheck(base)
    features, present, missing_extra = L.build_lane_features(enriched)
    lane = L.audit_entry_gate(
        features, present, liquidity_usd=enriched["liquidity_usd"], missing_extra=missing_extra
    )
    # real holders/top10/rug_risk are evaluable (not MISSING)...
    for k in ("holders", "top10_pct", "rug_risk"):
        assert k not in lane["missing"], k
    # ...but lane still NOT ok: dev/progress/analyst_score genuinely unavailable.
    assert lane["ok"] is False
    for k in ("dev_pct", "progress", "analyst_score"):
        assert k in lane["missing"], k


def _lane_candidate(**extra):
    c = {
        "asset": "TEST", "chain": "solana", "buys_5m": 50, "sells_5m": 5,
        "volume_h24": 100000, "change_5m": 1.0, "change_1h": 5.0, "change_24h": 20.0,
        "market_cap": 5e6, "fdv": 5e6, "liquidity_usd": 1_500_000,
    }
    c.update(extra)
    return c


def test_build_lane_features_maps_enriched_dev_progress_analyst():
    features, _present, missing_extra = L.build_lane_features(
        _lane_candidate(dev_pct=2.5, progress=35, analyst_score=0.71)
    )
    assert features["dev_pct"] == 2.5
    assert features["progress"] == 35
    assert features["analyst_score"] == 0.71
    assert not ({"dev_pct", "progress", "analyst_score"} & missing_extra)


def test_build_lane_features_absent_enrichment_still_missing():
    features, _present, missing_extra = L.build_lane_features(_lane_candidate(dev_pct=2.5))
    assert features["dev_pct"] == 2.5
    assert "progress" in missing_extra and "analyst_score" in missing_extra


def _re_row(**extra):
    row = {
        "asset": "TEST",
        "signature": {"buys_5m": 50, "sells_5m": 5, "momentum_ramp": 0.2},
        "still_works": {
            "buyer_share_basis": 0.6, "fee_pct": 0.003, "wash_est_pct": 0.1,
            "net_sells_vs_buys_pct": -5.0,
        },
        "luck": {"momentum_fatigue_px": 60},
    }
    row.update(extra)
    return row


def test_round_to_pair_carries_real_enrichment():
    row = _re_row(
        holders=5000, top10_pct=21.0, dev_pct=2.5, progress=35, rug_risk=0.7,
        analyst_score=0.71, spread_bps=40, wallets=12,
    )
    pair = pg.round_to_pair(row, "2026-12-23T00:00:00")
    for k, v in (
        ("holders", 5000), ("top10_pct", 21.0), ("dev_pct", 2.5), ("progress", 35),
        ("rug_risk", 0.7), ("analyst_score", 0.71), ("spread_bps", 40), ("wallets", 12),
    ):
        assert pair[k] == v, k


def test_round_to_pair_leaves_absent_enrichment_absent():
    pair = pg.round_to_pair(_re_row(), "2026-12-23T00:00:00")
    for k in pg.PAIR_ENVELOPE_KEYS:
        assert k not in pair, k


def test_verdict_for_carries_real_enrichment(monkeypatch):
    import pumpfun_reverse_engineer as re

    monkeypatch.setattr(re, "reconstruct_bot_signature", lambda c: {"mode": "MIXED"})
    monkeypatch.setattr(re, "skill_or_luck", lambda c, sig: {"verdict": "SKILL"})
    monkeypatch.setattr(
        re, "still_works_after_setting_change", lambda c, sig, luck: {"verdict": "OK"}
    )
    monkeypatch.setattr(re, "_determine_opinion", lambda sig, luck, works: "MIXED")
    c = _re_row(
        holders=500, top10_pct=20.0, dev_pct=1.0, progress=30, rug_risk=0.5,
        analyst_score=0.8, spread_bps=30, wallets=9,
    )
    row = re.verdict_for(c)
    for k, v in (
        ("holders", 500), ("top10_pct", 20.0), ("dev_pct", 1.0), ("progress", 30),
        ("rug_risk", 0.5), ("analyst_score", 0.8), ("spread_bps", 30), ("wallets", 9),
    ):
        assert row[k] == v, k


def test_verdict_for_leaves_absent_enrichment_absent(monkeypatch):
    import pumpfun_reverse_engineer as re

    monkeypatch.setattr(re, "reconstruct_bot_signature", lambda c: {"mode": "MIXED"})
    monkeypatch.setattr(re, "skill_or_luck", lambda c, sig: {"verdict": "SKILL"})
    monkeypatch.setattr(
        re, "still_works_after_setting_change", lambda c, sig, luck: {"verdict": "OK"}
    )
    monkeypatch.setattr(re, "_determine_opinion", lambda sig, luck, works: "MIXED")
    row = re.verdict_for(_re_row())
    for k in pg.PAIR_ENVELOPE_KEYS:
        assert k not in row, k