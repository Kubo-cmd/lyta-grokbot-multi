"""
LYTA Trading Desk (pump.fun) - PumpFunDataAdapter
Wires pump.fun /v1/stats candidate data into the 12-bot voting engine.
"""

from __future__ import annotations

from typing import Any, ClassVar


# Fallback Market class if main simulator is not available
class _Market:
    pass


def _get_market_class():
    try:
        from pumpfun_desk_simulator import Market

        return Market
    except ImportError:
        return _Market


# BOT_NAMES is imported at runtime via importlib; set here as fallback
BOT_NAMES = [
    "SCOUT",
    "FILTER",
    "ANALYST",
    "DEV_WATCH",
    "CONVICTION",
    "MOMENTUM",
    "SCALPER",
    "CONTRARIAN",
    "TREND",
    "RESEARCHER",
    "PORTFOLIO",
    "EXECUTOR",
]


class PumpFunDataAdapter:
    """Normalizes pump.fun payload into the desk's internal Market schema."""

    PUMPFUN_FIELDS: ClassVar[dict[str, str]] = {
        "progress_pct": "change_5m",
        "has_metadata": "metadata_ready",
        "unique_buyers": "buys_5m",
        "buys": "buys_total",
        "liquidity": "liquidity",
        "liquidity_usd": "liquidity_usd",
        "rug_risk": "rug_risk",
        "analyst_score": "analyst_score",
        "token_address": "pair",
        "name": "asset",
        "symbol": "asset",
    }

    @staticmethod
    def _num(payload: dict, cand: dict, key: str, fallback_key: str | None = None) -> float | None:
        """Read an observed numeric value; missing/invalid is None, never a default."""
        for source, key_name in ((payload, key), (cand, key)):
            value = source.get(key_name)
            if value is None or isinstance(value, bool):
                continue
            try:
                return float(value)
            except (TypeError, ValueError):
                continue
        if fallback_key:
            return PumpFunDataAdapter._num(payload, cand, fallback_key)
        return None

    @staticmethod
    def _count(payload: dict, cand: dict, key: str, fallback_key: str | None = None) -> int | None:
        value = PumpFunDataAdapter._num(payload, cand, key, fallback_key)
        return None if value is None else int(value)

    @classmethod
    def adapt(cls, payload: dict) -> dict:
        """Take a pump.fun payload and return a dict matching Market fields.

        Missing measurements are preserved as None so the A3b gate can stand
        down on an explicit data gap instead of scoring a default or proxy.
        """
        cand = payload.get("candidate", payload)
        stats = payload.get("stats", {})

        analyst = cls._num(payload, cand, "analyst_score", "score")
        if analyst is None:
            analyst = cls._num(stats, cand, "score")
        score100 = round(analyst * 100, 1) if analyst is not None else None

        liq_usd = cls._num(payload, cand, "liquidity_usd", "liquidity")
        liq_raw = cls._num(payload, cand, "liquidity")
        holder_count = cls._count(payload, cand, "holder_count", "holders")
        if holder_count is None:
            holder_count = cls._count(stats, cand, "holder_count", "holders")
        top10 = cls._num(payload, cand, "top10_concentration", "top10")
        if top10 is None:
            top10 = cls._num(stats, cand, "top10_concentration", "top10")
        dev_holdings = cls._num(payload, cand, "dev_holdings", "dev_holder_pct")
        if dev_holdings is None:
            dev_holdings = cls._num(stats, cand, "dev_holdings", "dev_holder_pct")
        holder_addresses = payload.get("holder_addresses")
        if holder_addresses is None:
            holder_addresses = cand.get("holder_addresses")
        buyer_wallets = payload.get("buyer_wallets")
        if buyer_wallets is None:
            buyer_wallets = cand.get("buyer_wallets")
        if not isinstance(holder_addresses, (list, tuple)):
            holder_addresses = None
        if not isinstance(buyer_wallets, (list, tuple)):
            buyer_wallets = None
        unique_wallets = cls._count(payload, cand, "unique_wallets", "unique_buyers")
        if unique_wallets is None:
            unique_wallets = cls._count(stats, cand, "unique_wallets", "unique_buyers")

        return {
            "asset": str(cand.get("name", cand.get("symbol", "PUMPFUN_TKN"))),
            "pair": str(cand.get("token_address", cand.get("pair", ""))),
            "price": cls._num(payload, cand, "price"),
            "is_pump": bool(payload.get("is_pump", cand.get("is_pump", False))),
            "is_new_launch": bool(payload.get("is_new_launch", cand.get("is_new_launch", True))),
            "on_bonding_curve": bool(
                payload.get("on_bonding_curve", cand.get("on_bonding_curve", False))
            ),
            "analyst_score": round(analyst, 3) if analyst is not None else None,
            "analyst_score_100": score100,
            "rug_risk": round(cls._num(payload, cand, "rug_risk"), 3)
            if cls._num(payload, cand, "rug_risk") is not None
            else None,
            "liquidity": round(liq_raw if liq_raw is not None else liq_usd, 0)
            if (liq_raw is not None or liq_usd is not None)
            else None,
            "liquidity_usd": round(liq_usd, 0) if liq_usd is not None else None,
            "buys_5m": cls._count(payload, cand, "buys_5m", "buys"),
            "sells_5m": cls._count(payload, cand, "sells_5m", "sells"),
            "buys_total": cls._count(payload, cand, "buys"),
            "change_5m": round(cls._num(payload, cand, "progress_pct"), 1)
            if cls._num(payload, cand, "progress_pct") is not None
            else None,
            "change_1h": round(cls._num(payload, cand, "change_1h"), 1)
            if cls._num(payload, cand, "change_1h") is not None
            else None,
            "change_6h": round(cls._num(payload, cand, "change_6h"), 1)
            if cls._num(payload, cand, "change_6h") is not None
            else None,
            "change_24h": round(cls._num(payload, cand, "change_24h"), 1)
            if cls._num(payload, cand, "change_24h") is not None
            else None,
            "unique_buyers": unique_wallets,
            "holders": holder_count,
            "holder_count": holder_count,
            "top10_concentration": top10,
            "dev_holdings": dev_holdings,
            "holder_addresses": list(holder_addresses) if holder_addresses is not None else None,
            "buyer_wallets": list(buyer_wallets) if buyer_wallets is not None else None,
            "unique_wallets": unique_wallets,
            "has_metadata": bool(payload.get("has_metadata", cand.get("has_metadata", False))),
            "raw": payload,
        }

    @classmethod
    def make_market(cls, payload: dict) -> Any:
        """Convert pump.fun payload into a Market object."""
        md = cls.adapt(payload)
        Market = _get_market_class()
        # No price/liquidity proxy: a missing observation must stay missing so
        # downstream quality screens stand down rather than trade a guess.
        return Market(
            **{
                k: md[k]
                for k in [
                    "asset",
                    "price",
                    "is_pump",
                    "is_new_launch",
                    "on_bonding_curve",
                    "analyst_score",
                    "rug_risk",
                    "liquidity",
                    "buys_5m",
                    "sells_5m",
                    "change_5m",
                    "change_1h",
                    "change_6h",
                    "change_24h",
                ]
            }
        )

    @classmethod
    def extract_candidates(cls, list_payload: dict) -> list:
        """Extract candidate list from pump.fun /categories/pumps responses."""
        raw = list_payload.get("pumps", list_payload.get("candidates", []))
        out = []
        for c in raw:
            try:
                out.append(cls.adapt({"candidate": c, **list_payload}))
            except (TypeError, ValueError, AttributeError, OverflowError):
                continue
        return out
