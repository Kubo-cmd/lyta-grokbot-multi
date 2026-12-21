"""Route C (pump.fun Phase 3) trade-spec regression — paper only, zero real trades."""

import os
import re
import sys
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import pumpfun_phase3_calibrated_run as p3


def _run_all(seed=2):
    voters = p3.build_voters()
    pool = p3.simulated_candidates(seed=seed)
    results = [p3.run_pair(p, voters, sim_seed=42 + i) for i, p in enumerate(pool)]
    return pool, results


def _closed(results):
    return [r for r in results if r["qualified"] and r.get("exit_reason")]


def _standdowns(results):
    return [r for r in results if not r["qualified"]]


def _legacy_normalize(p):
    """Pre-patch behavior: allowlisted dict that dropped holder/wallet fields."""
    return {
        "chain": p.get("chain", "solana"),
        "dex": p.get("dex", "pump"),
        "base": p.get("base") or p.get("baseToken", {}).get("symbol", "UNKNOWN"),
        "quote": p.get("quote") or p.get("quoteToken", {}).get("symbol", "UNKNOWN"),
        "liquidity_usd": p.get("liquidity_usd", p.get("liquidity", 0) or 0),
        "vol24_usd": p.get("vol24_usd", p.get("volume", 0) or 0),
        "fee": p.get("fee", p.get("creator_fee", 0.003)),
        "age_minutes": p.get("age_minutes", p.get("age_seconds", 0) / 60.0 or 0),
        "narrative": p.get("narrative", ""),
        "rug_risk": p.get("rug_risk", p.get("rug_screen_risk", 0.5)),
        "trend": p.get("trend"),
        "volatility": p.get("volatility"),
        "price": p.get("price") or 1e-6,
    }


def _run_20_rounds(normalizer):
    voters = p3.build_voters()
    scanned = qualified = closed = won = 0
    for seed in range(1, 21):
        for i, raw in enumerate(p3.simulated_candidates(seed=seed)):
            pair = normalizer(raw)
            r = p3.run_pair(pair, voters, sim_seed=1000 + seed * 13 + i)
            scanned += 1
            if r["qualified"]:
                qualified += 1
                assert "holders" in pair and "top10_concentration" in pair
                assert "holder" not in str(pair.get("proxy_used", [])).lower()
            if r.get("exit_reason"):
                closed += 1
                if r["pnl"] > 0:
                    won += 1
    return scanned, qualified, closed, won


def test_20_round_calibration_pass_rate_band_and_data_path():
    scanned, qualified, closed, won = _run_20_rounds(p3.normalize_pair)
    assert scanned == 260
    rate = qualified / scanned
    assert 0.35 <= rate <= 0.55, rate
    assert closed == qualified
    assert won > 0
    # Legacy path drops every holder/wallet field, so the Holder bot stands
    # down on an explicit data gap and the old path has zero entries.
    assert _run_20_rounds(_legacy_normalize) == (260, 0, 0, 0)


def test_adapter_ext_pool_pass_rate_stays_in_calibration_band():
    """The extended offline pool must stay in the 35-55% calibration band and
    must not upgrade curated red/thin/low-liquidity stand-downs."""
    import pumpfun_phase2_adapter_ext_run as ext

    pool = ext.pumpfun_candidate_pool()
    assert len(pool) == 60
    agg = ext.ConsensusAggregator(ext.build_voters())

    qualified = []
    for p in pool:
        r = agg.consensus(ext.to_engine_pair(p), narrative="")
        if r.get("qualified"):
            qualified.append(p)

    rate = len(qualified) / len(pool)
    assert 0.35 <= rate <= 0.55, rate
    assert len(qualified) < len(pool), "the pool must retain stand-down coverage"

    for p in qualified:
        assert "green" in str(p.get("narrative", "")).lower(), p["name"]
    for p in pool:
        narrative = str(p.get("narrative", "")).lower()
        if any(tag in narrative for tag in ("red", "thin", "low_liq")):
            assert p["name"] not in {q["name"] for q in qualified}, (p["name"], narrative)


