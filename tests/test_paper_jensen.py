"""Tests for the Jensen Street-style paper replay module.

Run with:
    python3 -m pytest tests/test_paper_jensen.py -q
"""

from __future__ import annotations

import json

import pytest

from paper_fair_value import FairValueMatcher
from paper_jensen import (
    JENSEN_ROM_TICKS,
    JENSEN_ROM_WORDS,
    EndOfFeed,
    JensenBot,
    JensenMarket,
    LfsrFeed,
    LimitOrderBook,
    NewsEvent,
    Order,
    OrderEvent,
    demo_market,
    lfsr_market,
    result_dict,
    rom_market,
    run,
)


def _book() -> LimitOrderBook:
    return LimitOrderBook()


def _order(order_id: str, side: str, price: float, qty: float) -> Order:
    return Order(order_id, side, price, qty, source="market", ts=0)


def test_book_crosses_at_resting_price_not_limit():
    book = _book()
    book.submit(_order("ask-1", "sell", 10.5, 2.0))
    fills = book.submit(Order("buy-1", "buy", 11.0, 1.0, source="bot"))

    assert len(fills) == 1
    fill = fills[0]
    assert fill.price == pytest.approx(10.5)
    assert fill.qty == pytest.approx(1.0)
    assert fill.buy_order_id == "buy-1"
    assert fill.sell_order_id == "ask-1"
    # The ask had 2.0 and only 1.0 filled, so it remains at its resting price.
    assert book.best_ask() == pytest.approx(10.5)
    assert book.best_ask_qty() == pytest.approx(1.0)


def test_book_price_time_priority():
    book = _book()
    book.submit(_order("a1", "sell", 10.5, 1.0))
    book.submit(_order("a2", "sell", 10.25, 1.0))
    book.submit(_order("a3", "sell", 10.25, 1.0))

    fills = book.submit(Order("buy-1", "buy", 11.0, 2.5, source="bot"))

    assert [(f.price, f.qty) for f in fills] == [
        (10.25, 1.0),
        (10.25, 1.0),
        (10.5, 0.5),
    ]


def test_limit_order_rests_when_not_marketable():
    book = _book()
    book.submit(_order("ask", "sell", 10.5, 1.0))

    fills = book.submit(Order("buy-1", "buy", 10.25, 2.0, source="bot"))

    assert fills == []
    assert book.best_bid() == pytest.approx(10.25)
    assert book.best_bid_qty() == pytest.approx(2.0)
    assert book.best_ask() == pytest.approx(10.5)


def test_market_order_sweeps_and_discards_remainder():
    book = _book()
    book.submit(_order("a1", "sell", 10.5, 1.0))
    book.submit(_order("a2", "sell", 10.75, 2.0))

    fills = book.market("buy", 3.0, limit_price=11.0, ts=5, order_id="bot-1")

    assert [(f.price, f.qty) for f in fills] == [(10.5, 1.0), (10.75, 2.0)]
    assert book.best_ask() is None
    assert book.fills[-2:] == fills


def test_market_order_respects_limit_price():
    book = _book()
    book.submit(_order("a1", "sell", 10.5, 1.0))
    book.submit(_order("a2", "sell", 10.75, 2.0))

    fills = book.market("buy", 2.0, limit_price=10.6, ts=5, order_id="bot-1")

    assert len(fills) == 1
    assert fills[0].price == pytest.approx(10.5)
    assert fills[0].qty == pytest.approx(1.0)
    assert book.best_ask() == pytest.approx(10.75)


def test_market_order_sell_sweeps_bids():
    book = _book()
    book.submit(_order("b1", "buy", 9.5, 1.0))
    book.submit(_order("b2", "buy", 9.25, 2.0))

    fills = book.market("sell", 2.0, limit_price=9.0, ts=6, order_id="bot-2")

    assert [(f.price, f.qty) for f in fills] == [(9.5, 1.0), (9.25, 1.0)]
    assert book.best_bid() == pytest.approx(9.25)
    assert book.best_bid_qty() == pytest.approx(1.0)


def test_market_order_does_not_rest():
    book = _book()
    fills = book.market("buy", 1.0, limit_price=10.5, ts=0, order_id="bot-3")

    assert fills == []
    assert book.bids == {}
    assert book.asks == {}


def test_snapshot_best_level_and_qty():
    book = _book()
    book.submit(_order("b1", "buy", 9.5, 2.0))
    book.submit(_order("b2", "buy", 9.0, 3.0))
    book.submit(_order("a1", "sell", 10.5, 1.5))

    snapshot = book.snapshot(1, 10.0, feed_id="test")

    assert snapshot.tick == 1
    assert snapshot.fair == pytest.approx(10.0)
    assert snapshot.bids[0].price == pytest.approx(9.5)
    assert snapshot.bids[0].qty == pytest.approx(2.0)
    assert snapshot.asks[0].price == pytest.approx(10.5)
    assert snapshot.asks[0].qty == pytest.approx(1.5)
    assert snapshot.feed_id == "test"


