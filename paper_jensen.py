"""
Jensen Street-style limit order book + news fair value + fair-value bot.

This is the integration of the `e-yang6/jensen-street` reference design into the
LYTA grok bot repo: a small deterministic exchange (limit order book with
price-time priority, market orders, partial fills), a news-driven fair value,
and the repo's existing `FairValueMatcher` as the bot's bargain logic.

The model is deliberately paper-only: there is no wallet, no signing, no network,
and no live order path. It consumes and produces plain Python objects so the
same replay can be asserted in tests.

Key mappings from the reference:
- jensen's order book  -> `LimitOrderBook` (16 counters conceptually; here a
  price -> FIFO order list per side, with best bid/ask by priority queue scan).
- jensen's matching FSM -> `LimitOrderBook.submit` / `LimitOrderBook.market`.
  A marketable order sweeps the opposite book price-time priority; a limit
  order crosses at the resting price and rests any remainder.
- jensen's news fair value -> `NewsEvent` + `JensenMarket.fair`.
- jensen's HEX3 reaction counter -> `JensenBot.stats.reactions` and
  `reactions_over_budget` (ticks from the first tick a bargain is visible to
  the tick the bot submits).
- jensen's bot > manual > market priority -> the bot's market order is the
  aggressor; it sweeps the book before any new resting market order is added.

Run the built-in demo:
    python3 paper_jensen.py --ticks 12 --verbose

Run the tests:
    python3 -m pytest tests/test_paper_jensen.py -q
"""

from __future__ import annotations

import argparse
import json
import math
from collections import Counter
from dataclasses import dataclass, field
from typing import Iterable, Optional, Sequence, Union

from paper_fair_value import Bargain, FairValueMatcher, Offer, Side, Snapshot


# ---------------------------------------------------------------------------
# Orders and fills
# ---------------------------------------------------------------------------


@dataclass
class Order:
    """A limit order resting in the book, or an incoming order being matched."""

    order_id: str
    side: Side
    price: float
    qty: float
    source: str = "market"
    ts: int = 0
    filled: float = 0.0

    def __post_init__(self) -> None:
        if self.side not in ("buy", "sell"):
            raise ValueError("side must be 'buy' or 'sell'")
        if not math.isfinite(self.price) or self.price <= 0:
            raise ValueError("price must be finite and > 0")
        if not math.isfinite(self.qty) or self.qty <= 0:
            raise ValueError("qty must be finite and > 0")
        if not math.isfinite(self.filled) or self.filled < 0:
            raise ValueError("filled must be finite and >= 0")
        if self.filled > self.qty + 1e-12:
            raise ValueError("filled cannot exceed qty")

    @property
    def remaining(self) -> float:
        return max(0.0, self.qty - self.filled)


@dataclass(frozen=True)
class BookFill:
    """One executable fill between two orders."""

    ts: int
    price: float
    qty: float
    buy_order_id: Optional[str]
    sell_order_id: Optional[str]
    aggressor: str


# ---------------------------------------------------------------------------
# Limit order book
# ---------------------------------------------------------------------------