def test_adapter_ext_gate_prints_roster_denominator(capsys):
    """Consent is printed over the full 8-source roster, never the 7-vote floor."""
    import pumpfun_phase2_adapter_ext_run as ext

    pool = ext.pumpfun_candidate_pool()
    ext.run_candidates(pool)

    pairs = re.findall(r"consent=(\d+)/(\d+)", capsys.readouterr().out)
    assert pairs, "gate output must contain consent counts"
    assert all(denominator == "8" for _, denominator in pairs), pairs[:5]


def test_offline_fixture_is_deterministic_and_never_applied_to_live():
    """The synthetic topology is offline-only and repeatable; a live payload
    with no holder data must stay a data gap, not receive invented holders."""
    import pumpfun_phase2_adapter_ext_run as ext

    p = ext.pumpfun_candidate_pool()[0]
    first = ext.to_engine_pair(p)
    second = ext.to_engine_pair(p)
    assert first == second
    assert first["holders"] == first["holder_count"]
    assert first["holders"] > 0
    assert first["holder_addresses"] and first["buyer_wallets"]
    assert first["trend"] is not None
    assert first["change_5m"] is not None

    live = {
        "name": "LIVE",
        "symbol": "LV",
        "pair": "0xlive",
        "price": 0.001,
        "liquidity_usd": 2_600_000,
        "vol_24h": 2_600_000,
        "fee": 0.003,
        "age_minutes": 30,
        "rug_risk": 0.10,
        "narrative": "green",
    }
    out = ext.to_engine_pair(live, src="dex")
    assert out["holders"] is None
    assert out["holder_addresses"] is None
    assert out["trend"] is None
    assert out["change_5m"] is None


def test_empty_holder_topology_does_not_trigger_fixture():
    """Explicit zero/empty holder topology is real data, not a gap to fill."""
    import pumpfun_phase2_adapter_ext_run as ext

    p = {
        "name": "EmptyHolders",
        "symbol": "EMP",
        "pair": "0xempty",
        "price": 0.001,
        "liquidity_usd": 2_600_000,
        "vol_24h": 2_600_000,
        "fee": 0.003,
        "age_minutes": 30,
        "rug_risk": 0.1,
        "narrative": "green",
        "holder_count": 0,
        "holder_addresses": [],
        "buyer_wallets": [],
    }
    out = ext.to_engine_pair(p)
    assert out["holders"] == 0
    assert out["holder_count"] == 0
    assert out["holder_addresses"] == []
    assert out["buyer_wallets"] == []


def test_empty_holder_topology_does_not_trigger_fixture_pumpfun_run():
    """The route-B runner keeps explicit zero/empty topology too."""
    import pumpfun_phase2_pumpfun_run as run

    p = {
        "name": "EmptyHoldersB",
        "symbol": "EMPB",
        "pair": "0xemptyb",
        "price": 0.001,
        "liquidity_usd": 2_600_000,
        "vol_24h": 2_600_000,
        "fee": 0.003,
        "age_minutes": 30,
        "rug_risk": 0.1,
        "narrative": "green",
        "holder_count": 0,
        "holders": 0,
        "holder_addresses": [],
        "buyer_wallets": [],
    }
    out = run.to_engine_pair(p, src="pumpfun_adapter")
    assert out["holders"] == 0
    assert out["holder_count"] == 0
    assert out["holder_addresses"] == []
    assert out["buyer_wallets"] == []


def test_adapter_ext_run_reports_paper_closes():
    """The observation banner must show the paper closes, not claim zero fills."""
    import contextlib
    import io

    import pumpfun_phase2_adapter_ext_run as ext

    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        results = ext.run_candidates(ext.pumpfun_candidate_pool())

    assert results["gate_qualified"] == results["paper_executed"]
    assert results["paper_executed"] > 0
    assert results["paper_executed"] == len(results["closes"])
    assert results["paper_trades"] == results["paper_executed"]
    assert all("exit=" in c and "pnl=$" in c for c in results["closes"])
    assert "CLOSE" in buf.getvalue()


