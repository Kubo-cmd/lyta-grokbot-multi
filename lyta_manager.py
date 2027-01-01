#!/usr/bin/env python3
"""Paper-only performance manager for the 12 LYTA voting agents.

Ranks agents from closed trades in the OpenBot paper book. The manager is
read-only: it never deletes agents, never places trades, and writes no files.
Synthetic, missing-data, and open-position trades are excluded.
"""

from __future__ import annotations

import argparse
import json
import math
import os
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
PROFILE_CANDIDATES = (HERE / "agent_profiles.json", HERE / "lyta-grok-desk" / "agent_profiles.json")
DEFAULT_BOOK_REL = Path("run-logs") / "openbot_book_state.json"
DEFAULT_LOSS_AVERSION = 2.0
DEFAULT_MIN_TRADES = 10
DATA_SOURCE = "dexscreener"


@dataclass
class ScoringConfig:
    """Scoring weights and the ranking cutoff.

    loss_aversion weights losing PnL and must be greater than 1. min_trades is
    the number of qualifying closed trades required to rank an agent.
    """

    loss_aversion: float = DEFAULT_LOSS_AVERSION
    min_trades: int = DEFAULT_MIN_TRADES

    def __post_init__(self) -> None:
        self.loss_aversion = _finite_number(self.loss_aversion, "loss_aversion")
        if self.loss_aversion <= 1.0:
            raise ValueError("loss_aversion must be greater than 1")
        self.min_trades = _positive_int(self.min_trades, "min_trades")

    @classmethod
    def from_env(cls) -> ScoringConfig:
        """Build a config from optional LYTA_LOSS_AVERSION / LYTA_MIN_TRADES."""
        return cls(
            loss_aversion=_env_number("LYTA_LOSS_AVERSION", DEFAULT_LOSS_AVERSION, "loss_aversion"),
            min_trades=_env_int("LYTA_MIN_TRADES", DEFAULT_MIN_TRADES, "min_trades"),
        )


def _finite_number(raw: object, field: str) -> float:
    if raw is None or isinstance(raw, bool):
        raise ValueError(f"{field} must be a finite number")
    try:
        value = float(raw)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{field} must be a finite number") from exc
    if not math.isfinite(value):
        raise ValueError(f"{field} must be finite")
    return value


def _positive_int(raw: object, field: str) -> int:
    value = _finite_number(raw, field)
    if value != int(value):
        raise ValueError(f"{field} must be a whole number")
    result = int(value)
    if result < 1:
        raise ValueError(f"{field} must be at least 1")
    return result


def _env_number(name: str, default: float, field: str) -> float:
    raw = os.environ.get(name)
    if raw is None or not raw.strip():
        return default
    return _finite_number(raw.strip(), field)


def _env_int(name: str, default: int, field: str) -> int:
    raw = os.environ.get(name)
    if raw is None or not raw.strip():
        return default
    return _positive_int(raw.strip(), name)


def load_voters() -> list[dict]:
    """Return the 12 voting agents from the identity catalog."""
    for path in PROFILE_CANDIDATES:
        if path.is_file():
            return [p for p in json.loads(path.read_text(encoding="utf-8")) if p["bot"]]
    raise FileNotFoundError("agent_profiles.json not found")


def _aliases(voters: list[dict]) -> dict[str, str]:
    aliases: dict[str, str] = {}
    for p in voters:
        for key in ("id", "bot", "name", "old", "slug"):
            if p.get(key):
                aliases[p[key].casefold()] = p["id"]
    return aliases


@dataclass(frozen=True)
class ClosedTrade:
    """A qualifying closed paper trade and its entry voters."""

    trade_id: str
    pnl_usd: float
    voters: tuple[str, ...]


