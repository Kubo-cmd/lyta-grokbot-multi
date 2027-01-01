import json

import pytest

import web_dashboard


@pytest.fixture
def desk(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    server = web_dashboard.TradingDeskServer(port=0, attach=True, open_browser=False)
    server._agents = web_dashboard.AgentDirectory(root=tmp_path)
    return server


def publish(desk, **updates):
    state = {
        "capital": 100.0,
        "starting_capital": 100.0,
        "ticks": 1,
        "trade_count": 0,
        "trades": [],
        "paper_only": True,
    }
    state.update(updates)
    desk.state_file.write_text(json.dumps(state))
    return desk.get_dashboard_state()


def trade(tick, pnl):
    return {
        "symbol": "pump",
        "tick": tick,
        "time": f"02:00:{tick:02d}",
        "side": "LONG",
        "price": 1.0,
        "pnl_usd": pnl,
    }


def test_legacy_history_accumulates_trades_and_metrics(desk):
    trades = [trade(i, 2.0 if i != 3 else -3.0) for i in range(1, 6)]
    capital = 100.0
    for i, item in enumerate(trades, 1):
        capital += item["pnl_usd"]
        result = publish(
            desk, ticks=i, capital=capital, trade_count=i,
            trades=trades[max(0, i - 2):i],
        )
    view = result["dashboard_view"]
    assert len(view["trade_history"]) == 5
    assert view["dashboard_metrics"]["win_rate"] == pytest.approx(80.0)
    assert view["dashboard_metrics"]["expectancy"] == pytest.approx(1.0)
    assert view["dashboard_metrics"]["max_drawdown"] == pytest.approx(3 / 104 * 100)
    assert json.loads(desk.state_file.read_text())["trades"] == trades[-2:]

    reset = publish(desk, ticks=0)["dashboard_view"]
    assert reset["dashboard_metrics"] == {}
    assert reset["equity_history"] == [{"tick": 0, "capital": 100.0}]


def test_mark_to_market_state_uses_equity_series_and_closed_trades(desk):
    closed = [
        {
            "symbol": "PUMP",
            "token": "long-token-mint-address",
            "exit_tick": i,
            "entry_price": 1.0,
            "exit_price": 1.1,
            "price": 1.1,
            "size": 10,
            "pnl_usd": 1.0,
            "exit_reason": "TAKE_PROFIT",
        }
        for i in range(1, 6)
    ]
    result = publish(
        desk,
        ticks=6,
        capital=105.0,
        equity=103.5,
        cash=93.5,
        realized_pnl=5.0,
        unrealized_pnl=-1.5,
        open_positions=[{
            "id": "p1", "symbol": "BONK", "token": "mint",
            "entry_price": 2.0, "current_price": 1.7,
            "size": 10.0, "unrealized_pnl": -1.5,
        }],
        closed_trades=closed,
        closed_count=5,
        trade_count=5,
        trades=list(reversed(closed)),
        equity_series=[
            {"tick": 1, "equity": 101.0},
            {"tick": 5, "equity": 105.0},
            {"tick": 6, "equity": 103.5},
        ],
        win_rate=100.0,
        expectancy=1.0,
        max_drawdown=1.43,
        per_agent_votes={"SCOUT": "buy", "FILTER": "sell"},
    )
    view = result["dashboard_view"]
    assert view["capital"] == 103.5
    assert view["net_pnl"] == 3.5
    assert view["dashboard_cash"] == 93.5
    assert view["dashboard_positions"][0]["symbol"] == "BONK"
    assert view["dashboard_positions"][0]["unrealized_pnl"] == -1.5
    assert [p["capital"] for p in view["equity_history"]] == [100.0, 101.0, 105.0, 103.5]
    assert view["trades"][0]["price"] == 1.0
    assert view["trades"][0]["exit_reason"] == "Take profit"
    assert view["dashboard_metrics"]["win_rate"] == 100.0
    assert view["dashboard_metrics"]["max_drawdown"] == pytest.approx(1.43)
    assert [a["vote"] for a in result["dashboard_agents"]] == ["buy", "sell"]
    assert result["capital"] == 105.0


def test_partial_market_state_is_supported(desk):
    result = publish(desk, equity=99.0, open_positions=[{"symbol": "X"}])
    view = result["dashboard_view"]
    assert view["capital"] == 99.0
    assert view["dashboard_positions"][0]["unrealized_pnl"] is None
    assert "win_rate" not in view["dashboard_metrics"]
    result = publish(desk, ticks=2, open_positions=[], closed_trades=[])
    assert result["dashboard_view"]["show_positions"] is True
    assert result["dashboard_view"]["dashboard_positions"] == []


def test_agent_profiles_supply_names_and_only_existing_local_avatars(desk, tmp_path):
    profiles = tmp_path / "lyta-grok-desk" / "agent_profiles.json"
    profiles.parent.mkdir()
    profiles.write_text(json.dumps([
        {"id": "lyta-grok-desk-scout", "bot": "SCOUT", "name": "Swing Scout",
         "avatar": "assets/agents/swing-scout.png"},
        {"id": "lyta-grok-desk-filter", "bot": "FILTER", "name": "Filter",
         "avatar": "../outside.png"},
    ]))
    votes = {"SCOUT": "buy", "FILTER": "pass"}
    agents = publish(desk, votes=votes)["dashboard_agents"]
    assert agents[0]["name"] == "Swing Scout"
    assert agents[0]["avatar"] == ""

    image = tmp_path / "assets" / "agents" / "swing-scout.png"
    image.parent.mkdir(parents=True)
    image.write_bytes(b"png")
    agents = publish(desk, votes=votes)["dashboard_agents"]
    assert agents[0]["avatar"].startswith("/avatars/SCOUT?")
    assert agents[1]["avatar"] == ""
    assert desk.get_avatar("SCOUT") == b"png"
    assert desk.get_avatar("../outside.png") is None


def test_initial_metrics_are_hidden_and_disclosures_remain(desk):
    view = publish(desk, ticks=1, capital=101, trade_count=1, trades=[trade(1, 1)])["dashboard_view"]
    assert "win_rate" not in view["dashboard_metrics"]
    assert "expectancy" not in view["dashboard_metrics"]
    html = desk.render_dashboard()
    assert "SYNTHETIC MARKET DATA" in html
    assert "trades and PnL are simulated with model returns." in html
    assert 'id="equity-chart"' in html
    assert "<script src=" not in html
