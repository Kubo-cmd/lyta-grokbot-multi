"""Durable, fail-closed kill switch for the LYTA paper desk.

Design contract (issue #5 scope):
- Two states: ARMED and HALTED. Entries (and entry retries) are allowed
  only while ARMED. Exits are always allowed: the switch must never trap
  an open position.
- Missing, corrupt, or invalid state reads as HALTED. A fresh install is
  halted until a human explicitly arms it.
- Trips latch. A trip survives restarts and survives the triggering
  condition clearing. Only an explicit manual arm() with a reason and an
  identified operator clears it; automated sources cannot re-arm.
- State is one JSON file, written atomically (temp file + fsync +
  os.replace) so a crash mid-write cannot produce a torn file that a
  reader might misread as ARMED.

This module is paper-mode infrastructure. It places no orders and holds
no credentials; a future live execution boundary must call the same
assert_allowed("entry") check immediately before every order and retry.
"""

from __future__ import annotations

import argparse
import contextlib
import json
import os
import sys
import tempfile
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path

STATE_VERSION = 1
DEFAULT_RELATIVE_PATH = Path(".paper") / "kill_switch.json"
ENV_PATH_VAR = "LYTA_KILL_SWITCH_PATH"

# Operators that may trip the switch but must never re-arm it.
AUTOMATED_OPERATORS = frozenset({"risk_agent", "auto", "system", "cron"})

ENTRY_ACTIONS = frozenset({"entry", "retry"})
EXIT_ACTIONS = frozenset({"exit"})


class SwitchState(StrEnum):
    ARMED = "ARMED"
    HALTED = "HALTED"


class EntriesHalted(RuntimeError):
    """Raised when an entry is attempted while the switch is not ARMED."""

    def __init__(self, state: KillSwitchState):
        self.state = state
        super().__init__(
            f"entries halted: {state.reason} (source={state.source}, sequence={state.sequence})"
        )


@dataclass(frozen=True)
class KillSwitchState:
    state: SwitchState
    reason: str
    source: str
    updated_by: str
    updated_at: str  # ISO 8601, UTC
    sequence: int
    version: int = STATE_VERSION

    @property
    def armed(self) -> bool:
        return self.state is SwitchState.ARMED

    def to_json(self) -> str:
        data = asdict(self)
        data["state"] = self.state.value
        return json.dumps(data, indent=2, sort_keys=True) + "\n"


def _now_iso() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def _halted(reason: str, source: str = "kill_switch") -> KillSwitchState:
    return KillSwitchState(
        state=SwitchState.HALTED,
        reason=reason,
        source=source,
        updated_by="kill_switch",
        updated_at=_now_iso(),
        sequence=0,
    )


def default_path() -> Path:
    override = os.environ.get(ENV_PATH_VAR)
    return Path(override) if override else DEFAULT_RELATIVE_PATH


