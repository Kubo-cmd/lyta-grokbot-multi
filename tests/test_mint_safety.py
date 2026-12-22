"""Fixture tests for the fail-closed mint/pool validator (issue #4).

Run: python3 -m pytest test_mint_safety.py -q
"""

import sys
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from datetime import UTC, datetime, timedelta

import pytest

from mint_safety import (
    CheckStatus,
    MintSafetySnapshot,
    QuoteEvidence,
    SafetyPolicy,
    validate_snapshot,
)

NOW = datetime(2026, 12, 16, 15, 30, tzinfo=UTC)
MINT = "7xKzTGqR9mP4vN8sW2yB5cD3fG6hJ9kL1nM4pQ7rS8tU"
POOL = "9aBcDeFgHiJkLmNoPqRsTuVwXyZ123456789abcdEF"
CREATOR = "4Nd1mPqRsTuVwXyZ123456789aBcDeFgHiJkLmNoPq"


def valid_snapshot(**overrides):
    snap = MintSafetySnapshot(
        mint=MINT,
        pool=POOL,
        mint_authority=None,
        freeze_authority=None,
        authority_known=True,
        token_program="spl-token",
        extensions=(),
        transfer_fee_bps=0,
        creator=CREATOR,
        creator_pct=4.0,
        top10_pct=18.0,
        holders=240,
        liquidity_usd=85_000.0,
        pool_fee_pct=0.01,
        quote=QuoteEvidence(
            buy_ok=True,
            sell_ok=True,
            price_impact_pct=1.2,
            round_trip_loss_pct=3.0,
            size_sol=0.05,
            quoted_at=NOW - timedelta(seconds=2),
            mint=MINT,
        ),
        observed_at=NOW - timedelta(seconds=3),
        slot=310_000_100,
        source="fixture",
    )
    return replace(snap, **overrides)


def verdict(snap, **kw):
    return validate_snapshot(snap, now=NOW, **kw)


def test_valid_snapshot_is_eligible():
    v = verdict(valid_snapshot(), current_slot=310_000_120)
    assert v.eligible, v.reasons
    assert v.reasons == []


def test_empty_snapshot_rejects_everything_unknown():
    v = verdict(MintSafetySnapshot())
    assert not v.eligible
    assert all(c.status is not CheckStatus.PASS for c in v.checks if c.name != "synthetic")


@pytest.mark.parametrize(
    "overrides,check",
    [
        ({"synthetic": True}, "synthetic"),
        ({"mint": None}, "mint"),
        ({"mint": "not an address!"}, "mint"),
        ({"pool": None}, "pool"),
        ({"pool": MINT}, "mint_pool_distinct"),
        ({"source": None}, "source"),
        ({"observed_at": None}, "freshness"),
        ({"observed_at": NOW - timedelta(seconds=60)}, "freshness"),
        ({"observed_at": NOW + timedelta(seconds=60)}, "freshness"),
        ({"authority_known": False}, "authorities"),
        ({"mint_authority": CREATOR}, "mint_authority"),
        ({"freeze_authority": CREATOR}, "freeze_authority"),
        ({"token_program": None}, "token_program"),
        ({"token_program": "mystery-program"}, "token_program"),
        ({"extensions": None}, "extensions"),
        ({"extensions": ("transfer_hook",)}, "extensions"),
        ({"extensions": ("permanent_delegate", "metadata_pointer")}, "extensions"),
        ({"transfer_fee_bps": None}, "transfer_fee"),
        ({"transfer_fee_bps": 500}, "transfer_fee"),
        ({"creator_pct": None}, "creator_concentration"),
        ({"creator_pct": 40.0}, "creator_concentration"),
        ({"top10_pct": 55.0}, "top10_concentration"),
        ({"creator_pct": 20.0, "top10_pct": 18.0}, "concentration_consistency"),
        ({"holders": 12}, "holders"),
        ({"liquidity_usd": None}, "liquidity"),
        ({"liquidity_usd": 5_000.0}, "liquidity"),  # the old adapter default
        ({"pool_fee_pct": None}, "pool_fee"),
        ({"pool_fee_pct": 0.10}, "pool_fee"),
        ({"quote": None}, "quote"),
    ],
)
def test_unsafe_fixtures_reject(overrides, check):
    v = verdict(valid_snapshot(**overrides))
    assert not v.eligible
    assert any(c.name == check and c.status is not CheckStatus.PASS for c in v.checks), v.reasons


@pytest.mark.parametrize(
    "quote_overrides,check",
    [
        ({"buy_ok": False}, "quote_buy"),
        ({"buy_ok": None}, "quote_buy"),
        ({"sell_ok": False}, "quote_sell"),
        ({"sell_ok": None}, "quote_sell"),
        ({"price_impact_pct": 25.0}, "price_impact"),
        ({"round_trip_loss_pct": 40.0}, "round_trip_loss"),
        ({"quoted_at": NOW - timedelta(minutes=5)}, "quote_freshness"),
        ({"mint": POOL}, "quote_mint"),
    ],
)
def test_quote_failures_reject(quote_overrides, check):
    snap = valid_snapshot()
    snap = replace(snap, quote=replace(snap.quote, **quote_overrides))
    v = verdict(snap)
    assert not v.eligible
    assert any(c.name == check for c in v.checks), v.reasons


def test_slot_lag_rejects_stale_chain_data():
    v = verdict(valid_snapshot(), current_slot=310_001_000)
    assert not v.eligible
    assert any(c.name == "slot_lag" for c in v.checks)


def test_unknown_is_not_a_pass():
    # Authority fields are None in both cases; only authority_known
    # distinguishes "revoked" from "never fetched".
    revoked = verdict(valid_snapshot(authority_known=True))
    unfetched = verdict(valid_snapshot(authority_known=False))
    assert revoked.eligible
    assert not unfetched.eligible


def test_policy_thresholds_are_configurable():
    snap = valid_snapshot(liquidity_usd=20_000.0)
    assert not verdict(snap).eligible  # default $50k floor
    relaxed = SafetyPolicy(min_liquidity_usd=10_000.0)
    assert validate_snapshot(snap, relaxed, now=NOW).eligible


def test_token_2022_with_benign_extensions_passes():
    snap = valid_snapshot(
        token_program="token-2022",
        extensions=("metadata_pointer", "transfer_fee_config"),
        transfer_fee_bps=50,
    )
    assert verdict(snap).eligible


def test_reasons_name_every_failure():
    v = verdict(valid_snapshot(liquidity_usd=100.0, top10_pct=90.0, mint_authority=CREATOR))
    assert len(v.reasons) >= 3
    text = " ".join(v.reasons)
    assert "liquidity" in text and "top10" in text and "mint_authority" in text