def test_order_validation():
    with pytest.raises(ValueError):
        Order("x", "hold", 10.0, 1.0)
    with pytest.raises(ValueError):
        Order("x", "buy", 0.0, 1.0)
    with pytest.raises(ValueError):
        Order("x", "buy", 10.0, 0.0)
    with pytest.raises(ValueError):
        Order("x", "buy", 10.0, -1.0)


def test_bot_buys_news_bargain():
    market = JensenMarket(
        fair=10.0,
        initial_orders=(_order("ask", "sell", 10.5, 1.0),),
        events=(NewsEvent(1, 11.0),),
        feed_id="test",
    )
    bot = JensenBot(cooldown_ticks=1, latency_budget=2)

    run(market, bot, ticks=3)

    assert bot.stats.fills == 1
    assert bot.stats.buys == 1
    assert bot.stats.sells == 0
    assert bot.stats.pnl == pytest.approx(0.5)
    assert bot.stats.reactions == [0]


def test_bot_sells_bid_bargain():
    market = JensenMarket(
        fair=10.0,
        initial_orders=(_order("bid", "buy", 9.5, 1.0),),
        events=(NewsEvent(1, 9.0),),
        feed_id="test",
    )
    bot = JensenBot(cooldown_ticks=1, latency_budget=2)

    run(market, bot, ticks=3)

    assert bot.stats.fills == 1
    assert bot.stats.sells == 1
    assert bot.stats.buys == 0
    assert bot.stats.pnl == pytest.approx(0.5)
    assert bot.stats.reactions == [0]


def test_bot_no_bargain():
    market = JensenMarket(
        fair=10.0,
        initial_orders=(
            _order("bid", "buy", 9.5, 1.0),
            _order("ask", "sell", 10.5, 1.0),
        ),
        feed_id="test",
    )
    bot = JensenBot()

    run(market, bot, ticks=5)

    assert bot.stats.fills == 0
    assert bot.stats.pnl == pytest.approx(0.0)
    assert bot.stats.standdowns["NO_BARGAIN"] > 0


def test_bot_cooldown_delays_second_fill_and_counts_standdown():
    market = JensenMarket(
        fair=11.0,
        initial_orders=(_order("ask", "sell", 10.5, 2.0),),
        feed_id="test",
    )
    bot = JensenBot(cooldown_ticks=2, latency_budget=2)

    run(market, bot, ticks=3)

    assert bot.stats.fills == 2
    assert bot.stats.pnl == pytest.approx(1.0)
    assert bot.stats.reactions == [0, 2]
    assert bot.stats.standdowns["COOLDOWN"] == 1


def test_bot_respects_min_edge_bps():
    market = JensenMarket(
        fair=10.0,
        initial_orders=(_order("ask", "sell", 10.9, 2.0),),
        events=(NewsEvent(1, 11.0),),
        feed_id="test",
    )
    bot = JensenBot(matcher=FairValueMatcher(min_edge_bps=100.0))

    run(market, bot, ticks=3)

    assert bot.stats.fills == 0
    assert bot.stats.standdowns["NO_BARGAIN"] > 0


def test_bot_counts_reactions_over_latency_budget():
    market = JensenMarket(
        fair=11.0,
        initial_orders=(_order("ask", "sell", 10.5, 2.0),),
        feed_id="test",
    )
    bot = JensenBot(cooldown_ticks=2, latency_budget=1)

    run(market, bot, ticks=3)

    assert bot.stats.fills == 2
    assert bot.stats.reactions == [0, 2]
    assert bot.stats.reactions_over_budget == 1


def test_market_processes_news_and_order_events():
    market = JensenMarket(
        fair=10.0,
        events=(
            NewsEvent(2, 11.0),
            OrderEvent(3, "sell", 10.25, 1.0),
            NewsEvent(4, 9.0),
        ),
        feed_id="test",
    )

    snapshots = []
    for _ in range(5):
        snapshots.append(market.step())

    assert len(snapshots) == 5
    assert market.fair == 9.0
    assert snapshots[2].fair == pytest.approx(11.0)
    assert snapshots[3].fair == pytest.approx(11.0)
    assert snapshots[4].fair == pytest.approx(9.0)
    # The sell order at tick 3 rests at 10.25, above the fair value, so it is
    # visible but not a bargain.
    assert snapshots[3].asks[0].price == pytest.approx(10.25)


def test_result_dict_is_json_serializable_and_consistent():
    market = demo_market()
    bot = JensenBot()
    run(market, bot, ticks=12)

    result = result_dict(market, bot)
    encoded = json.dumps(result)
    decoded = json.loads(encoded)

    assert decoded["ticks"] == 12
    assert decoded["fills"] == len(decoded["trades"])
    assert decoded["pnl"] == pytest.approx(sum(t["edge"] * t["qty"] for t in decoded["trades"]))
    assert decoded["fills"] == decoded["buys"] + decoded["sells"]


