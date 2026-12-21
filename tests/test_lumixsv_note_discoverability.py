"""Discoverability and integrity guard for the @lumixsv GrokBot prompt note.

The post is a self-reported 89.623x / 16-of-17 anecdote with only two itemized
trades. The note is observation-only. This test keeps the note linked and pins
the OSTR arithmetic plus the missing-ledger caveats so a later edit cannot
silently turn the post into an action or drop the caveats.
"""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NOTE = "research/notes/2026-12-20-lumixsv-grokbot-prompt-claim.md"
SLUG = "2026-12-20-lumixsv-grokbot-prompt-claim.md"


def _read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def _fold(rel: str) -> str:
    return " ".join(_read(rel).casefold().split())


def test_lumixsv_note_exists_and_is_observe_only() -> None:
    note = _fold(NOTE)
    assert "observe only" in note
    assert "no paper-desk change" in note
    assert "2134629899507740854" in _read(NOTE)
    assert "do not paste" in note


def test_lumixsv_note_pins_the_checked_arithmetic() -> None:
    note = _read(NOTE)
    folded = _fold(NOTE)
    assert "89.623" in folded
    assert "8,862.30%" in note
    assert "94.1176%" in note
    assert "40.92%" in note
    assert "$44.46" in note
    assert "$2,369.08" in note
    assert "23,278" in note
    assert "23,261" in note
    assert "x18" in folded or "x 18" in folded
    assert "30% trail" in folded or "30% trail after x2" in folded


def test_lumixsv_note_is_linked_everywhere() -> None:
    assert SLUG.casefold() in _fold("GET_STARTED.md")
    assert SLUG.casefold() in _fold("research/notes/README.md")
    learnings = _fold("LEARNINGS.md")
    assert "@lumixsv" in learnings
    assert "observe only" in learnings
