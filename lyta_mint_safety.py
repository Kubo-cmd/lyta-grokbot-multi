"""Issue #4 — fail closed on mint, pool, authority, concentration, and quotes.

Fixture-only. Not wired into any runner. Missing, stale, malformed, or
contradictory checks reject. No default analyst/rug/liquidity scores.

This run is observation only. No trades executed.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

DECLARATION = "This run is observation only. No trades executed."
WIRED_INTO_RUNNER = False
MAX_AGE_S = 60
MAX_TRANSFER_FEE_BPS = 0
MAX_CREATOR_PCT = 5.0
MAX_TOP10_PCT = 20.0
MIN_EXIT_LIQUIDITY_SOL = 1.0
_BASE58 = frozenset("123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz")


@dataclass(frozen=True)
class Quote:
    mint: str
    pool: str
    side: str
    in_amount: int
    out_amount: int
    price_impact_bps: int
    source: str


@dataclass(frozen=True)
class MintSafetySnapshot:
    mint: str
    pool: str
    bonding_curve: str
    mint_authority: str | None
    freeze_authority: str | None
    transfer_fee_bps: int | None
    creator_pct: float | None
    top10_pct: float | None
    exit_liquidity_sol: float | None
    quote_buy: Quote | None
    quote_sell: Quote | None
    observed_at_unix: int
    packet_now_unix: int
    source: str


@dataclass(frozen=True)
class MintSafetyVerdict:
    ok: bool
    order_eligible: bool
    reason: str


def mint_well_formed(mint: object) -> bool:
    if not isinstance(mint, str) or not mint:
        return False
    if any(ch.isspace() for ch in mint):
        return False
    if not (32 <= len(mint) <= 44):
        return False
    return all(ch in _BASE58 for ch in mint)


def _quote_from_mapping(raw: object) -> Quote | None:
    if not isinstance(raw, Mapping):
        return None
    try:
        return Quote(
            mint=str(raw["mint"]),
            pool=str(raw["pool"]),
            side=str(raw["side"]).strip().lower(),
            in_amount=int(raw["in_amount"]),
            out_amount=int(raw["out_amount"]),
            price_impact_bps=int(raw["price_impact_bps"]),
            source=str(raw["source"]),
        )
    except (KeyError, TypeError, ValueError):
        return None


def snapshot_from_mapping(data: Mapping[str, Any]) -> MintSafetySnapshot:
    def _opt_str(key: str) -> str | None:
        value = data.get(key)
        if value is None:
            return None
        return str(value)

    def _opt_int(key: str) -> int | None:
        value = data.get(key)
        if value is None:
            return None
        try:
            return int(value)
        except (TypeError, ValueError):
            return None

    def _opt_float(key: str) -> float | None:
        value = data.get(key)
        if value is None:
            return None
        try:
            return float(value)
        except (TypeError, ValueError):
            return None

    return MintSafetySnapshot(
        mint=str(data.get("mint") or ""),
        pool=str(data.get("pool") or ""),
        bonding_curve=str(data.get("bonding_curve") or ""),
        mint_authority=_opt_str("mint_authority"),
        freeze_authority=_opt_str("freeze_authority"),
        transfer_fee_bps=_opt_int("transfer_fee_bps"),
        creator_pct=_opt_float("creator_pct"),
        top10_pct=_opt_float("top10_pct"),
        exit_liquidity_sol=_opt_float("exit_liquidity_sol"),
        quote_buy=_quote_from_mapping(data.get("quote_buy")),
        quote_sell=_quote_from_mapping(data.get("quote_sell")),
        observed_at_unix=_opt_int("observed_at_unix") or 0,
        packet_now_unix=_opt_int("packet_now_unix") or 0,
        source=str(data.get("source") or ""),
    )


def load_snapshot(path: str | Path) -> MintSafetySnapshot:
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(payload, Mapping):
        raise ValueError("mint safety fixture must be an object")
    return snapshot_from_mapping(payload)


def _quote_problem(quote: Quote | None, *, snap: MintSafetySnapshot, side: str) -> str | None:
    if quote is None:
        return "missing_quote"
    if quote.side != side:
        return "contradictory_quote"
    if quote.mint != snap.mint or quote.pool != snap.pool:
        return "contradictory_quote"
    if quote.in_amount <= 0 or quote.out_amount <= 0:
        return "quote_no_fill"
    if not quote.source:
        return "missing_quote"
    return None


def evaluate_mint_safety(
    snap: MintSafetySnapshot,
    *,
    max_age_s: int = MAX_AGE_S,
) -> MintSafetyVerdict:
    """Reject unless every required chain/quote field is present and consistent."""
    if not mint_well_formed(snap.mint):
        return MintSafetyVerdict(ok=False, order_eligible=False, reason="malformed_mint")
    if not snap.pool:
        return MintSafetyVerdict(ok=False, order_eligible=False, reason="missing_pool")
    if not snap.bonding_curve:
        return MintSafetyVerdict(ok=False, order_eligible=False, reason="missing_bonding_curve")
    if not snap.source:
        return MintSafetyVerdict(ok=False, order_eligible=False, reason="missing_source")
    age = int(snap.packet_now_unix) - int(snap.observed_at_unix)
    if age < 0 or age > max_age_s:
        return MintSafetyVerdict(ok=False, order_eligible=False, reason="stale")
    if snap.mint_authority is None:
        return MintSafetyVerdict(ok=False, order_eligible=False, reason="missing_mint_authority")
    if snap.mint_authority != "revoked":
        return MintSafetyVerdict(ok=False, order_eligible=False, reason="mint_authority_enabled")
    if snap.freeze_authority is None:
        return MintSafetyVerdict(ok=False, order_eligible=False, reason="missing_freeze_authority")
    if snap.freeze_authority != "revoked":
        return MintSafetyVerdict(ok=False, order_eligible=False, reason="freeze_authority_enabled")
    if snap.transfer_fee_bps is None:
        return MintSafetyVerdict(ok=False, order_eligible=False, reason="missing_transfer_fee")
    if snap.transfer_fee_bps > MAX_TRANSFER_FEE_BPS or snap.transfer_fee_bps < 0:
        return MintSafetyVerdict(ok=False, order_eligible=False, reason="transfer_fee")
    if snap.creator_pct is None:
        return MintSafetyVerdict(ok=False, order_eligible=False, reason="missing_creator_pct")
    if snap.creator_pct > MAX_CREATOR_PCT:
        return MintSafetyVerdict(ok=False, order_eligible=False, reason="creator_concentration")
    if snap.top10_pct is None:
        return MintSafetyVerdict(ok=False, order_eligible=False, reason="missing_top10_pct")
    if snap.top10_pct > MAX_TOP10_PCT:
        return MintSafetyVerdict(ok=False, order_eligible=False, reason="top10_concentration")
    if snap.exit_liquidity_sol is None:
        return MintSafetyVerdict(ok=False, order_eligible=False, reason="missing_exit_liquidity")
    if snap.exit_liquidity_sol < MIN_EXIT_LIQUIDITY_SOL:
        return MintSafetyVerdict(ok=False, order_eligible=False, reason="exit_liquidity")
    buy_problem = _quote_problem(snap.quote_buy, snap=snap, side="buy")
    if buy_problem:
        return MintSafetyVerdict(ok=False, order_eligible=False, reason=buy_problem)
    sell_problem = _quote_problem(snap.quote_sell, snap=snap, side="sell")
    if sell_problem:
        return MintSafetyVerdict(ok=False, order_eligible=False, reason=sell_problem)
    return MintSafetyVerdict(ok=True, order_eligible=True, reason="safe")