def test_route3_constants_are_the_contract():
    assert p3.CAPITAL == 6.00
    assert p3.MICRO_MIN == 0.20
    assert p3.MICRO_MAX == 0.85
    assert p3.RISK_PCT == 0.03
    assert p3.MAX_POSITION_MULT == 5.0
    assert p3.CONSENSUS_MIN == 7
    assert p3.SIGNAL_GATE == 0.35
    assert p3.EXIT_TARGET_GAIN == 0.03
    assert p3.STOP_LOSS == 0.35
    assert p3.TRAILING_LOSS == 0.30
    assert p3.STALL_TICKS == 12
    assert p3.MAX_TICKS == 200
    assert p3.TICK_SECONDS == 2.5
    assert p3.STALL_SECONDS == 30


def test_legacy_bc_drop_rule_is_gone():
    import inspect

    src = inspect.getsource(p3)
    assert "bc_drop" not in src.lower()


def test_normalize_pair_preserves_rug_risk_and_drift():
    out = p3.normalize_pair(
        {
            "base": "X",
            "quote": "SOL",
            "price": 0.0001,
            "age_seconds": 120,
            "rug_risk": 0.87,
            "trend": 0.01,
            "volatility": 0.03,
        }
    )
    assert out["rug_risk"] == 0.87
    assert out["trend"] == 0.01
    assert out["volatility"] == 0.03
    assert out["age_minutes"] == 2.0


def test_normalize_pair_preserves_holder_and_wallet_data():
    addresses = [f"0x{i:040x}" for i in range(250)]
    buyers = [f"0x{i:040x}" for i in range(120)]
    out = p3.normalize_pair(
        {
            "base": "X",
            "quote": "SOL",
            "price": 0.0001,
            "holders": 250,
            "top10_concentration": 18.5,
            "dev_holdings": 6.0,
            "holder_addresses": addresses,
            "buyer_wallets": buyers,
            "unique_wallets": len(set(buyers)),
            "change_5m": 3.5,
            "change_24h": 42.0,
            "wash_est_pct": 0.0,
            "net_sells_vs_buys_pct": 2.0,
            "proxy_used": ["synthesized_fee"],
        }
    )
    assert out["holders"] == 250
    assert out["holder_count"] == 250
    assert out["top10_concentration"] == 18.5
    assert out["dev_holdings"] == 6.0
    assert out["holder_addresses"] == addresses
    assert out["buyer_wallets"] == buyers
    assert out["unique_wallets"] == len(set(buyers))
    assert out["change_5m"] == 3.5 and out["change_24h"] == 42.0
    assert out["wash_est_pct"] == 0.0
    assert out["net_sells_vs_buys_pct"] == 2.0
    assert out["proxy_used"] == ["synthesized_fee"]


def test_normalize_pair_omits_missing_holder_fields_without_synthesizing():
    out = p3.normalize_pair(
        {
            "base": "X",
            "quote": "SOL",
            "liquidity_usd": 2_000_000,
            "vol24_usd": 1_000_000,
            "fee": 0.003,
            "age_minutes": 30,
            "price": 0.001,
            "narrative": "green",
            "rug_risk": 0.10,
        }
    )
    for key in (
        "holders",
        "holder_count",
        "top10_concentration",
        "dev_holdings",
        "holder_addresses",
        "buyer_wallets",
        "unique_wallets",
    ):
        assert key not in out, key


def test_normalize_pair_does_not_split_non_list_wallet_fields():
    # A string must not be split into characters; a dict must not become a list.
    out = p3.normalize_pair(
        {
            "base": "X",
            "quote": "SOL",
            "liquidity_usd": 2_000_000,
            "vol24_usd": 1_000_000,
            "fee": 0.003,
            "age_minutes": 30,
            "price": 0.001,
            "narrative": "green",
            "rug_risk": 0.10,
            "holder_addresses": "0xdeadbeef",
            "buyer_wallets": {"0x1": 1},
            "unique_wallets": "100",
            "holders": "250",
            "holder_count": "250",
        }
    )
    assert "holder_addresses" not in out
    assert "buyer_wallets" not in out
    # counts must be numeric; a string is not a count and is not coerced
    assert "holders" not in out
    assert "holder_count" not in out
    # unique_wallets is only derived from a real list/tuple; a string is not
    # a distribution and must not be coerced into one.
    assert "unique_wallets" not in out


