"""Paper-only fill ledger and claim arithmetic helpers.

No trading, no network, no wallets, no signing. These helpers reconcile paper
fills against a reported ending balance and check the internal arithmetic of
self-reported claim posts. They are deliberately pure so they can be used in
tests and offline audits without touching the paper desk.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Iterable, Optional


_SIDE_VALUES = {"buy", "sell"}


def _dec(value: object) -> Decimal:
    """Convert a scalar to Decimal without binary-float noise."""
    if isinstance(value, Decimal):
        return value
    try:
        return Decimal(str(value))
    except InvalidOperation as exc:
        raise ValueError(f"not a number: {value!r}") from exc


@dataclass(frozen=True)
class Fill:
    """One paper fill. Costs are positive and subtract from cash.

    For a buy, cash decreases by qty * price + fee + slippage.
    For a sell, cash increases by qty * price - fee - slippage.
    """

    ts: str
    symbol: str
    side: str
    qty: float
    price: float
    fee: float = 0.0
    slippage: float = 0.0
    note: str = ""

    def __post_init__(self) -> None:
        if self.side not in _SIDE_VALUES:
            raise ValueError(f"side must be buy or sell, got {self.side!r}")
        if self.qty <= 0 or self.price <= 0:
            raise ValueError("qty and price must be positive")
        if self.fee < 0 or self.slippage < 0:
            raise ValueError("fee and slippage must be non-negative")


def fill_cash_flow(fill: Fill) -> Decimal:
    """Cash impact of one fill: negative for a buy, positive for a sell."""
    qty = _dec(fill.qty)
    price = _dec(fill.price)
    costs = _dec(fill.fee) + _dec(fill.slippage)
    gross = qty * price
    if fill.side == "buy":
        return -(gross + costs)
    return gross - costs


def reconstruct(start_balance: float, fills: Iterable[Fill]) -> Decimal:
    """Rebuild a cash balance from a starting balance and ordered fills."""
    balance = _dec(start_balance)
    for fill in fills:
        balance += fill_cash_flow(fill)
    return balance


def partial_exit(
    original_notional: float,
    fraction: float,
    multiple: float,
    fee: float = 0.0,
) -> dict[str, Decimal]:
    """Arithmetic for selling a fraction of a position at a price multiple.

    ``original_notional`` is the cost basis of the full position. The returned
    values separate the sold cost basis, gross/net proceeds, gross profit, and
    the remaining basis. This is a claim-arithmetic helper, not a fill.
    """
    if not 0 < fraction <= 1:
        raise ValueError("fraction must be > 0 and <= 1")
    if multiple <= 0:
        raise ValueError("multiple must be positive")

    basis = _dec(original_notional) * _dec(fraction)
    gross = basis * _dec(multiple)
    net = gross - _dec(fee)
    return {
        "sold_basis": basis,
        "gross_proceeds": gross,
        "net_proceeds": net,
        "gross_profit": net - basis,
        "remaining_basis": _dec(original_notional) - basis,
    }


def claim_counts(
    trades: int,
    wins: int,
    losses: int,
    checks: Optional[int] = None,
    rejected: Optional[int] = None,
) -> dict[str, object]:
    """Validate win/loss/check counts and return the rates.

    ``checks - rejected`` must equal ``trades`` when both are supplied.
    """
    if trades < 0 or wins < 0 or losses < 0:
        raise ValueError("counts must be non-negative")
    if wins + losses != trades:
        raise ValueError(
            f"counts do not add: {wins} wins + {losses} losses != {trades} trades"
        )
    if checks is not None and rejected is not None:
        if checks - rejected != trades:
            raise ValueError(
                f"checks - rejected != trades: {checks} - {rejected} != {trades}"
            )

    win_rate = Decimal(wins) / Decimal(trades) if trades else None
    loss_rate = Decimal(losses) / Decimal(trades) if trades else None
    return {
        "trades": trades,
        "wins": wins,
        "losses": losses,
        "win_rate": win_rate,
        "loss_rate": loss_rate,
        "checks_passed": (
            checks - rejected
            if checks is not None and rejected is not None
            else None
        ),
    }


def claim_ratio(start_balance: float, end_balance: float) -> dict[str, Decimal]:
    """Return the multiple and percentage return from start to end."""
    start = _dec(start_balance)
    if start <= 0:
        raise ValueError("start_balance must be positive")
    end = _dec(end_balance)
    multiple = end / start
    return {"multiple": multiple, "return_pct": (multiple - 1) * 100}