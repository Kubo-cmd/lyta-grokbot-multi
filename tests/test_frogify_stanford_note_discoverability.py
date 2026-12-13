"""Discoverability and integrity guard for the @0xFrogify Stanford/GrokBot note.

The post wraps a real Stanford GSB 93%/600% mutual-fund backtest as a
crypto GrokBot paste. The note is observation-only. This test keeps the
note linked and pins the population/cadence/parking mismatches so a later
edit cannot silently turn the post into an action or drop the caveats.
"""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NOTE = "research/notes/2026-12-13-0xfrogify-stanford-grokbot.md"
SLUG = "2026-12-13-0xfrogify-stanford-grokbot.md"


def _read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def _fold(rel: str) -> str:
    return " ".join(_read(rel).casefold().split())


def test_frogify_note_exists_and_is_observe_only() -> None:
    note = _fold(NOTE)
    assert "observe only" in note
    assert "no paper-desk change" in note
    assert "2132151009371672939" in _read(NOTE)


def test_frogify_note_pins_the_stanford_mismatch() -> None:
    note = _read(NOTE)
    folded = _fold(NOTE)
    assert "93%" in note
    assert "600%" in note
    assert "$2.8 million" in note
    assert "$17.1 million" in note
    assert "6.107" in note
    assert "mutual fund managers" in folded
    assert "index fund" in folded
    assert "quarter" in folded
    assert "$10k/mo" in folded
    assert "do not paste" in folded or "do not execute" in folded


def test_frogify_note_is_linked_everywhere() -> None:
    assert SLUG.casefold() in _fold("GET_STARTED.md")
    assert SLUG.casefold() in _fold("research/notes/README.md")
    learnings = _fold("LEARNINGS.md")
    assert "@0xfrogify" in learnings
    assert "observe only" in learnings
