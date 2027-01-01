#!/usr/bin/env python3
"""Bridge between the OpenBot 0.6.1 plugin and the LYTA paper desk.

Paper only. This script never imports a wallet, signs a transaction, or sends
a real order. It reads public DexScreener quotes (or a clearly labeled
synthetic market when the API is unreachable), runs the existing 12-bot
consensus desk, and persists the paper book plus the dashboard state file.

Subcommands
-----------
fetch-market
    Print the live market, all quotes, the data source, and any fallback reason
    as JSON. A small JSON cache keeps quote lookups at 4s and discovery at
    180s so repeated plugin ticks reuse live quotes.

tick
    Read one tick payload from stdin (market, quotes, votes, engine_meta,
    interval), mark open positions to the latest quotes, run the shared
    PaperDesk with the 12 votes, open a paper position when the 7-of-12 gate
    passes on real data, and atomically write the book and state files.

Usage:
    python scripts/openbot_desk_bridge.py fetch-market --advance
    python scripts/openbot_desk_bridge.py tick < tick.json
"""

from __future__ import annotations

import argparse
import json
import os
import signal
import sys
import time
from collections.abc import Callable
from dataclasses import asdict, fields
from datetime import datetime
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = Path(__file__).resolve().parent
for path in (str(REPO_ROOT), str(SCRIPTS_DIR)):
    if path not in sys.path:
        sys.path.insert(0, path)

import churn_guard  # noqa: E402  (repo-local module loaded from scripts/)
import risk_veto  # noqa: E402  (repo-local module loaded from scripts/)

import paper_book  # noqa: E402  (repo-local module loaded from REPO_ROOT)
import paper_run  # noqa: E402
from paper_run import (  # noqa: E402
    BOT_NAMES,
    CONSENSUS_MIN,
    PAPER_CAPITAL,
    TRADE_DESK,
    DexMarketFeed,
    compute_signal,
    run_bot,
)

DEFAULT_CACHE_FILE = "run-logs/openbot_market_cache.json"
DEFAULT_STATE_FILE = "trading_desk_state.json"
DEFAULT_BOOK_FILE = "run-logs/openbot_book_state.json"
QUOTE_TTL = 4.0
DISCOVERY_TTL = 180.0
DEFAULT_HISTORY_LIMIT = 5000
COUNTER_TRADE_LIMIT = 100
ALERT_LIMIT = 20
STATE_TRADE_LIMIT = 10
STATE_SERIES_LIMIT = 500
ENGINE_VERSION = "0.6.1"
RISK_REASONS = ("mint_authority", "freeze_authority", "top_holder", "top10", "lookup_failed")


def history_limit() -> int:
    """Stored tick history cap; invalid values fall back to the default."""
    raw = os.environ.get("LYTA_TICK_HISTORY_LIMIT")
    if raw is None:
        return DEFAULT_HISTORY_LIMIT
    try:
        limit = int(raw)
    except (TypeError, ValueError):
        return DEFAULT_HISTORY_LIMIT
    return limit if limit > 0 else DEFAULT_HISTORY_LIMIT


