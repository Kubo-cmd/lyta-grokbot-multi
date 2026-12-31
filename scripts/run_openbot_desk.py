#!/usr/bin/env python3
"""Drive the LYTA paper desk through the OpenBot 0.6.1 HTTP server.

Paper only. This runner never imports a wallet, signs a transaction, or sends a
real order. It starts the local OpenBot server (unless --openbot-url is given),
waits for /api/health, and posts agent:invoke messages for lyta-grok-desk on a
fixed interval. The plugin fetches live DexScreener data and writes the paper
book and dashboard state through scripts/openbot_desk_bridge.py.

Usage:
    python scripts/run_openbot_desk.py --once
    python scripts/run_openbot_desk.py --interval 5 --fresh
"""

from __future__ import annotations

import argparse
import json
import os
import signal
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
OPENBOT_BIN = "/opt/homebrew/bin/openbot"
AGENT_ID = "lyta-grok-desk"
CHANNEL_ID = "lyta-paper-desk"
OPENBOT_VERSION = "0.6.1"


def wait_for_health(base_url: str, timeout: float = 30.0) -> bool:
    """Wait until the OpenBot server answers GET /api/health."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            request = urllib.request.Request(base_url.rstrip("/") + "/api/health")
            with urllib.request.urlopen(request, timeout=2) as response:
                payload = json.loads(response.read().decode("utf-8"))
            if isinstance(payload, dict):
                return True
        except (OSError, ValueError):
            pass
        time.sleep(0.25)
    return False


def publish(base_url: str, reset: bool, timeout: float = 30.0) -> Any:
    """Invoke the desk agent once through OpenBot's HTTP control plane."""
    body = json.dumps(
        {
            "type": "agent:invoke",
            "data": {
                "agentId": AGENT_ID,
                "writeState": True,
                "reset": reset,
            },
        }
    ).encode("utf-8")
    request = urllib.request.Request(
        base_url.rstrip("/") + "/api/publish",
        data=body,
        headers={
            "Content-Type": "application/json",
            "x-openbot-agent-id": AGENT_ID,
            "x-openbot-channel-id": CHANNEL_ID,
        },
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        raw = response.read().decode("utf-8")
    try:
        return json.loads(raw)
    except ValueError:
        return {"raw": raw}


def build_child_env(base_url: str, grok_router: bool, grok_router_url: str) -> dict[str, str]:
    env = os.environ.copy()
    env.update(
        {
            "LYTA_REPO_ROOT": str(REPO_ROOT),
            "LYTA_PYTHON": sys.executable,
            "LYTA_OPENBOT_WRITE_STATE": "1",
            "LYTA_OPENBOT_VERSION": OPENBOT_VERSION,
            "LYTA_OPENBOT_URL": base_url,
            "LYTA_GROK_ROUTER_ENABLED": "1" if grok_router else "0",
            "LYTA_GROK_ROUTER_URL": grok_router_url,
        }
    )
    return env


def spawn_openbot(port: int, env: dict[str, str]) -> subprocess.Popen[bytes]:
    return subprocess.Popen(
        [OPENBOT_BIN, "start", "--port", str(port)],
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def summarize(response: Any) -> dict[str, Any]:
    if not isinstance(response, dict):
        return {"ok": True}
    output = response.get("output")
    if isinstance(output, str) and output.strip():
        return {"ok": True, "output": output.strip()[-4000:]}
    return {"ok": True}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Run the LYTA paper desk through OpenBot 0.6.1 (paper only)."
    )
    parser.add_argument("--port", type=int, default=4132, help="OpenBot server port")
    parser.add_argument(
        "--openbot-url",
        default=None,
        help="use an existing server instead of starting /opt/homebrew/bin/openbot",
    )
    parser.add_argument("--interval", type=float, default=5.0, help="seconds between ticks")
    parser.add_argument("--once", action="store_true", help="run one tick and exit")
    parser.add_argument(
        "--fresh", action="store_true", help="reset the paper book on the first tick"
    )
    parser.add_argument(
        "--grok-router", action="store_true", help="enable the optional Grok Bot router"
    )
    parser.add_argument("--grok-router-url", default="", help="Grok Bot router URL when enabled")
    args = parser.parse_args(argv)

    base_url = args.openbot_url or f"http://127.0.0.1:{args.port}"
    child: subprocess.Popen[bytes] | None = None
    stopped = False

    def _stop(_signum: int, _frame: object) -> None:
        nonlocal stopped
        stopped = True

    signal.signal(signal.SIGTERM, _stop)
    signal.signal(signal.SIGINT, _stop)

    if args.openbot_url is None:
        child = spawn_openbot(
            args.port, build_child_env(base_url, args.grok_router, args.grok_router_url)
        )

    try:
        if not wait_for_health(base_url):
            print(f"OpenBot server is not healthy at {base_url}", file=sys.stderr)
            return 1

        tick = 0
        while not stopped:
            tick += 1
            try:
                response = publish(base_url, reset=args.fresh and tick == 1)
            except (OSError, ValueError) as exc:
                print(f"OpenBot publish failed: {exc}", file=sys.stderr)
                return 1
            print(json.dumps(summarize(response)), flush=True)
            if args.once:
                break
            deadline = time.monotonic() + max(args.interval, 0.1)
            while not stopped and time.monotonic() < deadline:
                time.sleep(min(0.25, max(0.0, deadline - time.monotonic())))
    finally:
        if child is not None:
            child.terminate()
            try:
                child.wait(timeout=10)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait(timeout=5)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
