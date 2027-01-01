"""Tests for the paper-only pre-buy risk veto.

Every RiskVeto test injects a fake RPC/RugCheck fetcher, so no test touches
the network. The bridge-level tests either pass a fake checker or disable the
veto with LYTA_RISK_ENABLED=0.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))

import risk_veto  # noqa: E402

BRIDGE = ROOT / "scripts" / "openbot_desk_bridge.py"

MINT = "Mint1111111111111111111111111111111111111111"
PAIR = "Pair111111111111111111111111111111111111111"
SYSTEM = "11111111111111111111111111111111"
RAYDIUM_AMM = "675kPX9MHTjS2zt1qfr1NYHuzeLXfQM9H24wFSUt1Mp8"
TOKEN = "TestToken1111111111111111111111111111111111"
DECIMALS = 6
SUPPLY_TOKENS = 1000
TOKEN_SUPPLY_RAW = SUPPLY_TOKENS * 10**DECIMALS


def _raw(tokens: float) -> str:
    return str(int(tokens * 10**DECIMALS))


def _holder(address: str, owner: str, tokens: float, program: str = SYSTEM) -> dict:
    return {
        "address": address,
        "owner": owner,
        "amount": _raw(tokens),
        "decimals": DECIMALS,
        "program": program,
    }


def _token_account(address: str, owner: str) -> dict:
    return {
        "pubkey": address,
        "account": {
            "data": {
                "parsed": {"info": {"owner": owner}, "type": "account"},
                "program": "spl-token",
                "space": 165,
            },
            "executable": False,
            "lamports": 1,
            "owner": "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA",
            "rentEpoch": 0,
        },
    }


def _program_account(address: str, program: str) -> dict:
    return {
        "pubkey": address,
        "account": {
            "data": ["AAAA", "base64"],
            "executable": True,
            "lamports": 1,
            "owner": program,
            "dataSize": 0,
            "rentEpoch": 0,
        },
    }


def _envelope(result: dict) -> dict:
    return {"jsonrpc": "2.0", "id": 1, "result": result}


def _mint_account(mint_authority: str | None, freeze_authority: str | None) -> dict:
    return {
        "data": {
            "parsed": {
                "info": {
                    "mintAuthority": mint_authority,
                    "freezeAuthority": freeze_authority,
                },
                "type": "mint",
            },
            "program": "spl-token",
            "space": 82,
        },
        "executable": False,
        "lamports": 1,
        "owner": "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA",
        "rentEpoch": 0,
    }


class MockRpc:
    """Injected fetcher: RPC JSON-RPC responses plus an optional RugCheck report."""

    def __init__(
        self,
        holders: tuple[dict, ...] = (),
        mint_authority: str | None = None,
        freeze_authority: str | None = None,
        supply: float = SUPPLY_TOKENS,
        fail_counts: dict[str, int] | None = None,
        always_fail: tuple[str, ...] = (),
        fail_mode: str = "http",
        rugcheck: dict | None = None,
    ) -> None:
        self.holders = tuple(holders)
        self.mint_authority = mint_authority
        self.freeze_authority = freeze_authority
        self.supply = supply
        self.fail_counts = dict(fail_counts or {})
        self.always_fail = set(always_fail)
        self.fail_mode = fail_mode
        self.rugcheck = rugcheck
        self.calls: list[tuple[str, dict | None, float]] = []

    def _maybe_fail(self, method: str) -> None:
        if method in self.always_fail:
            message = "timeout" if self.fail_mode == "timeout" else "HTTP 500"
            raise risk_veto.RiskLookupError(message, retryable=True)
        if self.fail_counts.get(method, 0) > 0:
            self.fail_counts[method] -= 1
            message = "timeout" if self.fail_mode == "timeout" else "HTTP 500"
            raise risk_veto.RiskLookupError(message, retryable=True)

    def __call__(self, url: str, payload: dict | None, timeout: float):
        method = (payload or {}).get("method")
        self.calls.append((url, payload, timeout))
        if "rugcheck" in url:
            if self.rugcheck is None:
                raise risk_veto.RiskLookupError("HTTP 500", retryable=True)
            return self.rugcheck
        self._maybe_fail(method)
        if method == "getAccountInfo":
            return _envelope(
                {"value": _mint_account(self.mint_authority, self.freeze_authority)}
            )
        if method == "getTokenSupply":
            return _envelope(
                {
                    "value": {
                        "amount": _raw(self.supply),
                        "decimals": DECIMALS,
                        "uiAmount": self.supply,
                    }
                }
            )
        if method == "getTokenLargestAccounts":
            return _envelope(
                {
                    "value": [
                        {
                            "address": holder["address"],
                            "amount": holder["amount"],
                            "decimals": DECIMALS,
                        }
                        for holder in self.holders
                    ]
                }
            )
        if method == "getMultipleAccounts":
            addresses = payload["params"][0]
            encoding = payload["params"][1]["encoding"]
            by_address = {holder["address"]: holder for holder in self.holders}
            if encoding == "jsonParsed":
                value = [
                    _token_account(address, by_address[address]["owner"])
                    if address in by_address
                    else None
                    for address in addresses
                ]
            else:
                programs = {
                    holder["owner"]: holder.get("program", SYSTEM)
                    for holder in self.holders
                }
                value = [
                    _program_account(address, programs[address])
                    if address in programs
                    else None
                    for address in addresses
                ]
            return _envelope({"value": value})
        raise AssertionError(f"unexpected RPC method {method}")


def _rugcheck_report(
    holders: tuple[dict, ...],
    mint_authority: str | None = None,
    freeze_authority: str | None = None,
    known_pools: tuple[str, ...] = (),
) -> dict:
    return {
        "mint": MINT,
        "mintAuthority": mint_authority,
        "freezeAuthority": freeze_authority,
        "topHolders": [
            {
                "address": holder["address"],
                "owner": holder["owner"],
                "amount": holder["amount"],
                "decimals": DECIMALS,
                "pct": int(holder["amount"]) / TOKEN_SUPPLY_RAW * 100.0,
            }
            for holder in holders
        ],
        "knownAccounts": {address: {"type": "AMM"} for address in known_pools},
    }


def _clean_holders() -> tuple[dict, ...]:
    return (
        _holder("pool-pair", PAIR, 600),
        _holder("wallet-a", "WalletA", 30),
        _holder("wallet-b", "WalletB", 20),
        _holder("wallet-c", "WalletC", 20),
    )


def _whale_holders() -> tuple[dict, ...]:
    return (
        _holder("pool-pair", PAIR, 600),
        _holder("whale", "Whale", 600),
        _holder("wallet-b", "WalletB", 300),
    )


def _veto_config(**overrides) -> risk_veto.RiskConfig:
    return risk_veto.RiskConfig(**overrides)


def _check(veto: risk_veto.RiskVeto, now: float = 1000.0) -> dict:
    return veto.check(MINT, PAIR, now=now)


# ── kill rules and pass ────────────────────────────────────────────────────


def test_clean_holders_pass_and_pair_pool_is_excluded(tmp_path):
    veto = risk_veto.RiskVeto(
        config=_veto_config(),
        fetch=MockRpc(_clean_holders()),
        cache_file=tmp_path / "cache.json",
    )
    result = _check(veto)
    assert result["allowed"] is True
    assert result["code"] == "pass"
    assert result["reason"] == ""
    assert result["source"] == "rpc"
    assert result["detail"]["top_holder_pct"] == pytest.approx(3.0)
    assert result["detail"]["top10_pct"] == pytest.approx(7.0)
    excluded = {item["address"]: item["reason"] for item in result["detail"]["excluded_pools"]}
    assert excluded["pool-pair"] == "pair/pool"


def test_mint_authority_blocks(tmp_path):
    veto = risk_veto.RiskVeto(
        config=_veto_config(),
        fetch=MockRpc(_whale_holders(), mint_authority="MintAuthority111"),
        cache_file=tmp_path / "cache.json",
    )
    result = _check(veto)
    assert result["allowed"] is False
    assert result["code"] == "mint_authority"
    assert result["reason"].startswith("risk veto:")
    assert result["detail"]["mint_authority"] == "MintAuthority111"


def test_freeze_authority_blocks(tmp_path):
    veto = risk_veto.RiskVeto(
        config=_veto_config(),
        fetch=MockRpc(_whale_holders(), freeze_authority="FreezeAuthority111"),
        cache_file=tmp_path / "cache.json",
    )
    result = _check(veto)
    assert result["allowed"] is False
    assert result["code"] == "freeze_authority"
    assert result["reason"].startswith("risk veto:")
    assert result["detail"]["freeze_authority"] == "FreezeAuthority111"


def test_top_holder_blocks(tmp_path):
    holders = (
        _holder("pool-pair", PAIR, 500),
        _holder("whale", "Whale", 60),
        _holder("wallet-b", "WalletB", 30),
        _holder("wallet-c", "WalletC", 20),
        _holder("wallet-d", "WalletD", 20),
        _holder("wallet-e", "WalletE", 20),
        _holder("wallet-f", "WalletF", 20),
        _holder("wallet-g", "WalletG", 20),
        _holder("wallet-h", "WalletH", 20),
        _holder("wallet-i", "WalletI", 20),
        _holder("wallet-j", "WalletJ", 20),
    )
    veto = risk_veto.RiskVeto(
        config=_veto_config(),
        fetch=MockRpc(holders),
        cache_file=tmp_path / "cache.json",
    )
    result = _check(veto)
    assert result["allowed"] is False
    assert result["code"] == "top_holder"
    assert result["reason"] == "risk veto: top_holder 6.00% > 4%"
    assert result["detail"]["top_holder_pct"] == pytest.approx(6.0)
    assert result["detail"]["top10_pct"] < 30.0


def test_top10_blocks(tmp_path):
    holders = (_holder("pool-pair", PAIR, 500), *(
        _holder(f"wallet-{index}", f"Wallet{index}", 35) for index in range(10)
    ))
    veto = risk_veto.RiskVeto(
        config=_veto_config(),
        fetch=MockRpc(holders),
        cache_file=tmp_path / "cache.json",
    )
    result = _check(veto)
    assert result["allowed"] is False
    assert result["code"] == "top10"
    assert result["reason"] == "risk veto: top10 35.00% > 30%"
    assert result["detail"]["top_holder_pct"] == pytest.approx(3.5)
    assert result["detail"]["top10_pct"] == pytest.approx(35.0)


def test_pair_and_amm_program_owners_are_excluded(tmp_path):
    holders = (
        _holder("pool-pair", PAIR, 500),
        _holder("pool-amm", RAYDIUM_AMM, 300, program=RAYDIUM_AMM),
        _holder("wallet-a", "WalletA", 30),
        _holder("wallet-b", "WalletB", 20),
        _holder("wallet-c", "WalletC", 20),
    )
    veto = risk_veto.RiskVeto(
        config=_veto_config(),
        fetch=MockRpc(holders),
        cache_file=tmp_path / "cache.json",
    )
    result = _check(veto)
    assert result["allowed"] is True
    excluded = {item["address"]: item["reason"] for item in result["detail"]["excluded_pools"]}
    assert excluded["pool-pair"] == "pair/pool"
    assert excluded["pool-amm"] == "AMM/pump.fun pool"
    # 30 of 1000 supply: percentages are of total supply, pools included.
    assert result["detail"]["top_holder_pct"] == pytest.approx(3.0)


def test_burn_exclusion(tmp_path):
    holders = (
        _holder("burn", "1nc1nerator11111111111111111111111111111111", 700),
        _holder("wallet-a", "WalletA", 30),
        _holder("wallet-b", "WalletB", 20),
    )
    veto = risk_veto.RiskVeto(
        config=_veto_config(),
        fetch=MockRpc(holders),
        cache_file=tmp_path / "cache.json",
    )
    result = _check(veto)
    assert result["allowed"] is True
    assert result["detail"]["excluded_pools"][0]["reason"] == "burn/incinerator"
    assert result["detail"]["top_holder_pct"] == pytest.approx(3.0)


# ── cache behavior ─────────────────────────────────────────────────────────


def test_cache_hit_within_ttl(tmp_path, monkeypatch):
    cache = tmp_path / "cache.json"
    veto = risk_veto.RiskVeto(
        config=_veto_config(),
        fetch=MockRpc(_clean_holders()),
        cache_file=cache,
    )
    assert _check(veto, now=1000)["allowed"] is True
    calls_after_first = len(veto.fetch.calls)

    veto.fetch = MockRpc(_whale_holders())
    second = _check(veto, now=1001)
    assert second["allowed"] is True
    assert second["source"] == "cache"
    assert second["detail"]["cached"] is True
    assert len(veto.fetch.calls) == 0
    assert calls_after_first > 0


def test_cache_expires_after_ttl(tmp_path):
    cache = tmp_path / "cache.json"
    veto = risk_veto.RiskVeto(
        config=_veto_config(cache_sec=600),
        fetch=MockRpc(_clean_holders()),
        cache_file=cache,
    )
    assert _check(veto, now=1000)["allowed"] is True

    veto.fetch = MockRpc(_whale_holders())
    second = _check(veto, now=1000 + 601)
    assert second["allowed"] is False
    assert second["code"] == "top_holder"
    assert len(veto.fetch.calls) > 0


def test_cache_persists_across_instances(tmp_path):
    cache = tmp_path / "cache.json"
    first = risk_veto.RiskVeto(
        config=_veto_config(),
        fetch=MockRpc(_clean_holders()),
        cache_file=cache,
    )
    assert _check(first, now=1000)["allowed"] is True

    second = risk_veto.RiskVeto(
        config=_veto_config(),
        fetch=MockRpc(_whale_holders()),
        cache_file=cache,
    )
    result = _check(second, now=1001)
    assert result["allowed"] is True
    assert result["source"] == "cache"
    assert second.fetch.calls == []


# ── fallback and lookup failures ───────────────────────────────────────────


def test_rpc_holder_failure_falls_back_to_rugcheck(tmp_path):
    report = _rugcheck_report(_clean_holders())
    veto = risk_veto.RiskVeto(
        config=_veto_config(rpc_retries=0),
        fetch=MockRpc(
            _clean_holders(),
            always_fail=("getTokenLargestAccounts",),
            rugcheck=report,
        ),
        cache_file=tmp_path / "cache.json",
    )
    result = _check(veto)
    assert result["allowed"] is True
    assert result["source"] == "rugcheck"
    assert result["detail"]["holders_source"] == "rugcheck"
    assert result["detail"]["authority_source"] == "rpc"
    methods = [call[1].get("method") for call in veto.fetch.calls if call[1]]
    assert "getTokenLargestAccounts" in methods


def test_rpc_authority_failure_uses_rugcheck_authorities(tmp_path):
    report = _rugcheck_report(
        _clean_holders(), mint_authority=None, freeze_authority=None
    )
    veto = risk_veto.RiskVeto(
        config=_veto_config(rpc_retries=0),
        fetch=MockRpc(
            _clean_holders(),
            always_fail=("getAccountInfo", "getTokenLargestAccounts"),
            rugcheck=report,
        ),
        cache_file=tmp_path / "cache.json",
    )
    result = _check(veto)
    assert result["allowed"] is True
    assert result["source"] == "rugcheck"
    assert result["detail"]["authority_source"] == "rugcheck"
    assert result["detail"]["holders_source"] == "rugcheck"


def test_rpc_timeout_falls_back_to_rugcheck(tmp_path):
    report = _rugcheck_report(_clean_holders())
    veto = risk_veto.RiskVeto(
        config=_veto_config(rpc_retries=0),
        fetch=MockRpc(
            _clean_holders(),
            always_fail=("getTokenLargestAccounts",),
            fail_mode="timeout",
            rugcheck=report,
        ),
        cache_file=tmp_path / "cache.json",
    )
    result = _check(veto)
    assert result["allowed"] is True
    assert result["source"] == "rugcheck"


def test_both_failures_lookup_failed_block(tmp_path):
    veto = risk_veto.RiskVeto(
        config=_veto_config(rpc_retries=0, rugcheck_enabled=False),
        fetch=MockRpc(
            _clean_holders(),
            always_fail=("getAccountInfo", "getTokenLargestAccounts"),
        ),
        cache_file=tmp_path / "cache.json",
    )
    result = _check(veto)
    assert result["allowed"] is False
    assert result["code"] == "lookup_failed"
    assert result["reason"].startswith("risk veto: lookup_failed:")
    assert result["detail"]["top_holder_pct"] is None


def test_failure_is_cached_for_backoff_window(tmp_path):
    cache = tmp_path / "cache.json"
    failing = risk_veto.RiskVeto(
        config=_veto_config(
            rpc_retries=0,
            fail_backoff_sec=60,
            rugcheck_enabled=False,
        ),
        fetch=MockRpc(
            _clean_holders(),
            always_fail=("getAccountInfo", "getTokenLargestAccounts"),
        ),
        cache_file=cache,
    )
    first = _check(failing, now=2000)
    assert first["code"] == "lookup_failed"
    calls_after_first = len(failing.fetch.calls)

    second = _check(failing, now=2010)
    assert second["code"] == "lookup_failed"
    assert second["source"] == "cache"
    assert len(failing.fetch.calls) == calls_after_first

    failing.fetch = MockRpc(_clean_holders())
    third = _check(failing, now=2000 + 61)
    assert third["allowed"] is True
    assert len(failing.fetch.calls) > 0


# ── rate limiting ──────────────────────────────────────────────────────────


def test_429_then_success_retries_once(tmp_path, monkeypatch):
    sleeps: list[float] = []
    monkeypatch.setattr(risk_veto.time, "sleep", sleeps.append)
    veto = risk_veto.RiskVeto(
        config=_veto_config(rpc_retries=2),
        fetch=MockRpc(
            _clean_holders(),
            fail_counts={"getTokenLargestAccounts": 1},
        ),
        cache_file=tmp_path / "cache.json",
    )
    result = _check(veto)
    assert result["allowed"] is True
    assert veto.fetch.fail_counts["getTokenLargestAccounts"] == 0
    largest_calls = [
        call
        for call in veto.fetch.calls
        if call[1] and call[1].get("method") == "getTokenLargestAccounts"
    ]
    assert len(largest_calls) == 2
    assert sleeps == [0.5]


def test_429_backoff_does_not_spam(tmp_path, monkeypatch):
    sleeps: list[float] = []
    monkeypatch.setattr(risk_veto.time, "sleep", sleeps.append)
    veto = risk_veto.RiskVeto(
        config=_veto_config(rpc_retries=2, rugcheck_enabled=False),
        fetch=MockRpc(
            _clean_holders(),
            always_fail=("getTokenLargestAccounts",),
        ),
        cache_file=tmp_path / "cache.json",
    )
    result = _check(veto)
    assert result["allowed"] is False
    assert result["code"] == "lookup_failed"
    largest_calls = [
        call
        for call in veto.fetch.calls
        if call[1] and call[1].get("method") == "getTokenLargestAccounts"
    ]
    # One initial attempt plus two retries, never more.
    assert len(largest_calls) == 3
    assert sleeps == [0.5, 1.5]


def test_disabled_veto_makes_no_calls(tmp_path):
    veto = risk_veto.RiskVeto(
        config=_veto_config(enabled=False),
        fetch=MockRpc(_whale_holders()),
        cache_file=tmp_path / "cache.json",
    )
    result = _check(veto)
    assert result["allowed"] is True
    assert result["code"] == "disabled"
    assert veto.fetch.calls == []


# ── bridge wiring ──────────────────────────────────────────────────────────


def _load_bridge():
    spec = importlib.util.spec_from_file_location(
        "openbot_desk_bridge_risk_under_test", BRIDGE
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _market(token: str, pair: str, symbol: str) -> dict:
    return {
        "symbol": symbol,
        "token_address": token,
        "pair_address": pair,
        "dex": "pumpswap",
        "score": 90,
        "rug_risk": 0.1,
        "liquidity": 1.0,
        "volume": 1.0,
        "dex_liquidity_usd": 500_000,
        "dex_volume_usd": 900_000,
        "change24h": 12.5,
        "change5m": 2.0,
        "change1h": 15.0,
        "price": 0.00123,
        "volatility": 0.0,
        "trend": "up",
        "trend_strength": 0.5,
        "trend_age": 0,
        "data_source": "dexscreener",
    }


def _payload(token: str, pair: str, symbol: str, buy_count: int) -> dict:
    bridge = _load_bridge()
    votes = {
        bot: "buy" if index < buy_count else "pass"
        for index, bot in enumerate(bridge.BOT_NAMES)
    }
    return {
        "market": _market(token, pair, symbol),
        "quotes": [_market(token, pair, symbol)],
        "votes": votes,
        "engine_meta": {
            "openbot_version": "0.6.1",
            "openbot_pid": 4242,
            "openbot_url": "http://127.0.0.1:4132",
        },
        "interval": 5.0,
    }


def _run(bridge, payload: dict, tmp_path: Path, **kwargs):
    state = tmp_path / "state.json"
    book = tmp_path / "book.json"
    summary = bridge.run_tick(
        payload,
        state,
        book,
        risk_cache_file=tmp_path / "risk_cache.json",
        **kwargs,
    )
    return summary, state, book


def test_bridge_veto_blocks_seven_of_twelve_buy_and_records_counters(tmp_path, monkeypatch):
    monkeypatch.setenv("LYTA_RISK_ENABLED", "1")
    bridge = _load_bridge()
    calls: list[tuple[str, str]] = []

    def veto_check(mint: str, pair: str, now: float) -> dict:
        calls.append((mint, pair))
        return {
            "allowed": False,
            "reason": "risk veto: top_holder 6.14% > 4%",
            "code": "top_holder",
            "source": "rpc",
            "detail": {"top_holder_pct": 6.14, "top10_pct": 12.0, "excluded_pools": []},
        }

    summary, state, book = _run(
        bridge,
        _payload(TOKEN, PAIR, "TESTMEME", 7),
        tmp_path,
        risk_check=veto_check,
    )
    assert summary["opened"] is False
    assert summary["last_decision"].startswith("Skipped: risk veto:")
    assert calls == [(TOKEN, PAIR)]

    state_data = json.loads(state.read_text())
    risk = state_data["risk_veto"]
    assert risk["enabled"] is True
    assert risk["checks"] == 1
    assert risk["passed"] == 0
    assert risk["vetoed"] == 1
    assert risk["counts"]["top_holder"] == 1
    assert risk["last_reason"].startswith("risk veto: top_holder")
    assert risk["recent"][0]["buy_votes"] == 7
    assert risk["recent"][0]["symbol"] == "TESTMEME"
    assert risk["recent"][0]["token"] == TOKEN

    book_data = json.loads(book.read_text())
    booked = book_data["counters"]["risk"]
    assert booked["checks"] == 1
    assert booked["vetoed"] == 1
    assert booked["counts"]["top_holder"] == 1
    assert booked["recent"][0]["buy_votes"] == 7
    assert any("risk veto" in alert for alert in book_data["counters"]["alerts"])


def test_bridge_pass_allows_and_counters_persist_across_ticks(tmp_path, monkeypatch):
    monkeypatch.setenv("LYTA_RISK_ENABLED", "1")
    bridge = _load_bridge()

    def veto_check(mint: str, pair: str, now: float) -> dict:
        if mint == TOKEN:
            return {
                "allowed": False,
                "reason": "risk veto: top_holder 6.14% > 4%",
                "code": "top_holder",
                "source": "rpc",
                "detail": {"top_holder_pct": 6.14, "top10_pct": 12.0, "excluded_pools": []},
            }
        return {
            "allowed": True,
            "reason": "",
            "code": "pass",
            "source": "rpc",
            "detail": {"top_holder_pct": 3.0, "top10_pct": 10.0, "excluded_pools": []},
        }

    state = tmp_path / "state.json"
    book = tmp_path / "book.json"
    cache = tmp_path / "risk_cache.json"

    first = bridge.run_tick(
        _payload(TOKEN, PAIR, "TESTMEME", 7),
        state,
        book,
        risk_check=veto_check,
        risk_cache_file=cache,
    )
    assert first["opened"] is False
    assert first["last_decision"].startswith("Skipped: risk veto:")

    second = bridge.run_tick(
        _payload("SecondToken111111111111111111111111111111111", "Pair2", "SECOND", 7),
        state,
        book,
        risk_check=veto_check,
        risk_cache_file=cache,
    )
    assert second["opened"] is True

    risk = json.loads(state.read_text())["risk_veto"]
    assert risk["checks"] == 2
    assert risk["passed"] == 1
    assert risk["vetoed"] == 1
    assert risk["counts"]["top_holder"] == 1
    assert len(risk["recent"]) == 1
    assert risk["recent"][0]["tick"] == 1
    assert risk["recent"][0]["buy_votes"] == 7

    booked = json.loads(book.read_text())["counters"]["risk"]
    assert booked["checks"] == 2
    assert booked["passed"] == 1
    assert booked["vetoed"] == 1


def test_bridge_disabled_skips_veto(tmp_path, monkeypatch):
    monkeypatch.setenv("LYTA_RISK_ENABLED", "0")
    bridge = _load_bridge()
    calls: list[int] = []

    def boom(mint: str, pair: str, now: float) -> dict:
        calls.append(1)
        raise AssertionError("veto should be disabled")

    summary, state, _book = _run(
        bridge,
        _payload(TOKEN, PAIR, "TESTMEME", 7),
        tmp_path,
        risk_check=boom,
    )
    assert summary["opened"] is True
    assert calls == []
    risk = json.loads(state.read_text())["risk_veto"]
    assert risk["enabled"] is False
    assert risk["checks"] == 0


def test_bridge_does_not_check_below_consensus(tmp_path, monkeypatch):
    monkeypatch.setenv("LYTA_RISK_ENABLED", "1")
    bridge = _load_bridge()
    calls: list[int] = []

    def veto_check(mint: str, pair: str, now: float) -> dict:
        calls.append(1)
        return {
            "allowed": False,
            "reason": "risk veto: top_holder 99% > 4%",
            "code": "top_holder",
            "source": "rpc",
            "detail": {},
        }

    summary, state, _book = _run(
        bridge,
        _payload(TOKEN, PAIR, "TESTMEME", 6),
        tmp_path,
        risk_check=veto_check,
    )
    assert summary["opened"] is False
    assert calls == []
    assert json.loads(state.read_text())["risk_veto"]["checks"] == 0

# ── real RPC response shape (positional getMultipleAccounts, no "pubkey") ──


class RealShapeRpc(MockRpc):
    """Like MockRpc, but getMultipleAccounts items are positional account
    objects without a "pubkey" field, exactly as the public RPC returns."""

    def __call__(self, url, payload, timeout):
        result = super().__call__(url, payload, timeout)
        if (payload or {}).get("method") == "getMultipleAccounts":
            values = result["result"]["value"]
            result = {
                "jsonrpc": "2.0",
                "result": {
                    "context": {"slot": 1},
                    "value": [
                        None if item is None else item["account"] for item in values
                    ],
                },
            }
        return result


def test_real_rpc_positional_accounts_resolve_pool_owners(tmp_path):
    holders = (
        _holder("pool-pair", PAIR, 500),
        _holder("pool-amm", "AmmVault", 300, program=RAYDIUM_AMM),
        _holder("wallet-a", "WalletA", 30),
        _holder("wallet-b", "WalletB", 20),
    )
    veto = risk_veto.RiskVeto(
        config=_veto_config(),
        fetch=RealShapeRpc(holders),
        cache_file=tmp_path / "cache.json",
    )
    result = _check(veto)
    assert result["source"] == "rpc"
    excluded = {item["address"] for item in result["detail"]["excluded_pools"]}
    assert excluded == {"pool-pair", "pool-amm"}
    assert result["detail"]["top_holder_pct"] == pytest.approx(3.0)
    assert result["allowed"] is True


def test_rugcheck_locker_accounts_are_not_treated_as_pools(tmp_path):
    holders = (
        _holder("locked", "LockedWallet", 80),
        _holder("wallet-a", "WalletA", 30),
    )
    report = _rugcheck_report(holders)
    report["knownAccounts"] = {"LockedWallet": {"type": "LOCKER", "name": "Jupiter Locker"}}
    veto = risk_veto.RiskVeto(
        config=_veto_config(),
        fetch=MockRpc(holders, always_fail=("getTokenLargestAccounts",), rugcheck=report),
        cache_file=tmp_path / "cache.json",
    )
    result = _check(veto)
    assert result["source"] == "rugcheck"
    assert result["allowed"] is False
    assert result["code"] == "top_holder"
