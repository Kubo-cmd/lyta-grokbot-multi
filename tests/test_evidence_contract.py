"""Issue #9 — sourced evidence or abstain. Specified, not wired."""

from __future__ import annotations

from lyta_evidence_contract import (
    DECLARATION,
    WIRED_INTO_RUNNER,
    SourcedObservation,
    evaluate_evidence_packet,
)
from lyta_identity_consensus import VOTE_IDENTITIES


def _obs(**overrides: object) -> SourcedObservation:
    payload = {
        "mint": "Mint1111111111111111111111111111111111111",
        "pool": "Pool1111111111111111111111111111111111111",
        "observed_at_unix": 1000,
        "packet_now_unix": 1010,
        "source": "fixture.chain",
        "fields": {"change_5m": 6.0, "liquidity_usd": 5_000_000},
    }
    payload.update(overrides)
    return SourcedObservation(**payload)  # type: ignore[arg-type]


def test_bound_agents_are_order_eligible() -> None:
    verdict = evaluate_evidence_packet(_obs())
    assert verdict.order_eligible is True
    assert verdict.reason == "bound"
    assert len(verdict.agents) == 12
    assert {a.identity for a in verdict.agents} == set(VOTE_IDENTITIES)
    assert len({a.mint for a in verdict.agents}) == 1
    assert len({a.pool for a in verdict.agents}) == 1
    assert len({a.observed_at_unix for a in verdict.agents}) == 1
    assert WIRED_INTO_RUNNER is False
    assert "observation only" in DECLARATION


def test_missing_observation_is_not_eligible() -> None:
    verdict = evaluate_evidence_packet(None)
    assert verdict.order_eligible is False
    assert verdict.reason == "missing_observation"
    assert all(a.status == "abstain" for a in verdict.agents)


def test_stale_observation_is_not_eligible() -> None:
    verdict = evaluate_evidence_packet(_obs(observed_at_unix=1, packet_now_unix=1000))
    assert verdict.order_eligible is False
    assert verdict.reason == "stale"


def test_synthetic_source_is_not_eligible() -> None:
    verdict = evaluate_evidence_packet(_obs(source="btc.synthetic"))
    assert verdict.order_eligible is False
    assert verdict.reason == "forbidden_source"


def test_placeholder_scout_and_trencher_are_not_eligible() -> None:
    verdict = evaluate_evidence_packet(
        _obs(),
        enabled_agents=("SCOUT", "TRENCHER", "ANALYST"),
        agent_status={"SCOUT": "placeholder", "TRENCHER": "placeholder", "ANALYST": "evidence"},
    )
    assert verdict.order_eligible is False
    assert verdict.reason == "placeholder_agent"
    statuses = {a.identity: a.status for a in verdict.agents}
    assert statuses["SCOUT"] == "abstain"
    assert statuses["TRENCHER"] == "abstain"


def test_random_field_is_not_eligible() -> None:
    verdict = evaluate_evidence_packet(_obs(fields={"change_5m": "random"}))
    assert verdict.order_eligible is False
    assert verdict.reason == "placeholder_field"


def test_duplicate_enabled_agent_is_not_eligible() -> None:
    verdict = evaluate_evidence_packet(_obs(), enabled_agents=("SCOUT", "SCOUT"))
    assert verdict.order_eligible is False
    assert verdict.reason == "duplicate_identity"


def test_no_agents_and_missing_mint_pool_and_future() -> None:
    assert evaluate_evidence_packet(_obs(), enabled_agents=()).reason == "no_agents"
    assert evaluate_evidence_packet(_obs(mint="", pool="")).reason == "missing_mint_or_pool"
    assert (
        evaluate_evidence_packet(_obs(observed_at_unix=2000, packet_now_unix=1000)).reason
        == "stale_or_future"
    )
    assert evaluate_evidence_packet(_obs(fields={"synthetic": True})).reason == "forbidden_source"
