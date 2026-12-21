#!/usr/bin/env python3
"""Jensen Street-style fair-value paper matcher for the LYTA grok-bot desk.

Source of the pattern: https://github.com/e-yang6/jensen-street

The Verilog project teaches a small, useful execution architecture:

* a **register-based fair value** that is separate from the market quote,
* a **bargain** test (market price better than fair),
* a **single-flight bot state machine** (IDLE -> SEND -> DONE) that cannot
  re-enter on the same offer,
* a **matching engine** with a busy/ready state, and
* a **stand-down log** for every decision instead of a silent skip.

This module is the Python paper replay of that architecture. It is
**paper-only**: it never places a live order, never imports a wallet, and never
touches the network. It consumes snapshots with a fair value and a bid/ask
order book, chooses the best bargain, submits at most one order per cycle,
and logs every tick.

The repo's live pump.fun feed does not publish an order book or a fair value
(see ``quote_from_pair``). Use this harness with a quoted venue (Circuit paper,
an exchange WebSocket, or a recorded replay) or with a JSON file that supplies
``bid``/``ask``/``fair``. That is an intentional boundary, not a silent
fabrication of quotes.

Run the built-in constructed demo:

    python3 paper_fair_value.py --demo

Run a JSON replay:

    python3 paper_fair_value.py --ticks replay.json --json

Run the tests:

    python3 -m pytest tests/test_paper_fair_value.py -q
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

Side = str  # "buy" or "sell"

FILLED = "FILLED"
NO_BARGAIN = "NO_BARGAIN"
NO_FAIR = "NO_FAIR"
INVALID_FAIR = "INVALID_FAIR"
STALE_FAIR = "STALE_FAIR"
MATCHER_BUSY = "MATCHER_BUSY"
MATCHER_REJECTED = "MATCHER_REJECTED"
OFFER_GONE = "OFFER_GONE"
OFFER_CHANGED = "OFFER_CHANGED"
SINGLE_FLIGHT = "SINGLE_FLIGHT"
SINGLE_FLIGHT_SETTLED = "SINGLE_FLIGHT_SETTLED"

STAND_DOWN_REASONS = frozenset(
    {
        NO_FAIR,
        INVALID_FAIR,
        STALE_FAIR,
        MATCHER_BUSY,
        MATCHER_REJECTED,
        OFFER_GONE,
        OFFER_CHANGED,
        SINGLE_FLIGHT,
        SINGLE_FLIGHT_SETTLED,
    }
)


class MissingQuoteError(ValueError):
    """Raised when a pair feed cannot supply the quotes the matcher needs."""


@dataclass(frozen=True)
class Offer:
    """One resting order in a synthetic order book.

    ``qty`` is the remaining quantity. ``offer_id`` is optional and is used
    for logging; when empty the replay falls back to ``side[index]``.
    """

    price: float
    qty: float = 1.0
    offer_id: str = ""

    def __post_init__(self) -> None:
        if not math.isfinite(self.price) or self.price <= 0:
            raise ValueError(f"offer price must be finite and > 0: {self.price!r}")
        if not math.isfinite(self.qty) or self.qty <= 0:
            raise ValueError(f"offer qty must be finite and > 0: {self.qty!r}")


@dataclass(frozen=True)
class Snapshot:
    """One market tick: a fair value plus the resting bid/ask book."""

    tick: int
    fair: float | None
    bids: tuple[Offer, ...] = ()
    asks: tuple[Offer, ...] = ()
    feed_id: str = "paper"
    ts: float | None = None
    stale: bool = False

    def __post_init__(self) -> None:
        if not isinstance(self.tick, int) or self.tick < 0:
            raise ValueError(f"tick must be a non-negative int: {self.tick!r}")
        if self.fair is not None and not math.isfinite(self.fair):
            raise ValueError(f"fair must be finite or None: {self.fair!r}")


@dataclass(frozen=True)
class Quote:
    """A three-price quote: bid, ask, and a separate fair value."""

    bid: float
    ask: float
    fair: float
    feed_id: str = "paper"

    def __post_init__(self) -> None:
        for name, value in (("bid", self.bid), ("ask", self.ask), ("fair", self.fair)):
            if not math.isfinite(value) or value <= 0:
                raise ValueError(f"{name} must be finite and > 0: {value!r}")
        if self.bid > self.ask:
            raise ValueError(f"crossed quote: bid {self.bid} > ask {self.ask}")


@dataclass(frozen=True)
class Fill:
    """One paper fill.

    ``fair_value_pnl`` is the edge captured versus the fair value, not a
    realized mark-to-market P&L. For a real trade you would exit at a later
    price and compute the realized result then.
    """

    tick: int
    side: Side
    price: float
    qty: float
    fair: float
    offer_id: str
    feed_id: str = "paper"
    ts: float | None = None

    @property
    def edge(self) -> float:
        """Per-unit edge versus fair (positive means the side was a bargain)."""
        return (self.fair - self.price) if self.side == "buy" else (self.price - self.fair)

    @property
    def fair_value_pnl(self) -> float:
        return self.edge * self.qty


@dataclass(frozen=True)
class Bargain:
    """The best bargain chosen from one snapshot."""

    side: Side
    offer_index: int
    offer: Offer
    edge: float
    edge_bps: float


@dataclass(frozen=True)
class SendResult:
    """Outcome of submitting one bargain to the matcher."""

    fill: Fill | None
    reason: str


@dataclass(frozen=True)
class Decision:
    """One logged bot decision for one tick."""

    tick: int
    action: str  # BUY, SELL, or HOLD
    state: str  # IDLE, SEND->DONE, DONE, or DONE->IDLE
    side: Side | None
    price: float | None
    fair: float | None
    reason: str
    offer_id: str | None = None
    qty: float = 0.0
    edge_bps: float | None = None


@dataclass
class ReplayResult:
    """The full replay output: decisions, fills, and stand-down counts."""

    decisions: list[Decision]
    fills: list[Fill]
    standdowns: dict[str, int]
    final_state: str
    busy_ticks: int

    @property
    def trades(self) -> int:
        return len(self.fills)

    @property
    def edge_captured(self) -> float:
        return sum(fill.fair_value_pnl for fill in self.fills)

    @property
    def standdown_total(self) -> int:
        return sum(self.standdowns.values())

    def to_dict(self) -> dict[str, Any]:
        return {
            "ticks": len(self.decisions),
            "fills": [asdict(fill) for fill in self.fills],
            "decisions": [asdict(decision) for decision in self.decisions],
            "standdowns": dict(sorted(self.standdowns.items())),
            "standdown_total": self.standdown_total,
            "edge_captured": round(self.edge_captured, 10),
            "final_state": self.final_state,
            "busy_ticks": self.busy_ticks,
        }


class FairValueMatcher:
    """Single-flight matcher with a busy/ready state and one order per tick.

    Parameters
    ----------
    busy_ticks:
        How many ticks the matcher stays busy after accepting an order. The
        bot's DONE state also waits for ``ready``, so ``busy_ticks=0`` still
        leaves a one-tick single-flight gap.
    external_busy_ticks:
        Initial busy time, for modelling a matcher that another participant
        is already using when the replay starts.
    min_edge_bps:
        Minimum edge in basis points versus fair. Zero means any positive
        edge qualifies.
    order_qty:
        Quantity the bot sends per order. The matcher fills at most this
        quantity against one offer; a smaller offer is partially filled.
    """

    def __init__(
        self,
        *,
        busy_ticks: int = 0,
        external_busy_ticks: int = 0,
        min_edge_bps: float = 0.0,
        order_qty: float = 1.0,
    ) -> None:
        if busy_ticks < 0:
            raise ValueError("busy_ticks must be >= 0")
        if external_busy_ticks < 0:
            raise ValueError("external_busy_ticks must be >= 0")
        if min_edge_bps < 0:
            raise ValueError("min_edge_bps must be >= 0")
        if not math.isfinite(order_qty) or order_qty <= 0:
            raise ValueError("order_qty must be finite and > 0")

        self.busy_ticks = int(busy_ticks)
        self.external_busy_ticks = int(external_busy_ticks)
        self.min_edge_bps = float(min_edge_bps)
        self.order_qty = float(order_qty)
        self._busy_left = self.external_busy_ticks
        self.ready = self._busy_left == 0
        self.accepted = 0

    def advance(self, tick: int) -> None:
        """Advance the matcher one tick; call before evaluating the snapshot."""

        if self._busy_left > 0:
            self._busy_left -= 1
            self.ready = self._busy_left == 0

    def choose(self, snapshot: Snapshot) -> Bargain | None:
        """Return the best bargain, or ``None`` when there is none.

        Buy edge = fair - ask; sell edge = bid - fair. Both are converted to
        basis points of fair. On an edge tie the buy side wins, mirroring the
        Verilog's ``buy_bargain`` priority.
        """

        if snapshot.fair is None or snapshot.fair <= 0:
            return None

        best_buy = self._best_side(snapshot, side="buy")
        best_sell = self._best_side(snapshot, side="sell")
        if best_buy is None:
            return best_sell
        if best_sell is None:
            return best_buy
        if best_buy.edge_bps > best_sell.edge_bps + 1e-12:
            return best_buy
        if best_sell.edge_bps > best_buy.edge_bps + 1e-12:
            return best_sell
        return best_buy  # deterministic buy tie-break

    def _best_side(self, snapshot: Snapshot, *, side: Side) -> Bargain | None:
        if snapshot.fair is None:
            return None

        offers = snapshot.asks if side == "buy" else snapshot.bids
        best: Bargain | None = None
        for index, offer in enumerate(offers):
            if side == "buy":
                if offer.price >= snapshot.fair:
                    continue
                edge = snapshot.fair - offer.price
            else:
                if offer.price <= snapshot.fair:
                    continue
                edge = offer.price - snapshot.fair

            edge_bps = edge / snapshot.fair * 10000.0
            if edge_bps < self.min_edge_bps:
                continue

            candidate = Bargain(
                side=side,
                offer_index=index,
                offer=offer,
                edge=edge,
                edge_bps=edge_bps,
            )
            if best is None:
                best = candidate
                continue

            if candidate.edge_bps > best.edge_bps + 1e-12 or (
                abs(candidate.edge_bps - best.edge_bps) <= 1e-12
                and (
                    candidate.offer.price < best.offer.price
                    or (
                        candidate.offer.price == best.offer.price
                        and candidate.offer_index < best.offer_index
                    )
                )
            ):
                best = candidate
        return best

    def submit(self, snapshot: Snapshot, bargain: Bargain) -> SendResult:
        """Try to fill one bargain. Never fills twice in a row without DONE."""

        if not self.ready:
            return SendResult(None, MATCHER_BUSY)

        fair = snapshot.fair
        if fair is None or fair <= 0 or not math.isfinite(fair):
            return SendResult(None, INVALID_FAIR)

        offers = snapshot.asks if bargain.side == "buy" else snapshot.bids
        if bargain.offer_index < 0 or bargain.offer_index >= len(offers):
            return SendResult(None, OFFER_GONE)

        offer = offers[bargain.offer_index]
        if offer.price != bargain.offer.price or offer.qty != bargain.offer.qty:
            return SendResult(None, OFFER_CHANGED)

        fill_qty = min(self.order_qty, offer.qty)
        if fill_qty <= 0:
            return SendResult(None, OFFER_GONE)

        self._busy_left = self.busy_ticks
        self.ready = self.busy_ticks == 0
        self.accepted += 1

        fill = Fill(
            tick=snapshot.tick,
            side=bargain.side,
            price=offer.price,
            qty=fill_qty,
            fair=fair,
            offer_id=offer.offer_id or f"{bargain.side}[{bargain.offer_index}]",
            feed_id=snapshot.feed_id,
            ts=snapshot.ts,
        )
        return SendResult(fill, FILLED)


def _offer_from_json(raw: Any) -> Offer:
    if not isinstance(raw, Mapping):
        raise ValueError(f"offer must be a JSON object, got {type(raw).__name__}")
    if "price" not in raw:
        raise ValueError("offer is missing 'price'")
    try:
        price = float(raw["price"])
        qty = float(raw.get("qty", 1.0))
    except (TypeError, ValueError) as exc:
        raise ValueError(f"offer price/qty must be numeric: {exc}") from exc
    return Offer(price=price, qty=qty, offer_id=str(raw.get("offer_id", "")))


def _snapshot_from_json(raw: Any) -> Snapshot:
    if not isinstance(raw, Mapping):
        raise ValueError(f"tick must be a JSON object, got {type(raw).__name__}")
    if "tick" not in raw:
        raise ValueError("tick is missing 'tick'")
    try:
        tick = int(raw["tick"])
    except (TypeError, ValueError) as exc:
        raise ValueError(f"tick must be an integer: {exc}") from exc

    fair_raw = raw.get("fair")
    fair = None if fair_raw is None else float(fair_raw)
    bids = tuple(_offer_from_json(item) for item in raw.get("bids", []))
    asks = tuple(_offer_from_json(item) for item in raw.get("asks", []))
    return Snapshot(
        tick=tick,
        fair=fair,
        bids=bids,
        asks=asks,
        feed_id=str(raw.get("feed_id", "paper")),
        ts=raw.get("ts"),
        stale=bool(raw.get("stale", False)),
    )


def load_replay(path: Path) -> tuple[list[Snapshot], FairValueMatcher]:
    """Load a JSON replay file.

    Accepted shapes::

        {"busy_ticks": 2, "ticks": [{...}, {...}]}
        [{"tick": 0, "fair": 100.0, "bids": [...], "asks": [...]}]
    """

    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise FileNotFoundError(f"replay file not found: {path}") from exc
    except json.JSONDecodeError as exc:
        raise ValueError(f"replay file is not valid JSON: {path}: {exc}") from exc

    if isinstance(data, Mapping):
        if "ticks" not in data:
            raise ValueError("replay object must contain a 'ticks' array")
        raw_ticks = data["ticks"]
        if not isinstance(raw_ticks, list):
            raise ValueError("'ticks' must be an array")
        matcher = FairValueMatcher(
            busy_ticks=int(data.get("busy_ticks", 0)),
            external_busy_ticks=int(data.get("external_busy_ticks", 0)),
            min_edge_bps=float(data.get("min_edge_bps", 0.0)),
        )
    elif isinstance(data, list):
        raw_ticks = data
        matcher = FairValueMatcher()
    else:
        raise ValueError("replay JSON must be an object with 'ticks' or an array")

    return [_snapshot_from_json(item) for item in raw_ticks], matcher


def quote_from_pair(pair: Mapping[str, Any]) -> Quote:
    """Build a :class:`Quote` from a pair dict that already has bid/ask/fair.

    The live pump.fun pair feed does not publish an order book or a fair value.
    This adapter is intentionally strict: supply the three prices or use
    :class:`Snapshot` directly. It will not invent a fair value from
    ``lastPrice``.
    """

    missing = [key for key in ("bid", "ask", "fair") if pair.get(key) is None]
    if missing:
        available = sorted(str(key) for key in pair)
        raise MissingQuoteError(
            "pair quote needs bid, ask, and fair; missing "
            f"{missing}. The live pump.fun pair feed has no order book or fair "
            f"value. Available keys: {available}. Use a quoted venue or a "
            "recorded replay instead of fabricating quotes."
        )

    try:
        bid = float(pair["bid"])
        ask = float(pair["ask"])
        fair = float(pair["fair"])
    except (TypeError, ValueError) as exc:
        raise MissingQuoteError(f"bid/ask/fair must be numeric: {exc}") from exc

    return Quote(bid=bid, ask=ask, fair=fair, feed_id=str(pair.get("feed_id", "pair")))


def snapshot_from_quote(quote: Quote, tick: int, *, stale: bool = False) -> Snapshot:
    """Turn a three-price quote into a one-off synthetic order-book snapshot."""

    return Snapshot(
        tick=tick,
        fair=quote.fair,
        bids=(Offer(quote.bid, 1.0, "bid"),),
        asks=(Offer(quote.ask, 1.0, "ask"),),
        feed_id=quote.feed_id,
        stale=stale,
    )


def run_replay(
    ticks: Sequence[Snapshot],
    matcher: FairValueMatcher | None = None,
) -> ReplayResult:
    """Run the single-flight bot over a sequence of snapshots."""

    matcher = matcher or FairValueMatcher()
    decisions: list[Decision] = []
    fills: list[Fill] = []
    standdowns: Counter[str] = Counter()
    state = "IDLE"

    for snapshot in ticks:
        matcher.advance(snapshot.tick)

        if state == "DONE":
            if matcher.ready:
                state = "IDLE"
                decisions.append(
                    Decision(
                        tick=snapshot.tick,
                        action="STAND_DOWN",
                        state="DONE->IDLE",
                        side=None,
                        price=None,
                        fair=snapshot.fair,
                        reason=SINGLE_FLIGHT_SETTLED,
                        qty=0.0,
                    )
                )
                standdowns[SINGLE_FLIGHT_SETTLED] += 1
            else:
                decisions.append(
                    Decision(
                        tick=snapshot.tick,
                        action="STAND_DOWN",
                        state="DONE",
                        side=None,
                        price=None,
                        fair=snapshot.fair,
                        reason=SINGLE_FLIGHT,
                        qty=0.0,
                    )
                )
                standdowns[SINGLE_FLIGHT] += 1
            continue

        # IDLE
        if snapshot.fair is None:
            decisions.append(
                Decision(
                    tick=snapshot.tick,
                    action="STAND_DOWN",
                    state="IDLE",
                    side=None,
                    price=None,
                    fair=None,
                    reason=NO_FAIR,
                    qty=0.0,
                )
            )
            standdowns[NO_FAIR] += 1
            continue

        if not math.isfinite(snapshot.fair) or snapshot.fair <= 0:
            decisions.append(
                Decision(
                    tick=snapshot.tick,
                    action="STAND_DOWN",
                    state="IDLE",
                    side=None,
                    price=None,
                    fair=snapshot.fair,
                    reason=INVALID_FAIR,
                    qty=0.0,
                )
            )
            standdowns[INVALID_FAIR] += 1
            continue

        if snapshot.stale:
            decisions.append(
                Decision(
                    tick=snapshot.tick,
                    action="STAND_DOWN",
                    state="IDLE",
                    side=None,
                    price=None,
                    fair=snapshot.fair,
                    reason=STALE_FAIR,
                    qty=0.0,
                )
            )
            standdowns[STALE_FAIR] += 1
            continue

        bargain = matcher.choose(snapshot)
        if bargain is None:
            decisions.append(
                Decision(
                    tick=snapshot.tick,
                    action="HOLD",
                    state="IDLE",
                    side=None,
                    price=None,
                    fair=snapshot.fair,
                    reason=NO_BARGAIN,
                    qty=0.0,
                )
            )
            continue

        if not matcher.ready:
            decisions.append(
                Decision(
                    tick=snapshot.tick,
                    action="STAND_DOWN",
                    state="IDLE",
                    side=bargain.side,
                    price=bargain.offer.price,
                    fair=snapshot.fair,
                    reason=MATCHER_BUSY,
                    offer_id=bargain.offer.offer_id or f"{bargain.side}[{bargain.offer_index}]",
                    qty=0.0,
                    edge_bps=bargain.edge_bps,
                )
            )
            standdowns[MATCHER_BUSY] += 1
            continue

        result = matcher.submit(snapshot, bargain)
        if result.fill is None:
            decisions.append(
                Decision(
                    tick=snapshot.tick,
                    action="STAND_DOWN",
                    state="IDLE",
                    side=bargain.side,
                    price=bargain.offer.price,
                    fair=snapshot.fair,
                    reason=result.reason,
                    offer_id=bargain.offer.offer_id or f"{bargain.side}[{bargain.offer_index}]",
                    qty=0.0,
                    edge_bps=bargain.edge_bps,
                )
            )
            standdowns[result.reason] += 1
            continue

        fill = result.fill
        fills.append(fill)
        decisions.append(
            Decision(
                tick=snapshot.tick,
                action="BUY" if fill.side == "buy" else "SELL",
                state="SEND->DONE",
                side=fill.side,
                price=fill.price,
                fair=fill.fair,
                reason=FILLED,
                offer_id=fill.offer_id,
                qty=fill.qty,
                edge_bps=bargain.edge_bps,
            )
        )
        state = "DONE"

    return ReplayResult(
        decisions=decisions,
        fills=fills,
        standdowns=dict(standdowns),
        final_state=state,
        busy_ticks=matcher.busy_ticks,
    )


def _fmt(value: float | None, width: int, precision: int) -> str:
    if value is None:
        return f"{'-':>{width}}"
    return f"{value:>{width}.{precision}f}"


def format_result(result: ReplayResult) -> str:
    lines = ["tick  action      state          side  price    fair     edge_bps qty   reason"]
    for decision in result.decisions:
        lines.append(
            f"{decision.tick:>4}  {decision.action:<11} {decision.state:<14} "
            f"{(decision.side or '-'):<4} "
            f"{_fmt(decision.price, 9, 3)} {_fmt(decision.fair, 8, 3)} "
            f"{_fmt(decision.edge_bps, 7, 1)} {decision.qty:>4.1f} {decision.reason}"
        )
    lines.append("")
    lines.append(
        f"summary: ticks={len(result.decisions)} fills={result.trades} "
        f"edge_captured={result.edge_captured:.4f} final_state={result.final_state} "
        f"standdowns={result.standdowns}"
    )
    return "\n".join(lines)


def demo_ticks() -> list[Snapshot]:
    """A constructed, deterministic 17-tick replay.

    It exercises two buys, one sell, a no-bargain hold, a missing fair, a
    stale fair, single-flight waits, and a post-cooldown re-entry. It is a
    paper construction for testing the state machine, not market data.
    """

    return [
        # tick, fair, bids, asks, note
        Snapshot(
            0, 102.0, (Offer(99.5, 2.0, "b0"),), (Offer(100.5, 1.0, "a0"),), feed_id="jensen-demo"
        ),  # buy fill
        Snapshot(
            1, 102.0, (Offer(101.0, 1.0, "b1"),), (Offer(101.0, 1.0, "a1"),), feed_id="jensen-demo"
        ),  # DONE
        Snapshot(
            2, 102.0, (Offer(101.5, 1.0, "b2"),), (Offer(102.0, 1.0, "a2"),), feed_id="jensen-demo"
        ),  # DONE -> IDLE
        Snapshot(
            3, 100.0, (Offer(100.5, 1.0, "b3"),), (Offer(100.2, 1.0, "a3"),), feed_id="jensen-demo"
        ),  # sell fill
        Snapshot(
            4, 99.0, (Offer(98.5, 1.0, "b4"),), (Offer(99.5, 1.0, "a4"),), feed_id="jensen-demo"
        ),  # DONE
        Snapshot(
            5, 99.0, (Offer(98.0, 1.0, "b5"),), (Offer(99.0, 1.0, "a5"),), feed_id="jensen-demo"
        ),  # DONE -> IDLE
        Snapshot(
            6, 100.0, (Offer(99.0, 1.0, "b6"),), (Offer(99.5, 1.0, "a6"),), feed_id="jensen-demo"
        ),  # buy fill
        Snapshot(
            7, 100.0, (Offer(99.5, 1.0, "b7"),), (Offer(100.5, 1.0, "a7"),), feed_id="jensen-demo"
        ),  # DONE
        Snapshot(
            8, 100.0, (Offer(99.5, 1.0, "b8"),), (Offer(100.5, 1.0, "a8"),), feed_id="jensen-demo"
        ),  # DONE -> IDLE
        Snapshot(
            9, 100.0, (Offer(99.5, 1.0, "b9"),), (Offer(100.5, 1.0, "a9"),), feed_id="jensen-demo"
        ),  # HOLD NO_BARGAIN
        Snapshot(
            10, None, (Offer(99.5, 1.0, "b10"),), (Offer(100.5, 1.0, "a10"),), feed_id="jensen-demo"
        ),  # NO_FAIR
        Snapshot(
            11,
            100.0,
            (Offer(99.5, 1.0, "b11"),),
            (Offer(100.5, 1.0, "a11"),),
            feed_id="jensen-demo",
            stale=True,
        ),  # STALE
        Snapshot(
            12, 100.0, (Offer(99.5, 1.0, "b12"),), (Offer(99.8, 1.0, "a12"),), feed_id="jensen-demo"
        ),  # buy fill
        Snapshot(
            13,
            100.0,
            (Offer(99.5, 1.0, "b13"),),
            (Offer(100.5, 1.0, "a13"),),
            feed_id="jensen-demo",
        ),  # DONE
        Snapshot(
            14,
            100.0,
            (Offer(99.5, 1.0, "b14"),),
            (Offer(100.5, 1.0, "a14"),),
            feed_id="jensen-demo",
        ),  # DONE -> IDLE
        Snapshot(
            15,
            100.0,
            (Offer(99.5, 1.0, "b15"),),
            (Offer(100.5, 1.0, "a15"),),
            feed_id="jensen-demo",
        ),  # HOLD NO_BARGAIN
        Snapshot(
            16,
            100.0,
            (Offer(99.5, 1.0, "b16"),),
            (Offer(100.5, 1.0, "a16"),),
            feed_id="jensen-demo",
        ),  # HOLD NO_BARGAIN
    ]


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Jensen Street-style fair-value paper matcher (paper-only, no orders)."
    )
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--demo", action="store_true", help="run the built-in constructed demo")
    source.add_argument("--ticks", type=Path, help="JSON replay file")

    parser.add_argument(
        "--busy-ticks", type=int, default=5, help="matcher busy ticks after a fill (default: 5)"
    )
    parser.add_argument(
        "--external-busy-ticks",
        type=int,
        default=0,
        help="initial matcher busy ticks (models another participant; default: 0)",
    )
    parser.add_argument(
        "--min-edge-bps",
        type=float,
        default=0.0,
        help="minimum edge in basis points versus fair (default: 0)",
    )
    parser.add_argument("--json", action="store_true", help="emit JSON instead of a table")
    args = parser.parse_args(argv)

    if args.demo:
        ticks = demo_ticks()
        matcher = FairValueMatcher(
            busy_ticks=args.busy_ticks,
            external_busy_ticks=args.external_busy_ticks,
            min_edge_bps=args.min_edge_bps,
        )
    else:
        ticks, matcher = load_replay(args.ticks)
        # CLI knobs override the file, but reset the matcher's busy clock so a
        # replay always starts from the configured initial state.
        matcher.busy_ticks = args.busy_ticks
        matcher.external_busy_ticks = args.external_busy_ticks
        matcher.min_edge_bps = args.min_edge_bps
        matcher._busy_left = matcher.external_busy_ticks
        matcher.ready = matcher._busy_left == 0

    result = run_replay(ticks, matcher)
    if args.json:
        print(json.dumps(result.to_dict(), indent=2, sort_keys=True))
    else:
        print(format_result(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