class LimitOrderBook:
    """A tiny price-time-priority limit order book.

    Each side maps a price to a FIFO list of orders. The best bid is the max
    non-empty bid price and the best ask is the min non-empty ask price. A
    marketable order sweeps the opposite book from the best price inward and
    matches at the resting price (never at its own limit).
    """

    def __init__(self) -> None:
        self.bids: dict[float, list[Order]] = {}
        self.asks: dict[float, list[Order]] = {}
        self.fills: list[BookFill] = []
        self._seq = 0

    # -- queries -----------------------------------------------------------

    def best_bid(self) -> Optional[float]:
        return max(self.bids) if self.bids else None

    def best_ask(self) -> Optional[float]:
        return min(self.asks) if self.asks else None

    def best_bid_qty(self) -> float:
        price = self.best_bid()
        if price is None:
            return 0.0
        return sum(order.remaining for order in self.bids[price])

    def best_ask_qty(self) -> float:
        price = self.best_ask()
        if price is None:
            return 0.0
        return sum(order.remaining for order in self.asks[price])

    def depth(self, side: Side, price: float) -> float:
        levels = self.bids if side == "buy" else self.asks
        return sum(order.remaining for order in levels.get(price, ()))

    # -- mutations ---------------------------------------------------------

    def _remove(self, order: Order) -> None:
        levels = self.bids if order.side == "buy" else self.asks
        level = levels.get(order.price)
        if level is None:
            return
        try:
            level.remove(order)
        except ValueError:
            return
        if not level:
            del levels[order.price]

    def _append(self, order: Order) -> None:
        levels = self.bids if order.side == "buy" else self.asks
        levels.setdefault(order.price, []).append(order)

    def submit(self, order: Order) -> list[BookFill]:
        """Cross a limit order at the best opposite prices; rest any remainder.

        The incoming order executes at the resting price, never at its own
        limit. If it is not marketable, the whole order rests.
        """
        if order.side not in ("buy", "sell"):
            raise ValueError("side must be 'buy' or 'sell'")

        fills: list[BookFill] = []
        if order.side == "buy":
            while order.remaining > 1e-12 and self.asks:
                best = self.best_ask()
                if best is None or best > order.price + 1e-12:
                    break
                level = self.asks[best]
                assert level
                resting = level[0]
                qty = min(order.remaining, resting.remaining)
                if qty <= 1e-12:
                    # Defensive: an order with zero remaining should not be in
                    # a level, but skip it if bookkeeping drifts.
                    self._remove(resting)
                    continue
                order.filled += qty
                resting.filled += qty
                fills.append(
                    BookFill(
                        ts=order.ts,
                        price=best,
                        qty=qty,
                        buy_order_id=order.order_id,
                        sell_order_id=resting.order_id,
                        aggressor=order.source,
                    )
                )
                if resting.remaining <= 1e-12:
                    self._remove(resting)
        else:
            while order.remaining > 1e-12 and self.bids:
                best = self.best_bid()
                if best is None or best < order.price - 1e-12:
                    break
                level = self.bids[best]
                assert level
                resting = level[0]
                qty = min(order.remaining, resting.remaining)
                if qty <= 1e-12:
                    self._remove(resting)
                    continue
                order.filled += qty
                resting.filled += qty
                fills.append(
                    BookFill(
                        ts=order.ts,
                        price=best,
                        qty=qty,
                        buy_order_id=resting.order_id,
                        sell_order_id=order.order_id,
                        aggressor=order.source,
                    )
                )
                if resting.remaining <= 1e-12:
                    self._remove(resting)

        remaining = order.remaining
        if remaining > 1e-12:
            # The order rests at its limit, behind any orders already at that
            # price (price-time priority).
            self._append(order)

        self.fills.extend(fills)
        return fills

    def market(
        self,
        side: Side,
        qty: float,
        *,
        limit_price: float,
        ts: int,
        order_id: str,
        source: str = "bot",
    ) -> list[BookFill]:
        """Sweep the opposite book up to ``limit_price``; discard any remainder.

        This is the execution primitive for the bot's marketable orders. It
        never rests, so a market order cannot accidentally become passive
        liquidity. The limit price keeps the bot from trading beyond fair.
        """
        if side not in ("buy", "sell"):
            raise ValueError("side must be 'buy' or 'sell'")
        if not math.isfinite(qty) or qty <= 0:
            raise ValueError("qty must be finite and > 0")
        if not math.isfinite(limit_price) or limit_price <= 0:
            raise ValueError("limit_price must be finite and > 0")
        if not order_id:
            raise ValueError("order_id is required")

        fills: list[BookFill] = []
        remaining = qty
        if side == "buy":
            for best in sorted(price for price in self.asks if price <= limit_price + 1e-12):
                level = self.asks[best]
                while remaining > 1e-12 and level:
                    resting = level[0]
                    take = min(remaining, resting.remaining)
                    if take <= 1e-12:
                        self._remove(resting)
                        continue
                    remaining -= take
                    resting.filled += take
                    fills.append(
                        BookFill(
                            ts=ts,
                            price=best,
                            qty=take,
                            buy_order_id=order_id,
                            sell_order_id=resting.order_id,
                            aggressor=source,
                        )
                    )
                    if resting.remaining <= 1e-12:
                        self._remove(resting)
                if remaining <= 1e-12:
                    break
        else:
            for best in sorted(
                (price for price in self.bids if price >= limit_price - 1e-12),
                reverse=True,
            ):
                level = self.bids[best]
                while remaining > 1e-12 and level:
                    resting = level[0]
                    take = min(remaining, resting.remaining)
                    if take <= 1e-12:
                        self._remove(resting)
                        continue
                    remaining -= take
                    resting.filled += take
                    fills.append(
                        BookFill(
                            ts=ts,
                            price=best,
                            qty=take,
                            buy_order_id=resting.order_id,
                            sell_order_id=order_id,
                            aggressor=source,
                        )
                    )
                    if resting.remaining <= 1e-12:
                        self._remove(resting)
                if remaining <= 1e-12:
                    break

        self.fills.extend(fills)
        return fills

    def snapshot(
        self,
        tick: int,
        fair: Optional[float],
        *,
        feed_id: str = "jensen",
        ts: Optional[float] = None,
    ) -> Snapshot:
        """Build the best-offer ``Snapshot`` the fair-value matcher consumes."""
        bids: tuple[Offer, ...] = ()
        asks: tuple[Offer, ...] = ()
        bid_price = self.best_bid()
        if bid_price is not None:
            bids = (
                Offer(
                    price=bid_price,
                    qty=self.best_bid_qty(),
                    offer_id=f"bid:{bid_price:g}",
                ),
            )
        ask_price = self.best_ask()
        if ask_price is not None:
            asks = (
                Offer(
                    price=ask_price,
                    qty=self.best_ask_qty(),
                    offer_id=f"ask:{ask_price:g}",
                ),
            )
        return Snapshot(
            tick=tick,
            fair=fair,
            bids=bids,
            asks=asks,
            feed_id=feed_id,
            ts=ts,
        )


