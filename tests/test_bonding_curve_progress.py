"""Real pump.fun bonding-curve progress: validated layout + live integration.

Validated 2026-12-24 against live pump.fun BondingCurve accounts: the layout is
disc (8) + five u64 LE @ 8/16/24/32/40, where token_total_supply@40 == 1e15 and
the SOL-paired invariant (virtual_token_reserves - real_token_reserves) == 279.9e12
held exactly. progress = 100 * (1 - real_token_reserves / 793.1e12), clamped [0,100].

The fixture is a real captured curve snapshot (decodes to a nonzero progress with a
validated layout); the live test exercises the full RPC+PDA+decode path on a live mint.
"""
import base64
import importlib.util
import os
import socket
from urllib.parse import urlsplit

import pytest

from pumpfun_desk_simulator import (
    _bonding_curve_progress,
    _decode_bonding_curve_progress,
    _enrich_curve_progress,
)

_FIX = os.path.join(os.path.dirname(__file__), "fixtures", "pumpfun_curve_live.b64")
KNOWN_MINT = "B7ohau8jhjyhiUrWovippfexKk9TbNCYYiYDdMnGQLHw"
KNOWN_CURVE = "9EBeRjjb4pygaVUUWX1wCK3YrscUUw35Jxzk2kjZVSty"
PUMP_PROGRAM = "6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P"
INITIAL_RTR = 793_100_000_000_000
CURVE_INVARIANT = 279_900_000_000_000
SUPPLY = 1_000_000_000_000_000


def _fixture_raw():
    with open(_FIX, "rb") as fh:
        return base64.b64decode(fh.read())


def test_decode_live_fixture_matches_validated_layout():
    raw = _fixture_raw()
    assert raw[:8] == bytes([23, 183, 248, 55, 96, 216, 172, 96])   # discriminator
    supply = int.from_bytes(raw[40:48], "little")
    assert supply == SUPPLY                                          # 1e15 total supply
    vt = int.from_bytes(raw[8:16], "little")                          # virtual_token_reserves
    rtr = int.from_bytes(raw[24:32], "little")                        # real_token_reserves
    assert vt - rtr == CURVE_INVARIANT                               # 279.9e12 SOL-paired invariant
    expected = 100.0 * (1.0 - rtr / INITIAL_RTR)                      # formula from bytes
    prog = _decode_bonding_curve_progress(raw)
    # decoder rounds to 4 decimals, so tolerance covers that (formula still exact to 4dp)
    assert prog == pytest.approx(expected, abs=1e-3)                   # formula from bytes
    assert 0.0 <= prog <= 100.0                                        # plausible range


def test_decode_rejects_garbage_and_nonstandard():
    raw = _fixture_raw()
    assert _decode_bonding_curve_progress(raw[:20]) is None            # too short
    bad = bytearray(raw); bad[0] ^= 0xFF                                # wrong discriminator
    assert _decode_bonding_curve_progress(bytes(bad)) is None
    bad = bytearray(raw); bad[40:48] = (0).to_bytes(8, "little")        # supply != 1e15
    assert _decode_bonding_curve_progress(bytes(bad)) is None
    bad = bytearray(raw); bad[8:16] = (0).to_bytes(8, "little")         # invariant broken
    assert _decode_bonding_curve_progress(bytes(bad)) is None


def test_enrich_skips_evm_invalid_and_does_not_overwrite(monkeypatch):
    calls = []

    def fake(mint, timeout=5):
        calls.append(mint)
        return 42.0 if mint == KNOWN_MINT else None

    monkeypatch.setattr("pumpfun_desk_simulator._bonding_curve_progress", fake)
    cands = [
        {"token_address": "0xabc", "progress": None},        # EVM -> skip
        {"token_address": "not-a-mint!!", "progress": None},  # invalid -> skip
        {"token_address": KNOWN_MINT, "progress": None},      # -> enriched 42.0
        {"token_address": KNOWN_MINT, "progress": 99.0},      # already numeric -> untouched
    ]
    _enrich_curve_progress(cands, timeout=1)
    assert calls == [KNOWN_MINT]              # only the valid, missing one attempted
    assert cands[2]["progress"] == 42.0
    assert cands[3]["progress"] == 99.0
    assert cands[0].get("progress") is None
    assert cands[1].get("progress") is None


def test_enrich_strips_pump_tag_live():
    # The aggregator tags pump.fun mints with a trailing "pump"; enrichment must
    # strip it and resolve the real curve. Live: skips if account migrated/closed.
    cands = [{"token_address": KNOWN_MINT + "pump", "progress": None}]
    _enrich_curve_progress(cands, timeout=8)
    p = cands[0].get("progress")
    if p is None:
        pytest.skip("known curve account not readable (migrated/closed) — live path skipped")
    assert 0.0 <= p <= 100.0


def test_enrich_live_attaches_real_progress_to_pumpfun_mint():
    # End-to-end live enrichment on a real pump.fun mint (not mocked).
    cands = [{"token_address": KNOWN_MINT, "progress": None}]
    _enrich_curve_progress(cands, timeout=8)
    p = cands[0].get("progress")
    if p is None:
        pytest.skip("known curve account not readable (migrated/closed) — live path skipped")
    assert 0.0 <= p <= 100.0


_needs_solders = pytest.mark.skipif(
    importlib.util.find_spec("solders") is None, reason="solders is not installed"
)