def test_normalize_pair_omits_non_numeric_concentration_and_dev():
    out = p3.normalize_pair(
        {
            "base": "X",
            "quote": "SOL",
            "liquidity_usd": 2_000_000,
            "vol24_usd": 1_000_000,
            "fee": 0.003,
            "age_minutes": 30,
            "price": 0.001,
            "holders": 250,
            "top10_concentration": "18.5",
            "dev_holdings": "6.0",
        }
    )
    assert "top10_concentration" not in out
    assert "dev_holdings" not in out
    assert out["holders"] == 250

    bool_measurements = p3.normalize_pair(
        {
            "base": "X",
            "quote": "SOL",
            "liquidity_usd": 2_000_000,
            "vol24_usd": 1_000_000,
            "fee": 0.003,
            "age_minutes": 30,
            "price": 0.001,
            "holders": 250,
            "top10_concentration": True,
            "dev_holdings": False,
        }
    )
    assert "top10_concentration" not in bool_measurements
    assert "dev_holdings" not in bool_measurements
    assert bool_measurements["holders"] == 250


def test_eight_distinct_bots_no_duplicate_classes():
    voters = p3.build_voters()
    assert len(voters) == 8
    assert len({v.name for v in voters}) == 8
    assert len({type(v).__name__ for v in voters}) == 8


def test_calibration_pool_is_the_frozen_13():
    pool = p3.simulated_candidates(seed=2)
    assert len(pool) == 13
    assert len({p["base"] for p in pool}) == 13
    assert Counter(p["narrative"] for p in pool) == Counter({"green": 8, "red": 3, "": 2})
    assert p3.simulated_candidates(seed=2) == pool


def test_five_trades_close_on_the_calibrated_exit_pattern():
    _pool, results = _run_all(seed=2)
    assert len(results) == 13
    qualified = [r for r in results if r["qualified"]]
    closed = _closed(results)
    assert len(qualified) == 5
    assert len(closed) == 5
    assert len(_standdowns(results)) == 8
    assert Counter(r["exit_reason"] for r in closed) == {
        "TARGET_GAIN": 2,
        "STALL": 3,
    }
    assert sum(1 for r in closed if r["pnl"] > 0) == 2
    assert abs(sum(r["pnl"] for r in closed) - (-0.0047)) < 1e-9
    assert abs(sum(r["pnl"] for r in closed) / 5 - (-0.00094)) < 1e-9


def test_position_sizes_are_inside_the_micro_band():
    _, results = _run_all(seed=2)
    for r in _closed(results):
        value = r["size"] * r["entry"]
        assert p3.MICRO_MIN - 1e-9 <= value <= p3.MICRO_MAX + 1e-9, (r["pair"]["base"], value)
        assert value <= p3.CAPITAL * p3.MAX_POSITION_MULT + 1e-9


def test_standdowns_log_their_reasons():
    _, results = _run_all(seed=2)
    standdowns = _standdowns(results)
    assert len(standdowns) == 8
    by_base = {r["pair"]["base"]: r for r in standdowns}
    # two quality-screen rejects
    for base in ("THIN", "DRY"):
        assert any(reason.startswith("low_vol24") for reason in by_base[base]["reasons"])
    # six consensus rejects; the log carries the actual missing consent/score/tag
    for base in ("NEWFEE", "GOLD", "PUMP", "FIVE", "RUGGY", "NEON"):
        assert by_base[base]["reasons"], base
        assert by_base[base]["rollup"] is not None
    assert any("consent 5/8" in reason for reason in by_base["NEWFEE"]["reasons"])
    assert any("consent 6/8" in reason for reason in by_base["GOLD"]["reasons"])
    assert any("consent 4/8" in reason for reason in by_base["RUGGY"]["reasons"])
    assert any("hidden_liquidity" in reason for reason in by_base["NEWFEE"]["reasons"])


