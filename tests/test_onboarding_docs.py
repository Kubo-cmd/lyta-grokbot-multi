"""Onboarding/docs regression tests.

These guard the quick-start paths that were stale after the 7/12 Phase 2
freeze. They are intentionally small and read-only: no trading, no network,
no wallet.
"""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def test_get_started_uses_active_simulator():
    """The local quick start must point at the frozen 7/12 simulator."""
    doc = _read("GET_STARTED.md")
    assert "paper_desk_simulator.py --collateral 6" in doc
    assert "pumpfun_desk_simulator.py --cycles" not in doc
    assert "7/12" in doc


def test_readme_phase2_uses_active_simulator():
    """The README Phase 2 quick start must not point at the legacy adapter."""
    doc = _read("README.md")
    assert "paper_desk_simulator.py --collateral 6" in doc
    assert "pumpfun_desk_simulator.py --paper-only --capital 100" not in doc


def test_pumpfun_prompt_quick_start_is_valid():
    """The ready-to-paste prompt must not use the legacy 100/600-SOL adapter."""
    prompt = _read("pumpfun_prompt.txt")
    assert "paper_desk_simulator.py --collateral 6" in prompt
    assert "pumpfun_desk_simulator.py --paper-only --capital 100" not in prompt
    assert "paper_run.py --minutes" not in prompt
    assert "7 of 12" in prompt
    assert "PAPER APPARATUS" in prompt


def test_adr_records_the_research_verdict():
    """The ADR must preserve the process/signal split and the spec caveat."""
    adr = _read("research/x20/ADR-001.md")
    assert "1 adopt" in adr or "Adopt (1)" in adr
    assert "0.05 SOL" in adr
    assert "5+ bot consensus" in adr or "5 of 12" in adr
    assert "no verified" in adr.lower() or "reproducible trading edge" in adr.lower()
    assert "observation only" in adr.lower()


def test_research_notes_are_indexed_and_discoverable():
    """The latest learnings must be linked from onboarding and the summary."""
    note = "research/notes/yuruyurau-2026-12-05.md"
    assert note in _read("GET_STARTED.md")
    assert "yuruyurau-2026-12-05.md" in _read("research/notes/README.md")
    agent_note = "research/notes/agent-desktop-2026-12-04.md"
    assert agent_note in _read("GET_STARTED.md")
    assert "agent-desktop-2026-12-04.md" in _read("research/notes/README.md")
    assert "agent-desktop" in _read("LEARNINGS.md").lower()
    assert "1 adopt / 7 adapt / 6 observe / 6 reject" in _read("LEARNINGS.md")


def test_kaiju_animation_note_is_indexed_and_discoverable():
    """The latest animation-list note must be linked from onboarding and the summary."""
    note = "research/notes/2026-12-04-kaijucode-animation-repos.md"
    assert note in _read("GET_STARTED.md")
    assert "2026-12-04-kaijucode-animation-repos.md" in _read("research/notes/README.md")
    assert "19 unique" in _read(note)
    assert "kaijucode" in _read("LEARNINGS.md").lower()
