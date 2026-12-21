"""Research gate regression tests — paper-only, zero real trades."""

import os
import random
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import pumpfun_phase3_calibrated_run as p3  # noqa: E402
from research_gate import (  # noqa: E402
    check_strategy,
    expected_max_sharpe,
    kelly_continuous,
    max_drawdown,
    min_track_record_length,
    parametric_es,
    parametric_var,
    probabilistic_sharpe_ratio,
    sharpe_ratio,
)


def _five_sim_closed_returns():
    """Return per-notional PnL for the 5 closed simulated trades."""
    voters = p3.build_voters()
    pool = p3.simulated_candidates(seed=2)
    results = [p3.run_pair(p, voters, sim_seed=42 + i) for i, p in enumerate(pool)]
    closed = [r for r in results if r["qualified"] and r.get("exit_reason")]
    assert len(closed) == 5
    assert len({r["exit_reason"] for r in closed}) == 2
    return [r["pnl"] / r["notional"] for r in closed]


def test_five_paper_trades_cannot_claim_edge():
    rets = _five_sim_closed_returns()
    gate = check_strategy(rets, periods_per_year=252, n_trials=13)
    assert gate["n_obs"] == 5
    assert gate["verdict"] == "no evidence of edge"
    assert gate["min_track_record"] is None
    assert any("Only 5 observations" in reason for reason in gate["reasons"])


def test_good_generated_series_claims_edge():
    rng = random.Random(11)
    rets = [0.002 + rng.gauss(0.0, 0.01) for _ in range(252)]
    gate = check_strategy(rets, periods_per_year=252, n_trials=1)
    assert gate["verdict"] == "edge looks real"
    assert gate["min_track_record"] <= 252


def test_long_series_survives_deflation():
    rng = random.Random(5)
    rets = [0.003 + rng.gauss(0.0, 0.01) for _ in range(504)]
    gate = check_strategy(rets, periods_per_year=252, n_trials=13)
    assert gate["verdict"] == "edge looks real"
    assert gate["min_track_record"] is not None
    assert gate["min_track_record"] <= 504


def test_more_trials_lower_the_deflated_probability():
    rng = random.Random(3)
    rets = [0.002 + rng.gauss(0.0, 0.01) for _ in range(252)]
    one = check_strategy(rets, periods_per_year=252, n_trials=1)
    many = check_strategy(rets, periods_per_year=252, n_trials=8)
    assert many["dsr"] is not None
    assert many["dsr"] <= one["psr"] + 1e-12


def test_min_track_record_none_when_sharpe_not_positive():
    assert min_track_record_length(-0.1, 0.0) is None
    assert min_track_record_length(0.0, 0.0) is None


def test_expected_max_sharpe_monotone_in_trials():
    assert expected_max_sharpe(1, 0.2) == 0.0
    assert expected_max_sharpe(8, 0.2) > 0.0
    assert expected_max_sharpe(8, 0.2) < expected_max_sharpe(64, 0.2)


def test_max_drawdown_known_values():
    assert max_drawdown([100.0, 80.0, 120.0]) == pytest.approx(0.2)
    assert max_drawdown([100.0, 90.0, 105.0]) == pytest.approx(0.1)
    with pytest.raises(ValueError):
        max_drawdown([100.0, 0.0])


def test_var_es_and_kelly_formulas():
    assert parametric_var(0.01, 1.0, 0.95) == pytest.approx(1.6448536269514722 * 0.01)
    assert parametric_es(0.01, 1.0, 0.95) > parametric_var(0.01, 1.0, 0.95)
    assert kelly_continuous(0.002, 0.0, 0.01) == pytest.approx(20.0)
    assert probabilistic_sharpe_ratio(0.0, 0.0, 252) == pytest.approx(0.5)


def test_sharpe_rejects_degenerate_and_nonpositive_lengths():
    with pytest.raises(ValueError):
        sharpe_ratio([0.01])
    with pytest.raises(ValueError):
        sharpe_ratio([0.01, 0.01])
    with pytest.raises(ValueError):
        check_strategy([0.01] * 10, periods_per_year=252)
    with pytest.raises(ValueError):
        check_strategy([0.01, float("nan")] + [0.0] * 9, periods_per_year=252)


def test_check_strategy_rejects_bad_arguments():
    rets = [0.001] * 10
    with pytest.raises(ValueError):
        check_strategy(rets, periods_per_year=0)
    with pytest.raises(ValueError):
        check_strategy(rets, periods_per_year=252, n_trials=0)
    with pytest.raises(ValueError):
        check_strategy(rets, periods_per_year=252, n_trials=2.5)
    with pytest.raises(ValueError):
        check_strategy(rets, periods_per_year=252, confidence=1.0)