def load_closed_trades(payload: dict) -> list[ClosedTrade]:
    """Return dexscreener closed trades, ignoring synthetic/missing sources.

    The book stores entry voters for the executed side; a long entry carries
    the agents that voted buy. Exit votes are irrelevant because exits are
    automatic.
    """
    book = payload.get("book")
    if book is None:
        return []
    if not isinstance(book, dict):
        raise ValueError("book must be a JSON object")
    raw_closed = book.get("closed", [])
    if not isinstance(raw_closed, list):
        raise ValueError("book['closed'] must be a JSON array")
    trades: list[ClosedTrade] = []
    for index, item in enumerate(raw_closed):
        if not isinstance(item, dict):
            raise ValueError(f"book['closed'][{index}] must be a JSON object")
        if item.get("data_source") != DATA_SOURCE:
            continue
        trade_id = str(item.get("id") or f"closed-{index}")
        pnl = item.get("pnl_usd")
        if isinstance(pnl, bool) or pnl is None:
            raise ValueError(f"closed trade {trade_id!r} has no numeric pnl_usd")
        try:
            pnl_usd = float(pnl)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"closed trade {trade_id!r} has a non-numeric pnl_usd") from exc
        if not math.isfinite(pnl_usd):
            raise ValueError(f"closed trade {trade_id!r} has a non-finite pnl_usd")
        raw_voters = item.get("voters") or []
        if not isinstance(raw_voters, list):
            raise ValueError(f"closed trade {trade_id!r} has a non-list voters field")
        voters = tuple(dict.fromkeys(str(voter) for voter in raw_voters if voter))
        trades.append(ClosedTrade(trade_id, pnl_usd, voters))
    return trades


def book_stats(payload: dict) -> tuple[int, int]:
    """Return (qualifying closed trades, non-dexscreener closed trades)."""
    book = payload.get("book")
    if book is None:
        return 0, 0
    if not isinstance(book, dict):
        raise ValueError("book must be a JSON object")
    raw_closed = book.get("closed", [])
    if not isinstance(raw_closed, list):
        raise ValueError("book['closed'] must be a JSON array")
    qualifying = sum(
        1 for item in raw_closed if isinstance(item, dict) and item.get("data_source") == DATA_SOURCE
    )
    return qualifying, len(raw_closed) - qualifying


@dataclass(frozen=True)
class AgentScore:
    agent_id: str
    name: str
    score: float
    trades: int
    wins: int
    losses: int
    flats: int
    ranked: bool
    rank: int | None = None


def _score(values: list[float], cfg: ScoringConfig) -> tuple[float, int, int, int]:
    wins = sum(pnl for pnl in values if pnl > 0.0)
    losses = sum(pnl for pnl in values if pnl < 0.0)
    score = wins + cfg.loss_aversion * losses
    return (
        score,
        sum(1 for pnl in values if pnl > 0.0),
        sum(1 for pnl in values if pnl < 0.0),
        sum(1 for pnl in values if pnl == 0.0),
    )


def rank_agents(
    payload: dict, voters: list[dict], cfg: ScoringConfig
) -> tuple[list[AgentScore], list[AgentScore]]:
    """Rank qualifying agents and list the rest, deterministically."""
    aliases = _aliases(voters)
    pnls: dict[str, list[float]] = {p["id"]: [] for p in voters}
    for trade in load_closed_trades(payload):
        for bot in trade.voters:
            agent_id = aliases.get(bot.casefold())
            if agent_id is not None:
                pnls[agent_id].append(trade.pnl_usd)

    scores: list[AgentScore] = []
    for profile in voters:
        values = pnls[profile["id"]]
        score, wins, losses, flats = _score(values, cfg)
        scores.append(
            AgentScore(
                agent_id=profile["id"],
                name=profile["name"],
                score=score,
                trades=len(values),
                wins=wins,
                losses=losses,
                flats=flats,
                ranked=len(values) >= cfg.min_trades,
            )
        )

    ranked_agents = sorted((s for s in scores if s.ranked), key=lambda s: (-s.score, s.agent_id))
    ranked = [replace(s, rank=index) for index, s in enumerate(ranked_agents, start=1)]
    unranked = sorted((s for s in scores if not s.ranked), key=lambda s: (-s.trades, s.agent_id))
    return ranked, unranked


def _entry(agent: AgentScore, rank: int | None) -> dict[str, Any]:
    return {
        "rank": rank,
        "agent_id": agent.agent_id,
        "name": agent.name,
        "score": agent.score,
        "trades": agent.trades,
        "wins": agent.wins,
        "losses": agent.losses,
        "flats": agent.flats,
        "ranked": rank is not None,
    }


