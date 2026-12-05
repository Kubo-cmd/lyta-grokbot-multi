"""Deterministic, LLM-free pre-tool guard for the LYTA paper desk.

The guard is a pure policy engine. It takes a tool name and an argument
mapping and returns a :class:`Decision`. It never calls a model and never
touches the network. ``guard/policy.json`` is the source of truth.
"""
from __future__ import annotations

import json
import os
import re
import sys
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Mapping

LEVELS = ("shadow", "warn", "ask", "enforce")
_LEVEL_PRIORITY = {"shadow": 0, "warn": 1, "ask": 2, "enforce": 3}
_MATCH_MODES = {"path", "command", "content", "text"}


class PolicyError(ValueError):
    """Raised when a guard policy is malformed or self-conflicting."""


class GuardBlocked(RuntimeError):
    """Raised by :meth:`Guard.run_guarded` when an enforce rule blocks a call."""

    def __init__(self, decision: "Decision"):
        super().__init__(decision.message or "guard blocked tool call")
        self.decision = decision


class GuardAsk(RuntimeError):
    """Raised by :meth:`Guard.run_guarded` when an ask-level rule needs approval."""

    def __init__(self, decision: "Decision"):
        super().__init__(decision.message or "guard requires approval")
        self.decision = decision


@dataclass(frozen=True)
class Decision:
    """The result of a guard check."""

    tool: str
    args: dict[str, Any]
    level: str = "shadow"
    allowed: bool = True
    requires_approval: bool = False
    rule_id: str | None = None
    matched_rules: tuple[str, ...] = ()
    message: str = ""

    def to_dict(self, include_args: bool = False) -> dict[str, Any]:
        result: dict[str, Any] = {
            "tool": self.tool,
            "level": self.level,
            "allowed": self.allowed,
            "requires_approval": self.requires_approval,
            "rule_id": self.rule_id,
            "matched_rules": list(self.matched_rules),
            "message": self.message,
        }
        if include_args:
            result["args"] = self.args
        return result


@dataclass(frozen=True)
class Policy:
    """A validated policy."""

    default_mode: str
    allow: tuple[dict[str, Any], ...]
    rules: tuple[dict[str, Any], ...]
    description: str = ""


def _as_args(args: Mapping[str, Any] | str | None) -> dict[str, Any]:
    if args is None:
        return {}
    if isinstance(args, str):
        try:
            parsed = json.loads(args)
        except json.JSONDecodeError as exc:
            raise ValueError("args must be a JSON object or mapping") from exc
        if not isinstance(parsed, dict):
            raise ValueError("args JSON must be an object")
        return dict(parsed)
    if not isinstance(args, Mapping):
        raise ValueError("args must be a mapping or JSON object string")
    return dict(args)


def _text_for(rule: Mapping[str, Any], args: Mapping[str, Any]) -> str:
    match = rule.get("match", "text")
    if match == "path":
        return str(args.get("path", args.get("file", "")))
    if match == "command":
        return str(args.get("command", args.get("cmd", "")))
    if match == "content":
        return str(args.get("content", args.get("text", "")))
    # "text": include the common fields so code and command checks work.
    parts: list[str] = []
    for key in ("path", "file", "command", "cmd", "content", "text", "url", "script"):
        if key in args:
            parts.append(str(args[key]))
    return " ".join(parts)


def _rule_matches(rule: Mapping[str, Any], tool: str, args: Mapping[str, Any]) -> bool:
    tools = rule.get("tools")
    if tools is not None and tool not in tools:
        return False

    when = rule.get("when") or {}
    path = str(args.get("path", args.get("file", "")))
    command = str(args.get("command", args.get("cmd", "")))
    if "path" in when and not re.search(str(when["path"]), path, re.IGNORECASE):
        return False
    if "command" in when and not re.search(str(when["command"]), command, re.IGNORECASE):
        return False
    if "tool" in when and tool != str(when["tool"]):
        return False

    text = _text_for(rule, args)
    pattern = rule.get("pattern")
    if pattern is not None:
        try:
            if re.search(str(pattern), text, re.IGNORECASE | re.DOTALL) is None:
                return False
        except re.error as exc:
            raise PolicyError(
                f"rule {rule.get('id')!r} has an invalid regex: {exc}"
            ) from exc

    require_all = rule.get("require_all") or []
    if require_all and not all(item in text for item in require_all):
        return False

    require_any = rule.get("require_any") or []
    if require_any and not any(item in text for item in require_any):
        return False

    # "missing" is for should-be-present gates: the rule fires when any of
    # these required substrings is absent (e.g. PAPER ONLY / SIMULATION labels).
    missing = rule.get("missing") or []
    if missing and all(item in text for item in missing):
        return False

    if pattern is None and not require_all and not require_any and not missing:
        raise PolicyError(
            f"rule {rule.get('id')!r} needs a pattern, require_all, "
            "require_any, or missing"
        )
    return True


