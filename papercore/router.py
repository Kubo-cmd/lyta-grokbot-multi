#!/usr/bin/env python3
"""Multi-lane paper router — dispatch observations to separate focus lanes.

The desk treats each focus (memecoins, perps, prediction, spot) as an
independent paper lane: its own bots, its own feed, its own capital, its
own 7/12 consensus. Lanes are never merged into one combined bot, and no
real trades, orders, wallets, or RPC calls happen — this is observation
only.

Modes:
  multi  run every loaded lane (independent paper accounts) and roll the
         results up for observation.
  single run exactly one lane (``--focus``); the strict single-lane variant.

Paper-only is enforced per lane: a spec that is not paper-only (or that
allows live execution) is refused before any engine runs.

Determinism: every lane in a run shares the same ``seed`` and ``iterations``,
so a given invocation reproduces exactly (matching ``run_paper.py``).
"""

from __future__ import annotations

import argparse
import json
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from .engine import EngineResult
from .lanes import run_lane
from .spec import ALLOWED_FOCUSES, LaneSpec, load_all_lanes

ROOT = Path(__file__).resolve().parents[1]
LANES_DIR = ROOT / "lanes"

_MODES = ("multi", "single")


@dataclass(frozen=True)
class RouterResult:
    """Outcome of a router pass: per-lane results plus an observation roll-up."""

    mode: str
    foci: tuple[str, ...]
    seed: int
    iterations: int
    lanes: Mapping[str, EngineResult]
    total_trades: int
    total_wins: int
    total_losses: int
    total_net_pnl: float
    combined_win_rate: float | None
    all_paper_only: bool

    @property
    def paper_only(self) -> bool:
        return self.all_paper_only


def _assert_paper_only(spec: LaneSpec, focus: str) -> None:
    """Refuse any lane that is not strictly paper-only, before it runs."""
    if spec.focus != focus:
        raise ValueError(f"lane spec focus {spec.focus!r} != requested {focus!r}")
    if spec.mode != "paper-only" or not spec.paper_only or spec.live_execution:
        raise ValueError(
            f"lane {focus!r}: paper-only required "
            "(paper_only=true, live_execution=false, mode=paper-only)"
        )


def run_router(
    specs: Mapping[str, LaneSpec],
    mode: str = "multi",
    focus: str | None = None,
    seed: int = 7,
    iterations: int = 160,
    verbose: bool = False,
) -> RouterResult:
    """Run the selected lanes and roll the results up.

    ``mode="multi"`` runs every lane in *specs*; ``mode="single"`` runs only
    *focus*. Lanes are independent paper accounts — the totals are an
    observation roll-up, not a combined capital pool.
    """
    if mode not in _MODES:
        raise ValueError(f"mode must be one of {_MODES}, got {mode!r}")

    if mode == "single":
        if focus is None:
            raise ValueError("mode='single' requires a focus")
        if focus not in specs:
            raise ValueError(f"unknown focus {focus!r}")
        selected = (focus,)
    else:
        selected = tuple(specs)

    if not selected:
        raise ValueError("no lanes selected")

    for name in selected:
        _assert_paper_only(specs[name], name)

    lanes: dict[str, EngineResult] = {}
    for name in selected:
        lanes[name] = run_lane(
            specs[name],
            seed=seed,
            iterations=iterations,
            verbose=verbose,
        )

    total_trades = sum(len(r.trades) for r in lanes.values())
    total_wins = sum(r.wins for r in lanes.values())
    total_losses = sum(r.losses for r in lanes.values())
    total_net_pnl = sum(r.realized_pnl for r in lanes.values())
    decided = total_wins + total_losses
    combined_win_rate = (total_wins / decided) if decided else None
    all_paper_only = all(r.paper_only for r in lanes.values())

    return RouterResult(
        mode=mode,
        foci=selected,
        seed=seed,
        iterations=iterations,
        lanes=lanes,
        total_trades=total_trades,
        total_wins=total_wins,
        total_losses=total_losses,
        total_net_pnl=total_net_pnl,
        combined_win_rate=combined_win_rate,
        all_paper_only=all_paper_only,
    )


def _lane_summary(result: EngineResult) -> dict:
    return {
        "lane": result.lane,
        "paper_only": result.paper_only,
        "seed": result.seed,
        "iterations": result.iterations,
        "start_equity": round(result.start_equity, 6),
        "final_equity": round(result.final_equity, 6),
        "realized_pnl": round(result.realized_pnl, 6),
        "trades": len(result.trades),
        "wins": result.wins,
        "losses": result.losses,
        "win_rate": None if result.win_rate is None else round(result.win_rate, 4),
        "standdowns": result.standdowns,
    }


def router_summary(result: RouterResult) -> dict:
    """JSON-ready summary of a RouterResult (per-lane + totals)."""
    return {
        "mode": result.mode,
        "foci": list(result.foci),
        "paper_only": result.paper_only,
        "seed": result.seed,
        "iterations": result.iterations,
        "total_trades": result.total_trades,
        "total_wins": result.total_wins,
        "total_losses": result.total_losses,
        "total_net_pnl": round(result.total_net_pnl, 6),
        "combined_win_rate": (
            None if result.combined_win_rate is None else round(result.combined_win_rate, 4)
        ),
        "lanes": {name: _lane_summary(r) for name, r in result.lanes.items()},
    }


def _main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run the LYTA paper lane router.")
    parser.add_argument("--mode", choices=_MODES, default="multi",
                        help="multi = every lane; single = one --focus lane")
    parser.add_argument("--focus", choices=sorted(ALLOWED_FOCUSES), default=None,
                        help="required with --mode single")
    parser.add_argument("--iterations", type=int, default=160)
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args(argv)

    if args.mode == "single" and args.focus is None:
        parser.error("--mode single requires --focus")

    specs = load_all_lanes(LANES_DIR)
    result = run_router(
        specs,
        mode=args.mode,
        focus=args.focus,
        seed=args.seed,
        iterations=args.iterations,
        verbose=args.verbose,
    )

    print("LYTA PAPER ROUTER — observation only. No trades executed.")
    print(f"mode={result.mode} foci={','.join(result.foci)} "
          f"iterations={result.iterations} seed={result.seed}\n")
    for name, r in result.lanes.items():
        print(
            f"cell {name:<10} trades={len(r.trades):<3} wins={r.wins:<3} "
            f"losses={r.losses:<3} pnl={r.realized_pnl:+.6f} "
            f"final_equity={r.final_equity:.6f} standdowns={r.standdowns}"
        )
    rate = "n/a" if result.combined_win_rate is None else f"{result.combined_win_rate:.4f}"
    print(f"\nTOTAL trades={result.total_trades} wins={result.total_wins} "
          f"losses={result.total_losses} pnl={result.total_net_pnl:+.6f} "
          f"combined_win_rate={rate}")
    print(json.dumps(router_summary(result), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(_main())