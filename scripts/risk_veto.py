"""Fail-closed pre-buy risk veto for the LYTA paper desk (paper only).

The veto runs after the consensus gate, the book guards, and the fee-churn
guard, and before a paper position is opened. It reads public keyless Solana
data:

* ``getAccountInfo`` jsonParsed for the mint and freeze authorities,
* ``getTokenLargestAccounts`` + ``getTokenSupply`` for the largest accounts,
* ``getMultipleAccounts`` jsonParsed to resolve each token account's owner,
* ``getMultipleAccounts`` base64 to learn which program owns each owner.

If the holder lookup fails it falls back to the keyless RugCheck report. Any
exception from :meth:`RiskVeto.check` becomes a ``lookup_failed`` veto; it
never raises. No wallet, key, signing, or order code lives in this module.
"""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

__all__ = ["RiskConfig", "RiskLookupError", "RiskVeto"]

DEFAULT_RPC_URL = "https://api.mainnet-beta.solana.com"
DEFAULT_RUGCHECK_URL = "https://api.rugcheck.xyz/v1/tokens/{mint}/report"
DEFAULT_CACHE_FILE = "run-logs/risk_cache.json"
DEFAULT_TIMEOUT_SEC = 6.0
DEFAULT_RPC_RETRIES = 2
DEFAULT_FAIL_BACKOFF_SEC = 60.0
DEFAULT_CACHE_SEC = 600.0
DEFAULT_RECENT_N = 20
DEFAULT_MAX_TOP_HOLDER_PCT = 4.0
DEFAULT_MAX_TOP10_PCT = 30.0

REASONS = (
    "mint_authority",
    "freeze_authority",
    "top_holder",
    "top10",
    "lookup_failed",
)

# Backoff for the first and second retry, in seconds.
_BACKOFF_SECONDS = (0.5, 1.5)
# Retryable HTTP statuses: rate limit and server-side failures.
_RETRYABLE_STATUS = frozenset({429, 500, 502, 503, 504})

SYSTEM_PROGRAM = "11111111111111111111111111111111"
INCINERATOR = "1nc1nerator11111111111111111111111111111111"
BURN_ADDRESSES = frozenset({SYSTEM_PROGRAM, INCINERATOR})

# Known AMM / launch programs whose token accounts are pool liquidity, not
# holder concentration. A pool account is excluded from the holder ranking.
KNOWN_PROGRAMS = {
    "pump.fun": "6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P",
    "PumpSwap": "pAMMBay6oceH9fJKBRHGP5D4bD4sWpmSwMn52FMfXEA",
    "Raydium AMM v4": "675kPX9MHTjS2zt1qfr1NYHuzeLXfQM9H24wFSUt1Mp8",
    "Raydium CPMM": "CPMMoo8L3F4NbTegBCKVNunggL7H1ZpdTHKxQB5qKP1C",
    "Raydium CLMM": "CAMMCzo5YL8w4VFF8KVHrK22GGUsp5VTaW7grrKgrWqK",
    "Orca Whirlpool": "whirLbMiicVdio4qvUfM5KAg6Ct8VwpYzGff3uctyCc",
    "Meteora DLMM": "LBUZKhRxPF3XUpBCjp4YzTKgLccjZhTSDM9YuVaPwxo",
    "Meteora DAMM v2": "cpamdpZCGKUy5JxQXB4dcpGPiikHawvSWAd6mEn1sGG",
    "Meteora pools": "Eo7WjKq67rjJQSZxS6z3YkapzY3eMj6Xy8X5EQVn5UaB",
}
KNOWN_PROGRAM_ADDRESSES = frozenset(KNOWN_PROGRAMS.values())

Fetch = Callable[[str, Mapping[str, Any] | None, float], Any]


class RiskLookupError(Exception):
    """A data lookup failed; the caller turns it into a lookup_failed veto."""

    def __init__(
        self,
        message: str,
        *,
        retryable: bool = False,
        retry_after: float = 0.0,
        source: str = "rpc",
    ) -> None:
        super().__init__(message)
        self.retryable = retryable
        self.retry_after = retry_after
        self.source = source


