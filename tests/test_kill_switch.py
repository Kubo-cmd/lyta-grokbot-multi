"""Tests for the kill-switch core. Run: python3 -m pytest test_kill_switch.py -q"""

import json
import os
import stat
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from kill_switch import EntriesHalted, KillSwitch, SwitchState, main  # noqa: E402


@pytest.fixture()
def switch(tmp_path):
    return KillSwitch(tmp_path / ".paper" / "kill_switch.json")


def arm(switch):
    return switch.arm(reason="operator reviewed desk", updated_by="kubo")


# -- fail-closed defaults ---------------------------------------------------


def test_missing_state_is_halted(switch):
    state = switch.read()
    assert state.state is SwitchState.HALTED
    assert "state_missing" in state.reason
    assert not switch.allowed("entry")


def test_corrupt_state_is_halted(switch):
    switch.path.parent.mkdir(parents=True)
    switch.path.write_text("{not json", encoding="utf-8")
    assert switch.read().state is SwitchState.HALTED
    assert not switch.allowed("entry")


@pytest.mark.parametrize(
    "payload",
    [
        {
            "version": 99,
            "state": "ARMED",
            "reason": "x",
            "source": "manual",
            "updated_by": "kubo",
            "updated_at": "2026-12-16T00:00:00+00:00",
            "sequence": 1,
        },
        {
            "version": 1,
            "state": "MAYBE",
            "reason": "x",
            "source": "manual",
            "updated_by": "kubo",
            "updated_at": "2026-12-16T00:00:00+00:00",
            "sequence": 1,
        },
        {
            "version": 1,
            "state": "ARMED",
            "reason": "",
            "source": "manual",
            "updated_by": "kubo",
            "updated_at": "2026-12-16T00:00:00+00:00",
            "sequence": 1,
        },
        {
            "version": 1,
            "state": "ARMED",
            "reason": "x",
            "source": "manual",
            "updated_by": "kubo",
            "updated_at": "2026-12-16T00:00:00+00:00",
            "sequence": -1,
        },
        ["ARMED"],
    ],
)
def test_invalid_state_is_halted(switch, payload):
    switch.path.parent.mkdir(parents=True)
    switch.path.write_text(json.dumps(payload), encoding="utf-8")
    assert switch.read().state is SwitchState.HALTED
    with pytest.raises(EntriesHalted):
        switch.assert_allowed("entry")


# -- arm / trip lifecycle ---------------------------------------------------


def test_arm_then_entry_allowed(switch):
    state = arm(switch)
    assert state.armed and state.sequence == 1
    assert switch.allowed("entry")
    assert switch.assert_allowed("retry").armed


def test_trip_latches_across_restart(switch):
    arm(switch)
    switch.trip(reason="collateral floor breached", source="risk_agent", updated_by="risk_agent")
    # A fresh instance (new process / restart) sees the same halt.
    restarted = KillSwitch(switch.path)
    assert restarted.read().state is SwitchState.HALTED
    with pytest.raises(EntriesHalted):
        restarted.assert_allowed("entry")


def test_first_trip_reason_wins(switch):
    arm(switch)
    first = switch.trip(reason="manual halt", source="manual", updated_by="kubo")
    second = switch.trip(reason="later noise", source="risk_agent", updated_by="risk_agent")
    assert second.reason == "manual halt"
    assert second.sequence == first.sequence


def test_sequence_is_monotonic(switch):
    assert arm(switch).sequence == 1
    assert switch.trip(reason="halt", source="manual", updated_by="kubo").sequence == 2
    assert arm(switch).sequence == 3


def test_trip_from_missing_state_persists(switch):
    state = switch.trip(reason="precaution", source="manual", updated_by="kubo")
    assert state.sequence == 1
    assert KillSwitch(switch.path).read().reason == "precaution"


# -- re-arm discipline ------------------------------------------------------


@pytest.mark.parametrize("operator", ["risk_agent", "auto", "system", "cron", "Risk_Agent"])
def test_automated_operators_cannot_rearm(switch, operator):
    switch.trip(reason="halt", source="manual", updated_by="kubo")
    with pytest.raises(PermissionError):
        switch.arm(reason="all clear", updated_by=operator)
    assert not switch.allowed("entry")


def test_arm_requires_reason_and_operator(switch):
    with pytest.raises(ValueError):
        switch.arm(reason="  ", updated_by="kubo")
    with pytest.raises(ValueError):
        switch.arm(reason="reviewed", updated_by=" ")


def test_trip_requires_reason(switch):
    with pytest.raises(ValueError):
        switch.trip(reason="", source="manual", updated_by="kubo")


# -- enforcement semantics --------------------------------------------------


def test_exits_always_allowed(switch):
    # Even halted (or never armed), risk-reducing exits must not be trapped.
    assert switch.allowed("exit")
    switch.assert_allowed("exit")
    arm(switch)
    switch.trip(reason="halt", source="manual", updated_by="kubo")
    assert switch.allowed("exit")


def test_trip_mid_loop_blocks_next_signal(switch):
    arm(switch)
    opened = []
    for i in range(3):
        if i == 1:
            # Risk agent trips while the trader loop is running.
            KillSwitch(switch.path).trip(
                reason="consensus collapse", source="risk_agent", updated_by="risk_agent"
            )
        try:
            switch.assert_allowed("entry")  # re-reads state every call
            opened.append(i)
        except EntriesHalted:
            break
    assert opened == [0]


def test_unknown_action_rejected(switch):
    with pytest.raises(ValueError):
        switch.allowed("short")
    with pytest.raises(ValueError):
        switch.assert_allowed("short")


# -- persistence hygiene ----------------------------------------------------


def test_state_file_permissions_and_no_temp_leftovers(switch):
    arm(switch)
    mode = stat.S_IMODE(os.stat(switch.path).st_mode)
    assert mode == 0o600
    leftovers = [p.name for p in switch.path.parent.iterdir() if p.name != switch.path.name]
    assert leftovers == []


def test_env_path_override(tmp_path, monkeypatch):
    target = tmp_path / "elsewhere.json"
    monkeypatch.setenv("LYTA_KILL_SWITCH_PATH", str(target))
    assert KillSwitch().path == target


# -- CLI --------------------------------------------------------------------


def test_cli_round_trip(tmp_path, capsys):
    path = str(tmp_path / "ks.json")
    assert main(["--path", path, "status"]) == 1  # halted by default
    assert json.loads(capsys.readouterr().out)["state"] == "HALTED"

    assert main(["--path", path, "arm", "--reason", "reviewed", "--by", "kubo"]) == 0
    capsys.readouterr()
    assert main(["--path", path, "status"]) == 0
    capsys.readouterr()

    assert (
        main(["--path", path, "trip", "--reason", "stop", "--source", "manual", "--by", "kubo"])
        == 0
    )
    capsys.readouterr()
    assert main(["--path", path, "status"]) == 1


def test_cli_refuses_automated_rearm(tmp_path, capsys):
    path = str(tmp_path / "ks.json")
    assert main(["--path", path, "arm", "--reason", "all clear", "--by", "risk_agent"]) == 2
