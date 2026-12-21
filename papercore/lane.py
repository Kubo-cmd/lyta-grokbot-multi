"""Common lane scaffolding: voting, sizing, exits, and PnL.

Lane modules implement only two things: a feed that produces snapshots and an
``entry_gate`` that decides whether a snapshot is tradeable.  Everything else
is shared so the four lanes remain comparable.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence

from .engine import Bot, BotVote, Decision, Position, SizePlan, Snapshot
from .spec import LaneSpec


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


class BaseLane:
    """Shared lane behavior; subclasses override feed and entry gate."""

    spec: LaneSpec
    bots: Sequence[Bot]

    def __init__(self, spec: LaneSpec) -> None:
        self.spec = spec
        self.bots = list(self.bots)

    # -- feed -----------------------------------------------------------
    def snapshot(self, tick: int, rng) -> Snapshot:  # pragma: no cover - abstract
        raise NotImplementedError

    # -- voting ---------------------------------------------------------
    def allowed_sides(self) -> tuple[str, ...]:
        if self.spec.focus == "prediction":
            return ("yes", "no")
        if self.spec.direction == "long-only":
            return ("long",)
        return ("long", "short")

    def decide(self, snap: Snapshot) -> Decision:
        votes = tuple(
            BotVote(bot.name, *bot.vote(snap)) for bot in self.bots
        )
        # "pass" is silence, not a vote for any side; it must not poison the
        # consensus floor or be treated as a disallowed action.
        signal_votes = tuple(vote for vote in votes if vote.action != "pass")
        counts = Counter(vote.action for vote in signal_votes)
        allowed = self.allowed_sides()
        disallowed = sorted(action for action in counts if action not in allowed)
        if disallowed:
            return Decision(
                None,
                votes,
                dict(counts),
                "DISALLOWED_ACTION: " + ",".join(disallowed),
            )

        candidates = [action for action in allowed if counts.get(action, 0) > 0]
        if not candidates:
            return Decision(None, votes, dict(counts), "NO_VOTES")

        best = max(candidates, key=lambda action: counts[action])
        runner_up = max(
            (counts[action] for action in candidates if action != best),
            default=0,
        )
        if counts[best] < self.spec.consensus_min:
            return Decision(
                None, votes, dict(counts), "CONSENSUS_FLOOR"
            )
        if counts[best] <= runner_up:
            return Decision(None, votes, dict(counts), "TIE_OR_FRAGMENT")

        gate = self.entry_gate(snap)
        if gate:
            return Decision(None, votes, dict(counts), gate)
        return Decision(best, votes, dict(counts), None)

    def entry_gate(self, snap: Snapshot) -> str | None:  # pragma: no cover - abstract
        raise NotImplementedError

    # -- sizing ---------------------------------------------------------
    def size_position(
        self, snap: Snapshot, equity: float
    ) -> SizePlan | None:
        """Size one position using a fixed-risk budget and lane caps."""
        if self.spec.focus == "perps":
            # Margin-based: stop distance defines the risk budget.
            risk_budget = max(self.spec.min_size, self.spec.risk_pct * equity)
            margin = _clamp(
                risk_budget / self.spec.stop_pct,
                self.spec.min_size,
                self.spec.max_size,
            )
            notional = margin * self.spec.leverage
            if margin > equity:
                return None
            return SizePlan(notional=notional, margin=margin, reason="perp_margin")

        if self.spec.focus == "prediction":
            # Contract stake is the risk budget; no leverage.
            risk_budget = max(self.spec.min_size, self.spec.risk_pct * equity)
            notional = _clamp(
                risk_budget, self.spec.min_size, self.spec.max_size
            )
        else:
            # Spot/memecoin: position notional is risk budget / stop distance.
            risk_budget = max(self.spec.min_size, self.spec.risk_pct * equity)
            notional = _clamp(
                risk_budget / self.spec.stop_pct,
                self.spec.min_size,
                self.spec.max_size,
            )

        if notional > equity:
            return None
        return SizePlan(notional=notional, margin=notional, reason="cash")

    # -- exits ----------------------------------------------------------
    def manage(
        self, position: Position, snap: Snapshot
    ) -> tuple[float, str] | None:
        if self.spec.focus == "prediction":
            if snap.resolved:
                exit_price = (
                    1.0 if position.side == "yes" else 0.0
                )
                return exit_price, "RESOLVED"
            if snap.tick - position.entry_tick >= self.spec.max_hold_ticks:
                return snap.leg_price(position.side), "MAX_HOLD"
            return None

        mid = snap.mid
        if position.side == "long":
            if mid <= position.entry_price * (1.0 - self.spec.stop_pct):
                return mid, "STOP"
            if (
                self.spec.take_profit_pct is not None
                and mid
                >= position.entry_price * (1.0 + self.spec.take_profit_pct)
            ):
                return mid, "TAKE_PROFIT"

            position.high_water = max(position.high_water, mid)
            if (
                position.high_water
                > position.entry_price * (1.0 + self.spec.trail_trigger_pct)
                and mid
                <= position.high_water * (1.0 - self.spec.trailing_pct)
            ):
                return mid, "TRAILING"
            return None

        # short
        if mid >= position.entry_price * (1.0 + self.spec.stop_pct):
            return mid, "STOP"
        if (
            self.spec.take_profit_pct is not None
            and mid
            <= position.entry_price * (1.0 - self.spec.take_profit_pct)
        ):
            return mid, "TAKE_PROFIT"

        position.low_water = min(position.low_water, mid)
        if (
            position.low_water
            < position.entry_price * (1.0 - self.spec.trail_trigger_pct)
            and mid
            >= position.low_water * (1.0 + self.spec.trailing_pct)
        ):
            return mid, "TRAILING"
        return None

    def exit_price(self, snap: Snapshot, position: Position) -> float:
        if self.spec.focus == "prediction":
            return snap.leg_price(position.side)
        return snap.mid

    def gross_pnl(
        self, position: Position, snap: Snapshot, exit_price: float
    ) -> float:
        if position.side == "short":
            return position.notional * (
                1.0 - exit_price / position.entry_price
            )
        return position.notional * (
            exit_price / position.entry_price - 1.0
        )