def _validate_policy(policy: Mapping[str, Any]) -> Policy:
    if not isinstance(policy, Mapping):
        raise PolicyError("policy must be a JSON object")
    version = policy.get("policy_version")
    if not isinstance(version, int) or version < 1:
        raise PolicyError("policy_version must be a positive integer")

    default_mode = policy.get("default_mode", "shadow")
    if default_mode not in LEVELS:
        raise PolicyError(f"default_mode must be one of {LEVELS}")

    allow = policy.get("allow", [])
    rules = policy.get("rules", [])
    if not isinstance(allow, list) or not isinstance(rules, list):
        raise PolicyError("allow and rules must be lists")

    validated: list[dict[str, Any]] = []
    seen: set[str] = set()
    for collection_name, collection in (("allow", allow), ("rules", rules)):
        for index, raw in enumerate(collection):
            if not isinstance(raw, Mapping):
                raise PolicyError(f"{collection_name}[{index}] must be an object")
            rule_id = raw.get("id")
            if not isinstance(rule_id, str) or not rule_id.strip():
                raise PolicyError(f"{collection_name}[{index}] is missing a non-empty id")
            if rule_id in seen:
                raise PolicyError(f"duplicate rule id: {rule_id!r}")
            seen.add(rule_id)

            mode = raw.get("mode", default_mode)
            if mode not in LEVELS:
                raise PolicyError(f"rule {rule_id!r} has invalid mode {mode!r}")

            match = raw.get("match", "text")
            if match not in _MATCH_MODES:
                raise PolicyError(f"rule {rule_id!r} has invalid match {match!r}")

            tools = raw.get("tools")
            if tools is not None:
                if (
                    not isinstance(tools, list)
                    or not all(isinstance(t, str) and t for t in tools)
                ):
                    raise PolicyError(
                        f"rule {rule_id!r} tools must be a list of non-empty strings"
                    )

            when = raw.get("when") or {}
            if not isinstance(when, Mapping):
                raise PolicyError(f"rule {rule_id!r} when must be an object")
            for key in ("path", "command"):
                if key in when and not isinstance(when[key], str):
                    raise PolicyError(
                        f"rule {rule_id!r} when.{key} must be a regex string"
                    )

            if "pattern" in raw and not isinstance(raw["pattern"], str):
                raise PolicyError(f"rule {rule_id!r} pattern must be a string")
            if "pattern" in raw:
                try:
                    re.compile(raw["pattern"])
                except re.error as exc:
                    raise PolicyError(
                        f"rule {rule_id!r} has an invalid regex: {exc}"
                    ) from exc

            for key in ("require_all", "require_any", "missing"):
                if key in raw and (
                    not isinstance(raw[key], list)
                    or not all(isinstance(item, str) for item in raw[key])
                ):
                    raise PolicyError(
                        f"rule {rule_id!r} {key} must be a list of strings"
                    )

            if (
                "pattern" not in raw
                and "require_all" not in raw
                and "require_any" not in raw
                and "missing" not in raw
            ):
                raise PolicyError(
                    f"rule {rule_id!r} needs a pattern, require_all, "
                    "require_any, or missing"
                )

            validated.append({**raw, "mode": mode, "match": match})

    return Policy(
        default_mode=default_mode,
        allow=tuple(validated[: len(allow)]),
        rules=tuple(validated[len(allow):]),
        description=str(policy.get("description", "")),
    )


