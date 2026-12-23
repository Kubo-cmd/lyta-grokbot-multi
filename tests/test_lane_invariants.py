"""Guard tests: paper-only invariants and the adopted memecoins lane contract.

These pin the safety rails and the one live parameter change so a future edit
cannot quietly loosen them (no gate loosening, no execution, no freeze changes).
"""

import json
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
LANE_PATH = REPO / "lanes" / "memecoins" / "lane.json"


def _lane() -> dict:
    return json.loads(LANE_PATH.read_text(encoding="utf-8"))


def test_lane_json_is_paper_only_micro_spec():
    lane = _lane()
    assert lane["paper_only"] is True
    assert lane["live_execution"] is False
    assert lane["mode"] == "paper-only"
    assert lane["direction"] == "long-only"
    assert lane["capital_usd"] == 6.0
    assert lane["bots"] == 12 and lane["consensus_min"] == 7
    assert lane["size"] == {"min_usd": 0.2, "max_usd": 0.85}

    risk = lane["risk"]
    assert risk["risk_pct"] == 0.03
    assert risk["stop_pct"] == 0.10  # adopted 2026-12-22 (was 0.20)
    assert risk["take_profit_pct"] == 0.20  # adopted 2026-12-22 (was 0.08)
    assert risk["trailing_pct"] == 0.02  # adopted 2026-12-23 (was 0.15)
    assert risk["trail_trigger_pct"] == 0.02  # adopted 2026-12-23 (was 0.10)
    assert risk["max_hold_ticks"] == 160


def test_loaded_spec_matches_lane_json():
    from papercore.spec import load_all_lanes

    spec = load_all_lanes("lanes")["memecoins"]
    assert spec.paper_only is True
    assert spec.live_execution is False
    assert spec.capital_usd == 6.0
    assert spec.risk_pct == 0.03
    assert spec.stop_pct == 0.10
    assert spec.take_profit_pct == 0.20
    assert spec.trailing_pct == 0.02  # adopted 2026-12-23 (was 0.15)
    assert spec.trail_trigger_pct == 0.02
    assert spec.consensus_min == 7


def test_spec_defaults_match_adopted_lane(tmp_path):
    from papercore.spec import load_lane

    lane = _lane()
    lane["risk"] = {}  # exercise the loader defaults, not the file values
    p = tmp_path / "lane.json"
    p.write_text(json.dumps(lane), encoding="utf-8")
    spec = load_lane(p)
    # Defaults must mirror the adopted lane (2026-12-22/23), so a lane that
    # omits risk keys cannot silently fall back to −20% / 15% / 10%.
    assert spec.stop_pct == 0.10
    assert spec.trailing_pct == 0.02
    assert spec.trail_trigger_pct == 0.02


def test_scanner_order_executor_stays_none():
    import live_memecoins_scan as scan_mod

    assert scan_mod.PAPER_ONLY is True
    assert scan_mod.ORDER_EXECUTOR is None
    assert scan_mod.MAX_CAPITAL == 0.85


def test_scan_refuses_when_executor_attached(monkeypatch):
    import live_memecoins_scan as scan_mod

    monkeypatch.setattr(scan_mod, "ORDER_EXECUTOR", object())
    with pytest.raises(RuntimeError, match="ORDER_EXECUTOR"):
        scan_mod.scan(limit=1, verbose=False)


def test_scan_refuses_when_not_paper_only(monkeypatch):
    import live_memecoins_scan as scan_mod

    monkeypatch.setattr(scan_mod, "PAPER_ONLY", False)
    with pytest.raises(RuntimeError, match="PAPER_ONLY"):
        scan_mod.scan(limit=1, verbose=False)
