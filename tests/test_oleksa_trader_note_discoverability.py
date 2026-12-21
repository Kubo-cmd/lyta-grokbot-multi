"""Discoverability and integrity guard for the @OLeksa_trader gift-bot note.

The post is a self-reported $40 -> $1,186.42 / 12-of-14 anecdote with only one
itemized trade and a referral link. The note is observation-only. This test
keeps the note linked and pins the total-return, win-count, and
60%-of-free-cash caveats so a later edit cannot silently turn the post into an
action or drop the caveats.
"""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NOTE = "research/notes/2026-12-20-oleksa-trader-gift-bot-claim.md"
SLUG = "2026-12-20-oleksa-trader-gift-bot-claim.md"


def _read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def _fold(rel: str) -> str:
    return " ".join(_read(rel).casefold().split())


def test_oleksa_trader_note_exists_and_is_observe_only() -> None:
    note = _fold(NOTE)
    assert "observe only" in note
    assert "no paper-desk change" in note
    assert "2134778031793140024" in _read(NOTE)
    assert "do not paste" in note


def test_oleksa_trader_note_pins_the_checked_arithmetic() -> None:
    note = _read(NOTE)
    folded = _fold(NOTE)
    assert "29.6605" in folded
    assert "2,866.05%" in note
    assert "85.7143%" in note
    assert "60% of free cash" in folded
    assert "$1,150" in note
    assert "$1,186.42" in note
    assert "referral" in folded
    assert "$127,340" in note
    assert "-18%" in note


def test_oleksa_trader_note_is_linked_everywhere() -> None:
    assert SLUG.casefold() in _fold("GET_STARTED.md")
    assert SLUG.casefold() in _fold("research/notes/README.md")
    learnings = _fold("LEARNINGS.md")
    assert "@oleksa_trader" in learnings
    assert "observe only" in learnings