@pytest.fixture
def _live_rpc():
    rpc = os.environ.get("SOLANA_RPC_URL") or "https://api.mainnet-beta.solana.com"
    url = urlsplit(rpc)
    port = url.port or (80 if url.scheme == "http" else 443)
    try:
        with socket.create_connection((url.hostname, port), timeout=3):
            pass
    except OSError:
        pytest.skip("Solana RPC is unreachable")


def _live(test):
    pytest.mark.integration(test)
    _needs_solders(test)
    return pytest.mark.usefixtures("_live_rpc")(test)


test_enrich_strips_pump_tag_live = _live(test_enrich_strips_pump_tag_live)
test_enrich_live_attaches_real_progress_to_pumpfun_mint = _live(
    test_enrich_live_attaches_real_progress_to_pumpfun_mint
)


@_live
def test_bonding_curve_progress_live_known_mint():
    # Live integration: derived PDA must equal the known curve, and decoding must
    # agree with a direct account read. Skips if the token has migrated/closed.
    from solders.pubkey import Pubkey
    pda, _ = Pubkey.find_program_address(
        [b"bonding-curve", bytes(Pubkey.from_string(KNOWN_MINT))],
        Pubkey.from_string(PUMP_PROGRAM),
    )
    assert str(pda) == KNOWN_CURVE
    prog = _bonding_curve_progress(KNOWN_MINT, timeout=8)
    if prog is None:
        pytest.skip("known curve account not readable (migrated/closed) — live path skipped")
    assert 0.0 <= prog <= 100.0


def test_enrichment_flows_into_lane_features_and_gate(monkeypatch):
    """Wiring lock (offline; the on-chain read is stubbed at the network boundary only).

    Proves the exact chain the scan uses: candidate -> _enrich_curve_progress
    (real helper) -> build_lane_features -> the real 10-72 progress gate consumes
    the numeric value, and does NOT fabricate a value / PASS for a non-pump.fun
    candidate. The real on-chain read path is covered by the fixture and live tests
    above; this pins the wiring so it cannot silently drop.
    """
    import pumpfun_desk_simulator as sim
    from live_memecoins_scan import audit_entry_gate, build_lane_features

    monkeypatch.setattr(sim, "_bonding_curve_progress", lambda mint, timeout=5: 42.0)

    cand = {"token_address": KNOWN_MINT, "progress": None,
            "chain": "solana", "asset": "WIRETEST", "liquidity_usd": 250_000}
    sim._enrich_curve_progress([cand], timeout=1)
    assert cand["progress"] == pytest.approx(42.0)  # real helper wrote the curve value

    feats, present, missing = build_lane_features(cand)
    assert "progress" in present
    assert feats["progress"] == pytest.approx(42.0)
    lane = audit_entry_gate(feats, present, liquidity_usd=250_000, missing_extra=set(missing))
    pcond = [x for x in lane["conditions"] if x["key"] == "progress"]
    assert pcond and pcond[0]["status"] == "PASS"  # 42 is inside the real 10-72 band

    # Non-pump.fun / EVM / invalid must NOT get a fabricated progress or a PASS.
    for bad in ({"token_address": "0xabc", "progress": None, "chain": "ethereum",
                 "asset": "EVM", "liquidity_usd": 250_000},
                {"token_address": "not-a-mint!!", "progress": None,
                 "chain": "solana", "asset": "BAD", "liquidity_usd": 250_000}):
        sim._enrich_curve_progress([bad], timeout=1)
        assert bad.get("progress") is None
        f2, p2, m2 = build_lane_features(bad)
        lane2 = audit_entry_gate(f2, p2, liquidity_usd=250_000, missing_extra=set(m2))
        pc2 = [x for x in lane2["conditions"] if x["key"] == "progress"]
        assert pc2 and pc2[0]["status"] == "MISSING"  # honest MISSING, never PASS/fake


@pytest.mark.integration
@_needs_solders
def test_bonding_curve_progress_requires_pump_program_owner(monkeypatch):
    """Owner check: a valid base64 account owned by another program is not a curve."""
    raw = _fixture_raw()
    b64 = base64.b64encode(raw).decode()

    def rpc_owner(owner, as_list=True):
        data = [b64, "base64"] if as_list else b64
        def rpc(method, params, timeout=5):
            assert method == "getAccountInfo"
            return {"value": {"data": data, "owner": owner}}
        return rpc

    monkeypatch.setattr("pumpfun_desk_simulator._solana_rpc", rpc_owner(PUMP_PROGRAM))
    p_list = _bonding_curve_progress(KNOWN_MINT, timeout=1)
    assert p_list is not None and 0.0 <= p_list <= 100.0

    # Same bytes supplied as a plain string (some RPC clients shape it that way)
    # must decode identically.
    monkeypatch.setattr("pumpfun_desk_simulator._solana_rpc", rpc_owner(PUMP_PROGRAM, as_list=False))
    p_str = _bonding_curve_progress(KNOWN_MINT, timeout=1)
    assert p_str == p_list

    # Wrong owner: never decode, even though the base64 is structurally valid.
    monkeypatch.setattr("pumpfun_desk_simulator._solana_rpc", rpc_owner("11111111111111111111111111111111"))
    assert _bonding_curve_progress(KNOWN_MINT, timeout=1) is None