# ---------------------------------------------------------------------------
# Market events
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class NewsEvent:
    """A news event that moves the fair value, like jensen's fair-price register."""

    tick: int
    fair: float


@dataclass(frozen=True)
class OrderEvent:
    """A resting market order arriving from the market/manual source."""

    tick: int
    side: Side
    price: float
    qty: float
    source: str = "market"


@dataclass(frozen=True)
class EndOfFeed:
    """The reference ROM's bit-5 end marker: stop feeding, keep the book."""

    tick: int = 0


Event = Union[NewsEvent, OrderEvent, EndOfFeed]


class JensenMarket:
    """A deterministic news/order feed over a :class:`LimitOrderBook`."""

    def __init__(
        self,
        *,
        fair: float,
        events: Sequence[Event] = (),
        initial_orders: Sequence[Order] = (),
        tick: int = 0,
        feed_id: str = "jensen",
    ) -> None:
        if not math.isfinite(fair) or fair <= 0:
            raise ValueError("fair must be finite and > 0")
        self.fair = float(fair)
        self.book = LimitOrderBook()
        self.feed_id = feed_id
        self.tick = int(tick)
        self.history: list[Snapshot] = []

        # News is processed before resting orders at the same tick, so the
        # bot sees the new fair value after the book update, matching the
        # reference's news-then-match flow.
        self.events: list[Event] = sorted(
            events,
            key=lambda event: (
                event.tick,
                0 if isinstance(event, NewsEvent) else (1 if isinstance(event, OrderEvent) else 2),
            ),
        )
        self._event_index = 0
        self.feed_done = False

        for order in initial_orders:
            self.book.submit(order)

    def step(self) -> Snapshot:
        """Advance one tick, process due events, and record the new snapshot."""

        while (
            not self.feed_done
            and self._event_index < len(self.events)
            and self.events[self._event_index].tick <= self.tick
        ):
            event = self.events[self._event_index]
            if isinstance(event, EndOfFeed):
                self.feed_done = True
                self._event_index += 1
                break
            if isinstance(event, NewsEvent):
                self.fair = float(event.fair)
            elif isinstance(event, OrderEvent):
                order = Order(
                    order_id=f"mkt-{self.tick}-{self._event_index:04d}",
                    side=event.side,
                    price=event.price,
                    qty=event.qty,
                    source=event.source,
                    ts=event.tick,
                )
                self.book.submit(order)
            else:  # pragma: no cover - the union makes this unreachable
                raise TypeError(f"unsupported event: {event!r}")
            self._event_index += 1

        snapshot = self.book.snapshot(
            self.tick,
            self.fair,
            feed_id=self.feed_id,
            ts=float(self.tick),
        )
        self.history.append(snapshot)
        self.tick += 1
        return snapshot


