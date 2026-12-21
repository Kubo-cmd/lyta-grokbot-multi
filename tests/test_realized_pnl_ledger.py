"""Issue #11: realized P&L from confirmed balance deltas only.

Paper-only fixtures. No RPC, no wallet, no signing, no live capital.
Lamport integers throughout.
"""

from __future__ import annotations

import pytest

from lyta_realized_ledger import (
    ATA_RENT_LAMPORTS,
    PAPER_PNL_LABEL,
    ConfirmedTx,
    DuplicateSignatureError,
    HashChainedLedger,
    KillSwitch,
    LedgerMutationError,
    PaperMark,
    PositionBook,
    mix_forbidden,
    reconcile_day,
    reconcile_intent,
)

LAMPORTS = 1_000_000_000


def _tx(**overrides) -> ConfirmedTx:
    base = {
        "intent_id": "intent-1",
        "signature": "sig-aaa",
        "slot": 100,
        "status": "confirmed",
        "pre_sol": 100_000_000,
        "post_sol": 47_955_720,
        "pre_token": 0,
        "post_token": 1_000_000_000,
        "fee_lamports": 5_000,
        "rent_lamports": ATA_RENT_LAMPORTS,
        "evidence_ref": "ev-1",
        "consensus_ref": "cs-1",
        "day": "2026-12-16",
        "mint": "Mint1111111111111111111111111111111111111",
        "flow_type": "trade",
    }
    base.update(overrides)
    return ConfirmedTx(**base)


def test_realized_pnl_uses_confirmed_balance_deltas_not_quotes():
    book = PositionBook()
    book.apply(_tx())
    quote_mark = PaperMark(lamports=999_999_999, label=PAPER_PNL_LABEL)
    realized = book.realized_lamports()
    assert realized != quote_mark.lamports
    # Buy: tokens in, SOL out is inventory + costs, not a quote mark.
    assert realized == 0
    assert book.inventory_tokens == 1_000_000_000


def test_paper_pnl_is_labeled_and_cannot_be_summed_into_realized():
    book = PositionBook()
    book.apply(_tx())
    paper = PaperMark(lamports=12_345, label=PAPER_PNL_LABEL)
    assert "paper" in paper.label.lower()
    with pytest.raises(TypeError):
        mix_forbidden(book.realized_lamports(), paper)


def test_hash_chain_links_each_append():
    led = HashChainedLedger()
    a = led.append(_tx(signature="sig-a", slot=1))
    b = led.append(_tx(signature="sig-b", slot=2, intent_id="intent-2"))
    assert a.prev_hash == "0" * 64
    assert b.prev_hash == a.entry_hash
    assert a.entry_hash != b.entry_hash
    assert led.verify_chain() is True


def test_append_only_rejects_mutation():
    led = HashChainedLedger()
    led.append(_tx())
    with pytest.raises(LedgerMutationError):
        led.rewrite(0, _tx(signature="sig-mutated"))


def test_duplicate_signature_rejected():
    led = HashChainedLedger()
    led.append(_tx(signature="sig-dup"))
    with pytest.raises(DuplicateSignatureError):
        led.append(_tx(signature="sig-dup", slot=101))
    assert len(led.entries) == 1


def test_out_of_order_confirmation_recon_by_slot():
    led = HashChainedLedger()
    later = _tx(signature="sig-later", slot=200, intent_id="i-later")
    earlier = _tx(
        signature="sig-earlier",
        slot=90,
        intent_id="i-earlier",
        pre_sol=200_000_000,
        post_sol=200_000_000 - 5_000,
        pre_token=0,
        post_token=0,
        fee_lamports=5_000,
        rent_lamports=0,
        status="failed",
        flow_type="trade",
    )
    led.append(later)
    led.append(earlier)
    assert [e.tx.slot for e in led.entries] == [200, 90]
    assert [e.tx.slot for e in led.by_slot()] == [90, 200]
    assert led.verify_chain() is True


def test_failed_transaction_fees_are_cost_not_token_pnl():
    book = PositionBook()
    book.apply(
        _tx(
            signature="sig-fail",
            status="failed",
            pre_sol=100_000_000,
            post_sol=99_995_000,
            pre_token=0,
            post_token=0,
            fee_lamports=5_000,
            rent_lamports=0,
        )
    )
    assert book.inventory_tokens == 0
    assert book.realized_lamports() == -5_000
    assert book.fee_costs == 5_000


def test_partial_sell_inventory_at_cost():
    book = PositionBook()
    buy = _tx()  # 1e9 tokens, 50_000_000 token-cost, fee 5k, rent ATA
    book.apply(buy)
    assert book.inventory_cost_lamports == 50_000_000
    sell = _tx(
        intent_id="intent-sell",
        signature="sig-sell",
        slot=110,
        pre_sol=47_955_720,
        post_sol=47_955_720 + 22_000_000 - 5_000,
        pre_token=1_000_000_000,
        post_token=600_000_000,
        fee_lamports=5_000,
        rent_lamports=0,
    )
    book.apply(sell)
    assert book.inventory_tokens == 600_000_000
    assert book.inventory_cost_lamports == 30_000_000
    # proceeds 22_000_000 - cost_of_sold 20_000_000 - fee 5_000
    assert book.realized_lamports() == 1_995_000


def test_ata_rent_is_cost():
    book = PositionBook()
    book.apply(_tx())
    assert book.rent_costs == ATA_RENT_LAMPORTS
    assert book.inventory_cost_lamports == 50_000_000
    # Rent is not inventory and not a quote.
    assert book.rent_costs not in (book.inventory_cost_lamports, book.realized_lamports())


def test_intent_mismatch_trips_kill_switch():
    kill = KillSwitch()
    expected = {
        "pre_sol": 100_000_000,
        "post_sol": 47_955_720,
        "pre_token": 0,
        "post_token": 1_000_000_000,
    }
    actual = _tx(post_sol=47_955_719)  # one lamport short
    result = reconcile_intent(expected, actual, kill)
    assert result.ok is False
    assert kill.tripped is True
    assert "mismatch" in kill.reason.lower()


def test_day_recon_external_flow_is_not_pnl():
    led = HashChainedLedger()
    led.append(_tx())
    deposit = _tx(
        intent_id="intent-deposit",
        signature="sig-deposit",
        slot=120,
        pre_sol=47_955_720,
        post_sol=47_955_720 + LAMPORTS,
        pre_token=1_000_000_000,
        post_token=1_000_000_000,
        fee_lamports=0,
        rent_lamports=0,
        flow_type="external_in",
    )
    led.append(deposit)
    day = reconcile_day(
        ledger=led,
        day="2026-12-16",
        wallet_start_sol=100_000_000,
        wallet_end_sol=47_955_720 + LAMPORTS,
    )
    assert day.wallet_delta_sol == (47_955_720 + LAMPORTS) - 100_000_000
    assert day.external_flow_sol == LAMPORTS
    assert day.realized_lamports == 0
    assert day.ok is True
    assert "external" in day.flow_types


def test_lamport_precision_one_lamport():
    book = PositionBook()
    book.apply(
        _tx(
            signature="sig-tiny",
            status="failed",
            pre_sol=10,
            post_sol=9,
            pre_token=0,
            post_token=0,
            fee_lamports=1,
            rent_lamports=0,
        )
    )
    assert book.realized_lamports() == -1