# ── PaperDesk / Signal live in the desk's own module ───────────────────────
def _load_paper_core() -> Any:
    """Load lyta-grok-desk/paper_run_core.py without a package import."""
    import importlib.util

    path = REPO_ROOT / "lyta-grok-desk" / "paper_run_core.py"
    spec = importlib.util.spec_from_file_location("lyta_grok_desk_paper_core", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load paper core: {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


_CORE = _load_paper_core()
PaperDesk = _CORE.PaperDesk
Signal = _CORE.Signal


# ── DexScreener feed with a small JSON cache ────────────────────────────────
_FETCH_ERRORS = (OSError, ValueError, TypeError, AttributeError)


def _market_rank(market: dict) -> tuple[float, float]:
    """Rank a market by how many bots would buy it, then by signal."""
    signal = compute_signal(market)
    buys = sum(1 for bot in BOT_NAMES if run_bot(bot, signal) == "buy")
    return (buys, signal["signal"])


class CachedDexMarketFeed(DexMarketFeed):
    """DexMarketFeed with a JSON cache and tunable quote/discovery TTLs.

    The parent class refreshes quotes every 5s and re-discovers tokens every
    300s. This wrapper uses a 4s quote TTL and a 180s discovery TTL, and
    persists the market list so separate plugin invocations reuse live quotes.
    """

    def __init__(
        self,
        cache_file: str | os.PathLike[str] | None = None,
        quote_ttl: float = QUOTE_TTL,
        discovery_ttl: float = DISCOVERY_TTL,
        budget: float = 0.0,
    ) -> None:
        super().__init__()
        self.cache_path = Path(cache_file) if cache_file else None
        self.quote_ttl = float(quote_ttl)
        self.discovery_ttl = float(discovery_ttl)
        self.budget = float(budget)

    # -- cache --------------------------------------------------------------
    def load_cache(self) -> bool:
        if self.cache_path is None:
            return False
        try:
            payload = json.loads(self.cache_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return False
        markets = payload.get("markets")
        if not isinstance(markets, list) or not markets:
            return False
        loaded = [market for market in markets if isinstance(market, dict)]
        if not loaded:
            return False
        self.markets = loaded
        self.addresses = [
            str(market.get("token_address") or "")
            for market in loaded
            if market.get("token_address")
        ]
        self.fetched_at = float(payload.get("fetched_at") or 0.0)
        self.discovered_at = float(payload.get("discovered_at") or 0.0)
        self.index = int(payload.get("index") or 0)
        self.error = ""
        return True

    def save_cache(self) -> None:
        if self.cache_path is None:
            return
        payload = {
            "markets": self.markets,
            "fetched_at": self.fetched_at,
            "discovered_at": self.discovered_at,
            "index": self.index,
        }
        try:
            self.cache_path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.cache_path.with_name(self.cache_path.name + ".tmp")
            tmp.write_text(json.dumps(payload), encoding="utf-8")
            os.replace(tmp, self.cache_path)
        except OSError:
            # A unwritable cache must not turn live data into a hard failure.
            pass

    # -- refresh ------------------------------------------------------------
    def refresh_quotes(self) -> None:
        """Refresh quotes for the known tokens without re-discovering them."""
        if not self.addresses:
            self._discover()
        pairs: list[dict] = []
        for offset in range(0, len(self.addresses), 30):
            batch = paper_run._dex_get(
                "/tokens/v1/solana/" + ",".join(self.addresses[offset : offset + 30])
            )
            if not isinstance(batch, list):
                raise ValueError("unexpected DexScreener response")
            pairs.extend(batch)
        best: dict[str, dict] = {}
        for pair in pairs:
            if not isinstance(pair, dict):
                continue
            market = paper_run.market_from_pair(pair)
            if market is None:
                continue
            previous = best.get(market["token_address"])
            if previous is None or market["dex_liquidity_usd"] > previous["dex_liquidity_usd"]:
                best[market["token_address"]] = market
        if not best:
            raise ValueError("no usable Solana pairs returned")
        self.markets = [best[address] for address in self.addresses if address in best]
        self.fetched_at = time.time()
        self.error = ""

    def _with_budget(self, work: Callable[[], None]) -> None:
        """Cap a full discovery+quotes cycle so an offline API fails fast."""
        if self.budget <= 0:
            work()
            return

        def _expired(_signum: int, _frame: Any) -> None:
            raise OSError("DexScreener request budget exceeded")

        previous = signal.signal(signal.SIGALRM, _expired)
        signal.setitimer(signal.ITIMER_REAL, self.budget)
        try:
            work()
        finally:
            signal.setitimer(signal.ITIMER_REAL, 0)
            signal.signal(signal.SIGALRM, previous)

    def _refresh_all(self) -> None:
        self._discover()
        self.refresh_quotes()
        self.save_cache()

    def _synthetic(self) -> dict:
        market = paper_run.generate_market()
        market["data_source"] = "synthetic"
        market["data_fallback_reason"] = "DexScreener unavailable"
        return market

    def next_market(self) -> dict:
        now = datetime.now().timestamp()
        if not self.markets:
            if not self.load_cache():
                try:
                    self._with_budget(self._refresh_all)
                except _FETCH_ERRORS as exc:
                    self.error = f"{type(exc).__name__}: {exc}"
                    self.markets = []
                    self.retry_at = now + 30
                    print(
                        "  [WARN] DexScreener unavailable; using synthetic data",
                        file=sys.stderr,
                    )
            if not self.markets and now < self.retry_at:
                return self._synthetic()

        if self.markets and not self.error:
            quotes_fresh = (now - self.fetched_at) < self.quote_ttl
            discovery_fresh = (now - self.discovered_at) < self.discovery_ttl
            if not quotes_fresh:
                try:
                    if discovery_fresh:
                        self._with_budget(self.refresh_quotes)
                    else:
                        self._with_budget(self._refresh_all)
                    self.save_cache()
                except _FETCH_ERRORS as exc:
                    self.error = f"{type(exc).__name__}: {exc}"
                    self.retry_at = now + 30
                    print(
                        "  [WARN] DexScreener unavailable; using synthetic data",
                        file=sys.stderr,
                    )
            if self.markets and not self.error:
                if self.index % len(self.markets) == 0:
                    self.markets.sort(key=_market_rank, reverse=True)
                market = dict(self.markets[self.index % len(self.markets)])
                self.index += 1
                market["data_fetched_at"] = datetime.fromtimestamp(self.fetched_at).isoformat(
                    timespec="seconds"
                )
                return market
        return self._synthetic()


def fetch_market(
    cache_file: str | os.PathLike[str] | None,
    advance: bool,
    budget: float = 0.0,
) -> dict[str, Any]:
    """Return the current market, all quotes, and the data source as JSON."""
    feed = CachedDexMarketFeed(cache_file, budget=budget)
    if advance and feed.markets:
        # Rotate inside the loaded list; no network call is needed.
        feed.index = (feed.index + 1) % len(feed.markets)
        market = dict(feed.markets[feed.index])
        feed.save_cache()
    else:
        market = feed.next_market()
        if advance and feed.markets:
            feed.index = (feed.index + 1) % len(feed.markets)
            market = dict(feed.markets[feed.index])
            feed.save_cache()

    quotes = [dict(item) for item in feed.markets]
    if not quotes:
        quotes = [dict(market)]
    data_source = str(market.get("data_source") or "synthetic")
    return {
        "market": market,
        "quotes": quotes,
        "data_source": data_source,
        "fallback_reason": "" if data_source == "dexscreener" else "DexScreener unavailable",
    }


# ── Paper book persistence ─────────────────────────────────────────────────
def _fresh_book() -> paper_book.PaperBook:
    book = paper_book.PaperBook(paper_book.BookConfig.from_env())
    book.cash = PAPER_CAPITAL
    book.start_cash = PAPER_CAPITAL
    book.peak_equity = PAPER_CAPITAL
    return book


def _empty_counters() -> dict[str, Any]:
    return {
        "tick": 0,
        "opened_count": 0,
        "paused_ticks": 0,
        "tick_history": [],
        "stand_downs": 0,
        "trades": [],
        "alerts": [],
        "risk": _empty_risk_counters(),
    }


def _empty_risk_counters() -> dict[str, Any]:
    return {
        "checks": 0,
        "passed": 0,
        "vetoed": 0,
        "counts": dict.fromkeys(RISK_REASONS, 0),
        "recent": [],
        "last_reason": "",
    }


def _risk_counters(raw: Any) -> dict[str, Any]:
    """Fill a persisted risk counter block, tolerating older/malformed books."""
    risk = _empty_risk_counters()
    if not isinstance(raw, dict):
        return risk
    for key in ("checks", "passed", "vetoed"):
        try:
            risk[key] = int(raw.get(key) or 0)
        except (TypeError, ValueError):
            risk[key] = 0
    counts = raw.get("counts") if isinstance(raw.get("counts"), dict) else {}
    for reason in RISK_REASONS:
        try:
            risk["counts"][reason] = int(counts.get(reason) or 0)
        except (TypeError, ValueError):
            risk["counts"][reason] = 0
    recent = raw.get("recent")
    if isinstance(recent, list):
        risk["recent"] = [item for item in recent if isinstance(item, dict)]
    risk["last_reason"] = str(raw.get("last_reason") or "")
    return risk


def _record_risk_veto(
    counters: dict[str, Any],
    trade: dict[str, Any],
    tick: int,
    market: dict[str, Any],
    buy_votes: int,
    time_str: str,
    alerts: list[str],
    recent_n: int,
) -> None:
    """Book a veto, append its alert, and keep the recent list bounded."""
    risk = counters.setdefault("risk", _empty_risk_counters())
    risk["checks"] = int(risk.get("checks") or 0) + 1
    risk["vetoed"] = int(risk.get("vetoed") or 0) + 1
    code = str(trade.get("risk_code") or "lookup_failed")
    counts = risk.setdefault("counts", {})
    counts[code] = int(counts.get(code) or 0) + 1
    reason = str(trade.get("reason") or "")
    risk["last_reason"] = reason
    recent = list(risk.get("recent") or [])
    recent.append(
        {
            "tick": tick,
            "time": time_str,
            "symbol": market.get("symbol"),
            "token": market.get("token_address"),
            "reason": reason,
            "detail": trade.get("risk_detail") or {},
            "source": trade.get("risk_source") or "",
            "buy_votes": buy_votes,
        }
    )
    risk["recent"] = recent[-recent_n:] if recent_n > 0 else recent
    alert = f"tick {tick}: risk veto {market.get('symbol')} ({reason})"
    print(alert, file=sys.stderr)
    alerts.append(alert)


def _record_risk_pass(counters: dict[str, Any]) -> None:
    """Book a risk check that allowed the paper buy."""
    risk = counters.setdefault("risk", _empty_risk_counters())
    risk["checks"] = int(risk.get("checks") or 0) + 1
    risk["passed"] = int(risk.get("passed") or 0) + 1
    risk["last_reason"] = ""


def _book_payload(book: paper_book.PaperBook) -> dict[str, Any]:
    return {
        "cash": book.cash,
        "start_cash": book.start_cash,
        "positions": {
            position_id: asdict(position) for position_id, position in book.positions.items()
        },
        "closed": book.closed,
        "equity_series": book.equity_series,
        "cooldown_until": dict(book.cooldown_until),
        "realized_pnl": book.realized_pnl,
        "fees_paid": book.fees_paid,
        "next_id": book.next_id,
        "peak_equity": book.peak_equity,
        "max_drawdown": book.max_drawdown,
    }


def _book_from_payload(payload: dict[str, Any]) -> paper_book.PaperBook:
    book = paper_book.PaperBook()
    config = payload.get("cfg")
    if isinstance(config, dict):
        allowed = {field.name for field in fields(paper_book.BookConfig)}
        book.cfg = paper_book.BookConfig(**{k: v for k, v in config.items() if k in allowed})
    book.cash = float(payload.get("cash", book.cash))
    book.start_cash = float(payload.get("start_cash", book.start_cash))
    book.realized_pnl = float(payload.get("realized_pnl", 0.0))
    book.fees_paid = float(payload.get("fees_paid", 0.0))
    book.next_id = int(payload.get("next_id", 1))
    book.peak_equity = float(payload.get("peak_equity", book.cash))
    book.max_drawdown = float(payload.get("max_drawdown", 0.0))
    book.closed = list(payload.get("closed") or [])
    book.equity_series = list(payload.get("equity_series") or [])
    book.cooldown_until = {
        str(token): int(tick) for token, tick in (payload.get("cooldown_until") or {}).items()
    }
    position_fields = {field.name for field in fields(paper_book.OpenPosition)}
    for position_id, position in (payload.get("positions") or {}).items():
        if not isinstance(position, dict):
            continue
        clean = {k: v for k, v in position.items() if k in position_fields}
        book.positions[str(position_id)] = paper_book.OpenPosition(**clean)
    return book


def _read_json(path: Path) -> dict[str, Any]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return payload if isinstance(payload, dict) else {}


def _atomic_write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    os.replace(tmp, path)


# ── Tick helpers ───────────────────────────────────────────────────────────
def _normalise_vote(value: Any) -> str:
    vote = str(value or "pass").strip().lower()
    if vote in {"long", "buy", "b"}:
        return "buy"
    if vote in {"short", "sell", "s"}:
        return "sell"
    return "pass"


def _score(vote: str) -> float:
    return 1.0 if vote == "buy" else -1.0 if vote == "sell" else 0.0


def _round(value: Any, digits: int = 4) -> float | int | None:
    if value is None:
        return None
    try:
        return round(float(value), digits)
    except (TypeError, ValueError):
        return value


def _quotes_map(quotes: Any, market: dict[str, Any]) -> dict[str, dict]:
    mapped: dict[str, dict] = {}
    if isinstance(quotes, list):
        for quote in quotes:
            if not isinstance(quote, dict):
                continue
            token = quote.get("token_address")
            if token:
                mapped[str(token)] = quote
    token = market.get("token_address")
    if token:
        mapped.setdefault(str(token), market)
    return mapped


def _positive_float(value: Any) -> float | None:
    try:
        price = float(value)
    except (TypeError, ValueError):
        return None
    return price if price > 0 else None


def _tick_prices(quotes: Any, market: dict[str, Any]) -> dict[str, float]:
    """Every price this tick observed, keyed by token, for the churn history."""
    prices: dict[str, float] = {}
    if isinstance(quotes, list):
        for quote in quotes:
            if not isinstance(quote, dict):
                continue
            token = quote.get("token_address")
            price = _positive_float(quote.get("price"))
            if token and price is not None:
                prices[str(token)] = price
    token = market.get("token_address")
    price = _positive_float(market.get("price"))
    if token and price is not None:
        prices[str(token)] = price
    return prices


def _round_trip_cost_fn(book: paper_book.PaperBook):
    """Round-trip cost fraction for a size and liquidity, from the book config."""

    def cost_fn(size: float, liquidity_usd: float) -> float:
        return churn_guard.round_trip_cost(
            book.cfg.fee_rate,
            book.slippage(size, liquidity_usd),
            book.cfg.flat_fee_usd,
            size,
        )

    return cost_fn


def _execute_open(
    book: paper_book.PaperBook,
    market: dict[str, Any],
    votes: dict[str, str],
    tick: int,
    time_str: str,
    real_data: bool,
    opened: dict[str, Any],
    guard: churn_guard.ChurnGuard | None = None,
    now_ts: float = 0.0,
    veto: risk_veto.RiskVeto | None = None,
    checker=None,
):
    """Open one paper position when the gate, data, and guards allow it."""

    def execute(
        pair: dict[str, Any],
        direction: str,
        gate: dict[str, Any],
    ) -> dict[str, Any]:
        if not gate.get("qualified"):
            return {"executed": False, "reason": "consensus gate not met"}
        if not real_data:
            return {"executed": False, "reason": "trading paused: synthetic data, no real price"}
        token = str(market.get("token_address") or market.get("symbol") or "")
        symbol = str(market.get("symbol") or token)
        block = book.entry_block_reason(token, tick, real_data)
        if block:
            # The book's tick cooldown is short; when the wall-clock churn
            # cooldown is the thing blocking this token, report that instead.
            if guard is not None and block.startswith("cooldown:"):
                churn_block = guard.cooldown_reason(token, symbol, now_ts)
                if churn_block is not None:
                    return {
                        "executed": False,
                        "reason": churn_block,
                        "churn_rule": "cooldown",
                    }
            return {"executed": False, "reason": block}
        if guard is not None:
            size = book.equity * book.cfg.position_pct
            decision = guard.evaluate(
                market,
                token,
                liquidity_usd=float(market.get("dex_liquidity_usd") or 0.0),
                size=size,
                now=now_ts,
            )
            if not decision.allowed:
                return {
                    "executed": False,
                    "reason": decision.reason,
                    "churn_rule": decision.rule,
                }
        # Fail-closed risk veto: after the book and churn guards pass, before
        # the paper position is opened. Any exception is a lookup_failed block.
        veto_passed = False
        if veto is not None and veto.config.enabled:
            pair_address = str(market.get("pair_address") or "")
            try:
                decision = checker(token, pair_address, now_ts)
            except Exception as exc:
                decision = {
                    "allowed": False,
                    "reason": f"risk veto: lookup_failed: {exc}",
                    "code": "lookup_failed",
                    "source": "internal",
                    "detail": {},
                }
            if not decision.get("allowed"):
                return {
                    "executed": False,
                    "reason": str(decision.get("reason") or "risk veto: lookup_failed"),
                    "risk_veto": True,
                    "risk_code": str(decision.get("code") or "lookup_failed"),
                    "risk_source": str(decision.get("source") or ""),
                    "risk_detail": decision.get("detail") or {},
                }
            veto_passed = True
        position = book.open(
            token=token,
            symbol=str(market.get("symbol") or token),
            price=float(market.get("price") or 0.0),
            liquidity_usd=float(market.get("dex_liquidity_usd") or 0.0),
            tick=tick,
            time_str=time_str,
            voters=[bot for bot in BOT_NAMES if votes.get(bot) == "buy"],
            data_source=str(market.get("data_source") or "dexscreener"),
        )
        if position is None:
            return {
                "executed": False,
                "reason": "entry price missing",
                "risk_checked": veto_passed,
            }
        opened["position"] = position
        return {
            "executed": True,
            "symbol": position.symbol,
            "side": "LONG",
            "size": round(position.size_usd, 4),
            "price": position.entry_price,
            "position_id": position.id,
            "risk_checked": veto_passed,
        }

    return execute


def run_tick(
    payload: dict[str, Any],
    state_file: str | os.PathLike[str] = DEFAULT_STATE_FILE,
    book_file: str | os.PathLike[str] = DEFAULT_BOOK_FILE,
    reset: bool = False,
    *,
    risk_check=None,
    risk_cache_file: str | os.PathLike[str] | None = None,
) -> dict[str, Any]:
    """Run one paper tick and persist the book plus dashboard state."""
    now = datetime.now()
    now_str = now.strftime("%H:%M:%S")
    stamp = now.strftime("%Y-%m-%dT%H:%M:%S-08:00")

    if reset:
        book = _fresh_book()
        counters = _empty_counters()
    else:
        stored = _read_json(Path(book_file))
        book_payload = stored.get("book")
        if isinstance(book_payload, dict):
            book = _book_from_payload(book_payload)
            counters = dict(stored.get("counters") or {})
        else:
            book = _fresh_book()
            counters = dict(stored.get("counters") or {})
        counters.setdefault("tick", 0)
        counters.setdefault("opened_count", 0)
        counters.setdefault("paused_ticks", 0)
        counters.setdefault("stand_downs", 0)
        counters.setdefault("tick_history", [])
        counters.setdefault("trades", [])
        counters.setdefault("alerts", [])
        counters.setdefault("churn", {})
        counters["risk"] = _risk_counters(counters.get("risk"))

    tick = int(counters.get("tick", 0)) + 1

    market = payload.get("market")
    if not isinstance(market, dict) or not market:
        cache = payload.get("cache_file") or DEFAULT_CACHE_FILE
        market = fetch_market(cache, False)["market"]
    quotes = payload.get("quotes")
    engine_meta = payload.get("engine_meta") if isinstance(payload.get("engine_meta"), dict) else {}
    interval = float(payload.get("interval") or 5.0)
    real_data = str(market.get("data_source")) == "dexscreener"

    guard = churn_guard.ChurnGuard(
        config=churn_guard.ChurnConfig.from_env(),
        state=counters.get("churn") or {},
        cost_fn=_round_trip_cost_fn(book),
    )
    now_ts = now.timestamp()
    # Record every price observed this tick so the entry gate can use the
    # token's own recent range and restarts keep the history.
    guard.record_prices(_tick_prices(quotes, market), now_ts)

    # Mark to the latest observed prices, then let the book exit on stops,
    # take profits, trailing stops, or the max-hold cap.
    book.mark(_quotes_map(quotes, market), tick)
    # Snapshot liquidity before closing so the flat-MAX_HOLD cost check can
    # use each position's own liquidity; check_exits pops the positions.
    exit_liquidity = {pos.token: pos.liquidity_usd for pos in book.positions.values()}
    closed = book.check_exits(tick, now_str)
    for trade in closed:
        guard.record_exit(
            trade,
            now_ts,
            liquidity_usd=exit_liquidity.get(str(trade.get("token") or "")),
        )

    raw_votes = payload.get("votes") if isinstance(payload.get("votes"), dict) else {}
    votes = {bot: _normalise_vote(raw_votes.get(bot)) for bot in BOT_NAMES}
    signals = {
        bot: Signal(name=bot, kind=votes[bot], score=_score(votes[bot])) for bot in BOT_NAMES
    }

    desk = PaperDesk(
        name="OpenBot",
        capital=book.equity,
        consensus_min=CONSENSUS_MIN,
        verbose=False,
    )
    desk.open_positions = dict(book.positions)
    veto = risk_veto.RiskVeto(
        config=risk_veto.RiskConfig.from_env(),
        cache_file=risk_cache_file or (REPO_ROOT / "run-logs" / "risk_cache.json"),
    )
    checker = risk_check or veto.check
    opened: dict[str, Any] = {}
    result = desk.run_tick(
        market,
        vote_fn=lambda _pair, _signals=signals: _signals,
        execute_fn=_execute_open(
            book,
            market,
            votes,
            tick,
            now_str,
            real_data,
            opened,
            guard=guard,
            now_ts=now_ts,
            veto=veto,
            checker=checker,
        ),
    )

    position = opened.get("position")
    if position is not None:
        guard.record_entry(str(position.token), now_ts)
    skip_reason = ""
    trade_result = result.get("trade") or {}
    churn_rule = trade_result.get("churn_rule") if result.get("executed") else None
    category = churn_rule if churn_rule in ("hourly_cap", "cooldown", "entry_gate") else None
    if category:
        skip_reason = str(trade_result.get("reason") or "")
    buys = sum(1 for vote in votes.values() if vote == "buy")
    sells = sum(1 for vote in votes.values() if vote == "sell")
    passes = sum(1 for vote in votes.values() if vote == "pass")

    if category:
        # A churn skip wins over closes in the same tick so last_decision
        # always explains why no new position was opened.
        last_decision = "Skipped: " + skip_reason
    elif not real_data:
        last_decision = "Trading paused: synthetic data, no real price"
    elif closed:
        last_decision = "Closed " + ", ".join(
            f"{trade['symbol']} ({trade['exit_reason'].lower().replace('_', ' ')})"
            for trade in closed
        )
    elif position is not None:
        last_decision = f"Opened {position.symbol} at {position.entry_price:.8g}"
    elif result is None:
        last_decision = "Engine error"
    elif result.get("executed") and not (result.get("trade") or {}).get("executed", True):
        last_decision = "Skipped: " + str((result.get("trade") or {}).get("reason"))
    elif result.get("executed"):
        last_decision = "Entry qualified"
    else:
        last_decision = "Skipped: " + str(result.get("stand_down_reason") or "no entry").replace(
            "A3b gate not met", "consensus or risk gate not met"
        )

    counters["tick"] = tick
    counters["opened_count"] = int(counters.get("opened_count", 0)) + (1 if position else 0)
    counters["paused_ticks"] = int(counters.get("paused_ticks", 0)) + (0 if real_data else 1)
    counters["stand_downs"] = int(counters.get("stand_downs", 0)) + (0 if position else 1)

    signal = compute_signal(market)
    history_entry = {
        "tick": tick,
        "symbol": market.get("symbol"),
        "trend": market.get("trend", "sideways"),
        "change24h": _round(market.get("change24h", 0)),
        "score": _round(market.get("score", 0)),
        "rug_risk": _round(market.get("rug_risk", 0)),
        "liquidity": _round(market.get("liquidity", 0)),
        "volume": _round(market.get("volume", 0)),
        "change5m": _round(market.get("change5m")),
        "change1h": _round(market.get("change1h")),
        "change6h": _round(market.get("change6h")),
        "buys_m5": _round(market.get("buys_m5")),
        "sells_m5": _round(market.get("sells_m5")),
        "buys_h1": _round(market.get("buys_h1")),
        "sells_h1": _round(market.get("sells_h1")),
        "pair_created_at": _round(market.get("pair_created_at")),
        "token": market.get("token_address"),
        "price": _round(market.get("price"), 10),
        "dex_liquidity_usd": _round(market.get("dex_liquidity_usd")),
        "dex_volume_usd": _round(market.get("dex_volume_usd")),
        "signal": round(float(signal["signal"]), 4),
        "votes": {"buy": buys, "sell": sells, "pass": passes, "hold": 0, "stand_down": 0},
        "agent_votes": dict(votes),
    }
    history = list(counters.get("tick_history") or [])
    history.append(history_entry)
    counters["tick_history"] = history[-history_limit():]

    new_trades = list(closed)
    counters["trades"] = (list(counters.get("trades") or []) + new_trades)[-COUNTER_TRADE_LIMIT:]

    alerts = [str(alert) for alert in (counters.get("alerts") or [])]
    alert_mark = len(alerts)
    for trade in closed:
        alerts.append(
            f"tick {tick}: closed {trade['symbol']} ({trade['exit_reason'].lower()}) "
            f"pnl {trade['pnl_usd']:+.4f}"
        )
    if position is not None:
        alerts.append(
            f"tick {tick}: opened {position.symbol} at {position.entry_price:.8g} "
            f"size {position.size_usd:.4f}"
        )
    if category:
        guard.skip_counts[category] += 1
        guard.last_skip_reason = skip_reason
        alert = f"tick {tick}: skipped {market.get('symbol')} ({skip_reason})"
        print(alert, file=sys.stderr)
        alerts.append(alert)
        guard.skips.append(
            {
                "tick": tick,
                "symbol": market.get("symbol"),
                "reason": skip_reason,
                "category": category,
                "time": now_ts,
            }
        )
    if trade_result.get("risk_veto"):
        _record_risk_veto(
            counters,
            trade_result,
            tick,
            market,
            buys,
            now_str,
            alerts,
            veto.config.recent_n,
        )
    elif trade_result.get("risk_checked"):
        _record_risk_pass(counters)
    counters["alerts"] = alerts[-ALERT_LIMIT:]
    counters["churn"] = guard.state_dict()

    # Mirror new alerts into the legacy in-memory desk (paper-only, no orders).
    for alert in counters["alerts"][alert_mark:]:
        TRADE_DESK.set_alert(alert)

    book.record_equity(tick, now_str)
    desk.equity = book.equity
    desk.open_positions = dict(book.positions)
    stats = book.stats()

    _atomic_write_json(
        Path(book_file), {"version": 1, "counters": counters, "book": _book_payload(book)}
    )

    state = {
        "paper_only": True,
        "engine": "openbot",
        "openbot_version": str(engine_meta.get("openbot_version") or ENGINE_VERSION),
        "openbot_pid": engine_meta.get("openbot_pid"),
        "openbot_url": str(engine_meta.get("openbot_url") or ""),
        "grok_router_enabled": bool(engine_meta.get("grok_router_enabled", False)),
        "grok_router_url": str(engine_meta.get("grok_router_url") or ""),
        "capital": round(book.equity, 4),
        "starting_capital": PAPER_CAPITAL,
        "net_pnl": round(book.equity - PAPER_CAPITAL, 4),
        "net_pnl_pct": round((book.equity - PAPER_CAPITAL) / PAPER_CAPITAL * 100.0, 4),
        "equity": round(book.equity, 4),
        "cash": round(book.cash, 4),
        "realized_pnl": round(book.realized_pnl, 4),
        "unrealized_pnl": round(book.unrealized_pnl, 4),
        "fees_paid": round(book.fees_paid, 4),
        "open_positions": book.open_positions_view(),
        "closed_trades": list(book.closed[-50:]),
        "equity_series": list(book.equity_series[-STATE_SERIES_LIMIT:]),
        "win_rate": stats["win_rate"],
        "expectancy": stats["expectancy"],
        "avg_win": stats["avg_win"],
        "avg_loss": stats["avg_loss"],
        "max_drawdown": stats["max_drawdown_pct"],
        "wins": stats["wins"],
        "losses": stats["losses"],
        "opened_count": counters["opened_count"],
        "closed_count": stats["closed_count"],
        "trading_paused": not real_data,
        "paused_ticks": counters["paused_ticks"],
        "consensus_min": CONSENSUS_MIN,
        "accounting": "mark-to-market on observed prices, costs included",
        "cost_config": {
            "fee_bps_each_way": book.cfg.fee_bps,
            "flat_fee_usd": book.cfg.flat_fee_usd,
            "slippage_base": book.cfg.slippage_base,
            "slippage_impact": book.cfg.slippage_impact,
            "position_pct": book.cfg.position_pct,
            "stop_pct": book.cfg.stop_pct,
            "take_profit_pct": book.cfg.take_profit_pct,
            "trailing_pct": book.cfg.trailing_pct,
            "max_hold_ticks": book.cfg.max_hold_ticks,
        },
        "asset": market.get("symbol"),
        "price": market.get("price"),
        "data_source": market.get("data_source", "synthetic"),
        "data_fallback_reason": market.get("data_fallback_reason", ""),
        "trade_count": len(book.closed),
        "trades": list(reversed(book.closed[-STATE_TRADE_LIMIT:])),
        "stand_downs": counters["stand_downs"],
        "last_decision": last_decision,
        "skip_counts": dict(guard.skip_counts),
        "last_skip_reason": guard.last_skip_reason,
        "churn_guard": guard.config.as_dict(),
        "risk_veto": {
            "enabled": bool(veto.config.enabled),
            "thresholds": {
                "max_top_holder_pct": veto.config.max_top_holder_pct,
                "max_top10_pct": veto.config.max_top10_pct,
            },
            "checks": int((counters.get("risk") or {}).get("checks") or 0),
            "passed": int((counters.get("risk") or {}).get("passed") or 0),
            "vetoed": int((counters.get("risk") or {}).get("vetoed") or 0),
            "counts": dict((counters.get("risk") or {}).get("counts") or {}),
            "recent": list((counters.get("risk") or {}).get("recent") or []),
            "last_reason": str((counters.get("risk") or {}).get("last_reason") or ""),
        },
        "interval": interval,
        "ticks": tick,
        "tick_history": counters["tick_history"][-10:],
        "positions": len(book.positions),
        "total_votes": len(BOT_NAMES),
        "updated_at": stamp,
        "last_update": now_str,
        "session_running": True,
        "session_status": "PAPER-ONLY",
        "alerts": counters["alerts"][-5:],
        "votes": {bot: votes[bot] for bot in BOT_NAMES},
        "bots": [
            {
                "bot": bot,
                "side": votes[bot],
                "score": market.get("score"),
                "liquidity": market.get("liquidity"),
                "rug_risk": market.get("rug_risk"),
                "change24h": market.get("change24h"),
            }
            for bot in BOT_NAMES
        ],
        "last_updated": stamp,
    }
    _atomic_write_json(Path(state_file), state)

    return {
        "tick": tick,
        "symbol": market.get("symbol"),
        "price": market.get("price"),
        "data_source": state["data_source"],
        "votes": {bot: votes[bot] for bot in BOT_NAMES},
        "buy_votes": buys,
        "sell_votes": sells,
        "pass_votes": passes,
        "consensus_min": CONSENSUS_MIN,
        "opened": position is not None,
        "closed": len(closed),
        "equity": round(book.equity, 4),
        "cash": round(book.cash, 4),
        "open_positions_count": len(book.positions),
        "last_decision": last_decision,
        "engine": "openbot",
    }


# ── CLI ────────────────────────────────────────────────────────────────────
def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="LYTA paper desk <- OpenBot 0.6.1 bridge (paper only)"
    )
    sub = parser.add_subparsers(dest="command", required=True)

    fetch = sub.add_parser("fetch-market", help="print the live market and quotes as JSON")
    fetch.add_argument("--cache-file", default=DEFAULT_CACHE_FILE)
    fetch.add_argument(
        "--advance",
        action="store_true",
        help="advance the market index to the next token before printing",
    )
    fetch.add_argument(
        "--budget",
        type=float,
        default=0.0,
        help="cap a full discovery/quotes cycle in seconds (0 disables the cap)",
    )

    tick = sub.add_parser("tick", help="run one paper tick from a JSON payload on stdin")
    tick.add_argument("--state-file", default=DEFAULT_STATE_FILE)
    tick.add_argument("--book-file", default=DEFAULT_BOOK_FILE)
    tick.add_argument("--reset", action="store_true", help="start a fresh book at PAPER_CAPITAL")
    return parser


def _read_stdin() -> dict[str, Any]:
    raw = sys.stdin.read()
    if not raw.strip():
        return {}
    try:
        payload = json.loads(raw)
    except ValueError:
        return {}
    return payload if isinstance(payload, dict) else {}


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "fetch-market":
        payload = fetch_market(args.cache_file, args.advance, args.budget)
        print(json.dumps(payload, separators=(",", ":")))
        return 0

    summary = run_tick(_read_stdin(), args.state_file, args.book_file, args.reset)
    print(json.dumps(summary, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
