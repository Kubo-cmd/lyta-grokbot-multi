from __future__ import annotations

import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

import lyta_manager as manager

ROOT = Path(__file__).resolve().parents[1]
SCOUT = "lyta-grok-desk-scout"


def installer():
    spec = importlib.util.spec_from_file_location(
        "install_openbot_desk", ROOT / "scripts" / "install_openbot_desk.py"
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def write_book(path: Path, closed: list[dict], positions: dict | None = None) -> Path:
    book = {"closed": closed}
    if positions is not None:
        book["positions"] = positions
    path.write_text(
        json.dumps({"version": 1, "counters": {}, "book": book}),
        encoding="utf-8",
    )
    return path


def run_manager(book: Path, *args: str) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env.pop("LYTA_LOSS_AVERSION", None)
    env.pop("LYTA_MIN_TRADES", None)
    return subprocess.run(
        [sys.executable, str(ROOT / "lyta_manager.py"), "--book", str(book), *args],
        check=False,
        capture_output=True,
        text=True,
        env=env,
    )


def test_closed_trade_scoring_excludes_synthetic_and_weights_losses(tmp_path):
    closed = [
        {
            "id": f"scout-loss-{index}",
            "side": "LONG",
            "voters": ["SCOUT"],
            "data_source": "dexscreener",
            "pnl_usd": -1.0,
        }
        for index in range(9)
    ]
    closed.append(
        {
            "id": "scout-win",
            "side": "LONG",
            "voters": ["SCOUT"],
            "data_source": "dexscreener",
            "pnl_usd": 10.0,
        }
    )
    # Synthetic and missing data sources must never count.
    closed.append(
        {
            "id": "scout-synthetic",
            "side": "LONG",
            "voters": ["SCOUT"],
            "data_source": "synthetic",
            "pnl_usd": 1000.0,
        }
    )
    closed.append(
        {
            "id": "scout-no-source",
            "side": "LONG",
            "voters": ["SCOUT"],
            "pnl_usd": 1000.0,
        }
    )
    # A trade SCOUT did not vote on must not credit SCOUT.
    closed.append(
        {
            "id": "filter-only",
            "side": "LONG",
            "voters": ["FILTER"],
            "data_source": "dexscreener",
            "pnl_usd": 500.0,
        }
    )
    # Nine losses leave CONTRARIAN below the 10-trade cutoff.
    closed.extend(
        {
            "id": f"contrarian-loss-{index}",
            "side": "LONG",
            "voters": ["CONTRARIAN"],
            "data_source": "dexscreener",
            "pnl_usd": -1.0,
        }
        for index in range(9)
    )
    book = write_book(
        tmp_path / "book.json",
        closed,
        positions={"open-1": {"voters": ["SCOUT"], "pnl_usd": 5000.0}},
    )

    json_result = run_manager(book, "--json")
    assert json_result.returncode == 0, json_result.stderr
    data = json.loads(json_result.stdout)
    agents = {agent["agent_id"]: agent for agent in data["ranked"] + data["unranked"]}
    assert len(agents) == 12

    scout = agents[SCOUT]
    assert scout["ranked"] is True
    assert scout["trades"] == 10
    assert scout["wins"] == 1
    assert scout["losses"] == 9
    assert scout["flats"] == 0
    # 10.00 + 2.0 * (-9.00); synthetic/missing/open trades did not count.
    assert scout["score"] == pytest.approx(-8.0)

    contrarian = agents["lyta-grok-desk-contrarian"]
    assert contrarian["ranked"] is False
    assert contrarian["trades"] == 9
    assert contrarian["score"] == pytest.approx(-18.0)

    text_result = run_manager(book)
    assert text_result.returncode == 0, text_result.stderr
    assert "unranked (9/10)" in text_result.stdout
    assert "unranked (1/10)" in text_result.stdout  # FILTER: one trade.
    assert "score -8.0000" in text_result.stdout


def test_identities_are_unique_and_documented():
    m = installer()
    profiles = list(m.PROFILES.values())
    assert len(profiles) == 15
    voters = manager.load_voters()
    assert len(voters) == 12
    for field in ("id", "name", "description", "persona", "emoji", "color", "avatar"):
        assert len({p[field] for p in profiles}) == len(profiles), field
    docs = (ROOT / "lyta-grok-desk" / "AGENTS.md").read_text(encoding="utf-8")
    plugin = (ROOT / "lyta-grok-desk" / "openbot" / "plugin.ts").read_text(encoding="utf-8")
    index = (ROOT / "lyta-grok-desk" / "index.ts").read_text(encoding="utf-8")
    bots = re.findall(r'{ name: "([A-Z_]+)", conviction:', index)
    assert [p["bot"] for p in voters] == bots
    for p in profiles:
        assert re.fullmatch(r"#[0-9A-F]{6}", p["color"])
        assert p["name"] in docs and p["avatar"] in docs
        assert f'"{p["id"]}":' in plugin
        if p["bot"]:
            assert f'"{p["id"]}": reportVote("{p["bot"]}")' in plugin


@pytest.fixture
def fake_install(tmp_path, monkeypatch):
    m = installer()
    dist = tmp_path / "dist"
    (dist / "openbot").mkdir(parents=True)
    (dist / "openbot" / "plugin.js").write_text("exports.default = {};", encoding="utf-8")
    root = tmp_path / "root"
    root.mkdir()
    shutil.copy2(ROOT / "lyta_manager.py", root / "lyta_manager.py")
    monkeypatch.setattr(m, "DIST", dist)
    monkeypatch.setattr(m, "ROOT", root)
    home = tmp_path / "openbot"
    return m, home, root


def test_reinstall_edits_in_place_and_preserves_data(fake_install):
    m, home, root = fake_install
    old = home / "agents" / SCOUT
    old.mkdir(parents=True)
    (old / "AGENT.md").write_text("---\nname: LYTA Scout\n---\n", encoding="utf-8")
    other = home / "agents" / "system"
    other.mkdir()
    (other / "AGENT.md").write_text("untouched", encoding="utf-8")

    m.install(home)
    first = sorted(p.name for p in (home / "agents").iterdir())
    scout = (old / "AGENT.md").read_text(encoding="utf-8")
    assert 'name: "Swing Scout"' in scout
    assert "reports_to: lyta-grok-desk-manager" in scout
    manager_dir = home / "agents" / m.MANAGER_ID

    book = root / "book.json"
    book.write_text(
        json.dumps(
            {
                "version": 1,
                "counters": {},
                "book": {
                    "closed": [
                        {
                            "id": "t1",
                            "side": "LONG",
                            "voters": ["SCOUT"],
                            "data_source": "dexscreener",
                            "pnl_usd": 5.0,
                        }
                    ]
                },
            }
        ),
        encoding="utf-8",
    )
    daily = manager_dir / "daily_input.csv"
    daily.write_text(
        "agent_id,date,pnl_pct,drawdown_pct\nlyta-grok-desk-scout,2026-12-30,9999,1\n",
        encoding="utf-8",
    )
    result = subprocess.run(
        [
            sys.executable,
            str(manager_dir / "lyta_manager.py"),
            "--book",
            str(book),
            "--input",
            str(daily),
            "--log",
            str(manager_dir / "performance_log.csv"),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    assert "unranked (1/10)" in result.stdout
    assert "9999" not in result.stdout
    assert not (manager_dir / "performance_log.csv").exists()

    avatar = root / m.PROFILES[SCOUT]["avatar"]
    avatar.parent.mkdir(parents=True)
    avatar.write_bytes(b"\x89PNG\r\n\x1a\n" + b"test")
    m.install(home)
    assert "data:image/png;base64," in (old / "AGENT.md").read_text(encoding="utf-8")
    avatar.unlink()
    m.install(home)
    assert "data:image/png;base64," in (old / "AGENT.md").read_text(encoding="utf-8")
    assert sorted(p.name for p in (home / "agents").iterdir()) == first
    assert (other / "AGENT.md").read_text(encoding="utf-8") == "untouched"
    for p in m.PROFILES.values():
        text = (home / "agents" / p["id"] / "AGENT.md").read_text(encoding="utf-8")
        assert "paper-only" in text
        assert "Do not place real trades, import wallets, or sign transactions." in text


def test_compiled_plugin_reports_distinct_votes_and_manager(tmp_path):
    m = installer()
    if (
        not shutil.which("node")
        or not (ROOT / "lyta-grok-desk" / "dist" / "openbot" / "plugin.js").is_file()
    ):
        pytest.skip("requires compiled TypeScript desk and Node")
    home = tmp_path / "home"
    m.install(home)
    script = r"""
const plugin = require(process.argv[1]).plugin;
const ids = JSON.parse(process.argv[2]);
(async () => {
  const out = {};
  for (const id of ids) {
    let handler;
    plugin.factory({agentId: id}).on = null;
    plugin.factory({agentId: id})({on: (_, h) => { handler = h; }});
    out[id] = [];
    for await (const e of handler({data: {agentId: id}})) out[id].push(e.data.content);
  }
  process.stdout.write(JSON.stringify(out));
})();
""".replace(
        "plugin.factory({agentId: id})({",
        "plugin.factory({agentId: id, config: {manager_dir: process.argv[3], manager_python: process.argv[4]}})({",
    )
    ids = list(m.PROFILES)
    result = subprocess.run(
        [
            "node",
            "-e",
            script,
            str(home / "plugins" / "lyta-desk" / "dist" / "index.js"),
            json.dumps(ids),
            str(home / "agents" / m.MANAGER_ID),
            sys.executable,
        ],
        check=True,
        capture_output=True,
        text=True,
        timeout=60,
    )
    output = json.loads(result.stdout)
    for p in m.PROFILES.values():
        text = "\n".join(output[p["id"]])
        assert p["name"] in text
        assert "failed" not in text.lower(), text
        if p["bot"]:
            assert f"({p['bot']}) →" in text
    manager_output = "".join(output[m.MANAGER_ID])
    assert "[MANAGER] Paper performance ranking" in manager_output
    assert "unranked (" in manager_output
    assert "No scores calculated" not in manager_output