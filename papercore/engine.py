"""Paper-trading engine for the LYTA lane desk.

The engine is deliberately small and deterministic for a given lane + seed.
It never touches a live venue, wallet, or RPC endpoint.  All returns are paper
results only.
"""

from __future__ import annotations

import random
from collections import Counter
from dataclasses import dataclass, field
from typing import Callable, Protocol, Sequence

from .spec import LaneSpec


@dataclass(frozen=True)
class Snapshot:
    """One observation from a lane feed."""

    tick: int
    symbol: str
    price: float
    bid: float
    ask: float
    spread_bps: float
    liquidity_usd: float
    volume_24h: float
    volume_5m: float
    features: dict[str, float]
    resolved: bool | None = None

    @property
    def mid(self) -> float:
        return (self.bid + self.ask) / 2.0

    def leg_price(self, side: str) -> float:
        """Price of the contract/asset being traded.

        Prediction lanes use the selected leg (yes/no); everything else uses
        the instrument mid.  Bots and the engine must agree on this helper.
        """
        if side == "yes":
            return float(self.features["yes_price"])
        if side == "no":
            return float(self.features["no_price"])
        return self.mid


@dataclass(frozen=True)
class BotVote:
    name: str
    action: str
    confidence: float
    reason: str


@dataclass(frozen=True)
class Bot:
    """A bot is a named deterministic function from snapshot to vote."""

    name: str
    vote: Callable[[Snapshot], tuple[str, float, str]]


@dataclass(frozen=True)
class Decision:
    side: str | None
    votes: tuple[BotVote, ...]
    counts: dict[str, int]
    stand_down_reason: str | None

    @property
    def qualified(self) -> bool:
        return self.side is not None and self.stand_down_reason is None


@dataclass(frozen=True)
class SizePlan:
    notional: float
    margin: float
    reason: str


@dataclass
class Position:
    lane: str
    symbol: str
    side: str
    entry_price: float
    notional: float
    margin: float
    entry_tick: int
    high_water: float
    low_water: float
    entry_fee_usd: float
    flat_fee_usd: float
    entry_equity: float


@dataclass
class Trade:
    lane: str
    symbol: str
    side: str
    entry_tick: int
    exit_tick: int
    entry_price: float
    exit_price: float
    notional: float
    margin: float
    gross_pnl: float
    fees_usd: float
    net_pnl: float
    exit_reason: str


@dataclass
class EngineResult:
    lane: str
    seed: int
    iterations: int
    start_equity: float
    final_equity: float
    realized_pnl: float
    trades: list[Trade]
    wins: int
    losses: int
    win_rate: float | None
    standdowns: int
    log: list[str] = field(default_factory=list)

    @property
    def paper_only(self) -> bool:
        return True


class Lane(Protocol):
    """Interface implemented by every lane module."""

    spec: LaneSpec
    bots: Sequence[Bot]

    def snapshot(self, tick: int, rng: random.Random) -> Snapshot: ...

    def decide(self, snap: Snapshot) -> Decision: ...

    def size_position(
        self, snap: Snapshot, equity: float
    ) -> SizePlan | None: ...

    def manage(
        self, position: Position, snap: Snapshot
    ) -> tuple[float, str] | None: ...

    def exit_price(self, snap: Snapshot, position: Position) -> float: ...

    def gross_pnl(
        self, position: Position, snap: Snapshot, exit_price: float
    ) -> float: ...


