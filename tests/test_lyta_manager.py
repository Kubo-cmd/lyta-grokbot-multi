from __future__ import annotations

import csv
import importlib.util
import json
import re
import shutil
import subprocess
import sys
from datetime import date, timedelta
from pathlib import Path

import pytest

import lyta_manager as manager

ROOT = Path(__file__).resolve().parents[1]
AS_OF = date(2026, 12, 31)
SCOUT = "lyta-grok-desk-scout"


def installer():
    spec = importlib.util.spec_from_file_location(
        "install_openbot_desk", ROOT / "scripts" / "install_openbot_desk.py"
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def write_input(path: Path, rows: list[tuple]) -> None:
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["agent_id", "date", "pnl_pct", "drawdown_pct"])
        writer.writerows(rows)


def read_log(path: Path) -> list[dict]:
    with path.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        assert reader.fieldnames == manager.LOG_COLUMNS
        return list(reader)


def run_review(tmp_path: Path, rows: list[tuple], as_of: date = AS_OF):
    source = tmp_path / "daily.csv"
    log = tmp_path / "performance_log.csv"
    write_input(source, rows)
    report = manager.review(source, log, as_of)
    return read_log(log), report


def test_readme_examples_are_reproduced(tmp_path):
    log, _ = run_review(
        tmp_path,
        [
            (SCOUT, "2026-12-30", 3, 5),
            ("FILTER", "2026-12-30", -4, 8),
        ],
    )
    by_id = {r["agent_id"]: r for r in log}
    assert float(by_id[SCOUT]["total_score"]) == pytest.approx(103.5)
    assert float(by_id["lyta-grok-desk-filter"]["total_score"]) == pytest.approx(-112)
    assert by_id[SCOUT]["win"] == "true"
    assert by_id["lyta-grok-desk-filter"]["win"] == "false"


@pytest.mark.parametrize(
    ("rows", "as_of", "reason"),
    [
        (
            [(SCOUT, f"2026-12-{d:02d}", -1, 1) for d in range(1, 6)],
            AS_OF,
            "5 consecutive losing days",
        ),
        (
            [(SCOUT, d, -1, 1) for d in ("2026-12-05", "2026-12-12", "2026-12-19")],
            date(2026, 12, 25),
            "3 consecutive losing weeks",
        ),
        (
            [(SCOUT, d, -1, 1) for d in ("2026-09-20", "2026-10-20", "2026-11-20")],
            date(2026, 12, 20),
            "3 consecutive losing months",
        ),
        (
            [(SCOUT, "2026-12-29", -30, 30), (SCOUT, "2026-12-30", -30, 30)],
            AS_OF,
            "cumulative drawdown > 50%",
        ),
        (
            [
                (
                    SCOUT,
                    (date(2026, 12, 1) + timedelta(days=d)).isoformat(),
                    2 if d % 2 == 0 else -1,
                    1,
                )
                for d in range(21)
            ],
            AS_OF,
            None,
        ),
    ],
)
def test_pruning_conditions(tmp_path, rows, as_of, reason):
    log, report = run_review(tmp_path, rows, as_of)
    if reason is None:
        assert log[-1]["status"] == "retain"
    else:
        assert log[-1]["status"] == "prune"
        assert reason in report


def test_three_week_win_rate(tmp_path):
    rows = []
    for d in range(21):
        # Two losses, one win, then two wins or alternating to avoid longer streaks.
        pnl = -1 if d % 3 != 2 else 3
        rows.append((SCOUT, (date(2026, 12, 1) + timedelta(days=d)).isoformat(), pnl, 1))
    log, report = run_review(tmp_path, rows)
    assert log[19]["status"] in ("retain", "prune")
    assert "3-week win rate < 35%" in report
    assert log[-1]["status"] == "prune"


def test_drawdown_boundary_and_broken_streak(tmp_path):
    rows = [
        (SCOUT, "2026-12-01", -1, 50),
        (SCOUT, "2026-12-02", -1, 1),
        (SCOUT, "2026-12-03", 1, 1),
        (SCOUT, "2026-12-04", -1, 1),
        (SCOUT, "2026-12-05", -1, 1),
        (SCOUT, "2026-12-06", -1, 1),
        (SCOUT, "2026-12-07", -1, 1),
    ]
    log, _ = run_review(tmp_path, rows)
    assert all(r["status"] == "retain" for r in log)


def test_persistence_idempotence_and_no_fabricated_scores(tmp_path):
    source = tmp_path / "daily.csv"
    log = tmp_path / "performance_log.csv"
    report = manager.review(source, log, AS_OF)
    assert "No scores calculated" in report
    assert not log.exists()

    write_input(source, [(SCOUT, "2026-12-29", 2, 1)])
    manager.review(source, log, AS_OF, dry_run=True)
    assert not log.exists()
    manager.review(source, log, AS_OF)
    first = log.read_bytes()
    manager.review(source, log, AS_OF)
    assert log.read_bytes() == first

    write_input(source, [(SCOUT, "2026-12-30", 1, 1)])
    manager.review(source, log, AS_OF)
    assert len(read_log(log)) == 2


@pytest.mark.parametrize(
    "row",
    [
        ("unknown", "2026-12-30", 1, 1),
        (SCOUT, "2026-12-30", "nan", 1),
        (SCOUT, "2026-12-30", 1, -1),
        (SCOUT, "2027-01-01", 1, 1),
        ("lyta-grok-desk-manager", "2026-12-30", 1, 1),
    ],
)
def test_invalid_input_does_not_replace_log(tmp_path, row):
    run_review(tmp_path, [(SCOUT, "2026-12-29", 1, 1)])
    log = tmp_path / "performance_log.csv"
    before = log.read_bytes()
    with pytest.raises(ValueError):
        run_review(tmp_path, [row])
    assert log.read_bytes() == before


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
    daily = manager_dir / "daily_input.csv"
    write_input(daily, [(SCOUT, "2020-01-01", 3, 5)])
    result = subprocess.run(
        [
            sys.executable,
            str(manager_dir / "lyta_manager.py"),
            "--input",
            str(daily),
            "--log",
            str(manager_dir / "performance_log.csv"),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    assert "103.50" in result.stdout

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
    assert len(read_log(manager_dir / "performance_log.csv")) == 1
    assert "2020-01-01" in daily.read_text(encoding="utf-8")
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
"""
    # Pass installed manager configuration as OpenBot does.
    script = script.replace(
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
    assert "No scores calculated" in "".join(output[m.MANAGER_ID])
