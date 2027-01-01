"""Lane registry and a single paper run."""

from __future__ import annotations

from lanes.memecoins.lane import MemecoinLane

from .engine import PaperEngine
from .spec import LaneSpec

_LANES = {
    "memecoins": MemecoinLane,
}


def lane_for(spec: LaneSpec):
    try:
        return _LANES[spec.focus]
    except KeyError as exc:
        raise ValueError(f"unknown focus: {spec.focus!r}") from exc


def run_lane(
    spec: LaneSpec,
    seed: int = 7,
    iterations: int = 120,
    verbose: bool = False,
):
    if spec.focus not in _LANES:
        raise ValueError(f"unknown focus: {spec.focus!r}")
    engine = PaperEngine(
        spec,
        lane_for(spec)(spec),
        seed=seed,
        iterations=iterations,
        verbose=verbose,
    )
    return engine.run()