# ---------------------------------------------------------------------------
# Bot
# ---------------------------------------------------------------------------


@dataclass
class BotStats:
    fills: int = 0
    buys: int = 0
    sells: int = 0
    qty: float = 0.0
    pnl: float = 0.0
    edge_bps_weighted: float = 0.0
    reactions: list[int] = field(default_factory=list)
    reactions_over_budget: int = 0
    decisions: int = 0
    standdowns: Counter[str] = field(default_factory=Counter)

    @property
    def avg_edge(self) -> float:
        return self.pnl / self.qty if self.qty else 0.0

    @property
    def edge_bps(self) -> float:
        return self.edge_bps_weighted / self.qty if self.qty else 0.0

    @property
    def mean_reaction(self) -> float:
        return sum(self.reactions) / len(self.reactions) if self.reactions else 0.0

    @property
    def max_reaction(self) -> Optional[int]:
        return max(self.reactions) if self.reactions else None


class JensenBot:
    """Fair-value bot that submits marketable orders to a :class:`JensenMarket`."""

    def __init__(
        self,
        *,
        matcher: Optional[FairValueMatcher] = None,
        cooldown_ticks: int = 1,
        latency_budget: int = 2,
        feed_id: str = "jensen",
    ) -> None:
        if cooldown_ticks < 0:
            raise ValueError("cooldown_ticks must be >= 0")
        if latency_budget < 0:
            raise ValueError("latency_budget must be >= 0")
        self.matcher = matcher or FairValueMatcher()
        self.cooldown_ticks = int(cooldown_ticks)
        self.latency_budget = int(latency_budget)
        self.feed_id = feed_id
        self.stats = BotStats()
        self.trade_log: list[dict] = []
        self.order_seq = 0
        self.active_offer_id: Optional[str] = None
        self.bargain_tick: Optional[int] = None
        self.cooldown_until = -1

    def _record_fill(
        self,
        fill: BookFill,
        *,
        side: Side,
        fair: float,
        order_id: str,
    ) -> None:
        edge = (fair - fill.price) if side == "buy" else (fill.price - fair)
        self.stats.pnl += edge * fill.qty
        self.stats.edge_bps_weighted += (edge / fair * 10000.0) * fill.qty
        self.stats.fills += 1
        self.stats.qty += fill.qty
        if side == "buy":
            self.stats.buys += 1
        else:
            self.stats.sells += 1
        self.trade_log.append(
            {
                "ts": fill.ts,
                "order_id": order_id,
                "side": side,
                "price": fill.price,
                "qty": fill.qty,
                "fair": fair,
                "edge": edge,
                "edge_bps": edge / fair * 10000.0,
                "aggressor": fill.aggressor,
            }
        )

    def on_snapshot(self, snapshot: Snapshot, market: JensenMarket) -> list[BookFill]:
        fair = snapshot.fair
        if fair is None or not math.isfinite(fair) or fair <= 0:
            self.stats.standdowns["NO_FAIR"] += 1
            self.active_offer_id = None
            self.bargain_tick = None
            return []

        bargain = self.matcher.choose(snapshot)
        if bargain is None:
            self.stats.standdowns["NO_BARGAIN"] += 1
            self.active_offer_id = None
            self.bargain_tick = None
            return []

        # Reaction clock: start when the same offer is first visible, keep it
        # through a cooldown, and reset when a different offer becomes the
        # best bargain. This mirrors jensen's HEX3 counter.
        if self.active_offer_id != bargain.offer.offer_id:
            self.active_offer_id = bargain.offer.offer_id
            self.bargain_tick = snapshot.tick
        if self.bargain_tick is None:
            self.bargain_tick = snapshot.tick

        if snapshot.tick < self.cooldown_until:
            self.stats.standdowns["COOLDOWN"] += 1
            return []

        self.order_seq += 1
        order_id = f"bot-{snapshot.tick}-{self.order_seq:04d}"
        fills = market.book.market(
            bargain.side,
            self.matcher.order_qty,
            limit_price=fair,
            ts=snapshot.tick,
            order_id=order_id,
            source="bot",
        )
        if not fills:
            # The matcher saw a best offer, but the book changed between the
            # snapshot and the sweep (defensive; normally not reachable in a
            # single-threaded replay).
            self.stats.standdowns["NO_LIQUIDITY"] += 1
            self.active_offer_id = None
            self.bargain_tick = None
            return []

        reaction = snapshot.tick - self.bargain_tick
        self.stats.reactions.append(reaction)
        if reaction > self.latency_budget:
            self.stats.reactions_over_budget += 1

        for fill in fills:
            self._record_fill(fill, side=bargain.side, fair=fair, order_id=order_id)

        self.stats.decisions += 1
        self.cooldown_until = snapshot.tick + self.cooldown_ticks
        # Keep the offer/bargain clock so a repeat fill against the same resting
        # order measures total reaction time, including any cooldown.
        return fills


