"""Issue #7 — per-trade, per-mint, total-exposure, and daily loss caps.

Specified, not wired into any runner. Size from verified wallet equity only.
Missing balances reject. Recompute after every accepted order.

This is not lyta_budget.py (latency/cost/pnl taste-and-optimize).

This run is observation only. No trades executed.
"""

from __future__ import annotations

from dataclasses import dataclass, field

DECLARATION = "This run is observation only. No trades executed."
WIRED_INTO_RUNNER = False
LAMPORTS_PER_SOL = 1_000_000_000
DEFAULT_RISK_PCT = 0.03


@dataclass(frozen=True)
class LossLimits:
    per_trade_lamports: int
    per_mint_lamports: int
    total_exposure_lamports: int
    daily_loss_lamports: int


@dataclass(frozen=True)
class WalletEquity:
    sol_lamports: int | None
    verified: bool
    source: str


@dataclass(frozen=True)
class OrderVerdict:
    ok: bool
    accepted: bool
    reason: str
    size_lamports: int
    fee_lamports: int
    mint: str


@dataclass
class LossBudget:
    limits: LossLimits
    equity: WalletEquity
    realized_lamports: int = 0
    fees_lamports: int = 0
    exposure_by_mint: dict[str, int] = field(default_factory=dict)
    unrealized_by_mint: dict[str, int] = field(default_factory=dict)

    def verified_equity_lamports(self) -> int | None:
        if not self.equity.verified or self.equity.sol_lamports is None:
            return None
        if self.equity.sol_lamports < 0:
            return None
        return int(self.equity.sol_lamports)

    def size_from_equity(self, risk_pct: float = DEFAULT_RISK_PCT) -> int:
        equity = self.verified_equity_lamports()
        if equity is None:
            return 0
        sized = int(equity * risk_pct)
        if sized < 0:
            return 0
        return min(sized, self.limits.per_trade_lamports)

    def total_exposure_lamports(self) -> int:
        return int(sum(self.exposure_by_mint.values()))

    def daily_loss_lamports(self) -> int:
        unrealized = int(sum(self.unrealized_by_mint.values()))
        pnl = int(self.realized_lamports) + unrealized - int(self.fees_lamports)
        return max(0, -pnl)

    def evaluate_order(self, mint: str, size_lamports: int, fee_lamports: int) -> OrderVerdict:
        if not mint:
            return OrderVerdict(False, False, "missing_mint", size_lamports, fee_lamports, mint)
        if self.verified_equity_lamports() is None:
            return OrderVerdict(
                False, False, "unverified_equity", size_lamports, fee_lamports, mint
            )
        if size_lamports <= 0:
            return OrderVerdict(
                False, False, "non_positive_size", size_lamports, fee_lamports, mint
            )
        if fee_lamports < 0:
            return OrderVerdict(False, False, "negative_fee", size_lamports, fee_lamports, mint)
        trade_cost = size_lamports + fee_lamports
        if trade_cost > self.limits.per_trade_lamports:
            return OrderVerdict(False, False, "per_trade_cap", size_lamports, fee_lamports, mint)
        mint_exposure = self.exposure_by_mint.get(mint, 0) + size_lamports
        if mint_exposure > self.limits.per_mint_lamports:
            return OrderVerdict(False, False, "per_mint_cap", size_lamports, fee_lamports, mint)
        if self.total_exposure_lamports() + size_lamports > self.limits.total_exposure_lamports:
            return OrderVerdict(
                False, False, "total_exposure_cap", size_lamports, fee_lamports, mint
            )
        projected_fees = self.fees_lamports + fee_lamports
        projected_pnl = (
            self.realized_lamports + int(sum(self.unrealized_by_mint.values())) - projected_fees
        )
        projected_loss = max(0, -projected_pnl)
        if projected_loss > self.limits.daily_loss_lamports:
            return OrderVerdict(False, False, "daily_loss_cap", size_lamports, fee_lamports, mint)
        if self.daily_loss_lamports() >= self.limits.daily_loss_lamports:
            return OrderVerdict(False, False, "daily_loss_cap", size_lamports, fee_lamports, mint)
        return OrderVerdict(True, False, "within_caps", size_lamports, fee_lamports, mint)

    def accept_order(self, mint: str, size_lamports: int, fee_lamports: int) -> OrderVerdict:
        verdict = self.evaluate_order(mint, size_lamports, fee_lamports)
        if not verdict.ok:
            return verdict
        self.exposure_by_mint[mint] = self.exposure_by_mint.get(mint, 0) + size_lamports
        self.fees_lamports += fee_lamports
        return OrderVerdict(True, True, "accepted", size_lamports, fee_lamports, mint)

    def mark_unrealized(self, mint: str, unrealized_lamports: int) -> None:
        self.unrealized_by_mint[mint] = int(unrealized_lamports)

    def realize(self, mint: str, realized_lamports: int, fee_lamports: int = 0) -> None:
        self.realized_lamports += int(realized_lamports)
        self.fees_lamports += int(fee_lamports)
        self.exposure_by_mint.pop(mint, None)
        self.unrealized_by_mint.pop(mint, None)
