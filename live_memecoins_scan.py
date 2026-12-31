"""live_memecoins_scan.py — observation-only instrumentation for the live memecoins path.

Runs the REAL production path (CandidatePipeline.score -> 8 bots over the round_to_pair pair)
and the REAL conservative lane gate (the exact MemecoinLane.entry_gate conditions, with honest
MISSING status when the live adapter does not carry a field) on live candidates.

Purpose: answer "why 0/30 qualified?" with data, not by loosening thresholds. Captures:
  * per-bot votes (kind/score/tag/missing/evidence) from the production 8-bot consensus,
  * which pair keys round_to_pair() synthesizes vs. never sets (proxies vs. absent),
  * the conservative 8-gate screen per condition (PASS/FAIL/MISSING),
  * stand-down reasons and micro-budget status.

PAPER-ONLY / ZERO-BURN: no orders, no trades, no wallets, no burns. This module never calls an
execution path. Observation only.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from collections import Counter

PAPER_ONLY = True
MAX_CAPITAL = 0.85  # mirrors pumpfun_pipeline.MAX_CAPITAL

# Conservative memecoins screen — mirrors MemecoinLane.entry_gate exactly.
# liquidity_usd lives on the Snapshot top-level; the other seven live in Snapshot.features.
SCREEN_A_GATES = [
    ("liquidity_usd", "ge", 50_000, "liquidity_below_50k"),
    ("top10_pct", "le", 30, "top10_above_30"),
    ("dev_pct", "le", 15, "dev_above_15"),
    ("holders", "ge", 30, "holders_below_30"),
    ("buys_5m", "ge", 4, "buys_below_4"),
    ("progress", "between", (10, 72), "progress_outside_10_72"),
    ("rug_risk", "le", 3, "rug_risk_above_3"),
    ("analyst_score", "ge", 0.60, "analyst_score_below_0.60"),
]

# Pair keys that pumpfun_paper_gate.round_to_pair() SYNTHESIZES (surrogates, not observations).
SYNTHETIC_PAIR_KEYS = ("vol24_usd", "liquidity_usd", "age_minutes")

# Pair keys the 8-bot production gate needs but round_to_pair() NEVER sets (absent from live data).
ABSENT_PAIR_KEYS = (
    "holders", "holder_addresses", "buyer_wallets", "top10_pct", "dev_pct",
    "progress", "rug_risk", "analyst_score", "spread_bps", "wallets",
)

# Adapter candidate keys that are absent from live DexScreener payload (not in the lane contract).
MISSING_FROM_ADAPTER = (
    "liquidity_usd", "spread_bps", "top10_pct", "dev_pct", "holders", "wallets",
    "progress", "rug_risk", "analyst_score", "volume_5m", "pump_h1",
)

# Execution hook — MUST stay None (paper-only). If ever set, the scan refuses to run.
ORDER_EXECUTOR = None


def _satisfies(op: str, val: float, ref) -> bool:
    if op == "ge":
        return val >= ref
    if op == "le":
        return val <= ref
    if op == "between":
        return ref[0] <= val <= ref[1]
    raise ValueError(f"unknown op {op!r}")


def audit_entry_gate(features: dict, present: set, liquidity_usd, missing_extra=None) -> dict:
    """Mirror MemecoinLane.entry_gate with honest MISSING status per condition.

    A condition is MISSING when the live adapter does not carry the field; that is a data
    gap, not a value failure. ok is True only when every gate PASSES (no FAIL, no MISSING).
    """
    missing_extra = set(missing_extra or ())
    conditions = []
    any_missing = False
    any_fail = False
    first_fail = None
    first_missing = None

    for key, op, ref, label in SCREEN_A_GATES:
        if key == "liquidity_usd":
            present_now = ("liquidity_usd" in present) and (liquidity_usd is not None)
            val = liquidity_usd
        else:
            present_now = (key in present) and (features.get(key) is not None)
            val = features.get(key)

        if not present_now:
            status = "MISSING"
            any_missing = True
            if first_missing is None:
                first_missing = f"missing:{key}"
        else:
            try:
                ok = _satisfies(op, float(val), ref)
            except (TypeError, ValueError):
                status = "MISSING"
                any_missing = True
                if first_missing is None:
                    first_missing = f"missing:{key}"
                conditions.append({"key": key, "status": "MISSING", "value": val, "reason": None})
                continue
            status = "PASS" if ok else "FAIL"
            if not ok:
                any_fail = True
                if first_fail is None:
                    first_fail = label
        conditions.append({
            "key": key, "status": status, "value": val,
            "reason": label if status == "FAIL" else None,
        })

    ok = (not any_missing) and (not any_fail)
    # Headline reason is the real gate failure when one exists; a data gap is
    # only the headline when nothing failed (so PENDING reads correctly).
    reason = None if ok else (first_fail or first_missing)
    return {
        "ok": ok,
        "reason": reason,
        "conditions": conditions,
        "missing": [c["key"] for c in conditions if c["status"] == "MISSING"],
        "fails": [c["key"] for c in conditions if c["status"] == "FAIL"],
    }


def build_lane_features(c: dict) -> tuple[dict, set, set]:
    """Map a live adapter candidate -> lanes/memecoins Snapshot.features + present/missing sets.

    Uses only what the adapter actually carries; anything else is recorded MISSING (not invented).
    """
    features: dict = {}
    present: set = set()

    def put(key, val):
        if val is not None and val != "":
            features[key] = val
            present.add(key)

    # Present in the live adapter payload.
    put("buys_5m", c.get("buys_5m"))
    put("sells_5m", c.get("sells_5m"))
    put("volume_24h", c.get("volume_h24"))
    put("price_change_5m", c.get("change_5m"))
    put("price_change_1h", c.get("change_1h"))
    put("price_change_24h", c.get("change_24h"))
    put("market_cap", c.get("market_cap"))
    put("fdv", c.get("fdv"))
    # Real adapter fields: DexScreener liquidity and optional Birdeye holders/top10.
    put("liquidity_usd", c.get("liquidity_usd"))
    put("holders", c.get("holders"))
    put("top10_pct", c.get("top10_pct"))
    # Key-free REAL rug_risk (derived from mint/freeze-authority revocation) when present.
    put("rug_risk", c.get("rug_risk"))
    # Enriched real fields the lane gates read (dev <15, progress 10-72,
    # analyst >=0.60). Only present when the enrichment path actually supplied
    # them; otherwise MISSING, never defaulted to a passing value.
    put("dev_pct", c.get("dev_pct"))
    put("progress", c.get("progress"))
    put("analyst_score", c.get("analyst_score"))

    # age_min is computable from pair_created_at (a real observation).
    pca = c.get("pair_created_at")
    if pca:
        try:
            if isinstance(pca, (int, float)):
                age = max(0.0, time.time() - float(pca))
            else:
                from datetime import datetime
                ts = datetime.fromisoformat(str(pca).replace("Z", "+00:00")).timestamp()
                age = max(0.0, time.time() - ts)
            put("age_min", round(age, 2))
        except Exception as exc:
            print(
                f"[WARN] age_min unavailable for {c.get('asset', '?')}: {type(exc).__name__}",
                file=sys.stderr,
            )

    # Absent from the adapter (would be MISSING in the lane).
    missing_extra = set(MISSING_FROM_ADAPTER) - present
    return features, present, missing_extra


def run_candidate(pipe, c: dict) -> dict:
    """Score one candidate through the REAL production path and audit the conservative lane."""
    # 1) Real production path: row -> round_to_pair -> 8 bots -> consensus.
    res = pipe.score(c)

    # 2) Rebuild the pair deterministically to audit proxy/absent keys.
    from pumpfun_paper_gate import round_to_pair
    from pumpfun_reverse_engineer import verdict_for as re_verdict
    row = re_verdict(c)
    pair = round_to_pair(row, time.strftime("%Y-%m-%dT%H:%M:%S"))
    pair["base"] = c.get("asset")

    synthetic_present = [k for k in SYNTHETIC_PAIR_KEYS if k in pair]
    absent_present = [k for k in ABSENT_PAIR_KEYS if k not in pair]

    # 3) Conservative lane screen (honest MISSING).
    features, present, missing_extra = build_lane_features(c)
    lane = audit_entry_gate(
        features, present, liquidity_usd=c.get("liquidity_usd"), missing_extra=missing_extra
    )
    # Pending = no data to evaluate, not a failed gate. Never counted as
    # qualified, and never presented as a signal.
    lane["pending"] = bool(not lane["ok"] and not lane["fails"] and lane["missing"])

    bots = [
        {
            "name": b.name,
            "kind": b.kind,
            "score": round(float(b.score), 4),
            "tag": b.tag,
            "missing": b.missing,
            "evidence": str(b.evidence)[:200],
        }
        for b in res.get("bot_details", [])
    ]

    return {
        "asset": c.get("asset"),
        "chain": c.get("chain"),
        "price_usd": c.get("price_usd"),
        "source": "live",
        "production": {
            "decision": res.get("decision"),
            "qualified": bool(res.get("qualified")),
            "consent": res.get("consent"),
            "consent_min": res.get("consent_min"),
            "combined_score": round(float(res.get("combined_score") or 0.0), 4),
            "tag": res.get("tag"),
            "micro_budget_ok": bool(res.get("micro_budget_ok")),
            "stand_down_reasons": sorted(res.get("stand_down_reasons", [])),
        },
        "pair_proxies_used": synthetic_present,
        "pair_fields_absent": absent_present,
        "lane_screen_a": lane,
        "bots": bots,
    }


def aggregate(records: list[dict]) -> dict:
    n = len(records)
    q_b = sum(1 for r in records if r["production"]["qualified"])
    q_a = sum(1 for r in records if r["lane_screen_a"]["ok"])
    consents = [r["production"]["consent"] for r in records]
    bot_kinds = Counter()
    bot_missing = Counter()
    stand = Counter()
    proxies = Counter()
    absent = Counter()
    lane_missing = Counter()
    lane_fails = Counter()
    lane_pending = 0
    lane_failed = 0
    for r in records:
        for b in r["bots"]:
            bot_kinds[b["kind"]] += 1
            if b["missing"]:
                bot_missing[b["name"]] += 1
        for s in r["production"]["stand_down_reasons"]:
            stand[s] += 1
        for k in r["pair_proxies_used"]:
            proxies[k] += 1
        for k in r["pair_fields_absent"]:
            absent[k] += 1
        for k in r["lane_screen_a"]["missing"]:
            lane_missing[k] += 1
        for k in r["lane_screen_a"]["fails"]:
            lane_fails[k] += 1
        if r["lane_screen_a"].get("pending"):
            lane_pending += 1
        elif not r["lane_screen_a"]["ok"]:
            lane_failed += 1
    consent_hist = Counter(consents)
    return {
        "n": n,
        "qualified_production": q_b,
        "qualified_lane_a": q_a,
        "consent_hist": {str(k): v for k, v in sorted(consent_hist.items())},
        "mean_consent": round(sum(consents) / n, 3) if n else 0.0,
        "bot_kinds": dict(bot_kinds),
        "bots_with_missing": dict(bot_missing),
        "stand_down_reasons": dict(stand),
        "pair_proxies_used": dict(proxies),
        "pair_fields_absent": dict(absent),
        "lane_a_missing": dict(lane_missing),
        "lane_a_fails": dict(lane_fails),
        "lane_pending": lane_pending,
        "lane_failed": lane_failed,
    }


def fetch_candidates(limit: int = 30) -> list[dict]:
    """Real live candidates via the repo adapter (DexScreener), falling back to seed."""
    from pumpfun_reverse_engineer import fetch_real_candidates
    return fetch_real_candidates(limit=limit)


def scan(limit: int = 30, json_out: str | None = None, verbose: bool = True) -> dict:
    """Observation-only scan. Never executes an order (paper-only invariant)."""
    if not PAPER_ONLY:
        raise RuntimeError("paper-only invariant violated: PAPER_ONLY must be True")
    if ORDER_EXECUTOR is not None:
        raise RuntimeError("paper-only invariant violated: ORDER_EXECUTOR must be None")

    from pumpfun_pipeline import CandidatePipeline

    candidates = fetch_candidates(limit)
    # Honour --limit at the scan boundary too, even if a caller/fetch path
    # returns more rows: we never score or emit more than asked.
    candidates = list(candidates)[: max(0, int(limit))]
    # Best-effort: attach REAL on-chain pump.fun bonding-curve progress to Solana
    # candidates (never fabricates; failures leave MISSING). Wrapped so an RPC
    # hiccup can't break the scan. EVM/invalid/mayhem mints are skipped by the helper.
    enrichment_errors = []
    try:
        from pumpfun_desk_simulator import _enrich_curve_progress
        _enrich_curve_progress(candidates, timeout=5)
    except Exception as exc:
        enrichment_errors.append("curve_progress")
        print(f"[WARN] curve progress unavailable: {type(exc).__name__}", file=sys.stderr)
    # Best-effort: attach a REAL desk analyst_score (pure, no network) when all
    # five inputs are present; otherwise it stays absent so the lane reports a
    # data gap instead of a fabricated pass. Wrapped so it can't break the scan.
    try:
        from pumpfun_desk_simulator import _enrich_analyst
        _enrich_analyst(candidates)
    except Exception as exc:
        enrichment_errors.append("analyst_score")
        print(f"[WARN] analyst score unavailable: {type(exc).__name__}", file=sys.stderr)
    scratch = os.environ.get("TMPDIR") or "/tmp"
    state = os.path.join(scratch, "lyta_live_scan_state.json")
    pipe = CandidatePipeline(state_path=state)

    records = [run_candidate(pipe, c) for c in candidates]
    summary = aggregate(records)
    summary["source"] = "live_incomplete" if enrichment_errors else "live"
    summary["enrichment_errors"] = enrichment_errors
    summary["limit_requested"] = limit
    summary["n_actual"] = len(records)

    if verbose:
        print(f"\n=== LIVE memecoins observation scan (paper-only, no trades) — n={len(records)} ===")
        print(f"{'asset':16s} {'B(q/dec/cons/comb)':30s} {'laneA':22s} {'proxies':22s} {'absent(holders etc)':24s} veto bots")
        for r in records:
            p = r["production"]
            b = f"{'Y' if p['qualified'] else '-'} {p['decision'][:9]:9s} {str(p['consent'])+'/'+str(p['consent_min']):7s} {p['combined_score']:+.3f}"
            la = r["lane_screen_a"]
            if la["ok"]:
                lac = "OK"
            elif la["fails"]:
                lac = "FAIL:" + ",".join(la["fails"][:2])
                if la["missing"]:
                    lac += "+MISSING"
                lac = lac[:22]
            else:
                lac = "PENDING:" + ",".join(la["missing"][:2])[:20]
            px = ",".join(r["pair_proxies_used"]) or "-"
            ab = "holders" if "holders" in r["pair_fields_absent"] else "-"
            vetos = ",".join(b["name"].replace("Bot", "") for b in r["bots"] if b["kind"] != "buy" and not b["missing"])[:40]
            print(f"{str(r['asset'])[:15]:16s} {b:30s} {lac:22s} {px[:22]:22s} {ab:24s} {vetos}")
        print("\n--- aggregate ---")
        print(json.dumps(summary, indent=2, default=str))

    if json_out:
        os.makedirs(os.path.dirname(os.path.abspath(json_out)), exist_ok=True)
        with open(json_out, "w") as f:
            json.dump({"summary": summary, "records": records}, f, indent=2, default=str)

    return {"summary": summary, "records": records}


def _execute_order(*args, **kwargs):  # pragma: no cover - paper-only guard
    raise RuntimeError("live_memecoins_scan is paper-only: order execution is disabled")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Observation-only live memecoins scan (paper-only).")
    ap.add_argument("--limit", type=int, default=30)
    ap.add_argument("--json-out", default=None)
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    result = scan(limit=args.limit, json_out=args.json_out, verbose=not args.quiet)
    if result["summary"].get("enrichment_errors"):
        print(
            "[INCOMPLETE] live scan finished with enrichment errors: "
            + ", ".join(result["summary"]["enrichment_errors"]),
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())