def _env_bool(name: str, default: bool) -> bool:
    raw = os.environ.get(name)
    if raw is None or not raw.strip():
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _env_float(name: str, default: float) -> float:
    raw = os.environ.get(name)
    if raw is None or not raw.strip():
        return default
    try:
        value = float(raw)
    except ValueError:
        return default
    return value if value > 0 else default


def _env_int(name: str, default: int) -> int:
    raw = os.environ.get(name)
    if raw is None or not raw.strip():
        return default
    try:
        value = int(raw)
    except ValueError:
        return default
    return value if value > 0 else default


def _as_float(value: Any) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _as_int(value: Any) -> int | None:
    number = _as_float(value)
    if number is None:
        return None
    return int(number) if number.is_integer() else None


def _opt_str(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, str):
        return value or None
    if isinstance(value, dict):
        for key in ("address", "pubkey", "key"):
            candidate = value.get(key)
            if isinstance(candidate, str) and candidate:
                return candidate
    return None


def _retry_after(value: Any) -> float:
    try:
        return max(0.0, min(3.0, float(value)))
    except (TypeError, ValueError):
        return 0.0


def _http_json(
    url: str,
    payload: Mapping[str, Any] | None = None,
    timeout: float = DEFAULT_TIMEOUT_SEC,
) -> Any:
    """Minimal keyless JSON POST/GET used by the production fetch."""

    data = None if payload is None else json.dumps(payload).encode("utf-8")
    headers = {"Accept": "application/json"}
    if data is not None:
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(
        url,
        data=data,
        headers=headers,
        method="GET" if data is None else "POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            raw = response.read()
            retry_after = _retry_after(response.headers.get("Retry-After"))
    except urllib.error.HTTPError as exc:
        retry_after = _retry_after(
            exc.headers.get("Retry-After") if exc.headers is not None else None
        )
        if exc.code in _RETRYABLE_STATUS:
            raise RiskLookupError(
                f"HTTP {exc.code}", retryable=True, retry_after=retry_after
            ) from exc
        raise RiskLookupError(f"HTTP {exc.code}") from exc
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        # Timeouts, DNS failures, and connection resets are retryable like 5xx.
        raise RiskLookupError(str(exc), retryable=True) from exc
    try:
        return json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as exc:
        raise RiskLookupError("invalid JSON response") from exc


@dataclass(frozen=True)
class RiskConfig:
    """Effective risk-veto configuration, all values from the environment."""

    enabled: bool = True
    rpc_url: str = DEFAULT_RPC_URL
    rugcheck_url: str = DEFAULT_RUGCHECK_URL
    rugcheck_enabled: bool = True
    rpc_retries: int = DEFAULT_RPC_RETRIES
    timeout_sec: float = DEFAULT_TIMEOUT_SEC
    fail_backoff_sec: float = DEFAULT_FAIL_BACKOFF_SEC
    cache_sec: float = DEFAULT_CACHE_SEC
    recent_n: int = DEFAULT_RECENT_N
    max_top_holder_pct: float = DEFAULT_MAX_TOP_HOLDER_PCT
    max_top10_pct: float = DEFAULT_MAX_TOP10_PCT

    @classmethod
    def from_env(cls) -> RiskConfig:
        return cls(
            enabled=_env_bool("LYTA_RISK_ENABLED", True),
            rpc_url=os.environ.get("LYTA_RISK_RPC_URL") or DEFAULT_RPC_URL,
            rugcheck_url=os.environ.get("LYTA_RISK_RUGCHECK_URL") or DEFAULT_RUGCHECK_URL,
            rugcheck_enabled=_env_bool("LYTA_RISK_RUGCHECK", True),
            rpc_retries=_env_int("LYTA_RISK_RPC_RETRIES", DEFAULT_RPC_RETRIES),
            timeout_sec=_env_float("LYTA_RISK_TIMEOUT_SEC", DEFAULT_TIMEOUT_SEC),
            fail_backoff_sec=_env_float(
                "LYTA_RISK_FAIL_BACKOFF_SEC", DEFAULT_FAIL_BACKOFF_SEC
            ),
            cache_sec=_env_float("LYTA_RISK_CACHE_SEC", DEFAULT_CACHE_SEC),
            recent_n=_env_int("LYTA_RISK_RECENT_N", DEFAULT_RECENT_N),
            max_top_holder_pct=_env_float(
                "LYTA_RISK_MAX_TOP_HOLDER_PCT", DEFAULT_MAX_TOP_HOLDER_PCT
            ),
            max_top10_pct=_env_float("LYTA_RISK_MAX_TOP10_PCT", DEFAULT_MAX_TOP10_PCT),
        )

    def as_dict(self) -> dict[str, Any]:
        return {
            "enabled": self.enabled,
            "rpc_url": self.rpc_url,
            "rugcheck_url": self.rugcheck_url,
            "rugcheck_enabled": self.rugcheck_enabled,
            "rpc_retries": self.rpc_retries,
            "timeout_sec": self.timeout_sec,
            "fail_backoff_sec": self.fail_backoff_sec,
            "cache_sec": self.cache_sec,
            "recent_n": self.recent_n,
            "max_top_holder_pct": self.max_top_holder_pct,
            "max_top10_pct": self.max_top10_pct,
        }


@dataclass(frozen=True)
class _RugCheckData:
    holders: tuple[dict[str, Any], ...]
    mint_authority: str | None
    freeze_authority: str | None
    authorities_known: bool
    holders_known: bool


def _base_detail(**extra: Any) -> dict[str, Any]:
    detail: dict[str, Any] = {
        "top_holder_pct": None,
        "top10_pct": None,
        "excluded_pools": [],
        "excluded": [],
        "holders_considered": 0,
        "holders_excluded": 0,
        "mint_authority": None,
        "freeze_authority": None,
        "holders_source": None,
        "authority_source": None,
    }
    detail.update(extra)
    return detail


def _allowed_result(source: str, detail: dict[str, Any]) -> dict[str, Any]:
    return {
        "allowed": True,
        "reason": "",
        "code": "pass",
        "source": source,
        "detail": detail,
    }


def _veto_result(
    code: str,
    reason: str,
    source: str,
    detail: dict[str, Any],
) -> dict[str, Any]:
    return {"allowed": False, "reason": reason, "code": code, "source": source, "detail": detail}


def _exclusion_reason(
    address: str,
    owner: str,
    program: str | None,
    known_type: Any,
    pair_address: str,
) -> str | None:
    if address in BURN_ADDRESSES or owner in BURN_ADDRESSES:
        return "burn/incinerator"
    if pair_address and (address == pair_address or owner == pair_address):
        return "pair/pool"
    if known_type:
        return "known AMM/locker"
    if program and program in KNOWN_PROGRAM_ADDRESSES:
        return "AMM/pump.fun pool"
    return None


def _rank_holders(
    holders: Iterable[dict[str, Any]],
    pair_address: str,
) -> dict[str, Any]:
    """Rank non-pool holders and return the top holder/top-10 percentages."""
    kept: list[dict[str, Any]] = []
    excluded: list[dict[str, Any]] = []
    for holder in holders:
        if not isinstance(holder, dict):
            continue
        address = str(holder.get("address") or "")
        owner = str(holder.get("owner") or "")
        pct = _as_float(holder.get("pct"))
        if pct is None:
            continue
        reason = _exclusion_reason(
            address,
            owner,
            holder.get("program"),
            holder.get("known_type"),
            pair_address,
        )
        entry = {"address": address, "owner": owner, "pct": round(pct, 6)}
        if reason is not None:
            entry["reason"] = reason
            excluded.append(entry)
        else:
            kept.append(entry)
    kept.sort(key=lambda item: item["pct"], reverse=True)
    return {
        "top_holder_pct": kept[0]["pct"] if kept else 0.0,
        "top10_pct": sum(item["pct"] for item in kept[:10]),
        "excluded_pools": excluded,
        "holders_considered": len(kept) + len(excluded),
        "holders_excluded": len(excluded),
    }


class RiskVeto:
    """Paper-only pre-buy risk check with a persisted per-mint cache.

    ``fetch`` is injectable for tests: it is called as
    ``fetch(url, payload, timeout)`` and returns the parsed JSON body (for RPC
    calls, the full JSON-RPC envelope). Raising ``RiskLookupError`` with
    ``retryable=True`` triggers the configured backoff/retry.
    """

    def __init__(
        self,
        config: RiskConfig | None = None,
        fetch: Fetch | None = None,
        cache_file: str | os.PathLike[str] | None = None,
    ) -> None:
        self.config = config or RiskConfig.from_env()
        self.fetch = fetch or _http_json
        self.cache_file = (
            Path(cache_file) if cache_file is not None else Path(DEFAULT_CACHE_FILE)
        )
        self._cache: dict[str, dict[str, Any]] = {}
        self._cache_loaded = False

    # ── cache ─────────────────────────────────────────────────────────────
    def _load_cache(self) -> None:
        if self._cache_loaded:
            return
        entries: dict[str, Any] = {}
        try:
            payload = json.loads(self.cache_file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            payload = {}
        if isinstance(payload, dict) and isinstance(payload.get("mints"), dict):
            entries = {
                str(key): value
                for key, value in payload["mints"].items()
                if isinstance(value, dict)
            }
        self._cache = entries
        self._cache_loaded = True

    def _save_cache(self) -> None:
        self._load_cache()
        self.cache_file.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "version": 1,
            "mints": self._cache,
            "updated_at": time.time(),
        }
        tmp = self.cache_file.with_name(self.cache_file.name + ".tmp")
        tmp.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")
        os.replace(tmp, self.cache_file)

    def _cached_result(self, entry: dict[str, Any]) -> dict[str, Any]:
        detail = dict(entry.get("detail") or {})
        detail["cached"] = True
        if bool(entry.get("allowed")):
            return _allowed_result("cache", detail)
        code = "lookup_failed" if entry.get("failed") else str(entry.get("code") or "lookup_failed")
        reason = str(entry.get("reason") or "risk veto: lookup_failed")
        return _veto_result(code, reason, "cache", detail)

    # ── RPC ───────────────────────────────────────────────────────────────
    def _request(self, url: str, payload: Mapping[str, Any] | None, timeout: float) -> Any:
        attempt = 0
        while True:
            try:
                return self.fetch(url, payload, timeout)
            except RiskLookupError as exc:
                if exc.retryable and attempt < self.config.rpc_retries:
                    if exc.retry_after > 0:
                        delay = min(exc.retry_after, 3.0)
                    else:
                        delay = _BACKOFF_SECONDS[min(attempt, len(_BACKOFF_SECONDS) - 1)]
                    time.sleep(delay)
                    attempt += 1
                    continue
                raise

    def _rpc(self, method: str, params: Sequence[Any], timeout: float) -> Any:
        body = self._request(
            self.config.rpc_url,
            {"jsonrpc": "2.0", "id": 1, "method": method, "params": list(params)},
            timeout,
        )
        if not isinstance(body, dict) or "result" not in body:
            raise RiskLookupError(f"unexpected {method} response", source="rpc")
        if body.get("error") is not None:
            error = body["error"]
            message = error.get("message") if isinstance(error, dict) else str(error)
            raise RiskLookupError(f"JSON-RPC error: {message}", source="rpc")
        return body["result"]

    def _rpc_authorities(self, mint: str, timeout: float) -> tuple[str | None, str | None]:
        result = self._rpc("getAccountInfo", [mint, {"encoding": "jsonParsed"}], timeout)
        if not isinstance(result, dict):
            raise RiskLookupError("mint account response is not an object", source="rpc")
        value = result.get("value")
        if not isinstance(value, dict):
            raise RiskLookupError("mint account not found", source="rpc")
        info = (((value.get("data") or {}).get("parsed") or {}).get("info") or {})
        if "mintAuthority" not in info or "freezeAuthority" not in info:
            raise RiskLookupError("mint authority fields missing", source="rpc")
        return _opt_str(info.get("mintAuthority")), _opt_str(info.get("freezeAuthority"))

    def _rpc_holders(
        self,
        mint: str,
        timeout: float,
        pair_address: str,
    ) -> list[dict[str, Any]]:
        largest = self._rpc(
            "getTokenLargestAccounts", [mint, {"commitment": "confirmed"}], timeout
        )
        supply = self._rpc(
            "getTokenSupply", [mint, {"commitment": "confirmed"}], timeout
        )
        if not isinstance(largest, dict) or not isinstance(supply, dict):
            raise RiskLookupError("holder lookup returned an unexpected shape", source="rpc")
        accounts = largest.get("value")
        supply_value = supply.get("value")
        if not isinstance(accounts, list) or not isinstance(supply_value, dict):
            raise RiskLookupError("holder lookup payloads missing", source="rpc")
        total_raw = _as_int(supply_value.get("amount"))
        if total_raw is None or total_raw <= 0:
            raise RiskLookupError("token supply unavailable", source="rpc")

        addresses = [
            str(account.get("address"))
            for account in accounts
            if isinstance(account, dict) and account.get("address")
        ]
        if not addresses:
            raise RiskLookupError("no token accounts", source="rpc")

        owners_result = self._rpc(
            "getMultipleAccounts",
            [addresses, {"encoding": "jsonParsed"}],
            timeout,
        )
        owner_map: dict[str, str] = {}
        owner_values = owners_result.get("value") if isinstance(owners_result, dict) else None
        if not isinstance(owner_values, list):
            owner_values = []
        # The real RPC returns values positionally, with no "pubkey" field, so
        # fall back to the requested address order; honour "pubkey" if present.
        for index, account in enumerate(owner_values):
                if not isinstance(account, dict):
                    continue
                key = account.get("pubkey") or (addresses[index] if index < len(addresses) else None)
                if not key:
                    continue
                # Real RPC items are the account itself; mocks may wrap it.
                account_data = account.get("account") if isinstance(account.get("account"), dict) else account
                info = (((account_data.get("data") or {}).get("parsed") or {}).get("info") or {})
                owner = info.get("owner")
                if isinstance(owner, str) and owner:
                    owner_map[str(key)] = owner

        owner_addresses = list(dict.fromkeys(owner_map.values()))
        program_map: dict[str, str] = {}
        if owner_addresses:
            programs_result = self._rpc(
                "getMultipleAccounts",
                [owner_addresses, {"encoding": "base64"}],
                timeout,
            )
            program_values = programs_result.get("value") if isinstance(programs_result, dict) else None
            if not isinstance(program_values, list):
                program_values = []
            for index, account in enumerate(program_values):
                    key = account.get("pubkey") if isinstance(account, dict) else None
                    key = key or (owner_addresses[index] if index < len(owner_addresses) else None)
                    if not key:
                        continue
                    if account is None:
                        # Owner wallet closed or empty: a plain wallet, not a pool.
                        program_map[str(key)] = ""
                        continue
                    if not isinstance(account, dict):
                        continue
                    inner = account.get("account") if isinstance(account.get("account"), dict) else account
                    program = inner.get("owner")
                    if isinstance(program, str) and program:
                        program_map[str(key)] = program

        unresolved = [
            address
            for address in addresses
            if address not in owner_map or owner_map[address] not in program_map
        ]
        if unresolved:
            # Without owners we cannot tell pools from wallets, so fail closed
            # (the RugCheck fallback may still supply labelled holders).
            raise RiskLookupError(
                f"could not resolve owners for {len(unresolved)} large token accounts",
                source="rpc",
            )

        holders: list[dict[str, Any]] = []
        for account in accounts:
            if not isinstance(account, dict):
                continue
            address = str(account.get("address") or "")
            amount = _as_int(account.get("amount"))
            if not address or amount is None:
                continue
            owner = owner_map.get(address, "")
            holders.append(
                {
                    "address": address,
                    "owner": owner,
                    "pct": amount / total_raw * 100.0,
                    "program": program_map.get(owner),
                }
            )
        return holders

    # ── RugCheck fallback ──────────────────────────────────────────────────
    def _rugcheck_known_pools(self, body: Mapping[str, Any]) -> set[str]:
        known: set[str] = set()
        accounts = body.get("knownAccounts")
        if isinstance(accounts, dict):
            items: Iterable[tuple[Any, Any]] = accounts.items()
        elif isinstance(accounts, list):
            items = (
                (item.get("address"), item)
                for item in accounts
                if isinstance(item, dict)
            )
        else:
            return known
        for address, info in items:
            if not isinstance(info, dict) or not address:
                continue
            if str(info.get("type") or "").upper() in {"AMM"}:
                known.add(str(address))
        return known

    def _rugcheck(self, mint: str, timeout: float) -> _RugCheckData:
        url = self.config.rugcheck_url.format(
            mint=urllib.parse.quote(mint, safe="")
        )
        body = self._request(url, None, timeout)
        if not isinstance(body, dict):
            raise RiskLookupError("rugcheck report is not an object", source="rugcheck")
        raw_holders = body.get("topHolders")
        if not isinstance(raw_holders, list):
            raise RiskLookupError("rugcheck topHolders unavailable", source="rugcheck")
        known_pools = self._rugcheck_known_pools(body)
        holders: list[dict[str, Any]] = []
        for item in raw_holders:
            if not isinstance(item, dict):
                continue
            address = str(
                item.get("address") or item.get("token") or item.get("pubkey") or ""
            )
            owner = str(item.get("owner") or address)
            pct = _as_float(item.get("pct"))
            if pct is None:
                amount = _as_float(item.get("amount"))
                supply = _as_float(
                    body.get("totalSupply")
                    or body.get("supply")
                    or ((body.get("token") or {}).get("supply") if isinstance(body.get("token"), dict) else None)
                )
                if amount is None or not supply:
                    continue
                pct = amount / supply * 100.0
            if not address:
                continue
            holders.append(
                {
                    "address": address,
                    "owner": owner,
                    "pct": pct,
                    "known_type": "AMM/LOCKER"
                    if address in known_pools or owner in known_pools
                    else None,
                }
            )

        mint_authority = _opt_str(body.get("mintAuthority"))
        freeze_authority = _opt_str(body.get("freezeAuthority"))
        nested = body.get("token")
        nested_known = False
        if isinstance(nested, dict):
            mint_authority = mint_authority or _opt_str(nested.get("mintAuthority"))
            freeze_authority = freeze_authority or _opt_str(nested.get("freezeAuthority"))
            nested_known = "mintAuthority" in nested or "freezeAuthority" in nested
        authorities_known = (
            "mintAuthority" in body
            or "freezeAuthority" in body
            or nested_known
        )
        return _RugCheckData(
            holders=tuple(holders),
            mint_authority=mint_authority,
            freeze_authority=freeze_authority,
            authorities_known=authorities_known,
            holders_known=True,
        )

    # ── public check ──────────────────────────────────────────────────────
    def check(
        self,
        mint: str,
        pair_address: str,
        now: float | None = None,
    ) -> dict[str, Any]:
        """Return ``{allowed, reason, code, source, detail}``; never raises."""
        now = time.time() if now is None else float(now)
        mint = str(mint or "").strip()
        if not mint:
            return _veto_result(
                "lookup_failed",
                "risk veto: lookup_failed: missing mint",
                "internal",
                _base_detail(error="missing mint"),
            )
        if not self.config.enabled:
            return {
                "allowed": True,
                "reason": "",
                "code": "disabled",
                "source": "disabled",
                "detail": _base_detail(),
            }

        self._load_cache()
        entry = self._cache.get(mint)
        if isinstance(entry, dict) and float(entry.get("expires_at") or 0.0) > now:
            return self._cached_result(entry)

        try:
            result = self._evaluate(mint, str(pair_address or ""))
        except RiskLookupError as exc:
            result = _veto_result(
                "lookup_failed",
                f"risk veto: lookup_failed: {exc}",
                exc.source or "rpc",
                _base_detail(error=str(exc)),
            )
            self._cache[mint] = {
                "allowed": False,
                "reason": result["reason"],
                "code": "lookup_failed",
                "source": result["source"],
                "detail": result["detail"],
                "failed": True,
                "expires_at": now + self.config.fail_backoff_sec,
            }
        except Exception as exc:
            result = _veto_result(
                "lookup_failed",
                f"risk veto: lookup_failed: {exc}",
                "rpc",
                _base_detail(error=str(exc)),
            )
            self._cache[mint] = {
                "allowed": False,
                "reason": result["reason"],
                "code": "lookup_failed",
                "source": "rpc",
                "detail": result["detail"],
                "failed": True,
                "expires_at": now + self.config.fail_backoff_sec,
            }
        else:
            self._cache[mint] = {
                "allowed": result["allowed"],
                "reason": result["reason"],
                "code": result["code"],
                "source": result["source"],
                "detail": result["detail"],
                "failed": False,
                "expires_at": now + self.config.cache_sec,
            }
        self._save_cache()
        return result

    def _evaluate(self, mint: str, pair_address: str) -> dict[str, Any]:
        timeout = self.config.timeout_sec

        auth_ok = False
        mint_authority: str | None = None
        freeze_authority: str | None = None
        auth_source: str | None = None
        auth_error: RiskLookupError | None = None
        try:
            mint_authority, freeze_authority = self._rpc_authorities(mint, timeout)
            auth_ok = True
            auth_source = "rpc"
        except RiskLookupError as exc:
            auth_error = exc

        holders: list[dict[str, Any]] | None = None
        holders_source: str | None = None
        holders_error: RiskLookupError | None = None
        try:
            holders = self._rpc_holders(mint, timeout, pair_address)
            holders_source = "rpc"
        except RiskLookupError as exc:
            holders_error = exc

        rug: _RugCheckData | None = None
        if (not auth_ok or holders is None) and self.config.rugcheck_enabled:
            try:
                rug = self._rugcheck(mint, timeout)
            except RiskLookupError:
                rug = None

        if not auth_ok:
            if rug is not None and rug.authorities_known:
                mint_authority = rug.mint_authority
                freeze_authority = rug.freeze_authority
                auth_ok = True
                auth_source = "rugcheck"
            else:
                raise RiskLookupError(
                    f"mint authorities unavailable ({auth_error})",
                    source="rpc",
                )

        ranked = _rank_holders(holders, pair_address) if holders is not None else None
        detail = self._detail(
            mint_authority=mint_authority,
            freeze_authority=freeze_authority,
            holders_source=holders_source,
            authority_source=auth_source,
            ranked=ranked,
        )

        if mint_authority:
            return _veto_result(
                "mint_authority",
                "risk veto: mint authority is still set",
                auth_source or "rpc",
                detail,
            )
        if freeze_authority:
            return _veto_result(
                "freeze_authority",
                "risk veto: freeze authority is still set",
                auth_source or "rpc",
                detail,
            )

        if holders is None:
            if rug is not None and rug.holders_known:
                holders = list(rug.holders)
                holders_source = "rugcheck"
            else:
                raise RiskLookupError(
                    f"holder data unavailable ({holders_error})",
                    source="rugcheck" if rug is not None else "rpc",
                )

        if ranked is None:
            ranked = _rank_holders(holders, pair_address)
            detail = self._detail(
                mint_authority=mint_authority,
                freeze_authority=freeze_authority,
                holders_source=holders_source,
                authority_source=auth_source,
                ranked=ranked,
            )

        if ranked["top_holder_pct"] > self.config.max_top_holder_pct:
            return _veto_result(
                "top_holder",
                "risk veto: top_holder "
                f"{ranked['top_holder_pct']:.2f}% > "
                f"{self.config.max_top_holder_pct:g}%",
                holders_source or "rpc",
                detail,
            )
        if ranked["top10_pct"] > self.config.max_top10_pct:
            return _veto_result(
                "top10",
                "risk veto: top10 "
                f"{ranked['top10_pct']:.2f}% > "
                f"{self.config.max_top10_pct:g}%",
                holders_source or "rpc",
                detail,
            )
        return _allowed_result(holders_source or "rpc", detail)

    @staticmethod
    def _detail(
        *,
        mint_authority: str | None = None,
        freeze_authority: str | None = None,
        holders_source: str | None = None,
        authority_source: str | None = None,
        ranked: Mapping[str, Any] | None = None,
        error: str | None = None,
    ) -> dict[str, Any]:
        detail = _base_detail(
            mint_authority=mint_authority,
            freeze_authority=freeze_authority,
            holders_source=holders_source,
            authority_source=authority_source,
        )
        if error is not None:
            detail["error"] = error
        if ranked is not None:
            detail["top_holder_pct"] = round(ranked["top_holder_pct"], 6)
            detail["top10_pct"] = round(ranked["top10_pct"], 6)
            detail["excluded_pools"] = ranked["excluded_pools"]
            detail["excluded"] = ranked["excluded_pools"]
            detail["holders_considered"] = ranked["holders_considered"]
            detail["holders_excluded"] = ranked["holders_excluded"]
        return detail