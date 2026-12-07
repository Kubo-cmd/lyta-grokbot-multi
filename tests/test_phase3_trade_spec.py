"""Route C (pump.fun Phase 3) trade-spec regression — paper only, zero real trades."""

import os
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
    out = p3.normalize_pair({
        "base": "X", "quote": "SOL", "price": 0.0001, "age_seconds": 120,
        "rug_risk": 0.87, "trend": 0.01, "volatility": 0.03,
    })
    assert out["rug_risk"] == 0.87
    assert out["trend"] == 0.01
    assert out["volatility"] == 0.03
    assert out["age_minutes"] == 2.0


def test_eight_distinct_bots_no_duplicate_classes():
    voters = p3.build_voters()
    assert len(voters) == 8
    assert len({v.name for v in voters}) == 8
    assert len({type(v).__name__ for v in voters}) == 8


def test_calibration_pool_is_the_frozen_13():
    pool = p3.simulated_candidates(seed=2)
    assert len(pool) == 13
    assert len({p["base"] for p in pool}) == 13
    assert Counter(p["narrative"] for p in pool) == Counter(
        {"green": 8, "red": 3, "": 2}
    )
    assert p3.simulated_candidates(seed=2) == pool


def test_five_trades_close_on_the_calibrated_exit_pattern():
    pool, results = _run_all(seed=2)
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
        "base": "TEST", "quote": "SOL", "liquidity_usd": 1_000_000,
        "vol24_usd": 1_000_000, "fee": 0.003, "age_minutes": 30,
        "price": 0.001, "narrative": "green", "rug_risk": 0.10,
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
    live = [{
        "pair": {"base": "LIVE1", "quote": "SOL", "age_minutes": 10, "price": 0.1},
        "qualified": True, "reasons": [],
        "rollup": {"consent": 7, "signals": 7, "combined_score": 0.42, "tag": ""},
    }]
    sim = [
        {
            "pair": {"base": "SIM1", "quote": "SOL", "age_minutes": 10, "price": 0.1},
            "qualified": True, "reasons": [],
            "rollup": {"consent": 8, "signals": 8, "combined_score": 0.51, "tag": ""},
            "entry": 0.1, "price": 0.103, "notional": 0.30, "size": 3.0, "pnl": 0.009,
            "exit_reason": "TARGET_GAIN", "ticks": 5,
        },
        {
            "pair": {"base": "BAD", "quote": "SOL", "age_minutes": 10, "price": 0.1},
            "qualified": False, "reasons": ["thin_liquidity 1,000 < $50,000"], "rollup": {},
        },
    ]
    flow = [
        {"t": "VOTE", "msg": "BOT01 up"},
        {"t": "WARN", "msg": "WARN msg"},
        {"t": "INFO", "msg": "QUALIFIED LIVE1 size=3.0 value=0.30 score=+0.420"},
        {"t": "TRADE", "msg": "CLOSE SIM1 exit=TARGET_GAIN"},
    ]
    text = p3.format_verbose_log("2026-12-05T00:00:00Z", live, sim, flow)
    for token in ("[POOL 1]", "[POOL 2]", "VERBOSE PER-VOTER", "OPERATIONAL EVENTS",
                  "QUALIFIED VOTES", "STANDBY / NON-QUALIFIED", "PER-PAIR RESULTS (CLOSED)",
                  "TARGET_GAIN", "LIVE1", "SIM1", "BAD", "consent=7/8", "consent=8/8",
                  "WARN msg", "paper run only",
                  "This run is observation only. No trades executed."):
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