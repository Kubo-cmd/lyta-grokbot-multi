"""Discoverability and integrity guard for the @rgk_degen 12-agent note.

The post claims a 12-agent, zero-touch $1 -> $40,937.09 run. The note is
observation-only and records the internal inconsistencies (the +2,431% label,
the 69.0% vs 90% companion win rate, and the 0.269 SOL vs 44.82 SOL loop total).
This test keeps the note linked from onboarding and the index, and pins the key
checks so a later edit cannot silently turn the post into an action or drop the
caveats.
"""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NOTE = "research/notes/2026-12-06-rgk-degen-grokbot-gain.md"


def _read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def test_rgk_degen_note_exists_and_is_observe_only() -> None:
    note = _read(NOTE)
    assert "12-agent" in note
    assert "40,937.09" in note
    assert "Observe only" in note
    assert "No paper-desk change" in note


def test_rgk_degen_note_pins_the_checked_arithmetic() -> None:
    note = _read(NOTE)
    assert "+2,331.00%" in note
    assert "69.0%" in note
    assert "0.269 SOL" in note
    assert "44.82" in note


def test_rgk_degen_note_is_linked_everywhere() -> None:
    assert NOTE in _read("GET_STARTED.md")
    assert "2026-12-06-rgk-degen-grokbot-gain.md" in _read("research/notes/README.md")
    learnings = _read("LEARNINGS.md")
    assert "@rgk_degen 12-agent" in learnings
    assert "Observe only" in learnings