def test_quality_screen_enforces_every_floor():
    voters = p3.build_voters()
    base = {
        "base": "TEST",
        "quote": "SOL",
        "liquidity_usd": 1_000_000,
        "vol24_usd": 1_000_000,
        "fee": 0.003,
        "age_minutes": 30,
        "price": 0.001,
        "narrative": "green",
        "rug_risk": 0.10,
        "hidden_liquidity": False,
    }
    cases = [
        ("too_new", {"age_minutes": 1}),
        ("thin_liquidity", {"liquidity_usd": 10_000}),
        ("low_vol24", {"vol24_usd": 10_000}),
        ("high_rug_risk", {"rug_risk": 0.90}),
        ("high_fee", {"fee": 0.020}),
    ]
    for expected, change in cases:
        candidate = dict(base, **change)
        screen = p3.screen_pair(candidate, voters)
        assert screen["qualified"] is False, expected
        assert any(reason.startswith(expected) for reason in screen["reasons"]), (
            expected,
            screen["reasons"],
        )


def test_qualified_results_carry_the_rollup_evidence():
    _, results = _run_all(seed=2)
    for r in _closed(results):
        roll = r["rollup"]
        assert roll["consent"] >= p3.CONSENSUS_MIN
        assert len(roll["signals"]) == 8
        assert roll["consent_min"] == 7
        assert abs(roll["combined_score"]) >= p3.SIGNAL_GATE
        assert not roll.get("tag")
        assert r["ticks"] > 0
        expected = r["size"] * (r["price"] - r["entry"])
        assert abs(r["pnl"] - expected) < 0.001
        assert abs(r["notional"] - r["size"] * r["entry"]) < 1e-3
        assert 0.20 <= r["notional"] <= 0.85


def test_sim_is_deterministic_for_fixed_seeds():
    pool = p3.simulated_candidates(seed=2)
    first = [p3.run_pair(p, p3.build_voters(), sim_seed=42 + i) for i, p in enumerate(pool)]
    second = [p3.run_pair(p, p3.build_voters(), sim_seed=42 + i) for i, p in enumerate(pool)]
    assert first == second


def test_run_pair_respects_max_ticks(monkeypatch):
    monkeypatch.setattr(p3, "MAX_TICKS", 5)
    voters = p3.build_voters()
    flat = None
    for i, p in enumerate(p3.simulated_candidates(seed=2)):
        r = p3.run_pair(p, voters, sim_seed=42 + i)
        if r["qualified"]:
            flat = dict(p)
            flat["trend"] = 0.0
            flat["volatility"] = 0.0
            break
    assert flat is not None, "expected at least one calibrated qualified pair"
    res = p3.run_pair(flat, voters, sim_seed=999)
    assert res["qualified"]
    assert res["ticks"] == 5
    assert res["exit_reason"] == "TIME_OUT"


def test_verbose_log_includes_live_and_sim_evidence():
    live = [
        {
            "pair": {"base": "LIVE1", "quote": "SOL", "age_minutes": 10, "price": 0.1},
            "qualified": True,
            "reasons": [],
            "rollup": {"consent": 7, "signals": 7, "combined_score": 0.42, "tag": ""},
        }
    ]
    sim = [
        {
            "pair": {"base": "SIM1", "quote": "SOL", "age_minutes": 10, "price": 0.1},
            "qualified": True,
            "reasons": [],
            "rollup": {"consent": 8, "signals": 8, "combined_score": 0.51, "tag": ""},
            "entry": 0.1,
            "price": 0.103,
            "notional": 0.30,
            "size": 3.0,
            "pnl": 0.009,
            "exit_reason": "TARGET_GAIN",
            "ticks": 5,
        },
        {
            "pair": {"base": "BAD", "quote": "SOL", "age_minutes": 10, "price": 0.1},
            "qualified": False,
            "reasons": ["thin_liquidity 1,000 < $50,000"],
            "rollup": {},
        },
    ]
    flow = [
        {"t": "VOTE", "msg": "BOT01 up"},
        {"t": "WARN", "msg": "WARN msg"},
        {"t": "INFO", "msg": "QUALIFIED LIVE1 size=3.0 value=0.30 score=+0.420"},
        {"t": "TRADE", "msg": "CLOSE SIM1 exit=TARGET_GAIN"},
    ]
    text = p3.format_verbose_log("2026-12-05T00:00:00Z", live, sim, flow)
    for token in (
        "[POOL 1]",
        "[POOL 2]",
        "VERBOSE PER-VOTER",
        "OPERATIONAL EVENTS",
        "QUALIFIED VOTES",
        "STANDBY / NON-QUALIFIED",
        "PER-PAIR RESULTS (CLOSED)",
        "TARGET_GAIN",
        "LIVE1",
        "SIM1",
        "BAD",
        "consent=7/8",
        "consent=8/8",
        "WARN msg",
        "paper run only",
        "This run is observation only. No trades executed.",
    ):
        assert token in text, token


