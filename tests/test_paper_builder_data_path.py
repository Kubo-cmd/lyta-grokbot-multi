"""Regression for the RealMarketBuilder data path (P0 0xgenai/Hrundel75 note).

Observed holder/owner/wallet fields must reach the consensus gate and the
paper Market unchanged; missing fields are omitted, never silently defaulted
and never labeled as proxies. The holder/owner-aware gate stands down on an
explicit data gap instead of scoring a fabricated distribution.
"""

import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from paper_desk_simulator import paper_observer_enter  # noqa: E402
from paper_trade_exec import RealMarketBuilder  # noqa: E402


def _pair(**overrides):
    pair = {
        "price_usd": 0.001,
        "vol24_usd": 250_000,
        "liquidity_usd": 100_000,
        "fee": 0.003,
    }
    pair.update(overrides)
    return pair


def _assert_no_proxy(augmented, *fields):
    proxy = augmented.get("proxy_used") or []
    for field in fields:
        assert field not in proxy, (field, proxy)


def test_from_pair_preserves_observed_holder_and_wallet_fields():
    augmented, market = RealMarketBuilder.from_pair(
        _pair(
            holders=12,
            holder_count=12,
            top10_concentration=95.0,
            dev_holdings=45.0,
            unique_wallets=9,
            age_minutes=120,
            holder_addresses=["h1", "h2"],
            buyer_wallets=["b1", "b2", "b3"],
        )
    )

    assert augmented["holders"] == 12
    assert augmented["holder_count"] == 12
    assert augmented["top10_concentration"] == 95.0
    assert augmented["dev_holdings"] == 45.0
    assert augmented["unique_wallets"] == 9
    assert augmented["age_minutes"] == 120.0
    assert augmented["holder_addresses"] == ["h1", "h2"]
    assert augmented["buyer_wallets"] == ["b1", "b2", "b3"]

    assert market.holders == 12
    assert market.top10_concentration == 95.0
    assert market.dev_holdings == 45.0
    assert market.unique_wallets == 9
    assert market.holder_addresses == ["h1", "h2"]
    assert market.buyer_wallets == ["b1", "b2", "b3"]

    _assert_no_proxy(
        augmented,
        "holders",
        "holder_count",
        "top10_concentration",
        "dev_holdings",
        "unique_wallets",
        "age_minutes",
        "holder_addresses",
        "buyer_wallets",
    )


def test_from_pair_derives_holders_from_addresses_and_unique_from_buyers():
    augmented, market = RealMarketBuilder.from_pair(
        _pair(
            holder_addresses=["a1", "a2", "a3"],
            buyer_wallets=["b1", "b1", "b2"],
        )
    )

    # Holder count is the observed address count; unique buyers is the count of
    # the observed buyer list. Both are derived from real data, not guesses.
    assert augmented["holders"] == 3
    assert augmented["holder_count"] == 3
    assert augmented["unique_wallets"] == 2
    assert augmented["holder_addresses"] == ["a1", "a2", "a3"]
    assert augmented["buyer_wallets"] == ["b1", "b1", "b2"]
    assert market.holders == 3
    assert market.unique_wallets == 2

    _assert_no_proxy(
        augmented,
        "holders",
        "holder_count",
        "unique_wallets",
        "holder_addresses",
        "buyer_wallets",
    )
    # Absent top10/dev/age must stay absent, not be labeled as proxies.
    assert "top10_concentration" not in augmented
    assert "dev_holdings" not in augmented
    assert "age_minutes" not in augmented
    assert augmented["proxy_used"] == []
    assert market.top10_concentration is None
    assert market.dev_holdings is None


def test_from_pair_preserves_observed_unique_over_derived_buyer_count():
    augmented, _ = RealMarketBuilder.from_pair(
        _pair(
            holders=50,
            buyer_wallets=["b1", "b2", "b3", "b4"],
            unique_wallets=17,
        )
    )

    # If both are observed, the reported unique count wins over a re-derivation.
    assert augmented["unique_wallets"] == 17
    assert "unique_wallets" not in augmented["proxy_used"]


def test_from_pair_accepts_holder_count_alias_without_holders_key():
    augmented, market = RealMarketBuilder.from_pair(_pair(holder_count=77))

    assert augmented["holders"] == 77
    assert augmented["holder_count"] == 77
    assert market.holders == 77
    _assert_no_proxy(augmented, "holders", "holder_count")


def test_from_pair_preserves_empty_holder_and_buyer_lists_without_defaults():
    augmented, market = RealMarketBuilder.from_pair(
        _pair(
            holder_addresses=[],
            buyer_wallets=[],
        )
    )

    # Explicit empty lists are a data gap, not a fabricated default.
    assert augmented["holders"] == 0
    assert augmented["holder_count"] == 0
    assert augmented["unique_wallets"] == 0
    assert augmented["holder_addresses"] == []
    assert augmented["buyer_wallets"] == []
    assert market.holders == 0
    assert market.unique_wallets == 0

    _assert_no_proxy(
        augmented,
        "holders",
        "holder_count",
        "unique_wallets",
        "holder_addresses",
        "buyer_wallets",
    )
    assert "top10_concentration" not in augmented
    assert "dev_holdings" not in augmented
    assert "age_minutes" not in augmented
    assert market.top10_concentration is None
    assert market.dev_holdings is None


