"""Issue #9 — every enabled agent consumes the same sourced observation.

Specified, not wired into any runner. Stale, missing, random, or placeholder
data is not order-eligible.

This run is observation only. No trades executed.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from lyta_identity_consensus import VOTE_IDENTITIES

DECLARATION = "This run is observation only. No trades executed."
WIRED_INTO_RUNNER = False
MAX_AGE_S = 60
FORBIDDEN_SOURCES = frozenset(
    {
        "placeholder",
        "synthetic",
        "random",
        "btc.synthetic",
        "generated",
    }
)
PLACEHOLDER_STATUS = frozenset({"placeholder", "synthetic", "random", "todo", "fixme"})


@dataclass(frozen=True)
class SourcedObservation:
    mint: str
    pool: str
    observed_at_unix: int
    packet_now_unix: int
    source: str
    fields: Mapping[str, object]


@dataclass(frozen=True)
class AgentEvidence:
    identity: str
    mint: str
    pool: str
    observed_at_unix: int
    source: str
    status: str
    reason: str


@dataclass(frozen=True)
class EvidenceVerdict:
    order_eligible: bool
    reason: str
    agents: tuple[AgentEvidence, ...]


def _source_forbidden(source: str) -> bool:
    token = str(source).strip().lower()
    if not token:
        return True
    if token in FORBIDDEN_SOURCES:
        return True
    return any(part in FORBIDDEN_SOURCES for part in token.replace("/", ".").split("."))


def _observation_problem(obs: SourcedObservation | None, *, max_age_s: int) -> str | None:
    if obs is None:
        return "missing_observation"
    if not obs.mint or not obs.pool:
        return "missing_mint_or_pool"
    if _source_forbidden(obs.source):
        return "forbidden_source"
    age = int(obs.packet_now_unix) - int(obs.observed_at_unix)
    if age < 0:
        return "stale_or_future"
    if age > max_age_s:
        return "stale"
    fields = obs.fields or {}
    if fields.get("synthetic") is True:
        return "forbidden_source"
    for value in fields.values():
        if isinstance(value, str) and value.strip().lower() in PLACEHOLDER_STATUS:
            return "placeholder_field"
    return None


def evaluate_evidence_packet(
    observation: SourcedObservation | None,
    enabled_agents: Sequence[str] | None = None,
    *,
    agent_status: Mapping[str, str] | None = None,
    max_age_s: int = MAX_AGE_S,
) -> EvidenceVerdict:
    """Bind every enabled agent to one mint/pool/timestamped source, or abstain."""
    identities = tuple(enabled_agents) if enabled_agents is not None else VOTE_IDENTITIES
    if not identities:
        return EvidenceVerdict(order_eligible=False, reason="no_agents", agents=())
    if len(set(identities)) != len(identities):
        return EvidenceVerdict(order_eligible=False, reason="duplicate_identity", agents=())

    problem = _observation_problem(observation, max_age_s=max_age_s)
    statuses = agent_status or {}
    agents: list[AgentEvidence] = []
    if problem is not None:
        for identity in identities:
            agents.append(
                AgentEvidence(
                    identity=identity,
                    mint="" if observation is None else observation.mint,
                    pool="" if observation is None else observation.pool,
                    observed_at_unix=0 if observation is None else observation.observed_at_unix,
                    source="" if observation is None else observation.source,
                    status="abstain",
                    reason=problem,
                )
            )
        return EvidenceVerdict(order_eligible=False, reason=problem, agents=tuple(agents))

    assert observation is not None
    blocked: str | None = None
    for identity in identities:
        status_raw = str(statuses.get(identity, "evidence")).strip().lower()
        if status_raw in PLACEHOLDER_STATUS:
            reason = "placeholder_agent"
            status = "abstain"
            blocked = blocked or reason
        else:
            reason = "bound"
            status = "evidence"
        agents.append(
            AgentEvidence(
                identity=identity,
                mint=observation.mint,
                pool=observation.pool,
                observed_at_unix=observation.observed_at_unix,
                source=observation.source,
                status=status,
                reason=reason,
            )
        )

    mints = {a.mint for a in agents}
    pools = {a.pool for a in agents}
    stamps = {a.observed_at_unix for a in agents}
    if len(mints) != 1 or len(pools) != 1 or len(stamps) != 1:
        return EvidenceVerdict(
            order_eligible=False,
            reason="contradictory_binding",
            agents=tuple(agents),
        )
    if blocked is not None:
        return EvidenceVerdict(order_eligible=False, reason=blocked, agents=tuple(agents))
    return EvidenceVerdict(order_eligible=True, reason="bound", agents=tuple(agents))