def run(
    market: JensenMarket,
    bot: JensenBot,
    ticks: int,
) -> JensenMarket:
    """Run ``ticks`` market steps, feeding each snapshot to the bot."""

    if ticks < 0:
        raise ValueError("ticks must be >= 0")
    for _ in range(ticks):
        snapshot = market.step()
        bot.on_snapshot(snapshot, market)
    return market


# ---------------------------------------------------------------------------
# Demo and output
# ---------------------------------------------------------------------------


def demo_market() -> JensenMarket:
    """A scripted news/order market with a recognizable buy/sell cycle."""

    initial_orders = (
        Order("m0", "buy", 9.5, 2.0, source="market", ts=0),
        Order("m1", "sell", 10.5, 2.0, source="market", ts=0),
    )
    events: tuple[Event, ...] = (
        NewsEvent(1, 11.0),
        OrderEvent(2, "sell", 10.25, 1.0),
        NewsEvent(3, 9.0),
        OrderEvent(4, "buy", 9.25, 1.0),
        NewsEvent(5, 11.0),
        OrderEvent(6, "sell", 10.25, 2.0),
        OrderEvent(6, "buy", 9.75, 2.0),
        NewsEvent(7, 9.0),
        OrderEvent(8, "sell", 10.5, 2.0),
        OrderEvent(8, "buy", 9.5, 2.0),
        NewsEvent(9, 11.0),
        NewsEvent(10, 9.0),
        OrderEvent(11, "sell", 10.25, 2.0),
        OrderEvent(11, "buy", 9.75, 2.0),
    )
    return JensenMarket(
        fair=10.0,
        initial_orders=initial_orders,
        events=events,
        feed_id="jensen-street",
    )


# ---------------------------------------------------------------------------
# Reference feeds: the ROM script and the 8-bit LFSR from jensen-street
# ---------------------------------------------------------------------------


