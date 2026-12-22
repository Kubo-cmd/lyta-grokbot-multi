"""Fail-closed mint/pool safety validator for the LYTA paper desk (issue #4).

Pure core: no network, no signing, no order placement. A data-source layer
(chain reader, quote source) produces a MintSafetySnapshot; this module
decides eligibility. Every field is optional in the snapshot because real
feeds omit things — and every omission is a rejection, not a default.
Unknown fails. That is the whole point: the previous adapter turned
missing analyst/rug/liquidity values into passing defaults.

Synthetic snapshots (simulator-generated) are ineligible by construction
on any live-capable path. Paper research can still use them, labeled.

Threshold defaults reuse the desk's existing config where it exists:
top-10 <= 30%, creator/dev <= 15%, pool fee <= 4%, liquidity floor
$50,000 (MIN_LIQ). Freshness, transfer-fee, and quote caps are new and
configurable via SafetyPolicy.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum

_BASE58 = re.compile(r"^[1-9A-HJ-NP-Za-km-z]{32,44}$")

# Token-2022 extensions that can block, redirect, or confiscate transfers.
DEFAULT_BLOCKED_EXTENSIONS = frozenset(
    {
        "transfer_hook",
        "permanent_delegate",
        "non_transferable",
        "confidential_transfer",
        "mint_close_authority",
        "default_account_state_frozen",
        "pausable",
    }
)


class CheckStatus(StrEnum):
    PASS = "pass"
    FAIL = "fail"
    UNKNOWN = "unknown"  # treated as fail for eligibility


@dataclass(frozen=True)
class QuoteEvidence:
    """Buy+sell quote/simulation for the intended size, before entry."""

    buy_ok: bool | None = None
    sell_ok: bool | None = None
    price_impact_pct: float | None = None
    round_trip_loss_pct: float | None = None
    size_sol: float | None = None
    quoted_at: datetime | None = None
    mint: str | None = None  # must match the snapshot mint


@dataclass(frozen=True)
class MintSafetySnapshot:
    mint: str | None = None
    pool: str | None = None  # pool or bonding-curve account
    mint_authority: str | None = None  # None means revoked ONLY if authority_known
    freeze_authority: str | None = None
    authority_known: bool = False  # distinguishes "revoked" from "not fetched"
    token_program: str | None = None  # "spl-token" | "token-2022"
    extensions: tuple[str, ...] | None = None  # None = not fetched
    transfer_fee_bps: int | None = None  # 0 for plain SPL tokens
    creator: str | None = None
    creator_pct: float | None = None
    top10_pct: float | None = None
    holders: int | None = None
    liquidity_usd: float | None = None
    pool_fee_pct: float | None = None  # as a fraction, e.g. 0.01 = 1%
    quote: QuoteEvidence | None = None
    observed_at: datetime | None = None
    slot: int | None = None
    source: str | None = None
    synthetic: bool = False


@dataclass(frozen=True)
class SafetyPolicy:
    min_liquidity_usd: float = 50_000.0  # MIN_LIQ
    max_top10_pct: float = 30.0  # PO_TOP10_MAX
    max_creator_pct: float = 15.0  # PO_DEV_MAX
    max_pool_fee_pct: float = 0.04  # PO_MAX_POOL_FEE
    max_transfer_fee_bps: int = 100  # 1%; new — flag if you want 0
    max_age_seconds: float = 15.0  # new — snapshot freshness bound
    max_slot_lag: int = 40  # new — ~16s at 400ms slots
    max_clock_skew_seconds: float = 5.0
    max_price_impact_pct: float = 5.0  # new — quote caps
    max_round_trip_loss_pct: float = 10.0
    min_holders: int = 30  # PO_MIN_HOLDERS
    blocked_extensions: frozenset = DEFAULT_BLOCKED_EXTENSIONS
    require_quote: bool = True


@dataclass(frozen=True)
class Check:
    name: str
    status: CheckStatus
    reason: str


@dataclass(frozen=True)
class SafetyVerdict:
    eligible: bool
    checks: tuple[Check, ...]
    mint: str | None
    pool: str | None
    source: str | None

    @property
    def reasons(self) -> list[str]:
        return [f"{c.name}: {c.reason}" for c in self.checks if c.status is not CheckStatus.PASS]


def _is_address(value: str | None) -> bool:
    return isinstance(value, str) and bool(_BASE58.match(value))


def validate_snapshot(
    snap: MintSafetySnapshot,
    policy: SafetyPolicy = SafetyPolicy(),
    *,
    now: datetime | None = None,
    current_slot: int | None = None,
) -> SafetyVerdict:
    now = now or datetime.now(UTC)
    checks: list[Check] = []

    def add(name: str, status: CheckStatus, reason: str) -> None:
        checks.append(Check(name, status, reason))

    def unknown(name: str, what: str) -> None:
        add(name, CheckStatus.UNKNOWN, f"{what} not provided")

    # -- identity ------------------------------------------------------
    if snap.synthetic:
        add(
            "synthetic", CheckStatus.FAIL, "synthetic snapshot is ineligible on a live-capable path"
        )
    else:
        add("synthetic", CheckStatus.PASS, "not synthetic")

    for name, value in (("mint", snap.mint), ("pool", snap.pool)):
        if value is None:
            unknown(name, name)
        elif not _is_address(value):
            add(name, CheckStatus.FAIL, f"{name} is not a valid address: {value!r}")
        else:
            add(name, CheckStatus.PASS, value)
    if snap.mint and snap.pool and snap.mint == snap.pool:
        add("mint_pool_distinct", CheckStatus.FAIL, "mint and pool are the same account")

    if not snap.source:
        unknown("source", "data source")
    else:
        add("source", CheckStatus.PASS, snap.source)

    # -- freshness -----------------------------------------------------
    if snap.observed_at is None:
        unknown("freshness", "observed_at")
    else:
        age = (now - snap.observed_at).total_seconds()
        if age < -policy.max_clock_skew_seconds:
            add(
                "freshness",
                CheckStatus.FAIL,
                f"observed_at is {-age:.0f}s in the future (clock skew or bad data)",
            )
        elif age > policy.max_age_seconds:
            add(
                "freshness",
                CheckStatus.FAIL,
                f"snapshot is {age:.0f}s old (max {policy.max_age_seconds:.0f}s)",
            )
        else:
            add("freshness", CheckStatus.PASS, f"{max(age, 0):.0f}s old")

    if current_slot is not None:
        if snap.slot is None:
            unknown("slot_lag", "slot")
        elif snap.slot > current_slot:
            add("slot_lag", CheckStatus.FAIL, "snapshot slot is ahead of current slot")
        elif current_slot - snap.slot > policy.max_slot_lag:
            add(
                "slot_lag",
                CheckStatus.FAIL,
                f"slot lag {current_slot - snap.slot} > {policy.max_slot_lag}",
            )
        else:
            add("slot_lag", CheckStatus.PASS, f"lag {current_slot - snap.slot}")

    # -- authorities ---------------------------------------------------
    if not snap.authority_known:
        unknown("authorities", "mint/freeze authority state")
    else:
        if snap.mint_authority is not None:
            add(
                "mint_authority",
                CheckStatus.FAIL,
                f"mint authority not revoked: {snap.mint_authority}",
            )
        else:
            add("mint_authority", CheckStatus.PASS, "revoked")
        if snap.freeze_authority is not None:
            add(
                "freeze_authority",
                CheckStatus.FAIL,
                f"freeze authority not revoked: {snap.freeze_authority}",
            )
        else:
            add("freeze_authority", CheckStatus.PASS, "revoked")

    # -- token program / extensions ------------------------------------
    if snap.token_program not in ("spl-token", "token-2022"):
        unknown("token_program", f"recognized token program (got {snap.token_program!r})")
    else:
        add("token_program", CheckStatus.PASS, snap.token_program)

    if snap.extensions is None:
        unknown("extensions", "extension list")
    else:
        blocked = sorted(set(snap.extensions) & policy.blocked_extensions)
        if blocked:
            add("extensions", CheckStatus.FAIL, f"blocked extensions present: {blocked}")
        else:
            add(
                "extensions", CheckStatus.PASS, f"{len(snap.extensions)} extension(s), none blocked"
            )

    if snap.transfer_fee_bps is None:
        unknown("transfer_fee", "transfer fee")
    elif snap.transfer_fee_bps < 0:
        add("transfer_fee", CheckStatus.FAIL, "negative transfer fee (malformed)")
    elif snap.transfer_fee_bps > policy.max_transfer_fee_bps:
        add(
            "transfer_fee",
            CheckStatus.FAIL,
            f"{snap.transfer_fee_bps} bps > cap {policy.max_transfer_fee_bps} bps",
        )
    else:
        add("transfer_fee", CheckStatus.PASS, f"{snap.transfer_fee_bps} bps")

    # -- concentration ---------------------------------------------------
    for name, value, cap in (
        ("creator_concentration", snap.creator_pct, policy.max_creator_pct),
        ("top10_concentration", snap.top10_pct, policy.max_top10_pct),
    ):
        if value is None:
            unknown(name, name)
        elif not (0 <= value <= 100):
            add(name, CheckStatus.FAIL, f"{value}% is malformed")
        elif value > cap:
            add(name, CheckStatus.FAIL, f"{value:.1f}% > cap {cap:.1f}%")
        else:
            add(name, CheckStatus.PASS, f"{value:.1f}%")

    if (
        snap.creator_pct is not None
        and snap.top10_pct is not None
        and snap.creator_pct > snap.top10_pct
    ):
        add(
            "concentration_consistency",
            CheckStatus.FAIL,
            "creator % exceeds top-10 % (contradictory data)",
        )

    if snap.holders is None:
        unknown("holders", "holder count")
    elif snap.holders < policy.min_holders:
        add("holders", CheckStatus.FAIL, f"{snap.holders} < {policy.min_holders}")
    else:
        add("holders", CheckStatus.PASS, str(snap.holders))

    # -- liquidity / pool fee --------------------------------------------
    if snap.liquidity_usd is None:
        unknown("liquidity", "liquidity_usd")
    elif snap.liquidity_usd < 0:
        add("liquidity", CheckStatus.FAIL, "negative liquidity (malformed)")
    elif snap.liquidity_usd < policy.min_liquidity_usd:
        add(
            "liquidity",
            CheckStatus.FAIL,
            f"${snap.liquidity_usd:,.0f} < floor ${policy.min_liquidity_usd:,.0f}",
        )
    else:
        add("liquidity", CheckStatus.PASS, f"${snap.liquidity_usd:,.0f}")

    if snap.pool_fee_pct is None:
        unknown("pool_fee", "pool fee")
    elif not (0 <= snap.pool_fee_pct <= 1):
        add("pool_fee", CheckStatus.FAIL, f"{snap.pool_fee_pct} is malformed")
    elif snap.pool_fee_pct > policy.max_pool_fee_pct:
        add(
            "pool_fee",
            CheckStatus.FAIL,
            f"{snap.pool_fee_pct:.2%} > cap {policy.max_pool_fee_pct:.2%}",
        )
    else:
        add("pool_fee", CheckStatus.PASS, f"{snap.pool_fee_pct:.2%}")

    # -- sellability quote -------------------------------------------------
    if policy.require_quote:
        q = snap.quote
        if q is None:
            unknown("quote", "buy/sell quote evidence")
        else:
            if q.mint is not None and snap.mint is not None and q.mint != snap.mint:
                add("quote_mint", CheckStatus.FAIL, "quote is for a different mint")
            if q.buy_ok is not True:
                add(
                    "quote_buy",
                    CheckStatus.FAIL if q.buy_ok is False else CheckStatus.UNKNOWN,
                    "buy quote did not succeed" if q.buy_ok is False else "buy quote not provided",
                )
            else:
                add("quote_buy", CheckStatus.PASS, "buy quote ok")
            if q.sell_ok is not True:
                add(
                    "quote_sell",
                    CheckStatus.FAIL if q.sell_ok is False else CheckStatus.UNKNOWN,
                    "sell quote did not succeed — exit not proven"
                    if q.sell_ok is False
                    else "sell quote not provided — exit not proven",
                )
            else:
                add("quote_sell", CheckStatus.PASS, "sell quote ok")
            for name, value, cap in (
                ("price_impact", q.price_impact_pct, policy.max_price_impact_pct),
                ("round_trip_loss", q.round_trip_loss_pct, policy.max_round_trip_loss_pct),
            ):
                if value is None:
                    unknown(name, name)
                elif value < 0 or value > cap:
                    add(name, CheckStatus.FAIL, f"{value:.1f}% outside 0–{cap:.1f}%")
                else:
                    add(name, CheckStatus.PASS, f"{value:.1f}%")
            if q.quoted_at is None:
                unknown("quote_freshness", "quoted_at")
            else:
                qage = (now - q.quoted_at).total_seconds()
                if qage > policy.max_age_seconds or qage < -policy.max_clock_skew_seconds:
                    add("quote_freshness", CheckStatus.FAIL, f"quote is {qage:.0f}s old")
                else:
                    add("quote_freshness", CheckStatus.PASS, f"{max(qage, 0):.0f}s old")

    eligible = all(c.status is CheckStatus.PASS for c in checks)
    return SafetyVerdict(
        eligible=eligible,
        checks=tuple(checks),
        mint=snap.mint,
        pool=snap.pool,
        source=snap.source,
    )
