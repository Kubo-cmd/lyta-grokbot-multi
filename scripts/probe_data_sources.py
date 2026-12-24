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
        _desk_analyst_score,
        _enrich_rugcheck,
        _solana_mint_rug_risk,
        _solana_top10_pct,
    )

    fields: dict[str, dict] = {}

    def put(name: str, status: str, value, note: str) -> None:
        fields[name] = {"status": status, "value": value, "note": note}

    # Key-free RugCheck enrichment: holders / top10_pct / rug_risk / dev_pct
    # from api.rugcheck.xyz. Never fabricates progress or analyst_score.
    if cand:
        cand = _enrich_rugcheck(cand)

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

    holders = None
    # Prefer key-free RugCheck totalHolders when present; else Birdeye.
    cand_holders = (cand or {}).get("holders")
    if isinstance(cand_holders, int) and cand_holders > 0:
        holders = {"holders": cand_holders}
    else:
        holders = _birdeye_holders(mint)
    if holders:
        put("holders", "LIVE", holders.get("holders"), "Birdeye" if not cand_holders else "RugCheck")
    else:
        put(
            "holders",
            "MISSING",
            None,
            "Birdeye key unset" if not os.environ.get("BIRDEYE_API_KEY")
            else "Birdeye call failed or returned no usable data",
        )

    top10 = (cand or {}).get("top10_pct")
    if top10 is None:
        top10 = _solana_top10_pct(mint)
    put(
        "top10_pct",
        "LIVE" if top10 is not None else "MISSING",
        top10,
        "RugCheck top-holder sum"
        if top10 is not None and (cand or {}).get("top10_pct")
        else "Solana RPC getTokenLargestAccounts"
        if top10 is not None
        else "RPC unavailable or not a token",
    )

    rug = (cand or {}).get("rug_risk")
    if rug is None:
        rug = _solana_mint_rug_risk(mint)
    put(
        "rug_risk",
        "LIVE" if rug is not None else "MISSING",
        rug,
        "RugCheck score_normalised/10"
        if rug is not None and (cand or {}).get("rug_risk")
        else "Solana mint/freeze authorities"
        if rug is not None
        else "RPC unavailable or not a mint",
    )

    # analyst_score: deterministic desk scorer. Only computed when ALL score
    # inputs are present (the lane itself calls it only after every real gate
    # passes, so top10_pct/rug_risk are guaranteed there). Defaults would
    # fabricate inputs, so we refuse to score when they're missing.
    if cand:
        liq = cand.get("liquidity_usd")
        buys = cand.get("buys_5m")
        vol = cand.get("volume_h24") or cand.get("volume_24h")
        if liq is not None and buys is not None and top10 is not None and rug is not None:
            score = _desk_analyst_score(
                liquidity_usd=liq,
                buys_5m=buys,
                volume_24h=float(vol or 0.0),
                top10_pct=float(top10),
                rug_risk=float(rug),
            )
            put("analyst_score", "LIVE", score, "desk deterministic scorer (provisional)")
        elif liq is not None and buys is not None:
            put(
                "analyst_score",
                "PENDING",
                None,
                "needs top10_pct + rug_risk before desk scorer can run (lane computes after gates pass)",
            )
        else:
            put("analyst_score", "NO_SOURCE", None, "insufficient fields for desk scorer")
    else:
        put("analyst_score", "NO_SOURCE", None, "no candidate fetched")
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