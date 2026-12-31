#!/usr/bin/env python3
"""Install the LYTA paper desk into a local OpenBot 0.6.x home.

OpenBot 0.6.x loads agents from ~/.openbot/agents/<name>/AGENT.md and loads
community plugins from ~/.openbot/plugins/<id>/dist/index.js. This script
builds the TypeScript sources, updates AGENT.md files in place, and copies the
compiled plugin. It does not start OpenBot, import wallets, or place trades.
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DESK = ROOT / "lyta-grok-desk"
DIST = DESK / "dist"
PROFILE_FILE = DESK / "agent_profiles.json"
PROFILES = {p["id"]: p for p in json.loads(PROFILE_FILE.read_text(encoding="utf-8"))}
MANAGER_ID = "lyta-grok-desk-manager"

AGENTS = tuple((p["id"], p["name"], p["description"]) for p in PROFILES.values())


def _yaml(value: str) -> str:
    return json.dumps(value, ensure_ascii=False)


def agent_image(agent_id: str, existing: Path | None = None) -> str | None:
    """Embed the supplied PNG, or keep an image already installed for this agent."""
    avatar = ROOT / PROFILES[agent_id]["avatar"]
    if avatar.is_file():
        data = avatar.read_bytes()
        if not data.startswith(b"\x89PNG\r\n\x1a\n"):
            raise SystemExit(f"avatar is not a PNG file: {avatar}")
        return "data:image/png;base64," + base64.b64encode(data).decode("ascii")
    if existing is not None and existing.is_file():
        text = existing.read_text(encoding="utf-8")
        parts = re.split(r"^---\s*$", text, maxsplit=2, flags=re.MULTILINE)
        front = parts[1] if text.startswith("---") and len(parts) == 3 else ""
        match = re.search(r"^image:\s*(.+?)\s*$", front, flags=re.MULTILINE)
        if match:
            value = match.group(1)
            try:
                decoded = json.loads(value)
            except ValueError:
                decoded = value.strip("'")
            if isinstance(decoded, str) and decoded:
                return decoded
    return None


def agent_md(
    agent_id: str,
    name: str,
    description: str,
    *,
    image: str | None = None,
    base_dir: Path | None = None,
) -> str:
    p = PROFILES[agent_id]
    front = [
        "---",
        f"name: {_yaml(name)}",
        f"description: {_yaml(description)}",
        f"emoji: {_yaml(p['emoji'])}",
        f"accent_color: {_yaml(p['color'])}",
        f"avatar: {_yaml(p['avatar'])}",
    ]
    if image:
        front.append(f"image: {_yaml(image)}")
    if agent_id != MANAGER_ID:
        front.append(f"reports_to: {MANAGER_ID}")
    front.extend(["plugins:", "  - id: lyta-desk"])
    if agent_id == MANAGER_ID and base_dir is not None:
        folder = base_dir.resolve() / "agents" / MANAGER_ID
        front.extend(
            [
                "    config:",
                f"      manager_dir: {_yaml(str(folder))}",
                f"      manager_python: {_yaml(sys.executable)}",
            ]
        )
    front.append("---")

    body = [
        "",
        f"You are {p['emoji']} {name} on the LYTA paper desk ({agent_id}).",
        description,
        f"Voice: {p['persona']}",
        f"Accent color: {p['color']}",
        f"Avatar: {p['avatar']}",
    ]
    if agent_id == MANAGER_ID:
        body.extend(
            [
                "",
                "You oversee these 12 voting agents:",
                *[f"- {q['name']} ({q['id']})" for q in PROFILES.values() if q["bot"]],
                "",
                "Score each agent daily using the Agent Performance Reward System in README.md.",
                "total_score = (+100 if win else -100) + pnl_pct * 2.0 - drawdown_pct * 0.5.",
                "A win is a day with pnl_pct greater than zero. Percentages are entered as points.",
                "Rank agents by cumulative score and save daily results to performance_log.csv.",
                "Flag an agent for pruning after 5 consecutive losing days, 3 consecutive losing weeks,",
                "3 consecutive losing months, cumulative drawdown above 50%, or a 3-week win rate below 35%.",
                "Report pruning recommendations to the owner. Do not delete agents automatically.",
                "Do not invent missing performance data or change frozen constants or trading gates.",
                "Do not vote or place paper or real trades.",
            ]
        )
    else:
        body.append(f"Report to {PROFILES[MANAGER_ID]['name']} ({MANAGER_ID}).")
        if p["bot"]:
            body.append(f"Report only your own consensus vote ({p['bot']}) from index.ts.")
    body.extend(
        [
            "This desk is paper-only. Do not place real trades, import wallets, or sign transactions.",
            "Report the paper run log from the lyta-desk plugin.",
            "",
        ]
    )
    return "\n".join(front + body)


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

    compiled_plugin = DIST / "openbot" / "plugin.js"
    if not compiled_plugin.is_file():
        raise SystemExit(f"missing compiled plugin: {compiled_plugin}")

    images = {
        agent_id: agent_image(agent_id, agents_dir / agent_id / "AGENT.md")
        for agent_id, _, _ in AGENTS
    }
    plugin_dist.mkdir(parents=True, exist_ok=True)
    agents_dir.mkdir(parents=True, exist_ok=True)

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
    shutil.copy2(PROFILE_FILE, plugin_dist / "agent_profiles.json")

    manager_dir = agents_dir / MANAGER_ID
    manager_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(ROOT / "lyta_manager.py", manager_dir / "lyta_manager.py")
    shutil.copy2(PROFILE_FILE, manager_dir / "agent_profiles.json")
    daily_input = manager_dir / "daily_input.csv"
    if not daily_input.exists():
        daily_input.write_text("agent_id,date,pnl_pct,drawdown_pct\n", encoding="utf-8")

    for agent_id, name, description in AGENTS:
        folder = agents_dir / agent_id
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "AGENT.md").write_text(
            agent_md(agent_id, name, description, image=images[agent_id], base_dir=base_dir),
            encoding="utf-8",
        )
        avatar = ROOT / PROFILES[agent_id]["avatar"]
        if avatar.is_file():
            target = folder / "assets"
            target.mkdir(parents=True, exist_ok=True)
            shutil.copy2(avatar, target / "avatar.png")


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
