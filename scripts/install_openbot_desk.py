#!/usr/bin/env python3
"""Install the LYTA paper desk into a local OpenBot 0.6.x home.

OpenBot 0.6.x loads agents from ~/.openbot/agents/<name>/AGENT.md and loads
community plugins from ~/.openbot/plugins/<id>/dist/index.js. This script
builds the TypeScript sources, writes AGENT.md files, and copies the compiled
plugin. It does not start OpenBot, import wallets, or place trades.
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DESK = ROOT / "lyta-grok-desk"
DIST = DESK / "dist"

AGENTS = (
    ("lyta-grok-desk", "LYTA Desk", "12-agent memecoin paper desk runner."),
    ("lyta-grok-desk-scout", "LYTA Scout", "Narrative and rug signal checker."),
    ("lyta-grok-desk-filter", "LYTA Filter", "Bias-based memecoin signal filter."),
    ("lyta-grok-desk-analyst", "LYTA Analyst", "Rug, liquidity, and score evaluation."),
    ("lyta-grok-desk-pumpchaser", "LYTA Pumpchaser", "Catalyst chaser for strong 24h moves."),
    ("lyta-grok-desk-conviction", "LYTA Conviction", "Balance check on rug score and 24h change."),
    ("lyta-grok-desk-momentum", "LYTA Momentum", "Momentum collector for rising memecoins."),
    ("lyta-grok-desk-scalper", "LYTA Scalper", "High-volatility paper scalper."),
    ("lyta-grok-desk-contrarian", "LYTA Contrarian", "Downtrend opportunity finder."),
    ("lyta-grok-desk-trend", "LYTA Trend", "Trend follower on memecoin volume."),
    ("lyta-grok-desk-researcher", "LYTA Researcher", "Liquidity and rug-score research seat."),
    ("lyta-grok-desk-portfolio", "LYTA Portfolio", "Paper position sizing manager."),
    ("lyta-grok-desk-executor", "LYTA Executor", "Final paper micro-sizing executor."),
    ("grok-bot", "LYTA Grok Router", "Optional control-plane router for the paper desk."),
)


def agent_md(agent_id: str, name: str, description: str) -> str:
    return (
        "---\n"
        f"name: {name}\n"
        f"description: {description}\n"
        "plugins:\n"
        "  - id: lyta-desk\n"
        "---\n\n"
        f"You are {name} on the LYTA paper desk ({agent_id}).\n"
        "This desk is paper-only. Do not place real trades, import wallets, or sign transactions.\n"
        "Report the paper run log from the lyta-desk plugin.\n"
    )


def build_desk() -> None:
    bun = shutil.which("bun") or shutil.which("bunx")
    npx = shutil.which("npx")
    if (DESK / "node_modules" / "typescript").exists() and bun:
        subprocess.check_call(["bunx", "tsc"], cwd=DESK)
        return
    if npx:
        subprocess.check_call(["npx", "--yes", "tsc"], cwd=DESK)
        return
    raise SystemExit("Need bunx or npx to compile lyta-grok-desk TypeScript sources.")


def install(base_dir: Path) -> None:
    plugin_dist = base_dir / "plugins" / "lyta-desk" / "dist"
    agents_dir = base_dir / "agents"
    plugin_dist.mkdir(parents=True, exist_ok=True)
    agents_dir.mkdir(parents=True, exist_ok=True)

    compiled_plugin = DIST / "openbot" / "plugin.js"
    if not compiled_plugin.is_file():
        raise SystemExit(f"missing compiled plugin: {compiled_plugin}")

    for src in DIST.glob("*.js"):
        if src.name == "index.js":
            shutil.copy2(src, plugin_dist / "desk_run.js")
        else:
            shutil.copy2(src, plugin_dist / src.name)
    plugin_text = (
        compiled_plugin.read_text(encoding="utf-8")
        .replace('require("../index")', 'require("./desk_run")')
        .replace('require("../', 'require("./')
    )
    (plugin_dist / "index.js").write_text(plugin_text, encoding="utf-8")

    for agent_id, name, description in AGENTS:
        folder = agents_dir / agent_id
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "AGENT.md").write_text(agent_md(agent_id, name, description), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="Install the LYTA desk into OpenBot 0.6.x.")
    parser.add_argument(
        "--base-dir",
        default=os.environ.get("OPENBOT_HOME", str(Path.home() / ".openbot")),
        help="OpenBot home directory (default: ~/.openbot)",
    )
    parser.add_argument("--skip-build", action="store_true")
    args = parser.parse_args()

    if not args.skip_build:
        build_desk()
    install(Path(args.base_dir).expanduser())
    print(f"Installed LYTA paper desk agents and lyta-desk plugin into {args.base_dir}")
    print("Restart OpenBot 0.6.x so it reloads ~/.openbot/agents and plugins.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
