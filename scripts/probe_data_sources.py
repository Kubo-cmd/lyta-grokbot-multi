#!/usr/bin/env python3
"""Report which lane data fields are actually sourceable for a real token, right now.

Read-only and paper-only: no trades, no wallet, no credentials printed.
A field that can't be sourced is printed as MISSING/NO_SOURCE -- never estimated.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def pick_candidate(explicit_mint: str | None) -> tuple[str | None, dict | None]:
    if explicit_mint:
        return explicit_mint, None
    from pumpfun_reverse_engineer import fetch_real_candidates

    cands = fetch_real_candidates(10)
    for c in cands:
        if c.get("chain") == "solana" and c.get("token_address"):
            return c["token_address"], c
    for c in cands:
        if c.get("token_address"):
            return c["token_address"], c
    return None, None


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--mint", help="token mint to probe (default: first Solana candidate)")
    ap.add_argument("--json", help="write the probe result here")
    args = ap.parse_args()

    mint, cand = pick_candidate(args.mint)
    if not mint:
        print("no mint found (pass --mint MINT)")
        return 2

    from pumpfun_desk_simulator import (
        _birdeye_holders,
        _solana_mint_rug_risk,
        _solana_top10_pct,
    )

    fields: dict[str, dict] = {}

    def put(name: str, status: str, value, note: str) -> None:
        fields[name] = {"status": status, "value": value, "note": note}

    if cand:
        for key, label in (
            ("liquidity_usd", "liquidity_usd"),
            ("buys_5m", "buys_5m"),
            ("volume_h24", "volume_24h"),
        ):
            v = cand.get(key)
            put(label, "LIVE" if v is not None else "MISSING", v, "DexScreener candidate")
    else:
        for label in ("liquidity_usd", "buys_5m", "volume_24h"):
            put(label, "MISSING", None, "candidate not fetched")

    holders = _birdeye_holders(mint)
    if holders:
        put("holders", "LIVE", holders.get("holders"), "Birdeye")
    else:
        put(
            "holders",
            "MISSING",
            None,
            "Birdeye key unset" if not os.environ.get("BIRDEYE_API_KEY")
            else "Birdeye call failed or returned no usable data",
        )

    top10 = _solana_top10_pct(mint)
    put(
        "top10_pct",
        "LIVE" if top10 is not None else "MISSING",
        top10,
        "Solana RPC getTokenLargestAccounts"
        if top10 is not None
        else "RPC unavailable or not a token",
    )

    rug = _solana_mint_rug_risk(mint)
    put(
        "rug_risk",
        "LIVE" if rug is not None else "MISSING",
        rug,
        "Solana mint/freeze authorities"
        if rug is not None
        else "RPC unavailable or not a mint",
    )

    # No pump.fun bonding-curve reader is wired; do not guess a PDA or formula.
    put("progress", "NO_SOURCE", None, "no curve account reader; MISSING, not 0")
    put("analyst_score", "NO_SOURCE", None, "no analyst source in the gate path")
    put("wallets", "MISSING", None, "not currently sourced")

    result = {
        "mint": mint,
        "label": (cand or {}).get("asset") or "explicit-mint",
        "chain": (cand or {}).get("chain"),
        "dex_id": (cand or {}).get("dexId"),
        "fields": fields,
    }
    print(f"mint: {mint}  ({result['label']}, {result['chain']}/{result['dex_id']})")
    for name, f in fields.items():
        val = f["value"]
        val_s = f"{val:g}" if isinstance(val, float) else str(val)
        print(f"  {name:<14} {f['status']:<10} {val_s:<12} {f['note']}")
    if args.json:
        with open(args.json, "w", encoding="utf-8") as fh:
            json.dump(result, fh, indent=2)
        print(f"wrote {args.json}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())