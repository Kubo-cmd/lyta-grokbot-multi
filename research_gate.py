"""Research gate for paper results.

This module asks a different question from "did the paper make money?": can the
sample support a claim of edge at all? It is a statistical sanity check, not
proof, and it deliberately refuses small samples.

The verdict rules mirror the reference ``check_strategy`` implementation:

    edge looks real       Sharpe > 0, PSR >= 0.975, DSR >= 0.975 (or PSR when
                         one trial), at least 60 periods, and a track record at
                         least as long as the minimum track record length.
    promising but unproven Sharpe > 0 and the deflated probability >= 0.80,
                         but the full gate above is not met.
    no evidence of edge   everything else.

The implementation is standard-library only (math + statistics), so the paper
desk keeps its zero-burn, no-extra-dependency posture.

References:
    Bailey, D. & Lopez de Prado, M. (2012), "The Sharpe Ratio Efficient Frontier",
        Journal of Risk 15(2). (PSR, MinTRL)
    Bailey, D. & Lopez de Prado, M. (2014), "The Deflated Sharpe Ratio",
        Journal of Portfolio Management 40(5). (DSR, expected max Sharpe)
"""

from __future__ import annotations

import math
import statistics
from typing import Iterable, Optional, Sequence

REAL_PROB = 0.975
PROMISING_PROB = 0.80
MIN_OBS = 60
SIGNIFICANCE = 0.05
EULER_GAMMA = 0.5772156649015329

VERDICTS = ("no evidence of edge", "promising but unproven", "edge looks real")


def _as_float_list(returns: Iterable[float]) -> list[float]:
    try:
        values = [float(x) for x in returns]
    except (TypeError, ValueError) as exc:
        raise ValueError("returns must be a sequence of numbers") from exc
    if not values:
        raise ValueError("returns must not be empty")
    return values


def _mean(values: Sequence[float]) -> float:
    return statistics.fmean(values)


def _sample_std(values: Sequence[float]) -> float:
    return statistics.stdev(values)


def _skew_kurtosis(values: Sequence[float]) -> tuple[float, float]:
    """Return (skew, raw kurtosis) using population moments.

    The reference implementation uses scipy's bias-corrected estimators; the
    small-sample difference does not change a paper-run verdict at these sample
    sizes, and keeping this module dependency-free is the point.
    """
    n = len(values)
    if n < 2:
        return 0.0, 3.0
    mean = _mean(values)
    m2 = sum((x - mean) ** 2 for x in values) / n
    if m2 == 0:
        return 0.0, 3.0
    m3 = sum((x - mean) ** 3 for x in values) / n
    m4 = sum((x - mean) ** 4 for x in values) / n
    sd = math.sqrt(m2)
    skew = m3 / sd ** 3
    kurtosis = m4 / sd ** 4
    return skew, kurtosis


def sharpe_ratio(returns: Sequence[float], risk_free: float = 0.0) -> float:
    """Per-period Sharpe = mean(R - rf) / sample std(R)."""
    values = _as_float_list(returns)
    if len(values) < 2:
        raise ValueError("need at least 2 returns")
    sd = _sample_std(values)
    if sd == 0:
        raise ValueError("zero volatility: Sharpe undefined")
    return (_mean(values) - risk_free) / sd


def annualize_sharpe(sharpe: float, periods_per_year: float = 252.0) -> float:
    if periods_per_year <= 0:
        raise ValueError("periods_per_year must be positive")
    return sharpe * math.sqrt(periods_per_year)


def sharpe_t_stat(sharpe: float, periods: float) -> float:
    if periods <= 0:
        raise ValueError("periods must be positive")
    return sharpe * math.sqrt(periods)


def sharpe_p_value(sharpe: float, periods: float, two_sided: bool = True) -> float:
    """Normal-approximation p-value for a Sharpe t-stat."""
    t = sharpe_t_stat(sharpe, periods)
    p = 0.5 * math.erfc(abs(t) / math.sqrt(2.0))
    return min(1.0, 2.0 * p) if two_sided else min(1.0, p)


def expected_max_sharpe(n_trials: int, sr_std: float) -> float:
    """SR0: the Sharpe the luckiest of N worthless tries is expected to show.

    SR0 = sr_std * [(1-g) * Phi^-1(1 - 1/N) + g * Phi^-1(1 - 1/(N e))]
    """
    if int(n_trials) != n_trials or n_trials < 1:
        raise ValueError("n_trials must be an integer >= 1")
    if sr_std < 0:
        raise ValueError("sr_std must be non-negative")
    if n_trials == 1:
        return 0.0
    normal = statistics.NormalDist()
    a = normal.inv_cdf(1.0 - 1.0 / n_trials)
    b = normal.inv_cdf(1.0 - 1.0 / (n_trials * math.e))
    return sr_std * ((1.0 - EULER_GAMMA) * a + EULER_GAMMA * b)


