#!/usr/bin/env python3
"""CLI for the LYTA deterministic pre-tool guard.

Examples:
    python3 -m guard.cli --tool shell --args '{"command":"import solana"}'
    python3 -m guard.cli --tool file_write --args '{"path":"trading_desk.html","content":"x"}'
    python3 -m guard.cli --tool shell --args '{"command":"import solana"}' --mode shadow

Exit codes: 0 allow, 2 block, 3 ask, 4 policy error.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .guard import Guard, PolicyError


def _build_parser() -> argparse.ArgumentParser:
    default_policy = Path(__file__).resolve().parent / "policy.json"
    parser = argparse.ArgumentParser(
        prog="python3 -m guard.cli",
        description="Check a tool call against the LYTA paper-only guard.",
    )
    parser.add_argument(
        "--tool",
        required=True,
        help="Tool name: shell, file_write, file_read, subprocess, http, ...",
    )
    parser.add_argument(
        "--args",
        default="{}",
        help="JSON object with tool arguments, e.g. '{\"command\":\"ls\"}'",
    )
    parser.add_argument(
        "--policy",
        default=str(default_policy),
        help="Path to the policy JSON file.",
    )
    parser.add_argument(
        "--mode",
        choices=("shadow", "warn", "ask", "enforce"),
        default=None,
        help="Override the policy mode for every rule.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print the full Decision as JSON (arguments redacted).",
    )
    parser.add_argument(
        "--approve",
        action="store_true",
        help="Treat an ask-level decision as approved (hook testing).",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    try:
        guard = Guard(args.policy, mode=args.mode)
        decision = guard.check(args.tool, args.args)
    except (PolicyError, ValueError) as exc:
        print(f"policy error: {exc}", file=sys.stderr)
        return 4

    if args.json:
        print(json.dumps(decision.to_dict(), indent=2, sort_keys=True))
    else:
        if decision.allowed and decision.requires_approval:
            status = "APPROVED" if args.approve else "ASK"
        elif decision.allowed:
            status = "ALLOW"
        else:
            status = "BLOCK"
        print(
            f"{status} tool={decision.tool} "
            f"rule={decision.rule_id or '-'} :: {decision.message}"
        )

    if decision.allowed:
        if decision.requires_approval and not args.approve:
            return 3
        return 0
    if decision.requires_approval and not args.approve:
        return 3
    return 2


if __name__ == "__main__":
    raise SystemExit(main())