# market_rom in project.v, verbatim.  Bit 5 = end, bit 4 = news, bit 3 =
# side (1 = buy), bits 2:0 = price (or the new fair price on news).
JENSEN_ROM_WORDS: tuple[int, ...] = (
    0b001010,
    0b000110,
    0b001100,
    0b000101,
    0b010110,
    0b001111,
    0b000011,
    0b000101,
    0b010001,
    0b001011,
    0b000110,
    0b010111,
)

# The ROM's address 12 is the default end marker (100000); the 12 defined
# words above are sent one per tick, then the feed stops and the book rests.
JENSEN_ROM_END_TICK = len(JENSEN_ROM_WORDS)

# The reference feeds one ROM word every TICK_CYCLES (2 s at 50 MHz).  In the
# Python replay one tick is one feed event, so ROM word index == tick.
JENSEN_ROM_TICKS = JENSEN_ROM_END_TICK + 1


def _decode_rom_word(word: int, tick: int) -> Event:
    if word & 0b100000:
        return EndOfFeed(tick=tick)
    if (word >> 4) & 0b1:
        return NewsEvent(tick=tick, fair=float(word & 0b111))
    side: Side = "buy" if (word >> 3) & 0b1 else "sell"
    return OrderEvent(tick=tick, side=side, price=float(word & 0b111), qty=1.0)


def rom_market(*, fair: float = 4.0) -> JensenMarket:
    """Port of the reference's scripted ROM market.

    The reference starts fair at 4 (the fair-price register reset value) and
    runs the 12 defined ROM words plus the end marker.  The Python replay runs one
    word per tick so the order flow is visible tick by tick.
    """

    events = tuple(
        _decode_rom_word(word, tick) for tick, word in enumerate(JENSEN_ROM_WORDS)
    )
    events += (EndOfFeed(tick=JENSEN_ROM_END_TICK),)
    return JensenMarket(fair=fair, events=events, feed_id="jensen-rom")


class LfsrFeed:
    """The reference's 8-bit LFSR random feed.

    Feedback taps are 7, 5, 4 and 3, the seed is 0xA5 (10100101), and the
    state is shifted left with the feedback XOR into bit 0.  The top three
    bits select news (000) or an order; bit 3 is the side and bits 2:0 are
    the price.  Non-zero states have period 255.
    """

    def __init__(self, seed: int = 0xA5) -> None:
        seed = int(seed)
        if not 1 <= seed <= 0xFF:
            raise ValueError("LFSR seed must be in 1..255")
        self.state = seed

    def step(self, tick: int = 0) -> Event:
        state = self.state
        news = ((state >> 5) & 0b111) == 0
        side: Side = "buy" if (state >> 3) & 0b1 else "sell"
        price = float(state & 0b111)
        feedback = (
            ((state >> 7) ^ (state >> 5) ^ (state >> 4) ^ (state >> 3)) & 0b1
        )
        self.state = ((state << 1) & 0xFF) | feedback
        if news:
            return NewsEvent(tick=tick, fair=price)
        return OrderEvent(tick=tick, side=side, price=price, qty=1.0)


def lfsr_events(
    ticks: int,
    *,
    seed: int = 0xA5,
    start_tick: int = 0,
) -> list[Event]:
    if ticks < 0:
        raise ValueError("ticks must be >= 0")
    feed = LfsrFeed(seed)
    return [feed.step(start_tick + offset) for offset in range(ticks)]


def lfsr_market(*, ticks: int = 40, seed: int = 0xA5, fair: float = 4.0) -> JensenMarket:
    """A deterministic random feed, ported from the reference's random_feed."""

    return JensenMarket(
        fair=fair,
        events=lfsr_events(ticks, seed=seed),
        feed_id=f"jensen-lfsr-{seed & 0xFF:02x}",
    )