def probabilistic_sharpe_ratio(
    sr: float,
    sr_benchmark: float,
    n_obs: int,
    skew: float = 0.0,
    kurtosis: float = 3.0,
) -> float:
    """P(true Sharpe > benchmark) for a per-period Sharpe."""
    if n_obs < 2:
        raise ValueError("n_obs must be at least 2")
    var = 1.0 - skew * sr + (kurtosis - 1.0) / 4.0 * sr ** 2
    if var <= 0:
        raise ValueError("invalid skew/kurtosis for this Sharpe")
    z = (sr - sr_benchmark) * math.sqrt(n_obs - 1) / math.sqrt(var)
    return statistics.NormalDist().cdf(z)


def deflated_sharpe_ratio(
    sr: float,
    n_trials: int,
    sr_std: float,
    n_obs: int,
    skew: float = 0.0,
    kurtosis: float = 3.0,
) -> float:
    """PSR with the expected maximum Sharpe of ``n_trials`` unskilled tries."""
    sr0 = expected_max_sharpe(n_trials, sr_std)
    return probabilistic_sharpe_ratio(sr, sr0, n_obs, skew, kurtosis)


def min_track_record_length(
    sr: float,
    sr_benchmark: float,
    skew: float = 0.0,
    kurtosis: float = 3.0,
    confidence: float = 0.95,
) -> Optional[float]:
    """Observations needed for the PSR to reach ``confidence``.

    MinTRL = 1 + [1 - skew*SR + (kurtosis-1)/4 * SR^2] * (z_c / (SR - SR*))^2
    """
    if not 0.0 < confidence < 1.0:
        raise ValueError("confidence must be in (0, 1)")
    if sr <= sr_benchmark:
        return None
    var = 1.0 - skew * sr + (kurtosis - 1.0) / 4.0 * sr ** 2
    if var <= 0:
        return None
    z = statistics.NormalDist().inv_cdf(confidence)
    return 1.0 + var * (z / (sr - sr_benchmark)) ** 2


def max_drawdown(equity_curve: Sequence[float]) -> float:
    """Largest peak-to-trough fall, as a positive fraction."""
    if not equity_curve:
        raise ValueError("equity curve must not be empty")
    if any(e <= 0 for e in equity_curve):
        raise ValueError("equity values must be positive")
    peak = equity_curve[0]
    mdd = 0.0
    for equity in equity_curve[1:]:
        peak = max(peak, equity)
        mdd = max(mdd, (peak - equity) / peak)
    return mdd


def _quantile(sorted_values: Sequence[float], q: float) -> float:
    if not sorted_values:
        raise ValueError("quantile of empty sequence")
    if q <= 0:
        return sorted_values[0]
    if q >= 1:
        return sorted_values[-1]
    pos = (len(sorted_values) - 1) * q
    lo = int(math.floor(pos))
    hi = int(math.ceil(pos))
    if lo == hi:
        return sorted_values[lo]
    weight = pos - lo
    return sorted_values[lo] * (1.0 - weight) + sorted_values[hi] * weight


def parametric_var(sigma: float, value: float, confidence: float = 0.95) -> float:
    if sigma < 0:
        raise ValueError("sigma must be non-negative")
    if value < 0:
        raise ValueError("value must be non-negative")
    if not 0.0 < confidence < 1.0:
        raise ValueError("confidence must be in (0, 1)")
    return statistics.NormalDist().inv_cdf(confidence) * sigma * value


def parametric_es(sigma: float, value: float, confidence: float = 0.95) -> float:
    if sigma < 0:
        raise ValueError("sigma must be non-negative")
    if value < 0:
        raise ValueError("value must be non-negative")
    if not 0.0 < confidence < 1.0:
        raise ValueError("confidence must be in (0, 1)")
    z = statistics.NormalDist().inv_cdf(confidence)
    pdf = math.exp(-0.5 * z * z) / math.sqrt(2.0 * math.pi)
    return sigma * pdf / (1.0 - confidence) * value


def kelly_continuous(mu: float, risk_free: float, sigma: float) -> float:
    if sigma <= 0:
        raise ValueError("sigma must be positive")
    return (mu - risk_free) / sigma ** 2