def test_demo_smoke_has_fills_and_positive_paper_pnl():
    market = demo_market()
    bot = JensenBot()
    run(market, bot, ticks=12)

    assert bot.stats.fills > 0
    assert bot.stats.pnl > 0
    assert bot.stats.buys > 0
    assert bot.stats.sells > 0


def _run_rom(ticks: int = JENSEN_ROM_TICKS) -> dict:
    market = rom_market()
    bot = JensenBot(cooldown_ticks=1)
    run(market, bot, ticks=ticks)
    return result_dict(market, bot)


def test_rom_port_decodes_reference_words():
    market = rom_market()

    assert len(JENSEN_ROM_WORDS) == 12
    assert len(market.events) == JENSEN_ROM_TICKS == 13
    assert isinstance(market.events[-1], EndOfFeed)
    assert market.events[-1].tick == JENSEN_ROM_TICKS - 1

    # Word 0 = 001010: bit 4 = 0, bit 3 = 1 -> buy 2.
    first = market.events[0]
    assert isinstance(first, OrderEvent)
    assert (first.side, first.price) == ("buy", 2.0)

    # Word 2 = 001100: bit 3 = 1 -> buy 4.
    buy4 = market.events[2]
    assert isinstance(buy4, OrderEvent)
    assert (buy4.side, buy4.price) == ("buy", 4.0)

    # Word 3 = 000101: bit 3 = 0 -> sell 5.
    fourth = market.events[3]
    assert isinstance(fourth, OrderEvent)
    assert (fourth.side, fourth.price) == ("sell", 5.0)

    # Word 4 = 010110: bit 4 = 1 -> news fair 6.
    fifth = market.events[4]
    assert isinstance(fifth, NewsEvent)
    assert fifth.fair == 6.0

    # The last defined word 11 = 010111 -> news 7.
    last_news = market.events[11]
    assert isinstance(last_news, NewsEvent)
    assert last_news.fair == 7.0


def test_rom_replay_is_deterministic_and_profitable():
    first = _run_rom()
    second = _run_rom()

    assert first["feed_id"] == "jensen-rom"
    assert first["ticks"] == JENSEN_ROM_TICKS
    assert first["fair_final"] == 7.0
    assert first["fills"] == 5
    assert first["buys"] == 3
    assert first["sells"] == 2
    assert first["pnl"] == 6.0
    assert all(trade["edge"] > 0 for trade in first["trades"])
    assert first["fills"] == second["fills"]
    assert first["trades"] == second["trades"]


def test_lfsr_has_period_255():
    feed = LfsrFeed(0xA5)
    states = []
    for _ in range(256):
        states.append(feed.state)
        feed.step()

    assert len(set(states[:255])) == 255
    assert states[255] == 0xA5
    with pytest.raises(ValueError):
        LfsrFeed(0)
    with pytest.raises(ValueError):
        LfsrFeed(256)


def test_lfsr_first_event_matches_verilog_bits():
    feed = LfsrFeed(0xA5)  # 1010 0101: bit 3 = 0 -> sell, price 101
    event = feed.step()

    assert isinstance(event, OrderEvent)
    assert event.side == "sell"
    assert event.price == 5.0


def test_lfsr_ever_produces_news_and_orders():
    feed = LfsrFeed(0xA5)
    saw_order = False
    saw_news = False
    for _ in range(255):
        event = feed.step()
        if isinstance(event, OrderEvent):
            saw_order = True
            assert 0 <= event.price <= 7
        elif isinstance(event, NewsEvent):
            saw_news = True
            assert 0 <= event.fair <= 7

    assert saw_order
    assert saw_news


def test_lfsr_replay_is_deterministic_and_trades():
    first = lfsr_market(ticks=40, seed=0xA5)
    bot = JensenBot(cooldown_ticks=1)
    run(first, bot, ticks=40)
    result = result_dict(first, bot)

    second = lfsr_market(ticks=40, seed=0xA5)
    bot2 = JensenBot(cooldown_ticks=1)
    run(second, bot2, ticks=40)
    result2 = result_dict(second, bot2)

    assert result["feed_id"] == "jensen-lfsr-a5"
    assert result["fills"] > 0
    assert result["trades"] == result2["trades"]
    assert all(trade["edge"] > 0 for trade in result["trades"])


def test_end_of_feed_stops_later_events_but_keeps_book():
    market = JensenMarket(
        fair=10.0,
        events=(
            OrderEvent(1, "sell", 10.5, 1.0),
            EndOfFeed(2),
            OrderEvent(3, "buy", 9.0, 1.0),
        ),
    )

    market.step()  # tick 0
    market.step()  # tick 1: resting sell
    market.step()  # tick 2: end marker
    assert market.feed_done

    market.step()  # tick 3: tick-3 order must not arrive
    assert market.book.best_bid() is None
    assert market.book.best_ask() == pytest.approx(10.5)
