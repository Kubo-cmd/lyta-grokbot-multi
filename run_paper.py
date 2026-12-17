#!/usr/bin/env python3
"""Run every focus lane in one deterministic paper-only pass.

Usage:
    python run_paper.py [--iterations 160] [--seed 7] [--verbose]

This is observation-only: no trades, orders, wallets, or RPC calls.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from papercore.lanes import run_lane  # noqa: E402
from papercore.spec import ALLOWED_FOCUSES, load_all_lanes  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Run the LYTA paper desk.")
    parser.add_argument("--iterations", type=int, default=160)
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--verbose", action="store_true")
    parser.add_argument(
        "--lane",
        action="append",
        choices=sorted(ALLOWED_FOCUSES),
        default=None,
        help="run only this focus; repeat for several",
    )
    args = parser.parse_args()

    specs = load_all_lanes(ROOT / "lanes")
    foci = tuple(args.lane) if args.lane else tuple(
        ("memecoins", "perps", "prediction", "spot")
    )
    print("LYTA PAPER DESK — observation only. No trades executed.")
    print(f"lanes={len(foci)} iterations={args.iterations} seed={args.seed}\n")

    summaries = {}
    for focus in foci:
        spec = specs[focus]
        result = run_lane(
            spec,
            seed=args.seed,
            iterations=args.iterations,
            verbose=args.verbose,
        )
        summaries[focus] = {
            "lane": result.lane,
            "focus": focus,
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
        print(
            f"cell {focus:<10} trades={len(result.trades):<3} "
            f"wins={result.wins:<3} losses={result.losses:<3} "
            f"pnl={result.realized_pnl:+.6f} "
            f"final_equity={result.final_equity:.6f} "
            f"standdowns={result.standdowns}"
        )

    print("\nJSON:")
    print(json.dumps(summaries, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
