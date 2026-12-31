"""OpenBot 0.6.x install files stay paper-only and point at TypeScript sources."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DESK = ROOT / "lyta-grok-desk"


def test_openbot_plugin_source_exists() -> None:
    plugin = (DESK / "openbot" / "plugin.ts").read_text(encoding="utf-8")
    assert "lyta-grok-desk-trend" in plugin
    assert "lyta-grok-desk-executor" in plugin
    assert "_paper_agent" not in plugin
    assert "paper-only" in plugin


def test_install_script_writes_agent_manifests(tmp_path: Path) -> None:
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "install_openbot_desk", ROOT / "scripts" / "install_openbot_desk.py"
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    dist = DESK / "dist" / "openbot"
    dist.mkdir(parents=True, exist_ok=True)
    plugin_js = dist / "plugin.js"
    created = not plugin_js.exists()
    if created:
        plugin_js.write_text("exports.default = { name: 'stub' };\n", encoding="utf-8")
    try:
        module.install(tmp_path)
    finally:
        if created:
            plugin_js.unlink(missing_ok=True)

    scout = (tmp_path / "agents" / "lyta-grok-desk-scout" / "AGENT.md").read_text(encoding="utf-8")
    assert "id: lyta-desk" in scout
    assert "paper-only" in scout
    installed = (tmp_path / "plugins" / "lyta-desk" / "dist" / "index.js").read_text(encoding="utf-8")
    assert "require(\"../" not in installed
    assert (tmp_path / "plugins" / "lyta-desk" / "dist" / "index.js").is_file()
    assert (tmp_path / "agents" / "lyta-grok-desk-trend" / "AGENT.md").is_file()
    assert (tmp_path / "agents" / "lyta-grok-desk-executor" / "AGENT.md").is_file()
    assert not (tmp_path / "agents" / "lyta-grok-desk-paper").exists()
