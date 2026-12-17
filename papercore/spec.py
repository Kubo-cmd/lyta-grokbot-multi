"""Typed lane specifications for the LYTA paper desk.

A lane is one focus area (memecoins, perps, prediction markets, or spot
crypto).  Every lane is paper-only by construction: the spec refuses to load
if ``paper_only`` is false or ``live_execution`` is true.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

ALLOWED_FOCUSES = frozenset({"memecoins", "perps", "prediction", "spot"})


@dataclass(frozen=True)
class LaneSpec:
    """Immutable, validated lane configuration."""

    id: str
    name: str
    focus: str
    venue: str
    mode: str
    direction: str
    bots: int
    consensus_min: int
    min_size: float
    max_size: float
    risk_pct: float
    leverage: float
    entry_fee: float
    exit_fee: float
    flat_fee_usd: float
    stop_pct: float
    trailing_pct: float
    trail_trigger_pct: float
    take_profit_pct: float | None
    max_hold_ticks: int
    capital_usd: float
    paper_only: bool
    live_execution: bool

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> "LaneSpec":
        size = raw.get("size", {})
        risk = raw.get("risk", {})
        fees = raw.get("fees", {})
        take_profit = risk.get("take_profit_pct")
        return cls(
            id=str(raw["id"]),
            name=str(raw["name"]),
            focus=str(raw["focus"]),
            venue=str(raw["venue"]),
            mode=str(raw.get("mode", "paper-only")),
            direction=str(raw.get("direction", "long-only")),
            bots=int(raw["bots"]),
            consensus_min=int(raw["consensus_min"]),
            min_size=float(size.get("min_usd", 0.20)),
            max_size=float(size.get("max_usd", 0.85)),
            risk_pct=float(risk.get("risk_pct", 0.03)),
            leverage=float(risk.get("max_leverage", 1.0)),
            entry_fee=float(fees.get("entry_bps", 100)) / 10_000.0,
            exit_fee=float(fees.get("exit_bps", 100)) / 10_000.0,
            flat_fee_usd=float(fees.get("flat_usd", 0.001)),
            stop_pct=float(risk.get("stop_pct", 0.20)),
            trailing_pct=float(risk.get("trailing_pct", 0.15)),
            trail_trigger_pct=float(risk.get("trail_trigger_pct", 0.10)),
            take_profit_pct=(
                None if take_profit is None else float(take_profit)
            ),
            max_hold_ticks=int(risk.get("max_hold_ticks", 160)),
            capital_usd=float(raw.get("capital_usd", 6.00)),
            paper_only=bool(raw.get("paper_only", True)),
            live_execution=bool(raw.get("live_execution", False)),
        )

    def validate(self) -> None:
        """Raise ``ValueError`` if the lane cannot be paper-only."""
        if self.focus not in ALLOWED_FOCUSES:
            raise ValueError(f"lane {self.id!r}: unsupported focus {self.focus!r}")
        if self.mode != "paper-only":
            raise ValueError(f"lane {self.id!r}: mode must be paper-only")
        if not self.paper_only or self.live_execution:
            raise ValueError(
                f"lane {self.id!r}: paper-only mode is required "
                "(paper_only=true, live_execution=false)"
            )
        if self.bots < 1:
            raise ValueError(f"lane {self.id!r}: bots must be >= 1")
        if not 1 <= self.consensus_min <= self.bots:
            raise ValueError(
                f"lane {self.id!r}: consensus_min must be between 1 and {self.bots}"
            )
        if not 0 < self.min_size <= self.max_size:
            raise ValueError(
                f"lane {self.id!r}: require 0 < min_size <= max_size"
            )
        if not 0 < self.risk_pct <= 1:
            raise ValueError(f"lane {self.id!r}: risk_pct must be in (0, 1]")
        if self.leverage < 1:
            raise ValueError(f"lane {self.id!r}: leverage must be >= 1")
        if self.stop_pct <= 0:
            raise ValueError(f"lane {self.id!r}: stop_pct must be > 0")
        if self.trailing_pct <= 0:
            raise ValueError(f"lane {self.id!r}: trailing_pct must be > 0")
        if self.take_profit_pct is not None and self.take_profit_pct <= 0:
            raise ValueError(
                f"lane {self.id!r}: take_profit_pct must be positive or null"
            )
        if self.max_hold_ticks < 1:
            raise ValueError(f"lane {self.id!r}: max_hold_ticks must be >= 1")
        if self.capital_usd <= 0:
            raise ValueError(f"lane {self.id!r}: capital_usd must be > 0")


def load_lane(path: str | Path) -> LaneSpec:
    """Load and validate one ``lane.json``."""
    lane_path = Path(path)
    raw = json.loads(lane_path.read_text(encoding="utf-8"))
    spec = LaneSpec.from_dict(raw)
    spec.validate()
    return spec


def load_all_lanes(lanes_dir: str | Path) -> dict[str, LaneSpec]:
    """Load every ``<lane>/lane.json`` below *lanes_dir*, keyed by focus."""
    root = Path(lanes_dir)
    specs: dict[str, LaneSpec] = {}
    for lane_path in sorted(root.glob("*/lane.json")):
        spec = load_lane(lane_path)
        if spec.focus in specs:
            raise ValueError(f"duplicate lane focus {spec.focus!r} in {root}")
        specs[spec.focus] = spec
    if not specs:
        raise ValueError(f"no lane.json files found under {root}")
    return specs