def test_from_pair_omits_absent_holder_fields_without_synthesizing():
    pair = _pair()
    pair.pop("fee", None)  # no fee key at all, not an explicit None
    augmented, market = RealMarketBuilder.from_pair(pair)

    # No holder/wallet data is fabricated: the keys are absent, the Market
    # fields are None, and nothing is labeled as a proxy.
    for field in (
        "holders",
        "holder_count",
        "top10_concentration",
        "dev_holdings",
        "age_minutes",
        "unique_wallets",
        "holder_addresses",
        "buyer_wallets",
    ):
        assert field not in augmented, (field, augmented)

    # A missing fee is also omitted rather than defaulted; the Holder bot
    # must stand down on this explicit data gap.
    assert "fee" not in augmented
    for field in (
        "holders",
        "holder_count",
        "top10_concentration",
        "dev_holdings",
        "age_minutes",
        "unique_wallets",
        "holder_addresses",
        "buyer_wallets",
    ):
        assert field not in augmented, (field, augmented)

    assert augmented["proxy_used"] == []
    assert market.unique_wallets is None
    assert market.holders is None
    assert market.top10_concentration is None
    assert market.dev_holdings is None
    assert market.holder_addresses is None
    assert market.buyer_wallets is None


def test_complete_holder_data_allows_entry():
    _, market = RealMarketBuilder.from_pair(
        _pair(
            holders=180,
            holder_count=180,
            top10_concentration=18.0,
            dev_holdings=6.0,
            unique_wallets=180,
            buyer_wallets=[f"0x{i:040x}" for i in range(180)],
            holder_addresses=[f"0x{i:040x}" for i in range(180)],
        )
    )

    # Control for the stand-down tests: the same shape with observed data must
    # be eligible, so a None below is caused by the missing fields, not by the
    # entry window or another gate.
    assert paper_observer_enter(market) is not None


def test_from_pair_missing_holder_data_stands_down_in_observer():
    _, market = RealMarketBuilder.from_pair(_pair())

    # A missing distribution must be an explicit stand-down, not a zero-filled
    # pass or a fabricated gate score.
    assert market.holders is None
    assert market.unique_wallets is None
    assert paper_observer_enter(market) is None


def test_observer_stands_down_when_only_holder_count_is_missing():
    # A partial fixture: holder count is present, but concentration is not.
    # The gate must stand down on the missing distribution, not score it.
    pair = _pair()
    pair["holders"] = 120
    pair["holder_count"] = 120
    pair["unique_wallets"] = 120
    pair.pop("top10_concentration", None)
    pair.pop("dev_holdings", None)
    pair.pop("holder_addresses", None)
    pair.pop("buyer_wallets", None)

    augmented, market = RealMarketBuilder.from_pair(pair)

    assert augmented["holders"] == 120
    assert augmented["holder_count"] == 120
    assert augmented["unique_wallets"] == 120
    assert "top10_concentration" not in augmented
    assert "dev_holdings" not in augmented
    assert "holder_addresses" not in augmented
    assert "buyer_wallets" not in augmented
    assert market.holders == 120
    assert market.top10_concentration is None
    assert market.dev_holdings is None
    assert paper_observer_enter(market) is None


def test_from_pair_drops_unparseable_fee_instead_of_defaulting():
    pair = _pair(fee="0.003not-a-number")
    augmented, market = RealMarketBuilder.from_pair(pair)

    assert "fee" not in augmented
    assert paper_observer_enter(market) is None


def test_from_pair_omits_non_numeric_holder_data_without_crashing():
    pair = _pair()
    pair["holders"] = "250"
    pair["holder_count"] = "250"
    pair["top10_concentration"] = "18.0"
    pair["dev_holdings"] = "6.0"
    pair["age_minutes"] = "60"
    pair["unique_wallets"] = "180"
    pair["buyer_wallets"] = "0xnot-a-list"
    pair["holder_addresses"] = "0xnot-a-list"

    augmented, market = RealMarketBuilder.from_pair(pair)

    for key in (
        "holders",
        "holder_count",
        "top10_concentration",
        "dev_holdings",
        "age_minutes",
        "unique_wallets",
        "buyer_wallets",
        "holder_addresses",
    ):
        assert key not in augmented, key
    assert market.holders is None
    assert market.unique_wallets is None
    assert market.top10_concentration is None
    assert market.dev_holdings is None
    assert market.holder_addresses is None
    assert market.buyer_wallets is None
    assert paper_observer_enter(market) is None