def result_dict(market: JensenMarket, bot: JensenBot) -> dict:
    stats = bot.stats
    return {
        "feed_id": market.feed_id,
        "ticks": len(market.history),
        "fair_final": market.fair,
        "fills": stats.fills,
        "buys": stats.buys,
        "sells": stats.sells,
        "qty": stats.qty,
        "pnl": stats.pnl,
        "avg_edge": stats.avg_edge,
        "edge_bps": stats.edge_bps,
        "mean_reaction": stats.mean_reaction,
        "max_reaction": stats.max_reaction,
        "reactions_over_budget": stats.reactions_over_budget,
        "standdowns": dict(stats.standdowns),
        "trades": bot.trade_log,
    }


def format_result(market: JensenMarket, bot: JensenBot, *, verbose: bool = False) -> str:
    stats = bot.stats
    lines = [
        "Jensen Street-style paper replay (paper-only, no orders)",
        f"ticks={len(market.history)} fills={stats.fills} buys={stats.buys} "
        f"sells={stats.sells} qty={stats.qty:.4f}",
        f"fair-value PnL={stats.pnl:+.4f} avg_edge={stats.avg_edge:+.4f} "
        f"edge_bps={stats.edge_bps:+.1f}",
        f"reactions max={stats.max_reaction} mean={stats.mean_reaction:.2f} "
        f"over_budget={stats.reactions_over_budget} "
        f"standdowns={dict(stats.standdowns)}",
    ]
    if verbose:
        lines.append("")
        lines.append("tick side price qty fair edge edge_bps order")
        for trade in bot.trade_log:
            lines.append(
                f"{trade['ts']:>4} {trade['side']:>4} {trade['price']:>8.4f} "
                f"{trade['qty']:>6.4f} {trade['fair']:>8.4f} "
                f"{trade['edge']:>+8.4f} {trade['edge_bps']:>8.1f} "
                f"{trade['order_id']}"
            )
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Jensen Street-style paper replay (paper-only, no orders)."
    )
    parser.add_argument("--ticks", type=int, default=12, help="market ticks to run (default: 12)")
    parser.add_argument(
        "--cooldown-ticks",
        type=int,
        default=1,
        help="bot cooldown after a fill, in ticks (default: 1)",
    )
    parser.add_argument(
        "--latency-budget",
        type=int,
        default=2,
        help="reaction-tick budget used only for the over-budget counter (default: 2)",
    )
    parser.add_argument(
        "--min-edge-bps",
        type=float,
        default=0.0,
        help="minimum edge versus fair in basis points (default: 0)",
    )
    parser.add_argument(
        "--order-qty",
        type=float,
        default=1.0,
        help="bot order quantity per fill (default: 1.0)",
    )
    parser.add_argument("--json", action="store_true", help="emit JSON instead of a table")
    parser.add_argument("--verbose", action="store_true", help="print every fill")
    parser.add_argument(
        "--mode",
        choices=("demo", "rom", "lfsr"),
        default="demo",
        help="demo scripted market, the reference ROM, or the reference LFSR feed (default: demo)",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=0xA5,
        help="LFSR seed in 1..255 (default: 0xA5)",
    )
    args = parser.parse_args(argv)

    if args.mode == "rom":
        market = rom_market()
        ticks = max(args.ticks, JENSEN_ROM_TICKS)
        feed_id = "jensen-rom"
    elif args.mode == "lfsr":
        market = lfsr_market(ticks=args.ticks, seed=args.seed)
        ticks = max(args.ticks, 1)
        feed_id = market.feed_id
    else:
        market = demo_market()
        ticks = args.ticks
        feed_id = "jensen-street"

    bot = JensenBot(
        matcher=FairValueMatcher(
            min_edge_bps=args.min_edge_bps,
            order_qty=args.order_qty,
        ),
        cooldown_ticks=args.cooldown_ticks,
        latency_budget=args.latency_budget,
        feed_id=feed_id,
    )
    run(market, bot, ticks=ticks)

    if args.json:
        print(json.dumps(result_dict(market, bot), indent=2, sort_keys=True))
    else:
        print(format_result(market, bot, verbose=args.verbose))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())