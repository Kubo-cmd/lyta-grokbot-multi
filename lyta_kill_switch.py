"""Issue #5 — durable file-backed kill switch.

Fixture-only. Not wired into any runner. Missing files, unknown safety, and
failed checks halt. Restart cannot silently re-arm.

Separate from lyta_realized_ledger.KillSwitch (in-memory, used by replay).

This run is observation only. No trades executed.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

DECLARATION = "This run is observation only. No trades executed."
WIRED_INTO_RUNNER = False
ARMED = "armed"
HALTED = "halted"
_VALID_STATES = frozenset({ARMED, HALTED})


@dataclass(frozen=True)
class OrderGate:
    allowed: bool
    state: str
    reason: str


class DurableKillSwitch:
    """Authoritative halted/armed state persisted on disk."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        if not self.path.exists():
            self._persist(HALTED, "uninitialized")
        else:
            self._reload()

    def _persist(self, state: str, reason: str) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(
            {"state": state, "reason": reason}, sort_keys=True, separators=(",", ":")
        )
        tmp = self.path.with_name(self.path.name + ".tmp")
        tmp.write_text(payload, encoding="utf-8")
        tmp.replace(self.path)
        self._state = state
        self._reason = reason

    def _reload(self) -> None:
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError, UnicodeError):
            self._persist(HALTED, "corrupt_state")
            return
        if not isinstance(raw, dict):
            self._persist(HALTED, "corrupt_state")
            return
        state = str(raw.get("state") or "")
        reason = str(raw.get("reason") or "unspecified")
        if state not in _VALID_STATES:
            self._persist(HALTED, "unknown_state")
            return
        self._state = state
        self._reason = reason

    def state(self) -> str:
        self._reload()
        return self._state

    def reason(self) -> str:
        self._reload()
        return self._reason

    def is_armed(self) -> bool:
        return self.state() == ARMED

    def halt(self, reason: str) -> None:
        self._persist(HALTED, reason)

    def arm(self, reason: str, *, explicit: bool = False) -> None:
        if not explicit:
            raise PermissionError("kill switch cannot be re-armed silently")
        self._persist(ARMED, reason)

    def check_before_order(
        self,
        *,
        safety_ok: bool | None,
        feed_ok: bool | None = True,
    ) -> OrderGate:
        self._reload()
        if feed_ok is not True:
            self.halt("missing_feed")
            return OrderGate(allowed=False, state=HALTED, reason="missing_feed")
        if safety_ok is not True:
            reason = "unknown_safety" if safety_ok is None else "failed_safety"
            self.halt(reason)
            return OrderGate(allowed=False, state=HALTED, reason=reason)
        if self._state != ARMED:
            return OrderGate(allowed=False, state=self._state, reason=self._reason)
        return OrderGate(allowed=True, state=ARMED, reason=self._reason)

    def check_before_retry(
        self,
        *,
        safety_ok: bool | None,
        feed_ok: bool | None = True,
    ) -> OrderGate:
        return self.check_before_order(safety_ok=safety_ok, feed_ok=feed_ok)