def _years(periods: float, periods_per_year: float) -> str:
    years = periods / periods_per_year
    if years >= 1:
        return f"{years:.1f} years"
    return f"{periods:.0f} periods"


def check_strategy(
    returns: Sequence[float],
    periods_per_year: float = 252.0,
    n_trials: int = 1,
    trials_sharpe_std: Optional[float] = None,
    risk_free: float = 0.0,
    confidence: float = 0.95,
) -> dict:
    """Check whether a return series supports a claim of edge.

    Args:
        returns: periodic strategy returns as decimals (0.01 = 1%).
        periods_per_year: 252 daily, 52 weekly, 12 monthly.
        n_trials: how many strategy variants/parameters were tried before
            picking this one.
        trials_sharpe_std: std of the annualized Sharpe across trials. If
            omitted, use the standard error of this series' Sharpe,
            1/sqrt(n - 1), per period.
        risk_free: annual risk-free rate (decimal).
        confidence: confidence for VaR/ES and the minimum track record length.

    Returns:
        A dict with n_obs, sharpe, sharpe_t, sharpe_p, psr, dsr,
        min_track_record, max_drawdown, var/es, skew, kurtosis, kelly,
        verdict, and reasons. A verdict of "edge looks real" means the numbers
        pass the thresholds on this sample; it does not rule out regime change,
        look-ahead bias, bad fills, or an under-counted n_trials.
    """
    values = _as_float_list(returns)
    if len(values) < 2:
        raise ValueError("need a 1-D series of at least 2 returns")
    if not all(math.isfinite(x) for x in values):
        raise ValueError("returns contain NaN or inf")
    if any(x <= -1.0 for x in values):
        raise ValueError("a return of -100% or worse breaks the equity curve")
    if periods_per_year <= 0:
        raise ValueError("periods_per_year must be positive")
    if int(n_trials) != n_trials or n_trials < 1:
        raise ValueError("n_trials must be an integer >= 1")
    if not 0.0 < confidence < 1.0:
        raise ValueError("confidence must be in (0, 1)")

    n_trials = int(n_trials)
    ppy = float(periods_per_year)
    n = len(values)

    rf_p = risk_free / ppy
    excess = [x - rf_p for x in values]
    sd = _sample_std(excess)
    if max(excess) - min(excess) == 0:
        raise ValueError("zero volatility: Sharpe undefined")

    sr_p = sharpe_ratio(excess, 0.0)
    sr_a = annualize_sharpe(sr_p, ppy)
    t = sharpe_t_stat(sr_p, n)
    p = sharpe_p_value(sr_p, n, two_sided=True)
    skew, kurtosis = _skew_kurtosis(excess)

    def _psr(bench: float) -> float:
        try:
            return probabilistic_sharpe_ratio(sr_p, bench, n, skew, kurtosis)
        except ValueError:
            # Fall back to the normal approximation if the moment-adjusted
            # variance is invalid.
            return probabilistic_sharpe_ratio(sr_p, bench, n)

    psr = _psr(0.0)
    dsr: Optional[float] = None
    sr0_p = 0.0
    if n_trials > 1:
        if trials_sharpe_std is None:
            sd_p = 1.0 / math.sqrt(n - 1)
        else:
            sd_p = trials_sharpe_std / math.sqrt(ppy)
        sr0_p = expected_max_sharpe(n_trials, sd_p)
        dsr = _psr(sr0_p)
    mintrl = min_track_record_length(sr_p, sr0_p, skew, kurtosis, confidence)

    # Equity curve and risk diagnostics.
    equity = [1.0]
    for x in values:
        equity.append(equity[-1] * (1.0 + x))
    mdd = max_drawdown(equity)
    peak = equity[0]
    underwater_ticks = 0
    longest_underwater = 0
    for e in equity[1:]:
        if e >= peak:
            peak = e
            underwater_ticks = 0
        else:
            underwater_ticks += 1
            longest_underwater = max(longest_underwater, underwater_ticks)
    ordered = sorted(values)
    hist_var = max(0.0, -_quantile(ordered, 1.0 - confidence))
    tail = [x for x in values if x <= -hist_var] if hist_var > 0 else []
    hist_es = -statistics.fmean(tail) if tail else hist_var
    par_var = parametric_var(sd, 1.0, confidence)
    par_es = parametric_es(sd, 1.0, confidence)

    mu_a = _mean(values) * ppy
    vol_a = sd * math.sqrt(ppy)
    kelly = kelly_continuous(mu_a, risk_free, vol_a)
    cagr = math.prod(1.0 + x for x in values) ** (ppy / n) - 1.0

    # Verdict.
    gate = dsr if dsr is not None else psr
    if (
        sr_p > 0
        and psr >= REAL_PROB
        and gate >= REAL_PROB
        and n >= MIN_OBS
        and mintrl is not None
        and mintrl <= n
    ):
        verdict = VERDICTS[2]
    elif sr_p > 0 and gate >= PROMISING_PROB:
        verdict = VERDICTS[1]
    else:
        verdict = VERDICTS[0]

    # Reasons.
    span = _years(n, ppy)
    if sr_p < 0 and p < SIGNIFICANCE:
        reasons = [
            f"Sharpe {sr_a:.2f} over {span} is significantly NEGATIVE "
            f"(t={t:.1f}, p={p:.3f})."
        ]
    else:
        p_one = 0.5 * math.erfc(t / math.sqrt(2.0))  # one-sided P(t' > t)
        sig = "is" if p_one < SIGNIFICANCE else "is not"
        reasons = [
            f"Sharpe {sr_a:.2f} over {span} {sig} significant at "
            f"{SIGNIFICANCE:.0%} (t={t:.1f}, one-sided p={p_one:.3f})."
        ]
    reasons.append(
        f"Probabilistic Sharpe: {psr:.0%} chance the true Sharpe is above zero "
        f"(need {REAL_PROB:.1%})."
    )
    if dsr is not None:
        reasons.append(
            f"After {n_trials} trials the luckiest worthless strategy would show "
            f"a Sharpe near {annualize_sharpe(sr0_p, ppy):.2f}; "
            f"deflated probability is {dsr:.0%}."
        )
    if n < MIN_OBS:
        reasons.append(
            f"Only {n} observations; fewer than {MIN_OBS} can never count as a "
            f"real edge."
        )
    if mintrl is None:
        reasons.append(
            "Sharpe is not above the luck benchmark, so no track record length "
            "would be enough."
        )
    elif mintrl > n:
        reasons.append(
            f"You need about {_years(mintrl, ppy)} of data at this Sharpe; "
            f"you have {span}."
        )
    else:
        reasons.append(
            f"Track record is long enough: about {mintrl:.0f} periods needed, "
            f"you have {n}."
        )
    reasons.append(
        f"Max drawdown {mdd:.1%}; longest time under water {longest_underwater} "
        f"period(s)."
    )
    if kurtosis > 5 or skew < -1:
        reasons.append(
            f"Fat left tail (skew {skew:.2f}, kurtosis {kurtosis:.1f}): normal "
            f"VaR {par_var:.1%} understates the historical {hist_var:.1%}."
        )
    if kelly <= 0:
        reasons.append(
            "Kelly leverage is zero or negative: the sample mean does not "
            "justify any bet."
        )
    else:
        reasons.append(
            f"Full Kelly is {kelly:.1f}x, but it assumes your measured mean is "
            f"exact; half Kelly ({kelly / 2:.1f}x) is the usual ceiling."
        )

    return {
        "n_obs": n,
        "n_trials": n_trials,
        "ann_return": mu_a,
        "cagr": cagr,
        "ann_vol": vol_a,
        "sharpe": sr_a,
        "sharpe_t": t,
        "sharpe_p": p,
        "psr": psr,
        "dsr": dsr,
        "min_track_record": mintrl,
        "max_drawdown": mdd,
        "longest_underwater": longest_underwater,
        "var_historical": hist_var,
        "es_historical": hist_es,
        "var_parametric": par_var,
        "es_parametric": par_es,
        "skew": skew,
        "kurtosis": kurtosis,
        "kelly_full": kelly,
        "kelly_half": kelly / 2.0,
        "verdict": verdict,
        "reasons": reasons,
    }


if __name__ == "__main__":
    # Demo: the five closed simulated trades from Route C, scored against a
    # 13-trial calibration. Keep this paper-only and deterministic.
    sample = [-0.03813333333333333, -0.006048387096774193,
              0.03580901856763926, 0.03038451196558214, -0.03075117370892019]
    result = check_strategy(sample, periods_per_year=252, n_trials=13)
    mtrl = "inf" if result["min_track_record"] is None else f"{result['min_track_record']:.0f}"
    print(f"verdict: {result['verdict']}")
    print(f"n={result['n_obs']} Sharpe={result['sharpe']:.2f} "
          f"t={result['sharpe_t']:.2f} PSR={result['psr']:.1%} "
          f"DSR={result['dsr']:.1%} MinTRL={mtrl}")
    for reason in result["reasons"]:
        print(f"  - {reason}")