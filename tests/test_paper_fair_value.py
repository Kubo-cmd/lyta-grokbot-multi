"""Tests for the Jensen Street-style fair-value paper matcher.

Run from the repo root with:

    python3 -m pytest tests/test_paper_fair_value.py -q
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from paper_fair_value import (  # noqa: E402
    INVALID_FAIR,
    MATCHER_BUSY,
    NO_FAIR,
    OFFER_CHANGED,
    OFFER_GONE,
    STALE_FAIR,
    FairValueMatcher,
    MissingQuoteError,
    Offer,
    Snapshot,
    demo_ticks,
    load_replay,
    quote_from_pair,
    run_replay,
    snapshot_from_quote,
)


def make_snapshot(
    tick: int,
    *,
    fair: float = 100.0,
    asks=(),
    bids=(),
    stale: bool = False,
) -> Snapshot:
    """Build a snapshot with one offer per side by default."""

    return Snapshot(
        tick=tick,
        fair=fair,
        bids=tuple(bids) if not isinstance(bids, tuple) else bids,
        asks=tuple(asks) if not isinstance(asks, tuple) else asks,
        stale=stale,
    )


def test_demo_is_deterministic():
    first = run_replay(demo_ticks(), FairValueMatcher(busy_ticks=5))
    second = run_replay(demo_ticks(), FairValueMatcher(busy_ticks=5))
    assert first.to_dict() == second.to_dict()


def test_demo_fills_and_standdowns():
    result = run_replay(demo_ticks(), FairValueMatcher(busy_ticks=2))

    assert result.trades == 4
    assert result.edge_captured == pytest.approx(2.7)
    assert result.final_state == "IDLE"
    assert result.standdowns["SINGLE_FLIGHT"] == 4
    assert result.standdowns["SINGLE_FLIGHT_SETTLED"] == 4
    assert result.standdowns[NO_FAIR] == 1
    assert result.standdowns[STALE_FAIR] == 1
    assert {fill.offer_id for fill in result.fills} == {"a0", "b3", "a6", "a12"}


def test_buy_and_sell_fills_are_logged_with_the_right_edge():
    result = run_replay(demo_ticks(), FairValueMatcher(busy_ticks=2))

    buy_fill = next(fill for fill in result.fills if fill.side == "buy")
    sell_fill = next(fill for fill in result.fills if fill.side == "sell")

    assert buy_fill.price == 100.5
    assert buy_fill.fair == 102.0
    assert buy_fill.edge == pytest.approx(1.5)
    assert buy_fill.fair_value_pnl == pytest.approx(1.5)

    assert sell_fill.price == 100.5
    assert sell_fill.fair == 100.0
    assert sell_fill.edge == pytest.approx(0.5)
    assert sell_fill.fair_value_pnl == pytest.approx(0.5)


def test_quote_from_pair_without_order_book_is_strict():
    with pytest.raises(MissingQuoteError) as excinfo:
        quote_from_pair({"lastPrice": 100.0})

    message = str(excinfo.value)
    assert "bid, ask, and fair" in message
    assert "no order book or fair value" in message


def test_quote_from_pair_and_snapshot_preserves_prices():
    quote = quote_from_pair({"bid": 99.0, "ask": 100.5, "fair": 100.0, "feed_id": "test"})
    snap = snapshot_from_quote(quote, tick=7)

    assert snap.fair == 100.0
    assert snap.bids[0].price == 99.0
    assert snap.asks[0].price == 100.5
    assert snap.feed_id == "test"


@pytest.mark.parametrize(
    "pair",
    [
        {"bid": 100.0, "ask": 99.0, "fair": 100.0},
        {"bid": 0.0, "ask": 100.0, "fair": 100.0},
        {"bid": 100.0, "ask": 100.0, "fair": 0.0},
        {"bid": 100.0, "ask": 100.0, "fair": float("nan")},
    ],
)
def test_quote_validation_rejects_bad_prices(pair):
    with pytest.raises(ValueError):
        quote_from_pair(pair)


def test_choose_picks_highest_edge_bps():
    snap = Snapshot(
        tick=0,
        fair=100.0,
        bids=(Offer(99.0, 1.0, "bid"), Offer(99.8, 1.0, "bid2")),
        asks=(Offer(99.5, 1.0, "ask"), Offer(101.0, 1.0, "ask2")),
    )
    bargain = FairValueMatcher().choose(snap)

    # The best bid is below fair, so only ask 99.5 is a bargain, at 50 bps.
    assert bargain is not None
    assert bargain.side == "buy"
    assert bargain.offer.offer_id == "ask"
    assert bargain.edge_bps == pytest.approx(50.0)


def test_choose_prefers_sell_when_its_edge_is_bigger():
    snap = Snapshot(
        tick=0,
        fair=100.0,
        bids=(Offer(101.0, 1.0, "bid"),),
        asks=(Offer(99.5, 1.0, "ask"),),
    )
    bargain = FairValueMatcher().choose(snap)

    assert bargain is not None
    assert bargain.side == "sell"
    assert bargain.offer.offer_id == "bid"


def test_no_bargain_when_book_on_one_side():
    snap = Snapshot(tick=0, fair=100.0, asks=(Offer(100.0, 1.0, "at-fair"),))
    assert FairValueMatcher().choose(snap) is None

    snap = Snapshot(tick=0, fair=100.0, bids=(Offer(100.0, 1.0, "at-fair"),))
    assert FairValueMatcher().choose(snap) is None


def test_tie_break_prefers_buy():
    snap = Snapshot(
        tick=0,
        fair=100.0,
        bids=(Offer(100.5, 1.0, "bid"),),
        asks=(Offer(99.5, 1.0, "ask"),),
    )
    bargain = FairValueMatcher().choose(snap)

    assert bargain is not None
    assert bargain.side == "buy"


def test_min_edge_bps_filters_thin_edges():
    snap = Snapshot(tick=0, fair=100.0, asks=(Offer(99.5, 1.0, "ask"),))
    matcher = FairValueMatcher(min_edge_bps=100)

    assert matcher.choose(snap) is None

    matcher = FairValueMatcher(min_edge_bps=40)
    bargain = matcher.choose(snap)
    assert bargain is not None
    assert bargain.edge_bps == pytest.approx(50.0)


def test_single_flight_waits_before_reentry():
    ticks = [
        Snapshot(0, 100.0, asks=(Offer(99.0, 1.0, "a0"),), bids=(Offer(100.0, 1.0, "b0"),)),
        Snapshot(1, 100.0, asks=(Offer(99.0, 1.0, "a1"),), bids=(Offer(100.0, 1.0, "b1"),)),
        Snapshot(2, 100.0, asks=(Offer(99.0, 1.0, "a2"),), bids=(Offer(100.0, 1.0, "b2"),)),
        Snapshot(3, 100.0, asks=(Offer(99.0, 1.0, "a3"),), bids=(Offer(100.0, 1.0, "b3"),)),
        Snapshot(4, 100.0, asks=(Offer(99.0, 1.0, "a4"),), bids=(Offer(100.0, 1.0, "b4"),)),
        Snapshot(5, 100.0, asks=(Offer(99.0, 1.0, "a5"),), bids=(Offer(100.0, 1.0, "b5"),)),
    ]
    result = run_replay(ticks, FairValueMatcher(busy_ticks=2))

    assert result.trades == 2
    assert [fill.tick for fill in result.fills] == [0, 3]


def test_single_flight_cooldown_is_respected():
    ticks = [
        Snapshot(
            tick, 100.0, asks=(Offer(99.0, 1.0, f"a{tick}"),), bids=(Offer(100.0, 1.0, f"b{tick}"),)
        )
        for tick in range(10)
    ]
    result = run_replay(ticks, FairValueMatcher(busy_ticks=2))

    fill_ticks = [fill.tick for fill in result.fills]
    assert result.trades == 4
    # With busy_ticks=2, fills occur at 0, 3, 6, 9.
    assert fill_ticks == [0, 3, 6, 9]


def test_external_busy_initial_state():
    ticks = [
        Snapshot(
            tick, 100.0, asks=(Offer(99.0, 1.0, f"a{tick}"),), bids=(Offer(100.0, 1.0, f"b{tick}"),)
        )
        for tick in range(10)
    ]
    result = run_replay(ticks, FairValueMatcher(external_busy_ticks=3, busy_ticks=2))

    assert result.fills[0].tick == 2
    assert result.fills[1].tick == 5
    assert result.fills[2].tick == 8
    assert result.standdowns[MATCHER_BUSY] > 0


def test_offer_gone():
    matcher = FairValueMatcher()
    snap = Snapshot(0, 100.0, asks=(Offer(99.0, 1.0, "a0"),), bids=())
    bargain = matcher.choose(snap)
    assert bargain is not None

    result = matcher.submit(Snapshot(0, 100.0, asks=()), bargain)
    assert result.fill is None
    assert result.reason == OFFER_GONE


def test_offer_changed():
    matcher = FairValueMatcher()
    snap = Snapshot(0, 100.0, asks=(Offer(99.0, 1.0, "a0"),), bids=())
    bargain = matcher.choose(snap)
    assert bargain is not None

    changed = Snapshot(0, 100.0, asks=(Offer(98.0, 1.0, "a0"),), bids=())
    result = matcher.submit(changed, bargain)
    assert result.fill is None
    assert result.reason == OFFER_CHANGED


def test_partial_fill_respects_order_qty():
    matcher = FairValueMatcher(order_qty=0.5)
    snap = Snapshot(0, 100.0, asks=(Offer(99.0, 1.0, "a0"),), bids=())
    result = matcher.submit(snap, matcher.choose(snap))

    assert result.fill is not None
    assert result.fill.qty == pytest.approx(0.5)
    assert result.fill.fair_value_pnl == pytest.approx(0.5 * 1.0)


def test_zero_order_qty_rejected():
    with pytest.raises(ValueError):
        FairValueMatcher(order_qty=0)


def test_negative_tick_and_infinite_fair_rejected():
    with pytest.raises(ValueError):
        Snapshot(-1, 100.0)
    with pytest.raises(ValueError):
        Snapshot(0, float("inf"))


def test_replay_json_shape():
    ticks = [
        Snapshot(0, 100.0, asks=(Offer(99.0, 1.0, "a0"),), bids=(Offer(100.0, 1.0, "b0"),)),
        Snapshot(1, 100.0, asks=(Offer(99.0, 1.0, "a1"),), bids=(Offer(100.0, 1.0, "b1"),)),
    ]
    result = run_replay(ticks, FairValueMatcher(busy_ticks=1))
    data = result.to_dict()

    assert data["ticks"] == 2
    assert data["fills"][0]["side"] == "buy"
    assert data["fills"][0]["offer_id"] == "a0"
    assert data["final_state"] in {"DONE", "IDLE"}
    assert set(data) >= {"ticks", "fills", "decisions", "standdowns", "edge_captured"}


def test_load_replay_object_and_array_shapes(tmp_path: Path):
    obj = {
        "busy_ticks": 2,
        "min_edge_bps": 10,
        "ticks": [
            {
                "tick": 0,
                "fair": 100.0,
                "bids": [{"price": 100.0}],
                "asks": [{"price": 99.0, "offer_id": "a0"}],
            },
            {
                "tick": 1,
                "fair": 100.0,
                "bids": [{"price": 100.0}],
                "asks": [{"price": 99.0, "offer_id": "a1"}],
            },
        ],
    }
    obj_path = tmp_path / "replay.json"
    obj_path.write_text(json.dumps(obj), encoding="utf-8")

    ticks, matcher = load_replay(obj_path)
    assert matcher.busy_ticks == 2
    assert matcher.min_edge_bps == 10
    assert len(ticks) == 2

    array_path = tmp_path / "array.json"
    array_path.write_text(
        json.dumps([{"tick": 0, "fair": 100.0, "asks": [{"price": 99.0}]}]), encoding="utf-8"
    )
    ticks, matcher = load_replay(array_path)
    assert len(ticks) == 1
    assert matcher.busy_ticks == 0


def test_load_replay_rejects_missing_ticks(tmp_path: Path):
    path = tmp_path / "bad.json"
    path.write_text(json.dumps({"ticks": {}}), encoding="utf-8")
    with pytest.raises(ValueError):
        load_replay(path)


def test_no_fair_and_invalid_fair_are_standdowns_not_fills():
    ticks = [
        Snapshot(0, None),
        Snapshot(1, 0.0),
        Snapshot(2, -5.0),
    ]
    result = run_replay(ticks, FairValueMatcher())

    assert result.trades == 0
    assert result.standdowns[NO_FAIR] == 1
    assert result.standdowns[INVALID_FAIR] == 2
    assert [decision.reason for decision in result.decisions] == [
        NO_FAIR,
        INVALID_FAIR,
        INVALID_FAIR,
    ]


def test_stale_fair_is_checked_before_bargain():
    snap = make_snapshot(0, fair=100.0, asks=(Offer(99.0, 1.0, "a0"),), stale=True)
    result = run_replay([snap], FairValueMatcher())

    assert result.trades == 0
    assert result.standdowns[STALE_FAIR] == 1
    assert result.decisions[0].reason == STALE_FAIR