class KillSwitch:
    def __init__(self, path: Path | str | None = None):
        self.path = Path(path) if path is not None else default_path()

    # -- reading -------------------------------------------------------

    def read(self) -> KillSwitchState:
        """Return the persisted state, or HALTED if it cannot be trusted."""
        try:
            raw = self.path.read_text(encoding="utf-8")
        except FileNotFoundError:
            return _halted("state_missing: switch has never been armed")
        except OSError as exc:
            return _halted(f"state_unreadable: {exc.__class__.__name__}")

        try:
            data = json.loads(raw)
        except (json.JSONDecodeError, ValueError):
            return _halted("state_corrupt: not valid JSON")

        state = self._validate(data)
        if state is None:
            return _halted("state_invalid: schema check failed")
        return state

    @staticmethod
    def _validate(data: object) -> KillSwitchState | None:
        if not isinstance(data, dict):
            return None
        if data.get("version") != STATE_VERSION:
            return None
        try:
            state = SwitchState(data["state"])
        except (KeyError, ValueError):
            return None
        for field in ("reason", "source", "updated_by", "updated_at"):
            if not isinstance(data.get(field), str) or not data[field]:
                return None
        sequence = data.get("sequence")
        if not isinstance(sequence, int) or isinstance(sequence, bool) or sequence < 0:
            return None
        return KillSwitchState(
            state=state,
            reason=data["reason"],
            source=data["source"],
            updated_by=data["updated_by"],
            updated_at=data["updated_at"],
            sequence=sequence,
        )

    # -- checking ------------------------------------------------------

    def allowed(self, action: str) -> bool:
        """Exits always allowed; entries/retries only while ARMED."""
        if action in EXIT_ACTIONS:
            return True
        if action in ENTRY_ACTIONS:
            return self.read().armed
        raise ValueError(f"unknown action: {action!r} (expected entry, retry, or exit)")

    def assert_allowed(self, action: str) -> KillSwitchState:
        """Gate to call immediately before every order and every retry.

        Re-reads state from disk on every call, so a trip that lands
        mid-loop blocks the next signal, not just the next run.
        """
        if action in EXIT_ACTIONS:
            return self.read()
        if action not in ENTRY_ACTIONS:
            raise ValueError(f"unknown action: {action!r} (expected entry, retry, or exit)")
        state = self.read()
        if not state.armed:
            raise EntriesHalted(state)
        return state

    # -- writing -------------------------------------------------------

    def trip(self, *, reason: str, source: str, updated_by: str) -> KillSwitchState:
        """Latch the switch HALTED. First trip wins: an already-halted
        switch keeps its original reason and sequence."""
        if not reason.strip():
            raise ValueError("trip requires a non-empty reason")
        current = self.read()
        if not current.armed and current.sequence > 0:
            return current
        new = KillSwitchState(
            state=SwitchState.HALTED,
            reason=reason.strip(),
            source=source,
            updated_by=updated_by,
            updated_at=_now_iso(),
            sequence=current.sequence + 1,
        )
        self._write(new)
        return new

    def arm(self, *, reason: str, updated_by: str) -> KillSwitchState:
        """Explicitly re-arm. Manual only: automated operators are refused,
        and both a reason and an identified operator are required."""
        if not reason.strip():
            raise ValueError("arm requires a non-empty reason")
        if not updated_by.strip():
            raise ValueError("arm requires an identified operator")
        if updated_by.strip().lower() in AUTOMATED_OPERATORS:
            raise PermissionError(
                f"{updated_by!r} may trip the switch but cannot re-arm it; "
                "re-arming is a manual decision"
            )
        current = self.read()
        if current.armed:
            return current
        new = KillSwitchState(
            state=SwitchState.ARMED,
            reason=reason.strip(),
            source="manual",
            updated_by=updated_by.strip(),
            updated_at=_now_iso(),
            sequence=current.sequence + 1,
        )
        self._write(new)
        return new

    def _write(self, state: KillSwitchState) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(
            dir=str(self.path.parent), prefix=".kill_switch.", suffix=".tmp"
        )
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write(state.to_json())
                fh.flush()
                os.fsync(fh.fileno())
            os.chmod(tmp_name, 0o600)
            os.replace(tmp_name, self.path)
        except BaseException:
            with contextlib.suppress(OSError):
                os.unlink(tmp_name)
            raise
        # Best-effort directory fsync so the rename itself is durable.
        try:
            dir_fd = os.open(str(self.path.parent), os.O_DIRECTORY)
            try:
                os.fsync(dir_fd)
            finally:
                os.close(dir_fd)
        except OSError:
            pass


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="LYTA kill switch (paper desk)")
    parser.add_argument("--path", default=None, help="state file path")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("status", help="print current state as JSON")
    trip = sub.add_parser("trip", help="latch the switch HALTED")
    trip.add_argument("--reason", required=True)
    trip.add_argument("--source", default="manual")
    trip.add_argument("--by", required=True)
    arm = sub.add_parser("arm", help="manually re-arm (human decision)")
    arm.add_argument("--reason", required=True)
    arm.add_argument("--by", required=True)
    args = parser.parse_args(argv)

    switch = KillSwitch(args.path)
    try:
        if args.command == "status":
            state = switch.read()
        elif args.command == "trip":
            state = switch.trip(reason=args.reason, source=args.source, updated_by=args.by)
        else:
            state = switch.arm(reason=args.reason, updated_by=args.by)
    except (ValueError, PermissionError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(state.to_json(), end="")
    return 0 if state.armed or args.command != "status" else 1


if __name__ == "__main__":
    raise SystemExit(main())
