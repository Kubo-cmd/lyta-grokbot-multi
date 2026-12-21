"""PMetaTrader / Meteora DLMM LP bot lane — arithmetic and doc reconciliation.

Research only. These tests pin the post's numbers to the lane's analysis.json
and check that the docs keep the same claims. No live capital, no strategy code.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "research" / "notes" / "2026-12-06-pmetatrader-meteora-dlmm-lp"


def _load() -> dict:
    return json.loads((LANE / "analysis.json").read_text(encoding="utf-8"))


def _read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def test_position_counts_reconcile() -> None:
    data = _load()
    counts = data["counts"]
    assert counts["positions_total_post"] == 2075
    assert counts["positions_closed_image"] == 2074
    assert counts["positions_open_image"] == 1
    assert counts["classified_up_sol"] + counts["classified_down_token"] == 1907
    assert counts["unclassified_closed"] == 167
    assert counts["unclassified_closed"] + counts["positions_open_image"] == 168
    assert counts["classified_total"] + counts["unclassified_closed"] == 2074
    assert (
        counts["positions_total_post"]
        == counts["positions_closed_image"] + counts["positions_open_image"]
    )


def test_flip_buckets_and_means() -> None:
    data = _load()
    up = data["flip_buckets"]["up_holding_sol"]
    down = data["flip_buckets"]["down_holding_token"]
    assert up["positions"] == 965
    assert down["positions"] == 942
    assert up["pnl_sol"] == 126.6
    assert down["pnl_sol"] == -4.8
    assert up["profitable_rate"] == 0.66
    assert down["profitable_rate"] == 0.39
    assert math.isclose(up["mean_pnl_per_position_sol"], 126.6 / 965, abs_tol=1e-6)
    assert math.isclose(down["mean_pnl_per_position_sol"], -4.8 / 942, abs_tol=1e-6)
    assert up["entry_mix"].startswith("80% SOL")
    assert down["entry_mix"].startswith("80% token")
    assert up["range"] == "-40% to +14%"
    assert down["range"] == "-10% to +64%"


def test_classified_total_and_unclassified_residual() -> None:
    data = _load()
    classified = data["flip_buckets"]["classified_total"]
    assert classified["positions"] == 1907
    assert math.isclose(classified["pnl_sol"], 121.8, abs_tol=1e-9)
    assert math.isclose(classified["share_of_position_pnl_pct"], 90.625, abs_tol=1e-6)

    decomp = data["decomposition"]
    assert math.isclose(decomp["classified_pnl_sol"], 121.8, abs_tol=1e-9)
    assert math.isclose(decomp["unclassified_pnl_sol"], 12.6, abs_tol=1e-9)
    assert math.isclose(decomp["unclassified_share_of_position_pnl_pct"], 9.375, abs_tol=1e-6)
    assert math.isclose(decomp["up_share_of_position_pnl_pct"], 94.1964, abs_tol=1e-6)
    assert math.isclose(decomp["down_share_of_position_pnl_pct"], -3.5714, abs_tol=1e-6)


def test_unclassified_win_rate_implied() -> None:
    data = _load()
    wr = data["win_rates"]
    assert math.isclose(wr["unclassified_closed_rate_implied"], 21.2073, abs_tol=1e-4)
    assert math.isclose(wr["unclassified_total_rate_implied"], 21.0811, abs_tol=1e-4)
    assert math.isclose(wr["classified_weighted_rate"], 52.6628, abs_tol=1e-4)
    assert math.isclose(wr["overall_closed_rate_image"] * 100, 50.13, abs_tol=1e-9)
    # 2,074 * 0.5013 = 1,039.6962 total wins
    assert math.isclose(wr["overall_wins_implied"], 1039.6962, abs_tol=1e-6)
    # classified wins: 965*0.66 + 942*0.39 = 1,004.28
    assert math.isclose(wr["classified_wins_implied"], 1004.28, abs_tol=1e-6)
    # residual wins: 1,039.6962 - 1,004.28 = 35.4162
    assert math.isclose(wr["unclassified_closed_wins_implied"], 35.4162, abs_tol=1e-6)


def test_fee_price_cost_bridge() -> None:
    data = _load()
    bridge = data["fee_price_bridge"]
    decomp = data["decomposition"]
    assert bridge["fees_sol"] == 1208
    assert bridge["price_impact_sol"] == -1074
    assert bridge["net_fees_minus_price_sol"] == 134.0
    assert bridge["post_stated_position_pnl_sol"] == 134.4
    assert bridge["rounding_residual_sol"] == 0.4
    assert bridge["post_stated_swap_cost_sol"] == 31
    assert bridge["post_stated_net_sol"] == 81
    assert math.isclose(bridge["residual_costs_after_swaps_sol"], 22.4, abs_tol=1e-9)
    assert math.isclose(decomp["net_over_position_pnl_pct"], 60.2679, abs_tol=1e-4)
    assert math.isclose(decomp["position_pnl_over_net_x"], 1.6593, abs_tol=1e-4)


def test_position_pnl_identity_and_costs() -> None:
    data = _load()
    decomp = data["decomposition"]
    assert math.isclose(
        decomp["position_pnl_sol"],
        decomp["fees_minus_price_sol"] + decomp["rounding_residual_sol"],
        abs_tol=1e-9,
    )
    assert math.isclose(
        decomp["position_pnl_sol"] - decomp["swap_cost_sol"] - decomp["residual_costs_sol"],
        decomp["net_wallet_sol"],
        abs_tol=1e-9,
    )
    assert decomp["position_pnl_sol"] - decomp["swap_cost_sol"] == 103.4
    assert data["counts"]["swaps_total"] == 2013
    assert math.isclose(
        decomp["swap_cost_sol"] / data["counts"]["swaps_total"], 31 / 2013, rel_tol=1e-12
    )


def test_win_rate_ladder_and_image_card() -> None:
    data = _load()
    wr = data["win_rates"]
    assert wr["overall_closed_rate_image"] == 0.5013
    assert math.isclose(wr["up_wins_implied"], 636.9, abs_tol=1e-9)
    assert math.isclose(wr["down_wins_implied"], 367.38, abs_tol=1e-9)
    assert math.isclose(wr["classified_wins_implied"], 1004.28, abs_tol=1e-6)

    image = data["image_reconciliation"]
    assert image["closed_positions"] == 2074
    assert image["win_rate"] == 0.5013
    assert image["avg_invested_usd"] == 442.64
    assert image["fee_earned_usd"] == 113110
    assert image["total_profit_usd"] == 2880
    assert image["avg_monthly_profit_usd"] == 574.48
    assert image["expected_value_usd"] == 1.52
    assert image["implied_average_invested_per_position_usd"] == 1.39
    assert math.isclose(image["ev_times_closed_usd"], 3152.48, abs_tol=1e-6)
    assert math.isclose(image["ev_total_minus_total_profit_usd"], 272.48, abs_tol=1e-6)
    assert math.isclose(image["avg_invested_times_closed_usd"], 918035.36, abs_tol=1e-6)


def test_fee_and_profit_on_deployed_usd() -> None:
    data = _load()
    image = data["image_reconciliation"]
    deployed = 442.64 * 2074
    assert math.isclose(deployed, 918035.36, abs_tol=1e-6)
    assert math.isclose(image["fee_over_deployed_pct"], 12.32, abs_tol=1e-6)
    assert math.isclose(image["profit_over_deployed_pct"], 0.3137, abs_tol=1e-6)
    assert math.isclose(113110 / deployed * 100, 12.320876, abs_tol=1e-4)
    assert math.isclose(2880 / deployed * 100, 0.313713, abs_tol=1e-6)


def test_curve_month_captions_and_trough() -> None:
    data = _load()
    image = data["image_reconciliation"]
    assert image["peak_sol"] == 262
    assert image["drawdown_sol"] == -143
    assert image["trough_sol"] == 119
    assert math.isclose(image["recovery_to_end_sol"], 15.4, abs_tol=1e-9)
    assert math.isclose(image["end_sol"], 134.4, abs_tol=1e-9)
    assert image["october_sol"] == 120.0
    assert image["november_sol"] == 14.5
    assert math.isclose(image["month_caption_sum_sol"], 134.5, abs_tol=1e-9)
    assert math.isclose(image["caption_rounding_diff_sol"], -0.1, abs_tol=1e-9)
    assert image["peak_sol"] + image["drawdown_sol"] == image["trough_sol"]
    assert math.isclose(
        image["end_sol"] - image["trough_sol"], image["recovery_to_end_sol"], abs_tol=1e-9
    )


def test_profile_567_gap_and_implied_base() -> None:
    data = _load()
    bridge = data["fee_price_bridge"]
    profile = data["profile_567"]
    assert profile["profile_start_sol"] == 30
    assert profile["profile_end_sol"] == 567
    assert profile["profile_delta_sol"] == 537
    assert profile["post_net_sol"] == 81
    assert profile["start_plus_post_net_sol"] == 111
    assert profile["unexplained_gap_sol"] == 456
    assert math.isclose(profile["unexplained_gap_pct_of_567"], 80.42, abs_tol=1e-6)
    assert math.isclose(profile["profile_multiple_vs_start"], 18.9, abs_tol=1e-9)
    assert math.isclose(profile["profile_gain_multiple_vs_start"], 17.9, abs_tol=1e-9)
    assert math.isclose(profile["profile_delta_over_post_net_x"], 6.63, abs_tol=1e-6)
    assert math.isclose(profile["profile_end_over_position_pnl_x"], 4.2188, abs_tol=1e-4)
    assert math.isclose(profile["profile_delta_over_position_pnl_x"], 3.9955, abs_tol=1e-4)
    assert math.isclose(bridge["implied_base_for_40pct_sol"], 202.5, abs_tol=1e-9)


def test_time_reconciliation() -> None:
    data = _load()
    time = data["time"]
    assert time["profile_days"] == 83
    assert time["post_weeks_stated"] == 8
    assert math.isclose(time["weeks_from_days"], 11.86, abs_tol=1e-6)
    assert time["days_difference"] == 27
    assert math.isclose(time["net_per_day_83d_sol"], 0.9759, abs_tol=1e-4)
    assert math.isclose(time["net_per_day_56d_sol"], 1.4464, abs_tol=1e-4)


def test_verdict_and_rejections() -> None:
    data = _load()
    verdict = data["verdict"]
    assert "90%" in " ".join(verdict["reject"])
    assert "567" in " ".join(verdict["reject"])
    assert "80" in " ".join(verdict["reject"]) and "pool count" in " ".join(verdict["reject"])
    assert "median $6.61" in " ".join(verdict["reject"])
    assert (
        "adopt" in verdict and "adapt" in verdict and "observe" in verdict and "reject" in verdict
    )
    assert "No live strategy code changes" in data["repo_change"]
    assert "No commit" in data["repo_change"] or "no commit" in data["repo_change"].lower()

    readme = _read("research/notes/2026-12-06-pmetatrader-meteora-dlmm-lp/README.md")
    analysis = _read("research/notes/2026-12-06-pmetatrader-meteora-dlmm-lp/analysis.md")
    for needle in (
        "50.13%",
        "965",
        "942",
        "21.21%",
        "202.5",
        "456",
        "8.8% of size",
        "not a 90%",
        "60.27%",
    ):
        assert needle in readme or needle in analysis, needle


def test_x20_lane_untouched() -> None:
    """This lane must not have altered the frozen x20 matrix (20 rows / 10 sources)."""
    import csv

    x20 = ROOT / "research" / "x20"
    with (x20 / "matrix.csv").open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 20
    sources = json.loads((x20 / "sources.json").read_text(encoding="utf-8"))
    assert sources["matrix_rows"] == 20
    assert len(sources["sources"]) == 10
