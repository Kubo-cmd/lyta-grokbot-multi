"""Issue #8 — seven independent votes on the same side. Specified, not wired."""
from __future__ import annotations

from lyta_identity_consensus import (
    DECLARATION,
    MIN_SAME_SIDE,
    VOTE_IDENTITIES,
    WIRED_INTO_RUNNER,
    Vote,
    tally_identity_votes,
)
from pumpfun_adapter import BOT_NAMES


def _votes(pairs: list[tuple[str, str]]) -> list[Vote]:
    return [Vote(identity=name, side=side) for name, side in pairs]


def test_twelve_unique_identities_match_adapter() -> None:
    assert len(VOTE_IDENTITIES) == 12
    assert len(set(VOTE_IDENTITIES)) == 12
    assert tuple(BOT_NAMES) == VOTE_IDENTITIES
    assert MIN_SAME_SIDE == 7
    assert WIRED_INTO_RUNNER is False
    assert "observation only" in DECLARATION


def test_four_to_three_split_is_not_eligible() -> None:
    names = list(VOTE_IDENTITIES)
    votes = _votes([(n, "buy") for n in names[:4]] + [(n, "sell") for n in names[4:7]])
    tally = tally_identity_votes(votes)
    assert tally.eligible is False
    assert tally.buy == 4
    assert tally.sell == 3
    assert tally.side == "pass"
    assert tally.reason == "split_or_below_bar"


def test_six_to_one_is_not_eligible() -> None:
    names = list(VOTE_IDENTITIES)
    votes = _votes([(n, "buy") for n in names[:6]] + [(names[6], "sell")])
    tally = tally_identity_votes(votes)
    assert tally.eligible is False
    assert tally.buy == 6
    assert tally.sell == 1


def test_seven_to_zero_is_eligible_buy() -> None:
    names = list(VOTE_IDENTITIES)
    votes = _votes([(n, "buy") for n in names[:7]])
    tally = tally_identity_votes(votes)
    assert tally.eligible is True
    assert tally.side == "buy"
    assert tally.same_side == 7
    assert tally.missing == 5
    assert tally.reason == "qualified_buy"


def test_seven_buy_five_sell_is_eligible() -> None:
    names = list(VOTE_IDENTITIES)
    votes = _votes([(n, "buy") for n in names[:7]] + [(n, "sell") for n in names[7:]])
    tally = tally_identity_votes(votes)
    assert tally.eligible is True
    assert tally.buy == 7
    assert tally.sell == 5
    assert tally.side == "buy"


def test_tie_stands_down() -> None:
    names = list(VOTE_IDENTITIES)
    votes = _votes([(n, "buy") for n in names[:6]] + [(n, "sell") for n in names[6:]])
    tally = tally_identity_votes(votes)
    assert tally.eligible is False
    assert tally.reason == "tie"
    assert tally.side == "pass"


def test_duplicate_identity_stands_down() -> None:
    votes = _votes(
        [("SCOUT", "buy"), ("SCOUT", "buy")]
        + [(n, "buy") for n in VOTE_IDENTITIES[1:7]]
    )
    tally = tally_identity_votes(votes)
    assert tally.eligible is False
    assert tally.reason == "duplicate_identity"


def test_unknown_identity_stands_down() -> None:
    votes = _votes([("TRENCHER", "buy")] + [(n, "buy") for n in VOTE_IDENTITIES[:7]])
    tally = tally_identity_votes(votes)
    assert tally.eligible is False
    assert tally.reason == "unknown_identity"


def test_missing_agents_count_as_pass_not_as_same_side() -> None:
    tally = tally_identity_votes([])
    assert tally.eligible is False
    assert tally.missing == 12
    assert tally.pass_count == 12
    assert tally.reason == "no_votes"


def test_long_alias_maps_to_buy() -> None:
    names = list(VOTE_IDENTITIES)
    votes = [{"identity": n, "side": "long"} for n in names[:7]]
    tally = tally_identity_votes(votes)
    assert tally.eligible is True
    assert tally.side == "buy"


def test_invalid_side_stands_down() -> None:
    tally = tally_identity_votes([Vote("SCOUT", "maybe")])
    assert tally.eligible is False
    assert tally.reason == "invalid_side"


def test_seven_sell_is_eligible() -> None:
    names = list(VOTE_IDENTITIES)
    votes = _votes([(n, "short") for n in names[:7]])
    tally = tally_identity_votes(votes)
    assert tally.eligible is True
    assert tally.side == "sell"
    assert tally.reason == "qualified_sell"


def test_invalid_bar_is_ineligible() -> None:
    tally = tally_identity_votes([Vote("SCOUT", "buy")], min_same_side=0)
    assert tally.eligible is False
    assert tally.reason == "invalid_bar"