def to_json_payload(
    book_path: Path,
    cfg: ScoringConfig,
    ranked: list[AgentScore],
    unranked: list[AgentScore],
    qualifying: int,
    excluded: int,
) -> dict[str, Any]:
    return {
        "book": str(book_path),
        "loss_aversion": cfg.loss_aversion,
        "min_trades": cfg.min_trades,
        "qualifying_closed_trades": qualifying,
        "excluded_non_dexscreener_trades": excluded,
        "ranked": [_entry(agent, agent.rank) for agent in ranked],
        "unranked": [_entry(agent, None) for agent in unranked],
    }


def render_report(
    book_path: Path,
    cfg: ScoringConfig,
    ranked: list[AgentScore],
    unranked: list[AgentScore],
    qualifying: int,
    excluded: int,
) -> str:
    lines = [
        f"[MANAGER] Paper performance ranking | {len(ranked) + len(unranked)} voting agents "
        f"| source: {book_path}",
        f"[MANAGER] Closed dexscreener trades: {qualifying} "
        f"| non-dexscreener closed trades ignored: {excluded}",
        f"[MANAGER] score = sum(win PnL) + {cfg.loss_aversion} * sum(loss PnL) "
        f"| loss_aversion={cfg.loss_aversion} | min_trades={cfg.min_trades}",
        "[MANAGER] Read-only: no trades, no deletions, no files written.",
        "",
    ]
    if ranked:
        lines.append(f"Ranked (at least {cfg.min_trades} qualifying closed trades)")
        for agent in ranked:
            lines.append(
                f"{agent.rank}. {agent.name} ({agent.agent_id}): "
                f"score {agent.score:.4f} | {agent.trades} closed trade(s) "
                f"({agent.wins} win / {agent.losses} loss / {agent.flats} flat)"
            )
    else:
        lines.append(f"Ranked (at least {cfg.min_trades} qualifying closed trades)")
        lines.append("(none)")
    lines.append("")
    lines.append(f"Unranked (fewer than {cfg.min_trades} qualifying closed trades)")
    if unranked:
        for agent in unranked:
            lines.append(
                f"unranked ({agent.trades}/{cfg.min_trades}) "
                f"{agent.name} ({agent.agent_id})"
            )
    else:
        lines.append("(none)")
    return "\n".join(lines)


def read_book(path: Path) -> dict:
    """Read a book payload; a missing book is an empty book."""
    if not path.exists():
        return {}
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"{path}: invalid JSON: {exc}") from exc
    except OSError as exc:
        raise ValueError(f"{path}: cannot read book: {exc}") from exc
    if not isinstance(payload, dict):
        raise ValueError(f"{path}: top-level JSON value must be an object")
    return payload


def default_book_path() -> Path:
    root = os.environ.get("LYTA_REPO_ROOT")
    base = Path(root) if root else HERE
    return base / DEFAULT_BOOK_REL


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Rank LYTA paper agents from closed paper-book trades."
    )
    parser.add_argument(
        "--book",
        type=Path,
        default=None,
        help=(
            "OpenBot paper book JSON (default: $LYTA_REPO_ROOT/run-logs/"
            "openbot_book_state.json when set, else lyta_manager.py's repo)"
        ),
    )
    parser.add_argument("--json", action="store_true", help="print machine-readable JSON")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="accepted for compatibility; the manager never writes files",
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=None,
        help="accepted for old plugin compatibility; ignored (never scored)",
    )
    parser.add_argument(
        "--log",
        type=Path,
        default=None,
        help="accepted for old plugin compatibility; ignored (no log is written)",
    )
    args = parser.parse_args(argv)

    book_path = args.book if args.book is not None else default_book_path()
    try:
        cfg = ScoringConfig.from_env()
        payload = read_book(book_path)
        voters = load_voters()
        ranked, unranked = rank_agents(payload, voters, cfg)
        qualifying, excluded = book_stats(payload)
        if args.json:
            print(
                json.dumps(
                    to_json_payload(
                        book_path, cfg, ranked, unranked, qualifying, excluded
                    ),
                    indent=2,
                )
            )
        else:
            print(
                render_report(book_path, cfg, ranked, unranked, qualifying, excluded)
            )
            if args.dry_run:
                print("[MANAGER] Dry run: no files written.")
    except (OSError, ValueError) as exc:
        parser.exit(1, f"[MANAGER] Review failed: {exc}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())