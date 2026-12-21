"""Regression tests for paper_ledger: claim arithmetic and paper fill reconciliation.

These fixtures come from the 2026-12-20 @lumixsv and @OLeksa_trader posts.
They are audit fixtures, not evidence that either strategy works. The ledger is
paper-only and changes no trading logic.
"""

from decimal import Decimal

import pytest

from paper_ledger import (
    Fill,
    claim_counts,
    claim_ratio,
    partial_exit,
    reconstruct,
)


def test_lumix_ostr_single_trade_reconciles() -> None:
    """OSTR: $124.13 in, x18 exit, ~$44.46 costs, $303.33 -> $2,369.08."""
    fills = [
        Fill("00:45", "OSTR", "buy", 124.13, 1.0, fee=0.0),
        Fill("00:56", "OSTR", "sell", 124.13, 18.0, fee=44.46),
    ]
    assert reconstruct(303.33, fills) == Decimal("2369.08")


def test_oleksa_fireball_partial_exit_math() -> None:
    """Fireball: $24 position, 30% sold at x2.3."""
    out = partial_exit(24.0, 0.30, 2.3)
    assert out["sold_basis"] == Decimal("7.20")
    assert out["gross_proceeds"] == Decimal("16.56")
    assert out["net_proceeds"] == Decimal("16.56")
    assert out["gross_profit"] == Decimal("9.36")
    assert out["remaining_basis"] == Decimal("16.80")


def test_oleksa_fireball_cash_only_ledger() -> None:
    """Cash-only view: $40 - $24 buy + $16.56 partial sale = $32.56.

    The remaining $16.80 basis is a position, not cash; the post's $143.82
    includes a mark on that remaining position, so this is not the post balance.
    """
    fills = [
        Fill("8:26pm", "Fireball", "buy", 24.0, 1.0),
        Fill("8:30pm", "Fireball", "sell", 7.2, 2.3),
    ]
    assert reconstruct(40.0, fills) == Decimal("32.56")


def test_claim_counts_lumix_checks_reconcile() -> None:
    counts = claim_counts(17, 16, 1, checks=23278, rejected=23261)
    assert counts["trades"] == 17
    assert counts["wins"] == 16
    assert counts["losses"] == 1
    assert counts["checks_passed"] == 17
    assert counts["win_rate"] == Decimal(16) / Decimal(17)


def test_claim_counts_oleksa() -> None:
    counts = claim_counts(14, 12, 2)
    assert counts["trades"] == 14
    assert counts["wins"] == 12
    assert counts["losses"] == 2
    assert counts["win_rate"] == Decimal(12) / Decimal(14)
    assert counts["checks_passed"] is None


def test_claim_ratios_match_both_posts() -> None:
    lumix = claim_ratio(50.0, 4481.15)
    assert lumix["multiple"] == Decimal("89.623")
    assert lumix["return_pct"] == Decimal("8862.30")

    oleksa = claim_ratio(40.0, 1186.42)
    assert oleksa["multiple"] == Decimal("29.6605")
    assert oleksa["return_pct"] == Decimal("2866.05")


def test_claim_counts_rejects_mismatched_counts() -> None:
    with pytest.raises(ValueError, match="do not add"):
        claim_counts(17, 16, 2)

    with pytest.raises(ValueError, match="checks - rejected"):
        claim_counts(17, 16, 1, checks=23278, rejected=23262)


def test_fill_rejects_bad_side() -> None:
    with pytest.raises(ValueError, match="side must be buy or sell"):
        Fill("t", "X", "hold", 1.0, 1.0)
