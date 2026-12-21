"""Issue #5 — durable kill switch. Fixture-only, not wired."""

from __future__ import annotations

from pathlib import Path

import pytest

from lyta_kill_switch import DECLARATION, WIRED_INTO_RUNNER, DurableKillSwitch
from lyta_realized_ledger import KillSwitch


def test_missing_file_starts_halted(tmp_path: Path) -> None:
    path = tmp_path / "kill.json"
    switch = DurableKillSwitch(path)
    assert path.exists()
    assert switch.is_armed() is False
    assert switch.state() == "halted"
    assert switch.reason() == "uninitialized"
    assert WIRED_INTO_RUNNER is False
    assert "observation only" in DECLARATION


def test_stand_down_persists_across_restart(tmp_path: Path) -> None:
    path = tmp_path / "kill.json"
    first = DurableKillSwitch(path)
    first.arm("desk_ready", explicit=True)
    assert first.is_armed() is True
    first.halt("stand_down")
    restarted = DurableKillSwitch(path)
    assert restarted.is_armed() is False
    assert restarted.state() == "halted"
    assert restarted.reason() == "stand_down"
    gate = restarted.check_before_order(safety_ok=True, feed_ok=True)
    assert gate.allowed is False


def test_silent_rearm_is_rejected(tmp_path: Path) -> None:
    switch = DurableKillSwitch(tmp_path / "kill.json")
    with pytest.raises(PermissionError):
        switch.arm("oops")
    assert switch.is_armed() is False


def test_unknown_safety_and_missing_feed_halt(tmp_path: Path) -> None:
    switch = DurableKillSwitch(tmp_path / "kill.json")
    switch.arm("desk_ready", explicit=True)
    unknown = switch.check_before_order(safety_ok=None, feed_ok=True)
    assert unknown.allowed is False
    assert unknown.reason == "unknown_safety"
    assert switch.is_armed() is False
    switch.arm("desk_ready", explicit=True)
    missing = switch.check_before_retry(safety_ok=True, feed_ok=None)
    assert missing.allowed is False
    assert missing.reason == "missing_feed"
    assert switch.is_armed() is False


def test_failed_safety_halts_and_blocks_retry(tmp_path: Path) -> None:
    switch = DurableKillSwitch(tmp_path / "kill.json")
    switch.arm("desk_ready", explicit=True)
    failed = switch.check_before_order(safety_ok=False)
    assert failed.allowed is False
    assert failed.reason == "failed_safety"
    retry = switch.check_before_retry(safety_ok=True, feed_ok=True)
    assert retry.allowed is False
    assert switch.state() == "halted"


def test_corrupt_state_fails_closed(tmp_path: Path) -> None:
    path = tmp_path / "kill.json"
    path.write_text("{not json", encoding="utf-8")
    switch = DurableKillSwitch(path)
    assert switch.is_armed() is False
    assert switch.reason() == "corrupt_state"


def test_ledger_in_memory_killswitch_is_untouched() -> None:
    ledger_switch = KillSwitch()
    assert ledger_switch.tripped is False
    assert not hasattr(ledger_switch, "path")


def test_armed_with_good_safety_allows_order(tmp_path: Path) -> None:
    switch = DurableKillSwitch(tmp_path / "kill.json")
    switch.arm("desk_ready", explicit=True)
    gate = switch.check_before_order(safety_ok=True, feed_ok=True)
    assert gate.allowed is True
    assert gate.state == "armed"


def test_unknown_and_non_object_state_fail_closed(tmp_path: Path) -> None:
    unknown = tmp_path / "unknown.json"
    unknown.write_text('{"state":"maybe","reason":"x"}', encoding="utf-8")
    switch = DurableKillSwitch(unknown)
    assert switch.is_armed() is False
    assert switch.reason() == "unknown_state"
    listed = tmp_path / "list.json"
    listed.write_text("[1]", encoding="utf-8")
    listed_switch = DurableKillSwitch(listed)
    assert listed_switch.reason() == "corrupt_state"
