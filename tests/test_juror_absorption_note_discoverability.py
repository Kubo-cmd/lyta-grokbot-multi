"""Discoverability and integrity guard for the 0xGenAi/Hrundel75 note.

The 0xGenAi post is a self-reported 43x anecdote with no ledger. The
Hrundel75 post is a video-only summary of a 5-agent absorption desk. The
note adopts the review rubric / sell-test gate / leave-one-out veto / journal
ideas, but records two repo data-path gaps: HolderConcentrationBot reads only
fee/age, and RealMarketBuilder.from_pair overwrites observed holders/top10/dev/
age with fabricated defaults. This test keeps the note linked and pins the
evidence so a later edit cannot silently drop the caveats.
"""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NOTE = "research/notes/2026-12-14-0xgenai-hrundel75-jurors-absorption.md"
SLUG = "2026-12-14-0xgenai-hrundel75-jurors-absorption.md"


def _read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def _fold(rel: str) -> str:
    return " ".join(_read(rel).casefold().split())


def test_juror_absorption_note_exists_and_is_observe_only() -> None:
    note = _fold(NOTE)
    assert "observation only" in note
    assert "no paper code change" in note
    assert "2131456227590705183" in _read(NOTE)
    assert "2132666155454095361" in _read(NOTE)


def test_juror_absorption_note_pins_the_data_path_gaps() -> None:
    note = _read(NOTE)
    folded = _fold(NOTE)
    assert "holderconcentrationbot" in folded
    assert "realmarketbuilder" in folded
    assert "out: 5" in note
    assert "holders out: 200" in note
    assert "top10 out: 20.0" in note
    assert "dev out: 3.0" in note
    assert "[] []" in note
    assert "64/64" in note
    assert "age_minutes" in note
    assert "holder_addresses" in note
    assert "buyer_wallets" in note


def test_juror_absorption_note_is_linked_everywhere() -> None:
    assert SLUG.casefold() in _fold("GET_STARTED.md")
    assert SLUG.casefold() in _fold("research/notes/README.md")
    learnings = _fold("LEARNINGS.md")
    assert "## 10. @0xgenai" in learnings
    assert "observe only" in learnings
    assert "the 11a code batch is implemented" in learnings
    assert "289 passed" in learnings


def test_juror_absorption_note_pins_the_adopt_reject_split() -> None:
    folded = _fold(NOTE)
    note = _read(NOTE)
    assert "leave-one-out" in folded
    assert "sell-test gate" in folded
    assert "43x" in folded
    assert "67.39%" in note
    assert "no paper code change" in folded
    assert "do not add 5 new voters" in folded
