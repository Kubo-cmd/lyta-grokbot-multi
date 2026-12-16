"""Issue #8 — twelve unique identities, seven votes on the same side.

Specified, not wired into any runner. A 4-to-3 split is not consensus.

This run is observation only. No trades executed.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping, Sequence, Union

DECLARATION = "This run is observation only. No trades executed."
WIRED_INTO_RUNNER = False

# Must stay identical to pumpfun_adapter.BOT_NAMES (asserted in tests).
VOTE_IDENTITIES: tuple[str, ...] = (
    "SCOUT",
    "FILTER",
    "ANALYST",
    "DEV_WATCH",
    "CONVICTION",
    "MOMENTUM",
    "SCALPER",
    "CONTRARIAN",
    "TREND",
    "RESEARCHER",
    "PORTFOLIO",
    "EXECUTOR",
)
MIN_SAME_SIDE = 7
_IDENTITY_SET = frozenset(VOTE_IDENTITIES)
_SIDE_ALIASES = {
    "buy": "buy",
    "sell": "sell",
    "pass": "pass",
    "long": "buy",
    "short": "sell",
}


@dataclass(frozen=True)
class Vote:
    identity: str
    side: str


@dataclass(frozen=True)
class Tally:
    buy: int
    sell: int
    pass_count: int
    missing: int
    side: str
    same_side: int
    eligible: bool
    reason: str
    counted_identities: tuple[str, ...]


def _normalize_side(raw: str) -> str | None:
    return _SIDE_ALIASES.get(str(raw).strip().lower())


def _as_vote(item: Union[Vote, Mapping[str, object]]) -> Vote:
    if isinstance(item, Vote):
        return item
    return Vote(identity=str(item["identity"]), side=str(item["side"]))


def tally_identity_votes(
    votes: Sequence[Union[Vote, Mapping[str, object]]],
    *,
    min_same_side: int = MIN_SAME_SIDE,
) -> Tally:
    """Count each of the 12 identities once. Require min_same_side on one side."""
    empty = Tally(
        buy=0,
        sell=0,
        pass_count=0,
        missing=len(VOTE_IDENTITIES),
        side="pass",
        same_side=0,
        eligible=False,
        reason="no_votes",
        counted_identities=(),
    )
    if min_same_side < 1:
        return empty.__class__(**{**empty.__dict__, "reason": "invalid_bar"})

    seen: dict[str, str] = {}
    for item in votes:
        vote = _as_vote(item)
        identity = vote.identity
        if identity not in _IDENTITY_SET:
            return Tally(
                buy=0,
                sell=0,
                pass_count=0,
                missing=len(VOTE_IDENTITIES),
                side="pass",
                same_side=0,
                eligible=False,
                reason="unknown_identity",
                counted_identities=(),
            )
        if identity in seen:
            return Tally(
                buy=0,
                sell=0,
                pass_count=0,
                missing=0,
                side="pass",
                same_side=0,
                eligible=False,
                reason="duplicate_identity",
                counted_identities=tuple(seen),
            )
        side = _normalize_side(vote.side)
        if side is None:
            return Tally(
                buy=0,
                sell=0,
                pass_count=0,
                missing=0,
                side="pass",
                same_side=0,
                eligible=False,
                reason="invalid_side",
                counted_identities=tuple(seen),
            )
        seen[identity] = side

    buy = sum(1 for side in seen.values() if side == "buy")
    sell = sum(1 for side in seen.values() if side == "sell")
    pass_count = sum(1 for side in seen.values() if side == "pass")
    missing = len(VOTE_IDENTITIES) - len(seen)
    pass_count += missing

    has_buy = buy > sell and buy >= min_same_side
    has_sell = sell > buy and sell >= min_same_side
    if has_buy:
        return Tally(
            buy=buy,
            sell=sell,
            pass_count=pass_count,
            missing=missing,
            side="buy",
            same_side=buy,
            eligible=True,
            reason="qualified_buy",
            counted_identities=tuple(seen),
        )
    if has_sell:
        return Tally(
            buy=buy,
            sell=sell,
            pass_count=pass_count,
            missing=missing,
            side="sell",
            same_side=sell,
            eligible=True,
            reason="qualified_sell",
            counted_identities=tuple(seen),
        )
    reason = "split_or_below_bar"
    if buy == sell and buy > 0:
        reason = "tie"
    elif not seen:
        reason = "no_votes"
    return Tally(
        buy=buy,
        sell=sell,
        pass_count=pass_count,
        missing=missing,
        side="pass",
        same_side=max(buy, sell),
        eligible=False,
        reason=reason,
        counted_identities=tuple(seen),
    )