class _FakeSim(p3.PaperMarket):
    def __init__(self, changes):
        self.changes = list(changes)

    def next_change(self):
        return self.changes.pop(0)


def _position(changes, entry=1.0, size=100):
    pos = p3.PaperPosition(
        {"base": "X", "quote": "SOL", "price": entry},
        size,
        entry,
        [],
        None,
    )
    return pos, _FakeSim(changes)


def test_exit_triggers_target_stop_trailing_stall():
    pos, sim = _position([0.04])
    res = pos.tick(sim)
    assert res["closed"] and res["reason"] == "TARGET_GAIN"

    pos, sim = _position([-0.40])
    res = pos.tick(sim)
    assert res["closed"] and res["reason"] == "STOP_LOSS"

    pos, sim = _position([0.02, -0.30])
    assert not pos.tick(sim)["closed"]
    res = pos.tick(sim)
    assert res["closed"] and res["reason"] == "TRAILING_LOSS"

    pos, sim = _position([0.0] * 12)
    reasons = [pos.tick(sim)["reason"] for _ in range(12)]
    assert reasons[-1] == "STALL"


def _qualified_pair(**overrides):
    """A pair that passes quality with complete observed holder data."""
    pair = {
        "base": "NOROW",
        "quote": "SOL",
        "liquidity_usd": 2_000_000,
        "vol24_usd": 2_000_000,
        "fee": 0.003,
        "age_minutes": 60,
        "price": 0.001,
        "rug_risk": 0.10,
        "narrative": "green",
        **p3._holder_fixture(500, 15, 5, 0, 0),
    }
    pair.update(overrides)
    return pair


def test_normalize_pair_omits_missing_fee_age_rug_and_price():
    pair = {
        "base": "X",
        "quote": "SOL",
        "liquidity_usd": 1_000_000,
        "vol24_usd": 1_000_000,
        "holders": 100,
        "top10_concentration": 10.0,
        "dev_holdings": 1.0,
        "holder_addresses": ["0xaa"],
        "buyer_wallets": ["0xbb"],
        "narrative": "green",
    }
    out = p3.normalize_pair(pair)
    for key in ("fee", "age_minutes", "rug_risk", "price"):
        assert key not in out, key
    assert out["holders"] == 100
    assert out["holder_addresses"] == ["0xaa"]
    assert out["buyer_wallets"] == ["0xbb"]


def test_normalize_pair_keeps_observed_fee_age_rug_and_price():
    pair = _qualified_pair(fee=0.004, age_minutes=30, rug_risk=0.20, price=0.002)
    out = p3.normalize_pair(pair)
    assert out["fee"] == 0.004
    assert out["age_minutes"] == 30
    assert out["rug_risk"] == 0.20
    assert out["price"] == 0.002


def test_run_pair_stands_down_on_missing_fee_age_rug_price_or_volume():
    voters = p3.build_voters()
    for key in ("fee", "age_minutes", "rug_risk", "price", "liquidity_usd", "vol24_usd"):
        pair = _qualified_pair()
        pair.pop(key)
        result = p3.run_pair(pair, voters, sim_seed=1)
        assert result["qualified"] is False, key
        assert any("missing_gate_data" in reason for reason in result["reasons"]), key


def test_run_pair_stands_down_when_holder_addresses_missing():
    pair = _qualified_pair()
    pair.pop("holder_addresses")
    pair.pop("buyer_wallets")
    pair.pop("unique_wallets")
    result = p3.run_pair(pair, p3.build_voters(), sim_seed=1)
    assert result["qualified"] is False
    assert any("stand_down_holder_data_missing" in reason for reason in result["reasons"])
