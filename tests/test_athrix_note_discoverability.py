"""Discoverability guard for the Athrix / ObsidianUI note.

The note records an unverified "this is open source" claim and is observe-only.
This test keeps it linked from onboarding and the index, and pins the verdict so
a later edit cannot silently turn it into an action or drop the caveat.
"""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NOTE = "research/notes/athrix-codes-2026-12-06.md"


def _read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def test_athrix_note_exists_and_states_observe_only() -> None:
    note = _read(NOTE)
    assert "ObsidianUI" in note
    assert "no repo change" in note.lower()
    assert "does not show a repo url, license" in note.lower()


def test_athrix_note_is_linked_everywhere() -> None:
    assert NOTE in _read("GET_STARTED.md")
    assert "athrix-codes-2026-12-06.md" in _read("research/notes/README.md")
    learnings = _read("LEARNINGS.md")
    assert "ObsidianUI" in learnings
    assert "observe only" in learnings.lower()
    assert "no repo change" in learnings.lower()
