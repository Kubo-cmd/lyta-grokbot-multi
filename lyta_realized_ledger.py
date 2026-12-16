"""Append-only hash-chained ledger of confirmed balance deltas.

Realized P&L is lamport arithmetic on confirmed pre/post balances.
Quotes and paper marks never enter realized P&L.

Paper-only module: no RPC, wallet, signing, or live capital.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass
from typing import List, Tuple


ATA_RENT_LAMPORTS = 2_039_280
PAPER_PNL_LABEL = "PAPER_MARK — not realized"
GENESIS_HASH = "0" * 64


class DuplicateSignatureError(ValueError):
    pass


class LedgerMutationError(ValueError):
    pass


@dataclass(frozen=True)
class ConfirmedTx:
    intent_id: str
    signature: str
    slot: int
    status: str
    pre_sol: int
    post_sol: int
    pre_token: int
    post_token: int
    fee_lamports: int
    rent_lamports: int
    evidence_ref: str
    consensus_ref: str
    day: str
    mint: str
    flow_type: str


@dataclass(frozen=True)
class LedgerEntry:
    tx: ConfirmedTx
    prev_hash: str
    entry_hash: str


@dataclass(frozen=True)
class PaperMark:
    lamports: int
    label: str = PAPER_PNL_LABEL


@dataclass(frozen=True)
class IntentRecon:
    ok: bool
    reason: str = ""


@dataclass(frozen=True)
class DayRecon:
    ok: bool
    wallet_delta_sol: int
    external_flow_sol: int
    realized_lamports: int
    flow_types: str
    reason: str = ""


class KillSwitch:
    def __init__(self) -> None:
        self.tripped = False
        self.reason = ""

    def trip(self, reason: str) -> None:
        self.tripped = True
        self.reason = reason


def mix_forbidden(realized: int, paper: PaperMark) -> int:
    raise TypeError("paper marks cannot mix into realized P&L")


def _canonical_tx(tx: ConfirmedTx) -> str:
    return json.dumps(asdict(tx), sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def hash_link(prev_hash: str, tx: ConfirmedTx) -> str:
    payload = json.dumps(
        {"prev": prev_hash, "tx": json.loads(_canonical_tx(tx))},
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


class HashChainedLedger:
    def __init__(self) -> None:
        self._entries: List[LedgerEntry] = []
        self._sigs: set[str] = set()

    @property
    def entries(self) -> Tuple[LedgerEntry, ...]:
        return tuple(self._entries)

    def append(self, tx: ConfirmedTx) -> LedgerEntry:
        if tx.signature in self._sigs:
            raise DuplicateSignatureError(f"duplicate signature {tx.signature}")
        prev = self._entries[-1].entry_hash if self._entries else GENESIS_HASH
        entry = LedgerEntry(tx=tx, prev_hash=prev, entry_hash=hash_link(prev, tx))
        self._entries.append(entry)
        self._sigs.add(tx.signature)
        return entry

    def rewrite(self, index: int, tx: ConfirmedTx) -> None:
        raise LedgerMutationError("append-only: confirmed ledger cannot be rewritten")

    def verify_chain(self) -> bool:
        prev = GENESIS_HASH
        for entry in self._entries:
            if entry.prev_hash != prev:
                return False
            if entry.entry_hash != hash_link(prev, entry.tx):
                return False
            prev = entry.entry_hash
        return True

    def by_slot(self) -> Tuple[LedgerEntry, ...]:
        return tuple(sorted(self._entries, key=lambda e: (e.tx.slot, e.tx.signature)))


def reconcile_intent(expected: dict, actual: ConfirmedTx, kill: KillSwitch) -> IntentRecon:
    checks = (
        ("pre_sol", expected["pre_sol"], actual.pre_sol),
        ("post_sol", expected["post_sol"], actual.post_sol),
        ("pre_token", expected["pre_token"], actual.pre_token),
        ("post_token", expected["post_token"], actual.post_token),
    )
    for name, want, got in checks:
        if int(want) != int(got):
            reason = f"intent mismatch {name}: expected {want} got {got}"
            kill.trip(reason)
            return IntentRecon(ok=False, reason=reason)
    return IntentRecon(ok=True)


class PositionBook:
    """Inventory at cost; fees and rent are costs; remainder stays at cost."""

    def __init__(self) -> None:
        self.inventory_tokens = 0
        self.inventory_cost_lamports = 0
        self.fee_costs = 0
        self.rent_costs = 0
        self._realized = 0
        self.external_flow_sol = 0

    def realized_lamports(self) -> int:
        return int(self._realized)

    def apply(self, tx: ConfirmedTx) -> None:
        if tx.flow_type.startswith("external"):
            self.external_flow_sol += tx.post_sol - tx.pre_sol
            return
        self.fee_costs += tx.fee_lamports
        self.rent_costs += tx.rent_lamports
        if tx.status != "confirmed":
            self._realized -= tx.fee_lamports + tx.rent_lamports
            return
        d_token = tx.post_token - tx.pre_token
        if d_token > 0:
            spent = tx.pre_sol - tx.post_sol
            token_cost = spent - tx.fee_lamports - tx.rent_lamports
            self.inventory_tokens += d_token
            self.inventory_cost_lamports += token_cost
            return
        if d_token < 0:
            sold = -d_token
            proceeds = (tx.post_sol - tx.pre_sol) + tx.fee_lamports
            if self.inventory_tokens <= 0:
                self._realized += proceeds - tx.fee_lamports
                return
            cost_sold = self.inventory_cost_lamports * sold // self.inventory_tokens
            self.inventory_cost_lamports -= cost_sold
            self.inventory_tokens -= sold
            self._realized += proceeds - cost_sold - tx.fee_lamports
            return
        # confirmed, no token delta: fee/rent still costs (e.g. no-op)
        self._realized -= tx.fee_lamports + tx.rent_lamports


def reconcile_day(
    ledger: HashChainedLedger,
    day: str,
    wallet_start_sol: int,
    wallet_end_sol: int,
) -> DayRecon:
    book = PositionBook()
    flow_types = []
    ledger_sol = 0
    for entry in ledger.by_slot():
        tx = entry.tx
        if tx.day != day:
            continue
        flow_types.append(tx.flow_type)
        ledger_sol += tx.post_sol - tx.pre_sol
        book.apply(tx)
    wallet_delta = wallet_end_sol - wallet_start_sol
    ok = wallet_delta == ledger_sol
    return DayRecon(
        ok=ok,
        wallet_delta_sol=wallet_delta,
        external_flow_sol=book.external_flow_sol,
        realized_lamports=book.realized_lamports(),
        flow_types=",".join(flow_types),
        reason="" if ok else f"wallet {wallet_delta} != ledger {ledger_sol}",
    )
