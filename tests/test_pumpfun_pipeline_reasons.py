"""Stand-down reason composition in the live candidate pipeline.

Regression guard: debug/annotation text from an earlier settings-change run must
never leak into production stand-down reasons, and the fee-resilience reason must
appear exactly when the x-ray says the strategy does not survive the breaker.
"""

from __future__ import annotations

from pumpfun_pipeline import _stand_down_reasons


def _row(mode="NORMAL", survives=False):
    return {
        "signature": {"mode": mode},
        "still_works": {"survives_breaker": survives},
    }


def _res(tag="thin", bots=None):
    return {"tag": tag, "decision": "standdown", "bot_details": bots or []}


def test_fee_resilience_thin_reason_clean():
    reasons = _stand_down_reasons(_res(), _row(survives=False))
    assert "fee-resilience thin" in reasons
    assert not any("setting-change" in r for r in reasons)


def test_no_fee_reason_when_survives_breaker():
    reasons = _stand_down_reasons(_res(), _row(survives=True))
    assert "fee-resilience thin" not in reasons


def test_pump_and_dump_signature_reason():
    reasons = _stand_down_reasons(_res(), _row(mode="PUMP-AND-DUMP", survives=True))
    assert "pump_and_dump / wash_grind signature" in reasons


def test_wash_grind_signature_reason():
    reasons = _stand_down_reasons(_res(), _row(mode="WASH-GRIND", survives=True))
    assert "pump_and_dump / wash_grind signature" in reasons


def test_bot_tags_and_consensus_tag_included():
    bots = [{"tag": "thin_volume"}, {"tag": ""}, {"tag": "rug"}]
    reasons = _stand_down_reasons(_res(tag="hidden_liquidity", bots=bots), _row(survives=True))
    assert {"thin_volume", "rug", "hidden_liquidity"} <= set(reasons)


def test_empty_reasons_fall_back_to_watch():
    assert _stand_down_reasons(_res(tag="", bots=[]), _row(survives=True)) == ["watch"]
