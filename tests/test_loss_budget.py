"""Issue #7 — loss caps from verified equity. Specified, not wired."""

from __future__ import annotations

from lyta_loss_budget import (
    DECLARATION,
    LAMPORTS_PER_SOL,
    WIRED_INTO_RUNNER,
    LossBudget,
    LossLimits,
    WalletEquity,
)

SOL = LAMPORTS_PER_SOL


def _budget() -> LossBudget:
    return LossBudget(
        limits=LossLimits(
            per_trade_lamports=int(0.4 * SOL),
            per_mint_lamports=int(0.5 * SOL),
            total_exposure_lamports=int(0.6 * SOL),
            daily_loss_lamports=int(0.2 * SOL),
        ),
        equity=WalletEquity(sol_lamports=SOL, verified=True, source="fixture.wallet"),
    )


def test_sizes_from_verified_equity_and_caps() -> None:
    budget = _budget()
    sized = budget.size_from_equity(0.03)
    assert sized == int(0.03 * SOL)
    first = budget.accept_order("mintA", int(0.3 * SOL), 5_000)
    assert first.accepted is True
    assert first.reason == "accepted"
    assert WIRED_INTO_RUNNER is False
    assert "observation only" in DECLARATION


def test_unverified_or_missing_balance_rejects() -> None:
    missing = LossBudget(
        limits=LossLimits(1, 1, 1, 1),
        equity=WalletEquity(sol_lamports=None, verified=False, source="none"),
    )
    assert missing.size_from_equity() == 0
    verdict = missing.evaluate_order("mintA", 1, 0)
    assert verdict.ok is False
    assert verdict.reason == "unverified_equity"


def test_second_signal_hits_per_mint_and_total_caps() -> None:
    budget = _budget()
    assert budget.accept_order("mintA", int(0.4 * SOL), 0).accepted is True
    per_mint = budget.evaluate_order("mintA", int(0.2 * SOL), 0)
    assert per_mint.ok is False
    assert per_mint.reason == "per_mint_cap"
    total = budget.evaluate_order("mintB", int(0.3 * SOL), 0)
    assert total.ok is False
    assert total.reason == "total_exposure_cap"


def test_daily_loss_includes_unrealized_and_fees() -> None:
    budget = _budget()
    assert budget.accept_order("mintA", int(0.1 * SOL), 0).accepted is True
    budget.mark_unrealized("mintA", -int(0.19 * SOL))
    over = budget.evaluate_order("mintB", int(0.1 * SOL), int(0.02 * SOL))
    assert over.ok is False
    assert over.reason == "daily_loss_cap"


def test_per_trade_cap_includes_fees() -> None:
    budget = _budget()
    verdict = budget.evaluate_order("mintA", int(0.4 * SOL), int(0.01 * SOL))
    assert verdict.ok is False
    assert verdict.reason == "per_trade_cap"


def test_missing_mint_and_non_positive_inputs_reject() -> None:
    budget = _budget()
    assert budget.evaluate_order("", 1, 0).reason == "missing_mint"
    assert budget.evaluate_order("mintA", 0, 0).reason == "non_positive_size"
    assert budget.evaluate_order("mintA", 1, -1).reason == "negative_fee"


def test_already_breached_daily_loss_rejects_next_order() -> None:
    budget = _budget()
    budget.realize("mintA", -int(0.2 * SOL), fee_lamports=0)
    verdict = budget.evaluate_order("mintB", 1, 0)
    assert verdict.ok is False
    assert verdict.reason == "daily_loss_cap"


def test_recompute_after_accept() -> None:
    budget = _budget()
    budget.accept_order("mintA", int(0.2 * SOL), 1_000)
    assert budget.total_exposure_lamports() == int(0.2 * SOL)
    assert budget.fees_lamports == 1_000
    budget.realize("mintA", -50_000, fee_lamports=2_000)
    assert "mintA" not in budget.exposure_by_mint
    assert budget.fees_lamports == 3_000
    assert budget.daily_loss_lamports() == 53_000
