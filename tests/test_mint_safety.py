"""Issue #4 — fail closed on mint/pool safety. Fixture-only, not wired."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from lyta_mint_safety import (
    DECLARATION,
    WIRED_INTO_RUNNER,
    evaluate_mint_safety,
    load_snapshot,
    mint_well_formed,
    snapshot_from_mapping,
)

FIXTURE_DIR = Path(__file__).parent / "fixtures" / "mint_safety"


def test_safe_fixture_is_eligible() -> None:
    snap = load_snapshot(FIXTURE_DIR / "safe.json")
    verdict = evaluate_mint_safety(snap)
    assert verdict.ok is True
    assert verdict.order_eligible is True
    assert verdict.reason == "safe"
    assert WIRED_INTO_RUNNER is False
    assert "observation only" in DECLARATION
    assert mint_well_formed(snap.mint)


def test_mint_authority_enabled_rejects() -> None:
    snap = load_snapshot(FIXTURE_DIR / "mint_authority_enabled.json")
    verdict = evaluate_mint_safety(snap)
    assert verdict.ok is False
    assert verdict.order_eligible is False
    assert verdict.reason == "mint_authority_enabled"


def test_missing_sell_quote_rejects() -> None:
    snap = load_snapshot(FIXTURE_DIR / "missing_quote.json")
    verdict = evaluate_mint_safety(snap)
    assert verdict.ok is False
    assert verdict.reason == "missing_quote"


def test_contradictory_quote_mint_rejects() -> None:
    snap = load_snapshot(FIXTURE_DIR / "contradictory.json")
    verdict = evaluate_mint_safety(snap)
    assert verdict.ok is False
    assert verdict.reason == "contradictory_quote"


def test_malformed_mint_rejects() -> None:
    snap = load_snapshot(FIXTURE_DIR / "safe.json")
    broken = snapshot_from_mapping(
        {
            **{
                "mint": "not a mint",
                "pool": snap.pool,
                "bonding_curve": snap.bonding_curve,
                "mint_authority": "revoked",
                "freeze_authority": "revoked",
                "transfer_fee_bps": 0,
                "creator_pct": 1.0,
                "top10_pct": 10.0,
                "exit_liquidity_sol": 5.0,
                "observed_at_unix": 1000,
                "packet_now_unix": 1010,
                "source": "fixture.chain",
            }
        }
    )
    verdict = evaluate_mint_safety(broken)
    assert verdict.ok is False
    assert verdict.reason == "malformed_mint"


def test_missing_authorities_reject_without_defaults() -> None:
    data = {
        "mint": "Mint1111111111111111111111111111111111111",
        "pool": "Pool1111111111111111111111111111111111111",
        "bonding_curve": "Curve11111111111111111111111111111111111",
        "observed_at_unix": 1000,
        "packet_now_unix": 1010,
        "source": "fixture.chain",
    }
    verdict = evaluate_mint_safety(snapshot_from_mapping(data))
    assert verdict.ok is False
    assert verdict.reason in {"missing_mint_authority", "missing_freeze_authority"}


def test_stale_snapshot_rejects() -> None:
    snap = load_snapshot(FIXTURE_DIR / "safe.json")
    stale = snapshot_from_mapping(
        {
            "mint": snap.mint,
            "pool": snap.pool,
            "bonding_curve": snap.bonding_curve,
            "mint_authority": "revoked",
            "freeze_authority": "revoked",
            "transfer_fee_bps": 0,
            "creator_pct": 1.0,
            "top10_pct": 10.0,
            "exit_liquidity_sol": 5.0,
            "observed_at_unix": 1,
            "packet_now_unix": 10_000,
            "source": "fixture.chain",
            "quote_buy": {
                "mint": snap.mint,
                "pool": snap.pool,
                "side": "buy",
                "in_amount": 1,
                "out_amount": 1,
                "price_impact_bps": 1,
                "source": "fixture.quote",
            },
            "quote_sell": {
                "mint": snap.mint,
                "pool": snap.pool,
                "side": "sell",
                "in_amount": 1,
                "out_amount": 1,
                "price_impact_bps": 1,
                "source": "fixture.quote",
            },
        }
    )
    assert evaluate_mint_safety(stale).reason == "stale"


def test_high_creator_and_low_liquidity_reject() -> None:
    snap = load_snapshot(FIXTURE_DIR / "safe.json")
    high = snapshot_from_mapping(
        {
            "mint": snap.mint,
            "pool": snap.pool,
            "bonding_curve": snap.bonding_curve,
            "mint_authority": "revoked",
            "freeze_authority": "revoked",
            "transfer_fee_bps": 0,
            "creator_pct": 40.0,
            "top10_pct": 10.0,
            "exit_liquidity_sol": 5.0,
            "observed_at_unix": 1000,
            "packet_now_unix": 1010,
            "source": "fixture.chain",
            "quote_buy": {
                "mint": snap.mint,
                "pool": snap.pool,
                "side": "buy",
                "in_amount": 1,
                "out_amount": 1,
                "price_impact_bps": 1,
                "source": "q",
            },
            "quote_sell": {
                "mint": snap.mint,
                "pool": snap.pool,
                "side": "sell",
                "in_amount": 1,
                "out_amount": 1,
                "price_impact_bps": 1,
                "source": "q",
            },
        }
    )
    assert evaluate_mint_safety(high).reason == "creator_concentration"
    thin = snapshot_from_mapping(
        {
            "mint": snap.mint,
            "pool": snap.pool,
            "bonding_curve": snap.bonding_curve,
            "mint_authority": "revoked",
            "freeze_authority": "revoked",
            "transfer_fee_bps": 0,
            "creator_pct": 1.0,
            "top10_pct": 10.0,
            "exit_liquidity_sol": 0.01,
            "observed_at_unix": 1000,
            "packet_now_unix": 1010,
            "source": "fixture.chain",
            "quote_buy": {
                "mint": snap.mint,
                "pool": snap.pool,
                "side": "buy",
                "in_amount": 1,
                "out_amount": 1,
                "price_impact_bps": 1,
                "source": "q",
            },
            "quote_sell": {
                "mint": snap.mint,
                "pool": snap.pool,
                "side": "sell",
                "in_amount": 1,
                "out_amount": 1,
                "price_impact_bps": 1,
                "source": "q",
            },
        }
    )
    assert evaluate_mint_safety(thin).reason == "exit_liquidity"


def test_remaining_fail_closed_reasons() -> None:
    snap = load_snapshot(FIXTURE_DIR / "safe.json")
    base = {
        "mint": snap.mint,
        "pool": snap.pool,
        "bonding_curve": snap.bonding_curve,
        "mint_authority": "revoked",
        "freeze_authority": "revoked",
        "transfer_fee_bps": 0,
        "creator_pct": 1.0,
        "top10_pct": 10.0,
        "exit_liquidity_sol": 5.0,
        "observed_at_unix": 1000,
        "packet_now_unix": 1010,
        "source": "fixture.chain",
        "quote_buy": {
            "mint": snap.mint,
            "pool": snap.pool,
            "side": "buy",
            "in_amount": 1,
            "out_amount": 1,
            "price_impact_bps": 1,
            "source": "q",
        },
        "quote_sell": {
            "mint": snap.mint,
            "pool": snap.pool,
            "side": "sell",
            "in_amount": 1,
            "out_amount": 1,
            "price_impact_bps": 1,
            "source": "q",
        },
    }

    def reason(**overrides: object) -> str:
        data = dict(base)
        data.update(overrides)
        return evaluate_mint_safety(snapshot_from_mapping(data)).reason

    assert reason(pool="") == "missing_pool"
    assert reason(bonding_curve="") == "missing_bonding_curve"
    assert reason(source="") == "missing_source"
    assert reason(freeze_authority="still_on") == "freeze_authority_enabled"
    assert reason(transfer_fee_bps=250) == "transfer_fee"
    assert reason(top10_pct=90.0) == "top10_concentration"
    no_fill = dict(base["quote_sell"])
    no_fill["out_amount"] = 0
    assert reason(quote_sell=no_fill) == "quote_no_fill"
    wrong_side = dict(base["quote_buy"])
    wrong_side["side"] = "sell"
    assert reason(quote_buy=wrong_side) == "contradictory_quote"


def test_missing_optional_fields_reject() -> None:
    snap = load_snapshot(FIXTURE_DIR / "safe.json")
    base = {
        "mint": snap.mint,
        "pool": snap.pool,
        "bonding_curve": snap.bonding_curve,
        "mint_authority": "revoked",
        "freeze_authority": "revoked",
        "transfer_fee_bps": 0,
        "creator_pct": 1.0,
        "top10_pct": 10.0,
        "exit_liquidity_sol": 5.0,
        "observed_at_unix": 1000,
        "packet_now_unix": 1010,
        "source": "fixture.chain",
    }
    for key, reason in (
        ("mint_authority", "missing_mint_authority"),
        ("freeze_authority", "missing_freeze_authority"),
        ("transfer_fee_bps", "missing_transfer_fee"),
        ("creator_pct", "missing_creator_pct"),
        ("top10_pct", "missing_top10_pct"),
        ("exit_liquidity_sol", "missing_exit_liquidity"),
    ):
        data = dict(base)
        data[key] = None
        assert evaluate_mint_safety(snapshot_from_mapping(data)).reason == reason, key


def test_malformed_quotes_fail_closed() -> None:
    snap = load_snapshot(FIXTURE_DIR / "safe.json")
    base = {
        "mint": snap.mint,
        "pool": snap.pool,
        "bonding_curve": snap.bonding_curve,
        "mint_authority": "revoked",
        "freeze_authority": "revoked",
        "transfer_fee_bps": 0,
        "creator_pct": 1.0,
        "top10_pct": 10.0,
        "exit_liquidity_sol": 5.0,
        "observed_at_unix": 1000,
        "packet_now_unix": 1010,
        "source": "fixture.chain",
        "quote_buy": {
            "mint": snap.mint,
            "pool": snap.pool,
            "side": "buy",
            "in_amount": 1,
            "out_amount": 1,
            "price_impact_bps": 1,
            "source": "q",
        },
        "quote_sell": {
            "mint": snap.mint,
            "pool": snap.pool,
            "side": "sell",
            "in_amount": 1,
            "out_amount": 1,
            "price_impact_bps": 1,
            "source": "q",
        },
    }
    for key in ("quote_buy", "quote_sell"):
        data = dict(base)
        data[key] = "not-a-mapping"
        assert evaluate_mint_safety(snapshot_from_mapping(data)).reason == "missing_quote", key
    no_source = dict(base["quote_buy"])
    no_source["source"] = ""
    data = dict(base)
    data["quote_buy"] = no_source
    assert evaluate_mint_safety(snapshot_from_mapping(data)).reason == "missing_quote"
    negative = dict(base["quote_sell"])
    negative["in_amount"] = -1
    data = dict(base)
    data["quote_sell"] = negative
    assert evaluate_mint_safety(snapshot_from_mapping(data)).reason == "quote_no_fill"


def test_malformed_mint_variants_reject() -> None:
    snap = load_snapshot(FIXTURE_DIR / "safe.json")
    for mint in (
        "1" * 45,
        "Mint1111111111111111111111111111111111111  ",
        "Mint0111111111111111111111111111111111111",
    ):
        data = {
            "mint": mint,
            "pool": snap.pool,
            "bonding_curve": snap.bonding_curve,
            "mint_authority": "revoked",
            "freeze_authority": "revoked",
            "transfer_fee_bps": 0,
            "creator_pct": 1.0,
            "top10_pct": 10.0,
            "exit_liquidity_sol": 5.0,
            "observed_at_unix": 1000,
            "packet_now_unix": 1010,
            "source": "fixture.chain",
        }
        assert evaluate_mint_safety(snapshot_from_mapping(data)).reason == "malformed_mint", mint


def test_malformed_timestamp_fails_closed(tmp_path: Path) -> None:
    bad = tmp_path / "bad.json"
    bad.write_text(
        json.dumps(
            {
                "mint": "Mint1111111111111111111111111111111111111",
                "pool": "Pool1111111111111111111111111111111111111",
                "bonding_curve": "Curve11111111111111111111111111111111111",
                "mint_authority": "revoked",
                "freeze_authority": "revoked",
                "transfer_fee_bps": 0,
                "creator_pct": 1.0,
                "top10_pct": 10.0,
                "exit_liquidity_sol": 5.0,
                "observed_at_unix": "not-a-time",
                "packet_now_unix": 1010,
                "source": "fixture.chain",
            }
        ),
        encoding="utf-8",
    )
    assert evaluate_mint_safety(load_snapshot(bad)).reason == "stale"


def test_load_snapshot_rejects_non_object(tmp_path: Path) -> None:
    bad = tmp_path / "list.json"
    bad.write_text("[]", encoding="utf-8")
    with pytest.raises(ValueError):
        load_snapshot(bad)


def test_default_scores_are_ignored_not_green_lights() -> None:
    data = {
        "mint": "Mint1111111111111111111111111111111111111",
        "pool": "Pool1111111111111111111111111111111111111",
        "bonding_curve": "Curve11111111111111111111111111111111111",
        "analyst_score": 90,
        "rug_risk": 0.01,
        "liquidity_usd": 9_999_999,
        "observed_at_unix": 1000,
        "packet_now_unix": 1010,
        "source": "fixture.chain",
    }
    verdict = evaluate_mint_safety(snapshot_from_mapping(data))
    assert verdict.ok is False
    assert verdict.order_eligible is False
