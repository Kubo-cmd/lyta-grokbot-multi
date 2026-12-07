"""Pre-tool hook entry point for the LYTA paper desk.

Reads a JSON object from stdin::

    {"tool": "file_write", "args": {"path": "trading_desk.html", "content": "..."}}

Prints the decision as JSON and exits 0 (allow), 2 (block), 3 (ask) or 4
(policy error). Hooks that prefer exceptions can use ``guard.guard.Guard``
directly; this wrapper exists for harness-agnostic wiring (CI, git hooks,
editor plugins).

No network, no model, no credentials: the guard is a pure policy check.
"""
from __future__ import annotations

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from guard.guard import Guard, PolicyError  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    mode = None
    policy = "guard/policy.json"
    args_json = None
    tool = None

    index = 0
    while index < len(argv):
        flag = argv[index]
        if flag in ("--mode", "-m"):
            index += 1
            mode = argv[index]
        elif flag in ("--policy", "-p"):
            index += 1
            policy = argv[index]
        elif flag in ("--tool", "-t"):
            index += 1
            tool = argv[index]
        elif flag in ("--json", "--quiet"):
            # The hook always prints JSON; accepted for harness compatibility.
            pass
        elif flag == "--args-json":
            index += 1
            args_json = argv[index]
        elif flag in ("-h", "--help"):
            print(__doc__)
            return 0
        else:
            print(f"unknown argument: {flag}", file=sys.stderr)
            return 4
        index += 1

    if args_json is None:
        try:
            payload = json.load(sys.stdin)
        except json.JSONDecodeError as exc:
            print(f"invalid JSON on stdin: {exc}", file=sys.stderr)
            return 4
        tool = tool or payload.get("tool")
        args = payload.get("args", payload.get("tool_input", {}))
    else:
        try:
            args = json.loads(args_json)
        except json.JSONDecodeError as exc:
            print(f"invalid --args-json: {exc}", file=sys.stderr)
            return 4

    if not tool:
        print("missing tool name", file=sys.stderr)
        return 4

    try:
        guard = Guard(policy, mode=mode)
    except PolicyError as exc:
        print(json.dumps({"ok": False, "error": str(exc)}))
        return 4

    decision = guard.check(tool, args)
    payload_out = decision.to_dict(include_args=False)
    payload_out["ok"] = decision.allowed and not decision.requires_approval
    print(json.dumps(payload_out, sort_keys=True))

    if decision.allowed and not decision.requires_approval:
        return 0
    if decision.requires_approval:
        return 3
    return 2


if __name__ == "__main__":
    raise SystemExit(main())