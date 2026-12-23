"""Tests for candidate-set capping in fetch_real_candidates.

Guards: --limit caps the candidates BEFORE enrichment/scoring (previously the
adapter returned more rows than asked, so a scan with --limit 10 still emitted
39+ records). Network is stubbed: no adapter, no enrichment, no RPC.
"""

import pumpfun_desk_simulator as sim
import pumpfun_reverse_engineer as R


class _FakeAdapter:
    def __init__(self, chain="solana", limit=8):
        self.chain = chain
        self.limit = limit

    def fetch_candidates(self):
        return [
            {"asset": f"FAKE{i}", "token_address": f"Mint{i}", "chain": "solana"} for i in range(20)
        ]


def test_fetch_caps_candidates_to_limit_before_enrichment(monkeypatch):
    monkeypatch.setattr(sim, "DexScreenerDataAdapter", _FakeAdapter)
    monkeypatch.setattr(sim, "enrich_with_birdeye_holders", lambda c: c)
    monkeypatch.setattr(sim, "_enrich_rpc_free", lambda c: c)
    monkeypatch.setattr(sim, "_enrich_rugcheck", lambda c: c)

    out = R.fetch_real_candidates(limit=3)
    assert len(out) == 3
    assert [c["token_address"] for c in out] == ["Mint0", "Mint1", "Mint2"]


def test_fetch_returns_fewer_than_limit_when_adapter_returns_fewer(monkeypatch):
    class _Small(_FakeAdapter):
        def fetch_candidates(self):
            return [{"asset": "A", "token_address": "MintA"}] * 2

    monkeypatch.setattr(sim, "DexScreenerDataAdapter", _Small)
    monkeypatch.setattr(sim, "enrich_with_birdeye_holders", lambda c: c)
    monkeypatch.setattr(sim, "_enrich_rpc_free", lambda c: c)
    monkeypatch.setattr(sim, "_enrich_rugcheck", lambda c: c)

    assert len(R.fetch_real_candidates(limit=10)) == 2


def test_scan_honours_limit_in_output(monkeypatch, tmp_path):
    """The scan must not emit more records than --limit."""
    import live_memecoins_scan as L

    monkeypatch.setattr(
        L,
        "fetch_candidates",
        lambda limit=30: [
            {
                "asset": f"X{i}",
                "chain": "solana",
                "token_address": f"M{i}",
                "price_usd": 0.001,
                "buys_5m": 12,
                "sells_5m": 4,
                "volume_h24": 200_000,
                "change_5m": 1.0,
                "change_24h": 5.0,
                "pair_created_at": 1_700_000_000,
            }
            for i in range(25)
        ],
    )
    out = L.scan(limit=4, json_out=str(tmp_path / "o.json"), verbose=False)
    assert out["summary"]["n"] == 4
    assert len(out["records"]) == 4