class PaperEngine:
    """Deterministic paper engine with one position per lane at a time."""

    def __init__(
        self,
        spec: LaneSpec,
        lane: Lane,
        seed: int = 7,
        iterations: int = 120,
        verbose: bool = False,
    ) -> None:
        self.spec = spec
        self.lane = lane
        self.seed = int(seed)
        self.rng = random.Random(self.seed)
        self.iterations = max(1, int(iterations))
        self.verbose = verbose
        self.equity = spec.capital_usd
        self.start_equity = spec.capital_usd
        self.trades: list[Trade] = []
        self.standdowns = 0
        self.open: Position | None = None
        self.next_id = 1
        self.log: list[str] = []
        self.last_snapshot: Snapshot | None = None

    # ------------------------------------------------------------------
    # Logging
    # ------------------------------------------------------------------
    def _log(self, message: str) -> None:
        self.log.append(message)
        if self.verbose:
            print(message)

    def _log_standdown(self, snap: Snapshot, reason: str, decision: Decision) -> None:
        vote_text = "; ".join(
            f"{vote.name}={vote.action}" for vote in decision.votes
        )
        self._log(
            f"STAND_DOWN tick={snap.tick} symbol={snap.symbol} "
            f"reason={reason} counts={decision.counts} votes=[{vote_text}]"
        )
        self.standdowns += 1

    # ------------------------------------------------------------------
    # Main loop
    # ------------------------------------------------------------------
    def run(self) -> EngineResult:
        for tick in range(self.iterations):
            snap = self.lane.snapshot(tick, self.rng)  # type: ignore[attr-defined]
            self.last_snapshot = snap

            if self.open is not None:
                exit_trade = self.lane.manage(self.open, snap)  # type: ignore[attr-defined]
                if exit_trade is not None:
                    exit_price, reason = exit_trade
                    self._close(snap, exit_price, reason)
                    self.open = None

            if self.open is None:
                decision = self.lane.decide(snap)  # type: ignore[attr-defined]
                if not decision.qualified:
                    self._log_standdown(
                        snap,
                        decision.stand_down_reason or "NO_SIDE",
                        decision,
                    )
                    continue

                plan = self.lane.size_position(snap, self.equity)  # type: ignore[attr-defined]
                if plan is None:
                    self._log_standdown(snap, "SIZE_BLOCKED", decision)
                    continue
                self._open(snap, decision, plan)

            if self.verbose and tick % 25 == 0:
                state = "OPEN" if self.open is not None else "FLAT"
                self._log(
                    f"STATE tick={tick} equity={self.equity:.4f} "
                    f"position={state} trades={len(self.trades)} "
                    f"standdowns={self.standdowns}"
                )

        if self.open is not None:
            assert self.last_snapshot is not None
            exit_price = self.lane.exit_price(  # type: ignore[attr-defined]
                self.last_snapshot, self.open
            )
            if isinstance(exit_price, tuple):
                exit_price, reason = exit_price
            else:
                reason = "END_OF_RUN"
            self._close(self.last_snapshot, exit_price, reason)
            self.open = None

        return self._result()

    # ------------------------------------------------------------------
    # Position lifecycle
    # ------------------------------------------------------------------
    def _open(self, snap: Snapshot, decision: Decision, plan: SizePlan) -> None:
        assert decision.side is not None
        side = decision.side
        entry_price = snap.leg_price(side)
        if entry_price <= 0:
            self._log_standdown(snap, "NONPOSITIVE_ENTRY_PRICE", decision)
            return

        entry_fee = plan.notional * self.spec.entry_fee
        flat_fee = self.spec.flat_fee_usd
        position = Position(
            lane=self.spec.id,
            symbol=snap.symbol,
            side=side,
            entry_price=entry_price,
            notional=plan.notional,
            margin=plan.margin,
            entry_tick=snap.tick,
            high_water=entry_price,
            low_water=entry_price,
            entry_fee_usd=entry_fee,
            flat_fee_usd=flat_fee,
            entry_equity=self.equity,
        )
        self.open = position
        self._log(
            f"OPEN tick={snap.tick} id={self.next_id} lane={self.spec.id} "
            f"symbol={snap.symbol} side={side} entry={entry_price:.8f} "
            f"notional={plan.notional:.4f} margin={plan.margin:.4f} "
            f"fees={entry_fee + flat_fee:.6f} equity={self.equity:.4f}"
        )
        self.next_id += 1

    def _close(self, snap: Snapshot, exit_price: float, reason: str) -> None:
        position = self.open
        assert position is not None
        gross = self.lane.gross_pnl(  # type: ignore[attr-defined]
            position, snap, exit_price
        )
        exit_fee = position.notional * self.spec.exit_fee
        flat_fee = self.spec.flat_fee_usd
        fees = position.entry_fee_usd + flat_fee + exit_fee
        net = gross - fees
        self.equity += net

        trade = Trade(
            lane=self.spec.id,
            symbol=position.symbol,
            side=position.side,
            entry_tick=position.entry_tick,
            exit_tick=snap.tick,
            entry_price=position.entry_price,
            exit_price=exit_price,
            notional=position.notional,
            margin=position.margin,
            gross_pnl=gross,
            fees_usd=fees,
            net_pnl=net,
            exit_reason=reason,
        )
        self.trades.append(trade)
        self._log(
            f"CLOSE tick={snap.tick} id={position.entry_tick}/{snap.tick} "
            f"lane={self.spec.id} symbol={position.symbol} side={position.side} "
            f"entry={position.entry_price:.8f} exit={exit_price:.8f} "
            f"notional={position.notional:.4f} gross={gross:.6f} "
            f"fees={fees:.6f} net={net:.6f} reason={reason} "
            f"equity={self.equity:.4f}"
        )

    def _result(self) -> EngineResult:
        wins = sum(1 for trade in self.trades if trade.net_pnl > 0)
        losses = sum(1 for trade in self.trades if trade.net_pnl <= 0)
        return EngineResult(
            lane=self.spec.id,
            seed=self.seed,
            iterations=self.iterations,
            start_equity=self.start_equity,
            final_equity=self.equity,
            realized_pnl=self.equity - self.start_equity,
            trades=list(self.trades),
            wins=wins,
            losses=losses,
            win_rate=(100.0 * wins / len(self.trades)) if self.trades else None,
            standdowns=self.standdowns,
            log=list(self.log),
        )