def load_policy(path: str | os.PathLike[str]) -> Policy:
    """Load and validate a policy JSON file."""
    policy_path = Path(path)
    try:
        raw = json.loads(policy_path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise PolicyError(f"cannot read policy {policy_path}: {exc}") from exc
    except json.JSONDecodeError as exc:
        raise PolicyError(f"policy {policy_path} is not valid JSON: {exc}") from exc
    return _validate_policy(raw)


class Guard:
    """A deterministic pre-tool guard.

    Parameters
    ----------
    policy:
        A path to a policy JSON file or a policy mapping.
    mode:
        Optional global override: ``shadow``, ``warn``, ``ask`` or ``enforce``.
        When set, it overrides every rule's mode (useful for a shadow run).
    audit_path:
        Optional path for an append-only JSONL audit log.
    verbose:
        Print one line per decision to stderr.
    """

    def __init__(
        self,
        policy: str | os.PathLike[str] | Mapping[str, Any] | Policy,
        *,
        mode: str | None = None,
        audit_path: str | os.PathLike[str] | None = None,
        verbose: bool = False,
    ) -> None:
        if isinstance(policy, Policy):
            self.policy = policy
        elif isinstance(policy, Mapping):
            self.policy = _validate_policy(policy)
        else:
            self.policy = load_policy(policy)
        if mode is not None and mode not in LEVELS:
            raise PolicyError(f"mode must be one of {LEVELS}")
        self.mode = mode
        self.audit_path = Path(audit_path) if audit_path is not None else None
        self.verbose = verbose
        self.logs: list[dict[str, Any]] = []
        self._lock = threading.Lock()

    def _effective_mode(self, rule_mode: str) -> str:
        return self.mode if self.mode is not None else rule_mode

    def check(self, tool: str, args: Mapping[str, Any] | str | None = None) -> Decision:
        """Return a :class:`Decision` for *tool*/*args* without executing it."""
        args_dict = _as_args(args)
        tool = str(tool)

        allow_hit = next(
            (rule for rule in self.policy.allow if _rule_matches(rule, tool, args_dict)),
            None,
        )
        matched = [
            rule for rule in self.policy.rules if _rule_matches(rule, tool, args_dict)
        ]

        # An allow rule grants the operation, but it never overrides an enforce
        # rule: a paper-runner allow must not turn `python3 paper_run.py; import
        # solana` into a pass. Matching rules are always evaluated.
        if allow_hit is not None and not matched:
            return Decision(
                tool=tool,
                args=args_dict,
                level="allow",
                allowed=True,
                rule_id=allow_hit["id"],
                matched_rules=(allow_hit["id"],),
                message=allow_hit.get("description") or "Allowlisted by policy.",
            )

        if not matched:
            effective = self._effective_mode(self.policy.default_mode)
            return Decision(
                tool=tool,
                args=args_dict,
                level=effective,
                allowed=effective not in ("ask", "enforce"),
                requires_approval=effective == "ask",
                message=(
                    "No policy rule matched."
                    if effective in ("shadow", "warn")
                    else "No policy rule matched and the default mode blocks or asks."
                ),
            )

        best = max(matched, key=lambda rule: _LEVEL_PRIORITY[rule["mode"]])
        effective = self._effective_mode(best["mode"])
        rule_ids = tuple(rule["id"] for rule in matched)
        messages = [
            rule.get("message") or rule.get("description") or rule["id"]
            for rule in matched
        ]
        return Decision(
            tool=tool,
            args=args_dict,
            level=effective,
            allowed=effective not in ("ask", "enforce"),
            requires_approval=effective == "ask",
            rule_id=best["id"],
            matched_rules=rule_ids,
            message=" | ".join(dict.fromkeys(messages)),
        )

    def run_guarded(
        self,
        tool: str,
        args: Mapping[str, Any] | str | None,
        action: Callable[[], Any],
        *,
        approve: bool = False,
    ) -> Any:
        """Check *tool*/*args*, then run *action* if the decision allows it.

        A blocked call raises :class:`GuardBlocked` before *action* runs. An
        ask-level call raises :class:`GuardAsk` unless *approve* is true.
        """
        decision = self.check(tool, args)
        self._record(decision)
        if decision.allowed:
            return action()
        if decision.requires_approval and approve:
            return action()
        if decision.requires_approval:
            raise GuardAsk(decision)
        raise GuardBlocked(decision)

    def _record(self, decision: Decision) -> None:
        entry = {
            "tool": decision.tool,
            "level": decision.level,
            "allowed": decision.allowed,
            "requires_approval": decision.requires_approval,
            "rule_id": decision.rule_id,
            "matched_rules": list(decision.matched_rules),
            "message": decision.message,
        }
        with self._lock:
            self.logs.append(entry)
            if self.audit_path is not None:
                try:
                    self.audit_path.parent.mkdir(parents=True, exist_ok=True)
                    with self.audit_path.open("a", encoding="utf-8") as fh:
                        fh.write(json.dumps(entry, sort_keys=True) + "\n")
                except OSError:
                    pass
        if self.verbose:
            print(
                f"[guard] {decision.tool}: {decision.level} "
                f"rule={decision.rule_id or '-'} :: {decision.message}",
                file=sys.stderr,
            )