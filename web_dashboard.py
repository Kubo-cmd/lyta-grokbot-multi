#!/usr/bin/env python3
"""
LYTA Trading Desk Web Dashboard Server
=======================================
Serves the live trading_desk.html with auto-refresh.
Usage:
    python3 web_dashboard.py              # auto-detects paper_run.py
    python3 web_dashboard.py --port 8080
    python3 web_dashboard.py --paper-run path/to/paper_run.py

The user opens http://localhost:8080 in a browser and watches the
trading desk update in real-time as paper_run.py regenerates HTML.
"""
from __future__ import annotations

import argparse
import ast
import json
import math
import os
import re
import sys
import threading
import webbrowser
from datetime import datetime
from pathlib import Path


def find_paper_run() -> str | None:
    """Find paper_run.py in the repo."""
    for p in [Path.cwd(), Path(__file__).parent]:
        candidate = p / "paper_run.py"
        if candidate.exists():
            return str(candidate)
    # Search upward
    current = Path.cwd()
    for _ in range(5):
        if (current / "paper_run.py").exists():
            return str(current / "paper_run.py")
        current = current.parent
    return None


DASHBOARD_HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>LYTA Trading Desk</title>
<script>
// Phase 2 pump.fun config - paper-only mode
window.PHASE = "2";
window.TRADING_MODE = "pumpfun";
window.PAPER_ONLY = true;
window.LIVE_TRADES = false;
window.WALLET_IMPORT = false;
window.SIGNING = false;
window.TELEGRAM_ALERTS = false;
</script>
<style>
  :root {
    --bg: #0d1117; --card: #161b22; --border: #30363d;
    --fg: #e6edf3; --muted: #8b949e;
    --green: #22c55e; --red: #ef4444; --amber: #f59e0b;
    --mono: 'SF Mono', 'JetBrains Mono', 'Fira Code', Menlo, Consolas, monospace;
  }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  [hidden] { display: none !important; }
  html, body { width: 100%; height: 100%; overflow: hidden; scrollbar-width: none; }
  html::-webkit-scrollbar, body::-webkit-scrollbar { display: none; }
  body {
    background: var(--bg); color: var(--fg);
    font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif;
    -webkit-font-smoothing: antialiased;
  }
  .num, td.num, .mono { font-family: var(--mono); font-variant-numeric: tabular-nums; }
  #data-banner {
    position: sticky; top: 0; z-index: 10; width: 100%; height: 30px;
    display: flex; align-items: center; justify-content: center; gap: 8px;
    padding: 0 24px; font-size: 13px; line-height: 1; color: var(--fg);
    background: var(--card); border-bottom: 1px solid var(--border);
    white-space: nowrap; outline: 1px solid var(--border); outline-offset: -1px;
  }
  #data-banner.synthetic { outline-color: rgba(245,158,11,.65); }
  .page {
    height: calc(100vh - 30px); padding: 16px 24px 20px;
    display: grid; grid-template-columns: repeat(12, minmax(0, 1fr));
    grid-template-rows: 36px minmax(0, 1fr) auto;
    column-gap: 24px; row-gap: 16px;
  }
  header { grid-column: 1 / -1; display: flex; align-items: center; justify-content: space-between; }
  h1 { font-size: 28px; line-height: 36px; font-weight: 650; letter-spacing: -.5px; }
  .header-right { display: flex; align-items: center; gap: 18px; }
  #clock { color: var(--muted); font-size: 14px; }
  #session-status {
    display: inline-flex; align-items: center; gap: 8px; padding: 6px 12px;
    border: 1px solid var(--border); border-radius: 999px; background: var(--card);
    font-size: 12px; font-weight: 600; letter-spacing: .4px;
  }
  .live-dot { width: 7px; height: 7px; border-radius: 50%; background: var(--muted); }
  .active .live-dot { background: var(--fg); animation: pulse 2s ease-in-out infinite; }
  @keyframes pulse { 0%, 100% { opacity: 1; } 50% { opacity: .35; } }
  .left, .right { min-height: 0; min-width: 0; display: flex; flex-direction: column; gap: 16px; }
  .left { grid-column: 1 / span 8; }
  .right { grid-column: 9 / span 4; }
  .card {
    background: var(--card); border: 1px solid var(--border); border-radius: 10px;
    min-width: 0; min-height: 0;
  }
  .label {
    color: var(--muted); font-size: 11px; line-height: 14px; font-weight: 500;
    text-transform: uppercase; letter-spacing: .65px; white-space: nowrap;
  }
  .hero { padding: 18px 22px 16px; flex: 0 0 auto; }
  .pnl-row { display: flex; align-items: baseline; gap: 16px; margin-top: 3px; height: 76px; }
  #net-pnl { font-size: 68px; line-height: 76px; font-weight: 650; letter-spacing: -2.5px; }
  #net-pnl-pct { font-size: 26px; font-weight: 500; }
  .pos { color: var(--green); } .neg { color: var(--red); }
  .capital-row { display: flex; align-items: baseline; gap: 10px; margin-top: 2px; font-size: 20px; line-height: 26px; }
  #start-capital { color: var(--muted); font-size: 15px; }
  .stats {
    display: flex; align-items: flex-start; justify-content: space-between; gap: 10px;
    border-top: 1px solid var(--border); margin-top: 16px; padding-top: 13px; min-height: 58px;
  }
  .stat { flex: 1 1 auto; min-width: 0; }
  .stat-value {
    margin-top: 5px; font-size: 20px; line-height: 25px; font-weight: 500;
    color: var(--fg); white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
  }
  .stat-value.pos { color: var(--green); } .stat-value.neg { color: var(--red); }
  .chart-card { flex: 1; padding: 16px 18px 12px; display: flex; flex-direction: column; }
  .card-head { display: flex; align-items: center; justify-content: space-between; gap: 12px; min-height: 20px; }
  h2 { font-size: 14px; line-height: 20px; font-weight: 600; }
  .legend { display: flex; align-items: center; gap: 14px; color: var(--muted); font-size: 11px; }
  .legend span { display: inline-flex; align-items: center; gap: 5px; }
  .legend i { display: inline-block; width: 7px; height: 7px; border-radius: 50%; }
  #chart-wrap { flex: 1; min-height: 0; position: relative; margin-top: 8px; }
  #equity-chart { position: absolute; inset: 0; width: 100%; height: 100%; display: block; overflow: hidden; }
  #equity-chart text { fill: var(--muted); font-family: var(--mono); font-size: 11px; font-variant-numeric: tabular-nums; }
  .signal-card { padding: 16px 18px; flex: 0 0 auto; }
  .signal-top { display: flex; align-items: center; justify-content: space-between; gap: 12px; }
  #signal-asset { font-size: 16px; font-weight: 600; margin-top: 5px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; max-width: 240px; }
  #net-signal {
    min-width: 126px; padding: 8px 20px; border-radius: 999px; text-align: center;
    font-size: 24px; line-height: 30px; font-weight: 750; letter-spacing: .5px;
  }
  .pill-buy { background: var(--green); color: #0d1117; }
  .pill-sell { background: var(--red); color: #0d1117; }
  .pill-hold { background: var(--amber); color: #0d1117; }
  .pill-pass { background: #30363d; color: var(--fg); }
  .pill-stand_down { background: #21262d; color: var(--muted); }
  #votes-bar { display: flex; height: 10px; overflow: hidden; border-radius: 99px; background: var(--bg); margin-top: 15px; }
  .vote-segment { height: 100%; flex-basis: 0; transition: flex-grow 400ms ease; min-width: 0; }
  .bg-buy { background: var(--green); } .bg-sell { background: var(--red); }
  .bg-pass { background: #8b949e; } .bg-hold { background: var(--amber); }
  .bg-stand_down { background: #484f58; }
  #vote-counts { position: relative; display: flex; height: 39px; margin-top: 6px; }
  .vote-count { flex: 1 1 0%; text-align: center; min-width: 0; overflow: hidden; }
  .vote-count .num { display: block; font-size: 15px; line-height: 19px; font-weight: 600; }
  .vote-count .label { display: block; font-size: 11px; letter-spacing: .2px; margin-top: 2px; }
  #last-decision { border-top: 1px solid var(--border); padding-top: 11px; margin-top: 5px; color: var(--muted); font-size: 12px; line-height: 17px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .agents-card { flex: 1; padding: 14px 16px 16px; display: flex; flex-direction: column; }
  #agent-grid {
    flex: 1; min-height: 0; margin-top: 10px; display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    grid-template-rows: repeat(3, minmax(0, 1fr)); gap: 8px;
  }
  .agent {
    border: 1px solid var(--border); border-radius: 8px; min-width: 0; min-height: 0;
    display: flex; flex-direction: column; align-items: center; justify-content: center;
    gap: 5px; padding: 5px 4px; background: var(--bg);
  }
  .avatar {
    width: 48px; height: 48px; flex: 0 0 48px; border-radius: 50%;
    display: flex; align-items: center; justify-content: center; overflow: hidden;
    background: #21262d; border: 1px solid var(--border);
    color: var(--fg); font-size: 15px; font-weight: 600;
  }
  .avatar img { width: 100%; height: 100%; object-fit: cover; display: block; }
  .agent-name {
    width: 100%; height: 26px; text-align: center; font-size: 11px; line-height: 13px;
    font-weight: 500; white-space: normal; overflow: hidden; overflow-wrap: anywhere;
    display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical;
  }
  .agent-vote {
    display: inline-flex; align-items: center; justify-content: center;
    min-width: 57px; height: 19px; padding: 0 7px; border-radius: 99px;
    font-size: 11px; line-height: 19px; font-weight: 600; white-space: nowrap;
    background: transparent;
  }
  .agent .buy { color: var(--green); background: rgba(34,197,94,.12); }
  .agent .sell { color: var(--red); background: rgba(239,68,68,.12); }
  .agent .hold { color: var(--amber); background: rgba(245,158,11,.12); }
  .agent .pass { color: var(--muted); background: rgba(139,148,158,.10); }
  .agent .stand_down { color: #6e7681; background: #21262d; }
  .trades-card { grid-column: 1 / -1; padding: 12px 20px 8px; }
  #trade-table { width: 100%; border-collapse: collapse; table-layout: fixed; margin-top: 5px; }
  #trade-table th {
    height: 25px; text-align: left; color: var(--muted); font-size: 11px;
    font-weight: 500; text-transform: uppercase; letter-spacing: .65px;
    border-bottom: 1px solid var(--border); padding: 0 10px;
  }
  #trade-table td {
    height: 29px; padding: 0 10px; border-bottom: 1px solid rgba(48,54,61,.65);
    font-size: 13px; line-height: 1; white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
  }
  #trade-table tr:last-child td { border-bottom: 0; }
  #trade-table th:first-child, #trade-table td:first-child { padding-left: 0; }
  #trade-table th:last-child, #trade-table td:last-child { padding-right: 0; }
  #trade-table .right-align { text-align: right; }
  #trade-table .side-long { color: var(--green); font-weight: 600; }
  #trade-table .side-short { color: var(--red); font-weight: 600; }
  #trade-table td.ticker { font-weight: 600; }
  .trade-new { animation: slide-in 400ms ease-out both, highlight 1s ease-out both; }
  @keyframes slide-in { from { opacity: 0; transform: translateY(-12px); } to { opacity: 1; transform: translateY(0); } }
  @keyframes highlight { from { background-color: rgba(230,237,243,.12); } to { background-color: rgba(230,237,243,0); } }
  #trade-empty { position: absolute; }
  .trade-wrap { position: relative; }
  #trade-empty { inset: 30px 0 0; display: flex; align-items: center; justify-content: center; color: var(--muted); font-size: 13px; }
  @media (min-height: 1060px) {
    .page { padding-top: 20px; padding-bottom: 24px; row-gap: 24px; }
    .left, .right { gap: 24px; }
    #trade-table td { height: 33px; }
    #net-pnl { font-size: 72px; }
  }
  @media (max-width: 1000px) {
    html, body { height: auto; overflow: auto; }
    .page { height: auto; grid-template-columns: 1fr; grid-template-rows: auto; }
    header, .left, .right, .trades-card { grid-column: 1; }
    .stats { flex-wrap: wrap; gap: 14px; }
    .stat { flex: 1 0 25%; }
    .chart-card { min-height: 320px; }
    #agent-grid { grid-template-rows: repeat(3, 125px); }
  }
  @media (prefers-reduced-motion: reduce) {
    *, *::before, *::after { animation: none !important; transition: none !important; }
    .active .live-dot { animation: pulse 2s ease-in-out infinite !important; }
  }
  #capital { font-size: 68px; line-height: 76px; font-weight: 650; letter-spacing: -2.5px; color: var(--fg); }
  .pnl-row #net-pnl { font-size: 26px; line-height: 32px; letter-spacing: 0; font-weight: 600; }
  .portfolio-details { display: flex; gap: 18px; margin-left: 12px; font-size: 14px; color: var(--muted); }
  .portfolio-details .num { color: var(--fg); }
  .portfolio-details .num.pos { color: var(--green); }
  .portfolio-details .num.neg { color: var(--red); }
  .portfolio-details span { white-space: nowrap; }
  .page.with-positions .trades-card { grid-column: 1 / span 8; grid-row: 3; }
  .positions-card { grid-column: 9 / span 4; grid-row: 3; padding: 12px 16px 8px; }
  #positions-table { width: 100%; border-collapse: collapse; table-layout: fixed; margin-top: 5px; }
  #positions-table th {
    height: 25px; text-align: left; color: var(--muted); font-size: 10px; letter-spacing: 0;
    font-weight: 500; text-transform: uppercase; border-bottom: 1px solid var(--border);
    padding: 0 4px; white-space: nowrap;
  }
  #positions-table td {
    height: 29px; padding: 0 4px; border-bottom: 1px solid rgba(48,54,61,.65);
    font-size: 12px; line-height: 1; white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
  }
  #positions-table tr:last-child td { border-bottom: 0; }
  #positions-table th:first-child, #positions-table td:first-child { padding-left: 0; }
  #positions-table th:last-child, #positions-table td:last-child { padding-right: 0; }
  #positions-table .right-align { text-align: right; }
  #positions-table td:first-child { font-weight: 600; }
  #positions-empty { position: absolute; inset: 30px 0 0; display: flex; align-items: center; justify-content: center; color: var(--muted); font-size: 13px; }
  .page.with-positions .legacy-tick { display: none; }
  @media (min-height: 1060px) {
    #capital { font-size: 72px; }
    #positions-table td { height: 33px; }
  }
  @media (max-width: 1000px) {
    .page.with-positions .trades-card, .positions-card { grid-column: 1; grid-row: auto; }
  }
  .agents-head { min-height: 28px; }
  .agents-head h2 { white-space: nowrap; }
  .agents-head-right { display: flex; align-items: center; gap: 12px; min-width: 0; }
  .manager { display: flex; align-items: center; gap: 6px; min-width: 0; font-size: 12px; white-space: nowrap; }
  .manager-avatar {
    width: 28px; height: 28px; flex: 0 0 28px; border-radius: 50%; overflow: hidden;
    display: inline-flex; align-items: center; justify-content: center;
    background: #21262d; border: 1px solid var(--border); color: var(--fg); font-size: 11px;
  }
  .manager-avatar img { width: 100%; height: 100%; object-fit: cover; }
  #activity-feed { height: 203px; margin-top: 5px; overflow: hidden; }
  .activity-row {
    display: flex; align-items: center; gap: 14px; height: 33px;
    border-bottom: 1px solid rgba(48,54,61,.65); font-size: 13px; min-width: 0;
  }
  .activity-row:last-child { border-bottom: 0; }
  .activity-time { flex: 0 0 72px; color: var(--muted); font-size: 12px; }
  .activity-kind { flex: 0 0 86px; font-size: 11px; text-transform: uppercase; letter-spacing: .5px; color: var(--muted); }
  .activity-text { flex: 1; min-width: 0; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .activity-row.buy-event .activity-kind { color: var(--green); }
  .activity-row.sell-event .activity-kind { color: var(--red); }
  .activity-row.hold-event .activity-kind { color: var(--amber); }
  #activity-head { display: none; }
  .trades-card.activity-only .trade-wrap { display: none; }
  .trades-card.has-closed #activity-panel { border-top: 1px solid var(--border); margin-top: 3px; padding-top: 5px; }
  .trades-card.has-closed #activity-head { display: flex; min-height: 16px; }
  .trades-card.has-closed #activity-feed { height: 46px; margin-top: 2px; }
  .trades-card.has-closed .activity-row { height: 23px; font-size: 12px; border-bottom: 0; }
  .trades-card.has-closed #trade-table th { height: 23px; }
  .trades-card.has-closed #trade-table td { height: 23px; }
  .trades-card.has-closed #trade-table tbody tr:nth-child(n+5) { display: none; }
  @media (min-height: 1060px) {
    #activity-feed { height: 227px; }
    .activity-row { height: 37px; }
    .trades-card.has-closed #trade-table td { height: 26px; }
    .trades-card.has-closed #activity-feed { height: 50px; }
    .trades-card.has-closed .activity-row { height: 25px; }
  }
</style>
</head>
<body>
<div id="data-banner">PAPER TRADING | Waiting for data...</div>
<main class="page">
  <header>
    <h1>LYTA Trading Desk</h1>
    <div class="header-right">
      <span id="clock" class="num"></span>
      <span id="session-status"><span class="live-dot"></span><span id="session-text">Waiting for data...</span></span>
    </div>
  </header>

  <section class="left">
    <div class="card hero">
      <div class="label">Paper equity</div>
      <div class="pnl-row"><span id="capital" class="num"></span><span id="net-pnl" class="num"></span><span id="net-pnl-pct" class="num"></span></div>
      <div class="capital-row"><span id="start-capital">start $100</span><span id="portfolio-details" class="portfolio-details"></span></div>
      <div class="stats">
        <div class="stat"><div class="label">Asset</div><div class="stat-value num" id="asset"></div></div>
        <div class="stat"><div class="label">Ticks</div><div class="stat-value num" id="ticks"></div></div>
        <div class="stat"><div class="label">Open Positions</div><div class="stat-value num" id="positions"></div></div>
        <div class="stat"><div class="label">Closed Trades</div><div class="stat-value num" id="trade-count"></div></div>
        <div class="stat"><div class="label">Total Votes</div><div class="stat-value num" id="total-votes"></div></div>
        <div class="stat" id="drawdown-stat" hidden><div class="label">Drawdown</div><div class="stat-value num" id="drawdown"></div></div>
        <div class="stat" id="max-drawdown-stat" hidden><div class="label">Max Drawdown</div><div class="stat-value num" id="max-drawdown"></div></div>
        <div class="stat" id="win-rate-stat" hidden><div class="label">Win Rate</div><div class="stat-value num" id="win-rate"></div></div>
        <div class="stat" id="expectancy-stat" hidden><div class="label">Expectancy</div><div class="stat-value num" id="expectancy"></div></div>
        <div class="stat"><div class="label">Last Update</div><div class="stat-value num" id="last-update"></div></div>
      </div>
    </div>
    <div class="card chart-card">
      <div class="card-head">
        <h2>Paper equity over time</h2>
        <div class="legend" id="chart-legend" hidden>
          <span><i class="bg-buy"></i>Winning trade</span>
          <span><i class="bg-sell"></i>Losing trade</span>
        </div>
      </div>
      <div id="chart-wrap"><svg id="equity-chart" role="img" aria-label="Paper capital over ticks"></svg></div>
    </div>
  </section>

  <aside class="right">
    <div class="card signal-card">
      <div class="signal-top">
        <div><div class="label">Net signal</div><div id="signal-asset" class="num"></div></div>
        <div id="net-signal"></div>
      </div>
      <div id="votes-bar" aria-label="Agent vote distribution"></div>
      <div id="vote-counts"></div>
      <div id="last-decision"></div>
    </div>
    <div class="card agents-card">
      <div class="card-head agents-head"><h2>Trading agents</h2>
        <div class="agents-head-right">
          <div class="manager" id="manager">
            <span class="manager-avatar"><span id="manager-initials">PM</span><img id="manager-avatar" alt="" hidden></span>
            <span id="manager-name">Performance Manager</span><span class="label">Lead</span>
          </div>
          <span class="label" id="agent-count"></span>
        </div>
      </div>
      <div id="agent-grid"></div>
    </div>
  </aside>

  <section class="card trades-card">
    <div class="card-head"><h2 id="trades-title">Recent paper trades</h2><span class="label">Newest first</span></div>
    <div class="trade-wrap">
      <table id="trade-table">
        <colgroup>
          <col style="width:13%"><col style="width:10%"><col style="width:20%">
          <col style="width:11%"><col style="width:14%"><col style="width:16%">
          <col style="width:16%">
        </colgroup>
        <thead><tr>
          <th>Time</th><th>Tick</th><th>Asset</th><th>Side</th>
          <th class="right-align">Entry price</th><th class="right-align">Size</th>
          <th class="right-align">Paper PnL</th>
        </tr></thead>
        <tbody></tbody>
      </table>
      <div id="trade-empty" hidden>No closed trades</div>
    </div>
    <div id="activity-panel">
      <div class="card-head" id="activity-head"><span class="label">Live activity</span></div>
      <div id="activity-feed" role="log" aria-live="off"></div>
    </div>
  </section>

  <section class="card positions-card" id="positions-card" hidden>
    <div class="card-head"><h2>Open positions</h2><span class="label" id="positions-summary"></span></div>
    <div class="trade-wrap">
      <table id="positions-table">
        <colgroup><col style="width:23%"><col style="width:18%"><col style="width:18%"><col style="width:15%"><col style="width:26%"></colgroup>
        <thead><tr><th>Token</th><th class="right-align">Entry</th><th class="right-align">Current</th><th class="right-align">Size</th><th class="right-align">Unrealized</th></tr></thead>
        <tbody></tbody>
      </table>
      <div id="positions-empty">No open positions</div>
    </div>
  </section>
</main>

<script>
  const $ = id => document.getElementById(id);
  const SVG = 'http://www.w3.org/2000/svg';
  const KINDS = ['buy', 'sell', 'pass', 'hold', 'stand_down'];
  const VOTE_LABELS = {buy: 'Buy', sell: 'Sell', pass: 'Pass', hold: 'Hold', stand_down: 'Stand down'};
  // Optional display overrides. Live state names and avatars take precedence.
  const AGENT_DISPLAY = {};
  const DEFAULT_AGENTS = ['SCOUT','FILTER','ANALYST','DEV_WATCH','CONVICTION','MOMENTUM',
    'SCALPER','CONTRARIAN','TREND','RESEARCHER','PORTFOLIO','EXECUTOR'];
  const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)');
  let initialized = false;
  let lastTick = null;
  let lastCount = null;
  let lastPnl = null;
  let equity = new Map();
  let knownTrades = new Map();
  let chartState = {points: [], trades: [], start: 100};
  let chartFrame = 0;
  let chartTimer = 0;
  let chartProgress = 1;
  let chartSignature = '';
  const agentTiles = new Map();
  const tradeRows = new Map();

  function finite(value) {
    if (value === null || value === undefined || value === '') return null;
    const n = Number(value);
    return Number.isFinite(n) ? n : null;
  }
  function setText(el, value) {
    const text = value == null ? '' : String(value);
    if (el.textContent !== text) el.textContent = text;
  }
  function setClass(el, value) {
    if (el.getAttribute('class') !== value) el.setAttribute('class', value);
  }
  function ticker(value) {
    const clean = String(value == null ? '' : value).trim().replace(/^\$+/, '');
    return clean ? '$' + clean.toUpperCase() : '';
  }
  function money(value, signed = false) {
    const abs = '$' + Math.abs(value).toLocaleString('en-US', {minimumFractionDigits: 2, maximumFractionDigits: 2});
    if (value < 0) return '-' + abs;
    return signed && value > 0 ? '+' + abs : abs;
  }
  function integer(value) { return Math.round(value).toLocaleString('en-US'); }
  function priceText(value) {
    const n = finite(value);
    if (n === null || n <= 0) return '';
    if (n >= 1) return '$' + n.toLocaleString('en-US', {maximumFractionDigits: 4});
    if (n < 0.00001) {
      const [mantissa, exponent] = n.toExponential(2).split('e');
      return '$' + mantissa + 'e' + Number(exponent);
    }
    const decimals = Math.min(20, Math.max(4, 3 - Math.floor(Math.log10(n))));
    return '$' + n.toFixed(decimals).replace(/0+$/, '').replace(/\.$/, '');
  }
  function tone(value) { return value < 0 ? 'neg' : value > 0 ? 'pos' : ''; }

  const tweens = new Map();
  function tween(id, value, format, baseClass = 'stat-value num', colored = false) {
    const el = $(id);
    const previous = tweens.get(id);
    if (previous && previous.target === value) return;
    const from = previous ? previous.current : value;
    if (previous && previous.frame) cancelAnimationFrame(previous.frame);
    if (previous && previous.timer) clearTimeout(previous.timer);
    const state = {target: value, current: from, frame: 0, timer: 0};
    tweens.set(id, state);
    const draw = v => {
      state.current = v;
      setText(el, format(v));
      if (colored) setClass(el, (baseClass + ' ' + tone(v)).trim());
    };
    if (!initialized || reducedMotion.matches || from === value) {
      draw(value);
      return;
    }
    const started = performance.now();
    function step(now) {
      const p = Math.min(1, (now - started) / 400);
      draw(from + (value - from) * (1 - Math.pow(1 - p, 3)));
      if (p < 1) state.frame = requestAnimationFrame(step);
      else { state.frame = 0; clearTimeout(state.timer); draw(value); }
    }
    state.frame = requestAnimationFrame(step);
    // Keep values current if the browser throttles animation frames.
    state.timer = setTimeout(() => {
      if (state.frame) cancelAnimationFrame(state.frame);
      state.frame = 0;
      draw(value);
    }, 450);
  }
  function optionalMetric(id, value, format) {
    const visible = finite(value) !== null;
    $(id + '-stat').hidden = !visible;
    if (visible) tween(id, Number(value), format);
    else {
      const old = tweens.get(id);
      if (old && old.frame) cancelAnimationFrame(old.frame);
      if (old && old.timer) clearTimeout(old.timer);
      tweens.delete(id);
      setText($(id), '');
    }
  }

  function plainDecision(value) {
    const raw = String(value || '').trim();
    if (!raw) return '';
    if (/^A\d+[a-z]*\s+gate not met/i.test(raw)) return 'skipped, risk gate not met';
    if (/minimum equity/i.test(raw)) return 'skipped, paper capital below minimum';
    if (/open-position cap/i.test(raw)) return 'skipped, position limit reached';
    if (/^paper trade executed$/i.test(raw)) return 'paper trade executed';
    if (/entry not qualified/i.test(raw)) return 'skipped, entry conditions not met';
    if (/engine error/i.test(raw)) return 'skipped, paper engine error';
    return raw.replace(/^paper guard:\s*/i, 'skipped, ')
      .replace(/\bA\d+[a-z]*\b/gi, 'risk')
      .replace(/_/g, ' ');
  }

  function normalizeVote(value) {
    const v = value && typeof value === 'object' ? (value.side || value.vote || '') : value;
    return String(v || '').toLowerCase().replace(/[\s-]+/g, '_');
  }
  function getAgents(data) {
    let agents = [];
    if (Array.isArray(data.dashboard_agents)) {
      agents = data.dashboard_agents.map(a => ({...a}));
    } else if (Array.isArray(data.agents)) {
      agents = data.agents.map(a => ({
        id: a.bot || a.id, name: a.display_name || a.name,
        avatar: a.avatar || a.avatar_path || a.avatar_url, vote: a.vote || a.side
      }));
    }
    if (!agents.length && Array.isArray(data.bots) && data.bots.length) {
      agents = data.bots.map(b => ({
        id: b.bot || b.id, name: b.display_name || b.name,
        avatar: b.avatar || b.avatar_path || b.avatar_url, vote: b.side
      }));
    }
    if (!agents.length && data.votes && !Array.isArray(data.votes)) {
      agents = Object.entries(data.votes).filter(([, v]) => typeof v !== 'number').map(([id, v]) => ({
        id, vote: v, ...(v && typeof v === 'object' ? {name: v.display_name || v.name, avatar: v.avatar || v.avatar_path} : {})
      }));
    }
    if (!agents.length) agents = DEFAULT_AGENTS.map(id => ({id, vote: ''}));
    return agents.filter(a => a && a.id != null).slice(0, 12).map(a => {
      const id = String(a.id);
      const fallback = AGENT_DISPLAY[id] || {};
      return {
        id,
        name: String(a.name || fallback.name || id.toLowerCase().replace(/_/g, ' ').replace(/\b\w/g, c => c.toUpperCase())),
        avatar: String(a.avatar || a.avatar_path || fallback.avatar || ''),
        vote: normalizeVote(a.vote)
      };
    });
  }
  function initials(id, name) {
    const source = AGENT_DISPLAY[id]?.initials;
    if (source) return source;
    const words = name.replace(/_/g, ' ').trim().split(/\s+/);
    if (words.length > 1) return (words[0][0] + words[1][0]).toUpperCase();
    return name.slice(0, 2).toUpperCase();
  }
  function renderAgents(agents) {
    const grid = $('agent-grid');
    const ids = new Set(agents.map(a => a.id));
    for (const [id, tile] of agentTiles) {
      if (!ids.has(id)) { tile.el.remove(); agentTiles.delete(id); }
    }
    agents.forEach((a, index) => {
      let tile = agentTiles.get(a.id);
      if (!tile) {
        const el = document.createElement('div');
        el.className = 'agent';
        el.dataset.agent = a.id;
        const avatar = document.createElement('div'); avatar.className = 'avatar';
        const initial = document.createElement('span');
        const img = document.createElement('img'); img.hidden = true; img.alt = '';
        avatar.append(initial, img);
        const name = document.createElement('div'); name.className = 'agent-name';
        const vote = document.createElement('span'); vote.className = 'agent-vote';
        el.append(avatar, name, vote);
        tile = {el, initial, img, name, vote, value: a.vote, avatar: '', timer: 0};
        img.addEventListener('error', () => { img.hidden = true; initial.hidden = false; });
        img.addEventListener('load', () => { img.hidden = false; initial.hidden = true; });
        agentTiles.set(a.id, tile);
      }
      if (grid.children[index] !== tile.el) grid.insertBefore(tile.el, grid.children[index] || null);
      setText(tile.name, a.name);
      if (tile.name.title !== a.name) tile.name.title = a.name;
      setText(tile.initial, initials(a.id, a.name));
      if (tile.avatar !== a.avatar) {
        tile.avatar = a.avatar;
        tile.img.hidden = true;
        tile.initial.hidden = false;
        if (/^(https?:\/\/|\/avatars\/|data:image\/)/i.test(a.avatar)) tile.img.src = a.avatar;
        else tile.img.removeAttribute('src');
      }
      if (initialized && tile.value !== a.vote && typeof tile.el.animate === 'function') {
        tile.el.animate([
          {borderColor: '#e6edf3', boxShadow: '0 0 0 1px #e6edf3'},
          {borderColor: '#30363d', boxShadow: '0 0 0 1px transparent'}
        ], {duration: 300, easing: 'ease-out'});
      }
      tile.value = a.vote;
      setText(tile.vote, VOTE_LABELS[a.vote] || '');
      setClass(tile.vote, 'agent-vote' + (KINDS.includes(a.vote) ? ' ' + a.vote : ''));
      tile.vote.style.visibility = KINDS.includes(a.vote) ? 'visible' : 'hidden';
    });
    setText($('agent-count'), agents.some(a => a.vote) ? agents.filter(a => a.vote).length + ' votes' : '');
  }

  const voteElements = {};
  for (const kind of KINDS) {
    const segment = document.createElement('div');
    segment.className = 'vote-segment bg-' + kind;
    segment.style.flexGrow = '0';
    segment.hidden = true;
    $('votes-bar').appendChild(segment);
    const count = document.createElement('div');
    count.className = 'vote-count';
    const number = document.createElement('span'); number.className = 'num';
    const label = document.createElement('span'); label.className = 'label'; label.textContent = kind === 'stand_down' ? 'Stand down' : VOTE_LABELS[kind];
    count.append(number, label);
    $('vote-counts').appendChild(count);
    voteElements[kind] = {segment, count, number};
  }

  function renderVotes(data, agents) {
    const counts = Object.fromEntries(KINDS.map(k => [k, 0]));
    for (const a of agents) if (KINDS.includes(a.vote)) counts[a.vote]++;
    let total = KINDS.reduce((sum, k) => sum + counts[k], 0);
    if (!total && data.votes && typeof data.votes === 'object') {
      for (const k of KINDS) counts[k] = finite(data.votes[k]) || 0;
      total = KINDS.reduce((sum, k) => sum + counts[k], 0);
    }
    for (const k of KINDS) {
      const v = voteElements[k];
      v.segment.hidden = counts[k] === 0;
      v.segment.style.flexGrow = String(counts[k]);
      setText(v.number, total ? String(counts[k]) : '');
      v.count.style.flexGrow = '1';
    }
    let signal = '';
    if (total) signal = counts.buy > counts.sell ? 'BUY' : counts.sell > counts.buy ? 'SELL' : 'HOLD';
    setText($('net-signal'), signal);
    setClass($('net-signal'), signal ? 'pill-' + signal.toLowerCase() : '');
    $('net-signal').hidden = !signal;
  }

  function makeEmptyRow() {
    const row = document.createElement('tr');
    for (let i = 0; i < 7; i++) {
      const td = document.createElement('td');
      td.className = i === 3 ? '' : 'num';
      if (i >= 4) td.classList.add('right-align');
      if (i === 2) td.classList.add('ticker');
      row.appendChild(td);
    }
    return row;
  }
  const emptyRows = Array.from({length: 6}, makeEmptyRow);
  let tableMode = null;
  const portfolioElements = {};
  for (const [key, label] of [['cash','Cash'],['realized','Realized PnL'],['unrealized','Unrealized PnL']]) {
    const wrap = document.createElement('span');
    const value = document.createElement('span');
    value.id = 'portfolio-' + key;
    value.className = 'num';
    wrap.append(document.createTextNode(label + ' '), value);
    wrap.hidden = true;
    $('portfolio-details').appendChild(wrap);
    portfolioElements[key] = {wrap, id: value.id};
  }

  const positionRows = Array.from({length: 6}, () => {
    const row = document.createElement('tr');
    for (let i = 0; i < 5; i++) {
      const td = document.createElement('td');
      td.className = i ? 'num right-align' : 'num';
      row.appendChild(td);
    }
    document.querySelector('#positions-table tbody').appendChild(row);
    return row;
  });

  function renderPositions(data) {
    const positions = Array.isArray(data.dashboard_positions) ? data.dashboard_positions : [];
    const show = Boolean(data.show_positions);
    $('positions-card').hidden = !show;
    document.querySelector('.page').classList.toggle('with-positions', show);
    positionRows.forEach((row, i) => {
      const p = positions[i];
      if (!p) {
        [...row.children].forEach(td => { setText(td, ''); td.title = ''; });
        return;
      }
      const pnl = finite(p.unrealized_pnl);
      const pct = finite(p.unrealized_pnl_pct);
      const pnlText = pnl !== null ? money(pnl, true) : pct !== null ? (pct > 0 ? '+' : '') + pct.toFixed(2) + '%' : '';
      const values = [
        ticker(p.symbol), priceText(p.entry), priceText(p.current_price),
        finite(p.size) !== null ? money(Number(p.size)) : '', pnlText
      ];
      values.forEach((v, j) => {
        setText(row.children[j], v);
        row.children[j].title = v;
      });
      if (pnl !== null && pct !== null) {
        row.children[4].title = pnlText + ' (' + (pct > 0 ? '+' : '') + pct.toFixed(2) + '%)';
      }
      setClass(row.children[4], ('num right-align ' + (pnl !== null ? tone(pnl) : pct !== null ? tone(pct) : '')).trim());
    });
    $('positions-empty').hidden = positions.length > 0;
    setText($('positions-summary'), positions.length > 6 ? 'Showing 6 of ' + positions.length : String(positions.length));
  }

  let activityEvents = [];
  let previousActivity = null;
  let activitySequence = 0;
  const activityNodes = new Map();
  const activityEmpty = Array.from({length: 6}, () => {
    const row = document.createElement('div');
    row.className = 'activity-row';
    return row;
  });

  function activitySnapshot(data) {
    const trades = Array.isArray(data.trades) ? data.trades : [];
    return {
      tick: finite(data.tick_count) ?? finite(data.ticks) ?? 0,
      time: data.last_update || '',
      asset: data.asset || '',
      decision: String(data.last_decision || ''),
      count: finite(data.trade_count) ?? trades.length,
      trades,
      positions: Array.isArray(data.dashboard_positions) ? data.dashboard_positions : [],
      agents: getAgents(data)
    };
  }

  function addActivity(list, snap, kind, text, time, toneClass) {
    list.push({
      id: 'local-' + Date.now() + '-' + (++activitySequence),
      time: time || snap.time, kind, text, tone: toneClass || '', tick: snap.tick
    });
  }

  function activityDecision(list, snap) {
    if (!snap.decision) return;
    const decision = plainDecision(snap.decision);
    if (/skip|paused|error/i.test(decision)) {
      const reason = decision.replace(/^skipped\s*[:,]\s*/i, '');
      addActivity(list, snap, /paused/i.test(decision) ? 'Paused' : 'Skipped',
        (snap.asset ? ticker(snap.asset) + ': ' : '') + reason);
    }
  }

  function voteTone(vote) {
    return vote === 'buy' ? 'buy-event' : vote === 'sell' ? 'sell-event' : vote === 'hold' ? 'hold-event' : '';
  }

  function voteActivity(list, snap, agents) {
    const groups = new Map();
    for (const a of agents) {
      if (!a.vote) continue;
      if (!groups.has(a.vote)) groups.set(a.vote, []);
      groups.get(a.vote).push(a);
    }
    const ordered = [...groups.entries()];
    ordered.sort((a, b) => {
      const score = k => k === 'buy' || k === 'sell' ? 0 : 1;
      return score(a[0]) - score(b[0]) || b[1].length - a[1].length;
    });
    // Keep some rows free for position and skipped-signal events.
    for (const [vote, group] of ordered.slice(0, 3)) {
      const first = group[snap.tick % group.length];
      const others = group.length - 1;
      const who = others === 0 ? first.name : first.name + ' and ' + others + (others === 1 ? ' other' : ' others');
      addActivity(list, snap, 'Vote', who + ': ' + (VOTE_LABELS[vote] || vote) +
        (snap.asset ? ' ' + ticker(snap.asset) : ''), snap.time, voteTone(vote));
    }
  }

  function openedText(p) {
    return 'Opened ' + ticker(p.symbol) + (finite(p.entry) !== null ? ' at ' + priceText(p.entry) : '') +
      (finite(p.size) !== null ? ' with ' + money(Number(p.size)) : '');
  }

  function closedText(t) {
    const exit = finite(t.exit_price) ?? finite(t.price);
    const pnl = finite(t.pnl_usd);
    return 'Closed ' + ticker(t.symbol) + (exit !== null ? ' at ' + priceText(exit) : '') +
      (pnl !== null ? ' for ' + money(pnl, true) : '') +
      (t.exit_reason ? ' (' + t.exit_reason + ')' : '');
  }

  function suppliedActivity(data) {
    const source = Array.isArray(data.events) ? data.events : data.activity;
    if (!Array.isArray(source)) return null;
    const events = source.map(e => {
      if (typeof e === 'string') return {id: 'event:' + e, time: '', kind: 'Activity', text: e, tone: ''};
      if (!e || typeof e !== 'object') return null;
      const text = e.text || e.message || e.description || '';
      if (!text) return null;
      const kind = String(e.kind || e.type || 'Activity').replace(/_/g, ' ');
      let time = String(e.time || e.timestamp || '');
      if (time.includes('T')) time = time.split('T')[1].slice(0, 8);
      const id = e.id != null ? 'event:' + e.id : 'event:' + JSON.stringify([e.tick, time, kind, text]);
      return {id, time, kind, text: String(text), tone: voteTone(normalizeVote(e.vote || e.side || ''))};
    }).filter(Boolean);
    // Runner event lists are chronological, like trades and ticks.
    if (data.events_order === 'newest_first' || data.events_newest_first) return events.slice(0, 6);
    return events.slice(-6).reverse();
  }

  function positionKey(snap) {
    return snap.positions.map(p => p.id).join('|');
  }

  function renderActivity(data, reset) {
    const snap = activitySnapshot(data);
    if (reset) {
      activityEvents = [];
      previousActivity = null;
      activityNodes.clear();
    }
    if (!previousActivity && !reset) {
      try {
        const saved = JSON.parse(localStorage.getItem('lyta-dashboard-activity') || 'null');
        if (saved && saved.previous && saved.previous.tick <= snap.tick &&
            snap.tick - saved.previous.tick <= 120 && saved.previous.count <= snap.count &&
            saved.start === data.starting_capital && positionKey(saved.previous) === positionKey(snap)) {
          previousActivity = saved.previous;
          activityEvents = Array.isArray(saved.events) ? saved.events : [];
        }
      } catch (_) { /* optional storage */ }
    }

    const added = [];
    const prev = previousActivity;
    if (!prev) {
      voteActivity(added, snap, snap.agents);
      const positions = snap.positions.slice().sort((a, b) =>
        (finite(a.entry_tick) ?? 0) - (finite(b.entry_tick) ?? 0));
      for (const position of positions) addActivity(added, snap, 'Opened', openedText(position), position.time);
      activityDecision(added, snap);
    } else if (snap.tick !== prev.tick || snap.count !== prev.count ||
               snap.decision !== prev.decision || positionKey(snap) !== positionKey(prev)) {
      const beforeVotes = new Map((prev.agents || []).map(a => [a.id, a.vote]));
      const changed = snap.agents.filter(a => beforeVotes.has(a.id) && a.vote && beforeVotes.get(a.id) !== a.vote);
      voteActivity(added, snap, changed);
      const before = new Map(prev.positions.map(p => [String(p.id), p]));
      const after = new Map(snap.positions.map(p => [String(p.id), p]));
      for (const [id, position] of after) {
        if (!before.has(id)) addActivity(added, snap, 'Opened', openedText(position), position.time);
      }
      const closedCount = Math.max(0, snap.count - prev.count);
      const closed = closedCount ? snap.trades.slice(-closedCount) : [];
      for (const t of closed) {
        addActivity(added, snap, 'Closed', closedText(t), t.time,
          Number(t.pnl_usd) > 0 ? 'buy-event' : Number(t.pnl_usd) < 0 ? 'sell-event' : '');
      }
      if (!closedCount) {
        for (const [id, position] of before) {
          if (!after.has(id)) addActivity(added, snap, 'Closed', 'Closed position in ' + ticker(position.symbol));
        }
      }
      activityDecision(added, snap);
    }
    if (!prev) {
      // Initial data can mix older positions with current votes; show known times in order.
      added.sort((a, b) => String(a.time).localeCompare(String(b.time)));
    }
    if (added.length) activityEvents = added.reverse().concat(activityEvents).slice(0, 30);
    const changedTick = !prev || prev.tick !== snap.tick;
    previousActivity = snap;
    if (changedTick || added.length || reset) {
      try {
        localStorage.setItem('lyta-dashboard-activity', JSON.stringify({
          start: data.starting_capital, events: activityEvents,
          previous: {...snap, trades: []}
        }));
      } catch (_) { /* optional storage */ }
    }

    const hasClosed = snap.count > 0 || snap.trades.length > 0;
    const card = document.querySelector('.trades-card');
    card.classList.toggle('activity-only', !hasClosed);
    card.classList.toggle('has-closed', hasClosed);
    setText($('trades-title'), hasClosed ? 'Closed paper trades' : 'Live activity');

    const slots = hasClosed ? 2 : 6;
    const supplied = suppliedActivity(data);
    const visible = (supplied && supplied.length ? supplied : activityEvents).slice(0, slots);
    const feed = $('activity-feed');
    const desired = [];
    const keep = new Set(visible.map(e => e.id));
    for (const [id, node] of activityNodes) {
      if (!keep.has(id)) { node.remove(); activityNodes.delete(id); }
    }
    for (const event of visible) {
      let row = activityNodes.get(event.id);
      if (!row) {
        row = document.createElement('div');
        row.className = 'activity-row ' + (event.tone || '');
        for (const cls of ['activity-time num', 'activity-kind', 'activity-text']) {
          const span = document.createElement('span');
          span.className = cls;
          row.appendChild(span);
        }
        activityNodes.set(event.id, row);
        if (initialized && !reset) {
          row.classList.add('trade-new');
          const current = row;
          setTimeout(() => current.classList.remove('trade-new'), 1050);
        }
      }
      setText(row.children[0], event.time);
      setText(row.children[1], event.kind);
      setText(row.children[2], event.text);
      row.children[2].title = event.text;
      desired.push(row);
    }
    while (desired.length < slots) desired.push(activityEmpty[desired.length]);
    desired.forEach((row, i) => {
      if (feed.children[i] !== row) feed.insertBefore(row, feed.children[i] || null);
    });
    while (feed.children.length > desired.length) feed.lastElementChild.remove();
  }

  const managerImage = $('manager-avatar');
  managerImage.addEventListener('load', () => {
    managerImage.hidden = false;
    $('manager-initials').hidden = true;
  });
  managerImage.addEventListener('error', () => {
    managerImage.hidden = true;
    $('manager-initials').hidden = false;
  });
  function renderManager(data) {
    const manager = data.dashboard_manager;
    $('manager').hidden = !manager;
    if (!manager) return;
    setText($('manager-name'), manager.name || 'Performance Manager');
    const avatar = manager.avatar || '';
    if (avatar && managerImage.getAttribute('src') !== avatar) managerImage.setAttribute('src', avatar);
    if (!avatar) {
      managerImage.removeAttribute('src');
      managerImage.hidden = true;
      $('manager-initials').hidden = false;
    }
  }

  function renderTrades(data, reset) {
    const trades = Array.isArray(data.trades) ? data.trades : [];
    const count = finite(data.trade_count) ?? trades.length;
    const tbody = document.querySelector('#trade-table tbody');
    if (reset) tradeRows.clear();
    const desired = [];
    const recent = trades.slice(-6);
    for (let i = recent.length - 1; i >= 0; i--) {
      const t = recent[i];
      const index = count - recent.length + i;
      const key = index + ':' + t.tick + ':' + t.time + ':' + t.symbol;
      let row = tradeRows.get(key);
      if (!row) {
        row = makeEmptyRow();
        row.dataset.trade = key;
        tradeRows.set(key, row);
        if (initialized && !reset) {
          row.classList.add('trade-new');
          const added = row;
          setTimeout(() => added.classList.remove('trade-new'), 1050);
        }
      }
      const pnl = finite(t.pnl_usd);
      const side = String(t.side || '').toUpperCase();
      const marked = Boolean(data.mark_to_market);
      const values = [
        t.time || '', t.tick ?? '', ticker(t.symbol), marked ? (t.exit_reason || '') : side,
        priceText(t.price), marked ? priceText(t.exit_price) : (finite(t.size) !== null ? money(Number(t.size)) : ''),
        pnl !== null ? money(pnl, true) + (finite(t.pnl_pct) !== null
          ? ' (' + (Number(t.pnl_pct) > 0 ? '+' : '') + Number(t.pnl_pct).toFixed(2) + '%)' : '') : ''
      ];
      values.forEach((v, j) => setText(row.children[j], v));
      setClass(row.children[3], marked ? '' : side === 'LONG' || side === 'BUY' ? 'side-long' :
        side === 'SHORT' || side === 'SELL' ? 'side-short' : '');
      setClass(row.children[6], ('num right-align ' + (pnl === null ? '' : tone(pnl))).trim());
      desired.push(row);
    }
    for (const [key, row] of tradeRows) {
      if (!desired.includes(row)) tradeRows.delete(key);
    }
    while (desired.length < 6) desired.push(emptyRows[desired.length]);
    desired.forEach((row, i) => {
      if (tbody.children[i] !== row) tbody.insertBefore(row, tbody.children[i] || null);
    });
    while (tbody.children.length > 6) tbody.lastElementChild.remove();
    const marked = Boolean(data.mark_to_market);
    if (tableMode !== marked) {
      tableMode = marked;
      const heads = document.querySelectorAll('#trade-table th');
      const cols = document.querySelectorAll('#trade-table col');
      heads[1].classList.toggle('legacy-tick', marked);
      cols[1].classList.toggle('legacy-tick', marked);
      setText(heads[3], marked ? 'Exit reason' : 'Side');
      setText(heads[5], marked ? 'Exit price' : 'Size');
      heads[5].className = 'right-align';
      const widths = marked ? ['13%','0%','20%','17%','15%','15%','20%'] : ['13%','10%','20%','11%','14%','16%','16%'];
      cols.forEach((col, i) => { col.style.width = widths[i]; });
      document.querySelectorAll('#trade-table tbody tr').forEach(row => row.children[1].classList.toggle('legacy-tick', marked));
      setText($('trades-title'), marked ? 'Closed paper trades' : 'Recent paper trades');
    }
    document.querySelectorAll('#trade-table tbody tr').forEach(row => {
      if (row.children[1].classList.contains('legacy-tick') !== marked) row.children[1].classList.toggle('legacy-tick', marked);
    });
    $('trade-empty').hidden = trades.length > 0;
    renderActivity(data, reset);
    renderManager(data);
  }

  function svgEl(tag, attrs = {}, text = '') {
    const el = document.createElementNS(SVG, tag);
    for (const [k, v] of Object.entries(attrs)) el.setAttribute(k, String(v));
    if (text) el.textContent = text;
    return el;
  }

  // Persistent SVG nodes keep the chart stable between refreshes.
  const chart = $('equity-chart');
  const defs = svgEl('defs');
  defs.innerHTML =
    '<linearGradient id="fill-up" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#22c55e" stop-opacity=".28"/><stop offset="1" stop-color="#22c55e" stop-opacity=".03"/></linearGradient>' +
    '<linearGradient id="fill-down" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#ef4444" stop-opacity=".03"/><stop offset="1" stop-color="#ef4444" stop-opacity=".28"/></linearGradient>' +
    '<clipPath id="clip-up"><rect id="clip-up-rect"/></clipPath>' +
    '<clipPath id="clip-down"><rect id="clip-down-rect"/></clipPath>';
  chart.appendChild(defs);
  const gridLayer = svgEl('g');
  const area = svgEl('path', {fill: 'url(#fill-up)', 'clip-path': 'url(#clip-up)'});
  const areaDown = svgEl('path', {fill: 'url(#fill-down)', 'clip-path': 'url(#clip-down)'});
  const line = svgEl('path', {fill: 'none', stroke: '#22c55e', 'stroke-width': 2.2, 'stroke-linejoin': 'round', 'stroke-linecap': 'round', 'clip-path': 'url(#clip-up)'});
  const lineDown = svgEl('path', {fill: 'none', stroke: '#ef4444', 'stroke-width': 2.2, 'stroke-linejoin': 'round', 'stroke-linecap': 'round', 'clip-path': 'url(#clip-down)'});
  const baseline = svgEl('line', {stroke: '#8b949e', 'stroke-width': 1, 'stroke-dasharray': '5 5', opacity: .8});
  const dotsLayer = svgEl('g');
  chart.append(gridLayer, area, areaDown, baseline, line, lineDown, dotsLayer);

  function drawChart() {
    const wrap = $('chart-wrap');
    const width = Math.max(1, wrap.clientWidth);
    const height = Math.max(1, wrap.clientHeight);
    chart.setAttribute('viewBox', '0 0 ' + width + ' ' + height);
    const points = chartState.points.slice();
    if (!points.length) return;
    const start = chartState.start;
    const left = 66, right = width - 12, top = 10, bottom = height - 27;
    if (points.length > 1 && chartProgress < 1) {
      const last = points[points.length - 1];
      const prev = chartState.from ?? points[points.length - 2];
      const p = 1 - Math.pow(1 - chartProgress, 3);
      points[points.length - 1] = {
        tick: prev.tick + (last.tick - prev.tick) * p,
        capital: prev.capital + (last.capital - prev.capital) * p
      };
    }
    const values = chartState.points.map(p => p.capital).concat(start);
    const minValue = Math.min(...values), maxValue = Math.max(...values);
    let low = start * .98, high = start * 1.02;
    const padding = start * .002;
    if (minValue < low) low = minValue - padding;
    if (maxValue > high) high = maxValue + padding;
    if (low < 0 && minValue >= 0) low = 0;
    const firstTick = chartState.points[0].tick;
    const endTick = Math.max(firstTick + 1, chartState.points[chartState.points.length - 1].tick);
    const x = t => left + (t - firstTick) / (endTick - firstTick) * (right - left);
    const y = c => bottom - (c - low) / (high - low) * (bottom - top);
    const baseY = y(start);

    const axis = [];
    for (let i = 0; i <= 4; i++) {
      const value = low + (high - low) * i / 4;
      const yy = y(value);
      axis.push(svgEl('line', {x1: left, x2: right, y1: yy, y2: yy, stroke: '#30363d', opacity: .55}));
      axis.push(svgEl('text', {x: left - 10, y: yy + 4, 'text-anchor': 'end'}, '$' + value.toFixed(high - low < 10 ? 2 : 0)));
    }
    for (let i = 0; i <= 4; i++) {
      const tick = Math.round(firstTick + (endTick - firstTick) * i / 4);
      axis.push(svgEl('text', {
        x: left + (right - left) * i / 4, y: height - 5,
        'text-anchor': i === 0 ? 'start' : i === 4 ? 'end' : 'middle'
      }, i === 0 ? 'Tick ' + integer(tick) : integer(tick)));
    }
    // Reuse axis nodes to avoid replacing the chart on every frame.
    axis.forEach((node, i) => {
      const existing = gridLayer.children[i];
      if (!existing || existing.tagName !== node.tagName) {
        if (existing) gridLayer.replaceChild(node, existing); else gridLayer.appendChild(node);
      } else {
        for (const attr of node.attributes) {
          if (existing.getAttribute(attr.name) !== attr.value) existing.setAttribute(attr.name, attr.value);
        }
        if (existing.textContent !== node.textContent) existing.textContent = node.textContent;
      }
    });

    const display = points.length === 1 ? [points[0], {tick: endTick, capital: points[0].capital}] : points;
    const path = display.map((p, i) => (i ? 'L' : 'M') + x(p.tick).toFixed(2) + ',' + y(p.capital).toFixed(2)).join(' ');
    const areaPath = path + ' L' + x(display[display.length - 1].tick).toFixed(2) + ',' + baseY.toFixed(2) +
      ' L' + x(display[0].tick).toFixed(2) + ',' + baseY.toFixed(2) + ' Z';
    line.setAttribute('d', path); lineDown.setAttribute('d', path);
    area.setAttribute('d', areaPath); areaDown.setAttribute('d', areaPath);
    for (const [id, attrs] of [
      ['clip-up-rect', {x: 0, y: 0, width, height: Math.max(0, baseY)}],
      ['clip-down-rect', {x: 0, y: baseY, width, height: Math.max(0, height - baseY)}]
    ]) for (const [k, v] of Object.entries(attrs)) $(id).setAttribute(k, v);
    for (const [k, v] of Object.entries({x1: left, x2: right, y1: baseY, y2: baseY})) baseline.setAttribute(k, v);

    const byTick = new Map(chartState.points.map(p => [p.tick, p.capital]));
    const visibleTrades = chartState.trades.filter(t => finite(t.pnl_usd) !== null && byTick.has(Number(t.tick)));
    const dotsWanted = visibleTrades.slice(-600);
    while (dotsLayer.children.length > dotsWanted.length) dotsLayer.lastElementChild.remove();
    $('chart-legend').hidden = dotsWanted.length === 0;
    dotsWanted.forEach((t, i) => {
      let dot = dotsLayer.children[i];
      if (!dot) {
        dot = svgEl('circle', {r: 3.6, stroke: '#161b22', 'stroke-width': 1.5});
        dot.appendChild(svgEl('title'));
        dotsLayer.appendChild(dot);
      }
      const pnl = Number(t.pnl_usd);
      const tick = Number(t.tick);
      const animating = chartProgress < 1 && tick === chartState.points[chartState.points.length - 1].tick;
      const current = animating ? points[points.length - 1] : {tick, capital: byTick.get(tick)};
      dot.setAttribute('cx', x(current.tick).toFixed(2));
      dot.setAttribute('cy', y(current.capital).toFixed(2));
      dot.setAttribute('fill', pnl < 0 ? '#ef4444' : pnl > 0 ? '#22c55e' : '#8b949e');
      setText(dot.firstChild, ticker(t.symbol) + ' | tick ' + tick + ' | ' + money(pnl, true));
    });
  }

  function updateHistory(data, reset) {
    const tick = finite(data.ticks) ?? 0;
    const capital = finite(data.capital);
    const start = finite(data.starting_capital) ?? 100;
    if (reset) { equity.clear(); knownTrades.clear(); }
    if (!initialized) {
      try {
        const saved = JSON.parse(localStorage.getItem('lyta-dashboard-history') || 'null');
        if (saved && saved.lastTick <= tick && saved.start === start && saved.count <= (finite(data.trade_count) ?? 0)) {
          // Restore only if an overlapping trade identifies the same session.
          const current = Array.isArray(data.trades) ? data.trades : [];
          const matches = current.some(t => (saved.trades || []).some(s =>
            s[1].tick === t.tick && s[1].time === t.time && s[1].symbol === t.symbol && s[1].pnl_usd === t.pnl_usd));
          if (matches) {
            equity = new Map(saved.equity || []);
            knownTrades = new Map(saved.trades || []);
          }
        }
      } catch (_) { /* Storage can be unavailable in private windows. */ }
    }
    const count = finite(data.trade_count) ?? (Array.isArray(data.trades) ? data.trades.length : 0);
    if (Array.isArray(data.trade_history) && data.trade_history_complete) {
      knownTrades = new Map(data.trade_history.map((t, i) => [String(t.tick) + ':' + i, t]));
    } else if (Array.isArray(data.trades)) {
      const offset = Math.max(0, count - data.trades.length);
      data.trades.forEach((t, i) => knownTrades.set(String(offset + i), t));
    }
    if (capital !== null) {
      equity.set(0, start);
      if (Array.isArray(data.equity_history) && data.equity_history.length) {
        equity = new Map(data.equity_history.filter(p => finite(p.tick) !== null && finite(p.capital) !== null)
          .map(p => [Number(p.tick), Number(p.capital)]));
      }
      equity.set(tick, capital);
    }
    let points = [...equity.entries()].sort((a, b) => a[0] - b[0]).map(([t, c]) => ({tick: t, capital: c}));
    if (points.length > 5000) {
      points = points.slice(-5000);
      equity = new Map(points.map(p => [p.tick, p.capital]));
    }
    const previousPoints = chartState.points;
    chartState = {points, trades: [...knownTrades.values()], start, from: previousPoints[previousPoints.length - 1]};
    const signature = tick + ':' + capital + ':' + points.length + ':' + count;
    if (signature !== chartSignature || reset) {
      chartSignature = signature;
      if (chartFrame) cancelAnimationFrame(chartFrame);
      clearTimeout(chartTimer);
      if (initialized && !reset && !reducedMotion.matches && chartState.from && tick !== lastTick) {
        chartProgress = 0;
        const began = performance.now();
        const step = now => {
          chartProgress = Math.min(1, (now - began) / 400);
          drawChart();
          chartFrame = chartProgress < 1 ? requestAnimationFrame(step) : 0;
        };
        chartFrame = requestAnimationFrame(step);
        chartTimer = setTimeout(() => {
          if (chartFrame) cancelAnimationFrame(chartFrame);
          chartFrame = 0;
          if (chartProgress < 1) {
            chartProgress = 1;
            drawChart();
          }
        }, 450);
      } else {
        chartProgress = 1;
        chartFrame = 0;
        drawChart();
      }
    }
    if (tick !== lastTick || reset) {
      try {
        localStorage.setItem('lyta-dashboard-history', JSON.stringify({
          lastTick: tick, start, count,
          equity: points.slice(-1500).map(p => [p.tick, p.capital]),
          trades: [...knownTrades.entries()].slice(-1500)
        }));
      } catch (_) { /* The in-memory series remains available. */ }
    }
    return points;
  }

  function setSession(text, active) {
    setText($('session-text'), text);
    setClass($('session-status'), active ? 'active' : '');
  }
  function updateClock() {
    setText($('clock'), new Date().toLocaleTimeString('en-US', {hour12: false}));
  }

  function updateDashboard(data) {
    if (!data || data.error) return;
    if (data.dashboard_view && typeof data.dashboard_view === 'object') data = data.dashboard_view;
    else {
      const savedEquity = data.dashboard_normalized ? null : finite(data.equity);
      if (savedEquity !== null) data = {...data, capital: savedEquity, net_pnl: savedEquity - (finite(data.starting_capital) ?? 100), net_pnl_pct: (savedEquity / (finite(data.starting_capital) || 100) - 1) * 100};
    }
    const tick = finite(data.tick_count) ?? finite(data.ticks) ?? 0;
    const count = finite(data.trade_count) ?? (Array.isArray(data.trades) ? data.trades.length : 0);
    const reset = initialized && ((lastTick !== null && tick < lastTick) || (lastCount !== null && count < lastCount));
    const start = finite(data.starting_capital) ?? 100;
    const capital = finite(data.capital);
    const pnl = finite(data.net_pnl) ?? (capital !== null ? capital - start : null);
    if (reset) {
      for (const state of tweens.values()) {
        if (state.frame) cancelAnimationFrame(state.frame);
        if (state.timer) clearTimeout(state.timer);
      }
      tweens.clear();
    }
    if (pnl !== null) {
      tween('net-pnl', pnl, v => money(v, true), 'num', true);
      const pct = finite(data.net_pnl_pct) ?? (start ? pnl / start * 100 : 0);
      tween('net-pnl-pct', pct, v => (v > 0 ? '+' : '') + v.toFixed(2) + '%', 'num', true);
      if (initialized && lastPnl !== null && pnl !== lastPnl && !reducedMotion.matches) {
        const color = pnl > lastPnl ? 'rgba(34,197,94,.35)' : 'rgba(239,68,68,.35)';
        $('net-pnl').animate([{textShadow: '0 0 18px ' + color}, {textShadow: '0 0 0 transparent'}],
          {duration: 700, easing: 'ease-out'});
      }
      lastPnl = pnl;
    }
    if (capital !== null) tween('capital', capital, v => money(v), 'num');
    for (const [key, source] of [['cash','dashboard_cash'],['realized','dashboard_realized'],['unrealized','dashboard_unrealized']]) {
      const value = finite(data[source]);
      portfolioElements[key].wrap.hidden = value === null;
      if (value !== null) tween(portfolioElements[key].id, value, v => money(v, key !== 'cash'), 'num', key !== 'cash');
    }
    setText($('start-capital'), 'start ' + (Number.isInteger(start) ? '$' + start.toLocaleString('en-US') : money(start)));

    const banner = $('data-banner');
    const disclosure = data.pnl_model === 'market' || data.mark_to_market
      ? 'Trades and PnL are simulated at observed market prices.'
      : 'Trades and PnL are simulated with model returns.';
    if (data.data_source === 'dexscreener') {
      setText(banner, data.mark_to_market
        ? 'PAPER TRADING | REAL DEX DATA from DexScreener (Solana). Risk scores are estimates; ' + disclosure.charAt(0).toLowerCase() + disclosure.slice(1)
        : 'PAPER TRADING | REAL DEX DATA from DexScreener (Solana). Risk scores are estimates; trades and PnL are simulated with model returns.');
    } else if (data.data_source === 'synthetic') {
      setText(banner, 'PAPER TRADING | SYNTHETIC MARKET DATA' +
        (data.data_fallback_reason ? ' | Live DEX data unavailable, using fallback. ' : '. ') + disclosure);
    } else {
      setText(banner, 'PAPER TRADING | ' + (tick ? 'Data source not reported. ' : 'Waiting for data. ') + disclosure);
    }
    setClass(banner, data.data_source === 'synthetic' ? 'synthetic' : '');

    setText($('asset'), ticker(data.asset));
    $('asset').title = ticker(data.asset);
    setText($('signal-asset'), ticker(data.asset));
    tween('ticks', tick, integer);
    const positions = Array.isArray(data.dashboard_positions) && data.show_positions
      ? data.dashboard_positions.length
      : Array.isArray(data.positions) ? data.positions.length : finite(data.positions);
    if (positions !== null) tween('positions', positions, integer);
    tween('trade-count', count, integer);
    tween('total-votes', finite(data.total_votes) ?? 0, integer);
    setText($('last-update'), data.last_update || '');

    const points = updateHistory(data, reset);
    let peak = start, maxDrawdown = 0;
    for (const p of points) {
      peak = Math.max(peak, p.capital);
      if (peak > 0) maxDrawdown = Math.max(maxDrawdown, (peak - p.capital) / peak * 100);
    }
    const metrics = {};
    if (count > 0 && points.length > 1 && capital !== null) {
      metrics.drawdown = peak > 0 ? (peak - capital) / peak * 100 : 0;
      metrics.max_drawdown = maxDrawdown;
    }
    const allTrades = data.trade_history_complete && Array.isArray(data.trade_history)
      ? data.trade_history : Array.isArray(data.trades) ? data.trades : [];
    const pnls = allTrades.map(t => finite(t.pnl_usd)).filter(v => v !== null);
    if (count >= 5 && pnls.length === count) {
      metrics.win_rate = pnls.filter(p => p > 0).length / pnls.length * 100;
      metrics.expectancy = pnls.reduce((a, b) => a + b, 0) / pnls.length;
    }
    const finalMetrics = data.dashboard_metrics || metrics;
    optionalMetric('drawdown', finalMetrics.drawdown, v => v.toFixed(2) + '%');
    optionalMetric('max-drawdown', finalMetrics.max_drawdown, v => v.toFixed(2) + '%');
    optionalMetric('win-rate', finalMetrics.win_rate, v => v.toFixed(1) + '%');
    optionalMetric('expectancy', finalMetrics.expectancy, v => money(v, true));

    const agents = getAgents(data);
    renderAgents(agents);
    renderVotes(data, agents);
    const decision = plainDecision(data.last_decision);
    setText($('last-decision'), decision ? 'Last decision: ' + decision : '');
    $('last-decision').title = decision;
    renderTrades(data, reset);
    renderPositions(data);

    const updated = Date.parse(data.updated_at || '');
    const maxAge = Math.max(60, Number(data.interval || 10) * 3 + 30) * 1000;
    const stale = data.session_running && Number.isFinite(updated) && Date.now() - updated > maxAge;
    setSession(stale ? 'Session STALE' : data.session_running
      ? (data.trading_paused ? 'Session PAUSED' : 'Session ACTIVE') : 'Session STOPPED',
      Boolean(data.session_running && !stale && !data.trading_paused));
    updateClock();
    lastTick = tick;
    lastCount = count;
    initialized = true;
  }

  // Poll without overlapping requests, and abort a request that stalls.
  async function refreshDashboard() {
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 4000);
    try {
      const r = await fetch('/api/state', {cache: 'no-store', signal: controller.signal});
      if (!r.ok) throw new Error('HTTP ' + r.status);
      const data = await r.json();
      if (!data || data.error) throw new Error((data && data.error) || 'Empty state');
      updateDashboard(data);
      if (document.title.endsWith(' [STALE DATA]')) document.title = document.title.slice(0, -13);
    } catch (err) {
      console.error('Dashboard refresh failed', err);
      if (!document.title.endsWith(' [STALE DATA]')) document.title += ' [STALE DATA]';
      setSession('Disconnected, retrying', false);
    } finally {
      clearTimeout(timeout);
      setTimeout(refreshDashboard, 2000);
    }
  }

  updateClock();
  setInterval(updateClock, 1000);
  new ResizeObserver(() => drawChart()).observe($('chart-wrap'));
  refreshDashboard();
</script>
</body>
</html>
"""


def _pick(source: dict, *keys, default=None):
    for key in keys:
        value = source.get(key)
        if value is not None:
            return value
    return default


def _records(value) -> list | None:
    if isinstance(value, list):
        return value
    if isinstance(value, dict):
        return [
            {"token": key, **item} if isinstance(item, dict) else item
            for key, item in value.items()
        ]
    return None


def _display_time(value):
    if value is None:
        return ""
    text = str(value)
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        try:
            stamp = float(value)
            if stamp > 1e12:
                stamp /= 1000
            return datetime.fromtimestamp(stamp).strftime("%H:%M:%S")
        except (ValueError, OverflowError, OSError):
            return ""
    if "T" in text and len(text) >= 19:
        return text.split("T", 1)[1][:8]
    return text


def _exit_reason(value) -> str:
    text = str(value or "").strip()
    key = re.sub(r"[\s-]+", "_", text.lower())
    names = {
        "tp": "Take profit", "take_profit": "Take profit",
        "sl": "Stop loss", "stop_loss": "Stop loss", "stop": "Stop loss",
        "time": "Time exit", "time_exit": "Time exit", "timeout": "Time exit",
        "time_limit": "Time exit", "max_hold": "Time exit",
        "max_hold_time": "Time exit", "trailing_stop": "Trailing stop", "trailing": "Trailing stop",
    }
    return names.get(key, text.replace("_", " "))


def normalize_dashboard_data(data: dict) -> dict:
    """Adapt current and earlier runner snapshots for display only."""
    view = dict(data)
    marked = (
        "open_positions" in data or "closed_trades" in data
        or _number(data.get("equity")) is not None
    )
    view["mark_to_market"] = marked
    capital = _number(data.get("equity"), _number(data.get("capital")))
    starting = _number(
        _pick(data, "starting_capital", "initial_capital", "starting_equity", "initial_equity"),
        100.0,
    )
    view["starting_capital"] = starting
    if capital is not None:
        view["capital"] = capital
    if marked and capital is not None:
        pnl = capital - starting
        view["net_pnl"] = pnl
        view["net_pnl_pct"] = pnl / starting * 100 if starting else 0.0

    ticks = data.get("ticks")
    if isinstance(ticks, list):
        ticks = data.get("tick_count", data.get("tick", len(ticks)))
    if ticks is None:
        ticks = _pick(data, "tick_count", "tick", default=0)
    view["ticks"] = int(_number(ticks, 0) or 0)

    positions = _records(data.get("open_positions"))
    if positions is None and isinstance(data.get("positions"), (list, dict)):
        positions = _records(data["positions"])
    normalized_positions = []
    if positions is not None:
        for index, item in enumerate(positions):
            if not isinstance(item, dict):
                continue
            token = _pick(item, "symbol", "ticker", "token", "asset", default="")
            entry = _number(_pick(item, "entry", "entry_price", "price"))
            current = _number(_pick(item, "current_price", "current", "mark_price", "last_price"))
            size = _number(_pick(item, "size", "size_usd", "cost", "notional"))
            unrealized = _number(_pick(item, "unrealized_pnl", "unrealized_pnl_usd", "unrealized", "pnl_usd"))
            pct = _number(_pick(item, "unrealized_pnl_pct", "pnl_pct", "return_pct"))
            side = str(item.get("side") or "LONG").upper()
            if pct is None and entry is not None and entry > 0 and current is not None:
                pct = (current - entry) / entry * 100
                if side == "SHORT":
                    pct = -pct
            if unrealized is None and pct is not None and size is not None:
                unrealized = size * pct / 100
            if pct is None and unrealized is not None and size:
                pct = unrealized / size * 100
            normalized_positions.append({
                "id": str(_pick(item, "id", "position_id", default=f"{token}:{index}")),
                "symbol": str(token), "entry": entry, "current_price": current,
                "size": size, "unrealized_pnl": unrealized,
                "unrealized_pnl_pct": pct, "side": side,
                "take_profit": _number(_pick(item, "take_profit", "tp", "tp_price")),
                "stop_loss": _number(_pick(item, "stop_loss", "sl", "sl_price")),
                "time": _display_time(_pick(item, "entry_time", "opened_at", "time")),
                "entry_tick": _number(item.get("entry_tick")),
            })
        view["positions"] = len(normalized_positions)
    entry_times = {}
    series_data = data.get("equity_series")
    if isinstance(series_data, list):
        for point in series_data:
            if isinstance(point, dict) and point.get("time"):
                point_tick = _number(point.get("tick"))
                if point_tick is not None:
                    entry_times[point_tick] = _display_time(point["time"])
    for position in normalized_positions:
        if not position["time"] and position["entry_tick"] is not None:
            position["time"] = entry_times.get(position["entry_tick"], "")
    view["dashboard_positions"] = normalized_positions
    view["show_positions"] = positions is not None or marked

    cash = _number(data.get("cash"))
    realized = _number(_pick(data, "realized_pnl", "realized_pnl_usd"))
    unrealized_total = _number(_pick(data, "unrealized_pnl", "unrealized_pnl_usd"))
    if unrealized_total is None and positions is not None:
        amounts = [p["unrealized_pnl"] for p in normalized_positions]
        if all(a is not None for a in amounts):
            unrealized_total = sum(amounts)
    view["dashboard_cash"] = cash
    view["dashboard_realized"] = realized
    view["dashboard_unrealized"] = unrealized_total

    closed = _records(data.get("closed_trades"))
    if closed is not None:
        trades = []
        for item in closed:
            if not isinstance(item, dict):
                continue
            trade = dict(item)
            trade["symbol"] = str(_pick(item, "symbol", "ticker", "token", "asset", default=""))
            trade["price"] = _number(_pick(item, "entry", "entry_price", "price"))
            trade["exit_price"] = _number(_pick(item, "exit", "exit_price"))
            trade["pnl_usd"] = _number(_pick(item, "pnl_usd", "pnl", "realized_pnl", "net_pnl"))
            pct = _number(_pick(item, "pnl_pct", "return_pct", "realized_pnl_pct"))
            entry, exit_price = trade["price"], trade["exit_price"]
            if pct is None and entry and exit_price is not None:
                pct = (exit_price - entry) / entry * 100
                if str(item.get("side", "")).upper() == "SHORT":
                    pct = -pct
            size = _number(_pick(item, "size", "size_usd", "notional"))
            if pct is None and size and trade["pnl_usd"] is not None:
                pct = trade["pnl_usd"] / size * 100
            trade["pnl_pct"] = pct
            trade["size"] = size
            trade["time"] = _display_time(_pick(item, "exit_time", "closed_at", "time", "timestamp", "closed_time"))
            tick = _number(_pick(item, "exit_tick", "closed_tick", "tick_closed", "tick"))
            trade["tick"] = int(tick) if tick is not None else None
            trade["exit_reason"] = _exit_reason(_pick(item, "exit_reason", "reason", default=""))
            trades.append(trade)
        if len(trades) > 1:
            first = [t.get("tick") for t in trades]
            known = [t for t in first if t is not None]
            if len(known) == len(trades) and known[0] > known[-1] and all(
                known[i] >= known[i + 1] for i in range(len(known) - 1)
            ):
                trades.reverse()
        count = _number(_pick(data, "closed_count", "closed_trade_count", "closed_trades_count"))
        if count is None:
            old_count = _number(data.get("trade_count"))
            # Prefer the closed list unless an explicit total describes a longer history.
            count = len(trades)
            if old_count is not None and old_count > len(trades) and data.get("trades") == data.get("closed_trades"):
                count = old_count
        view["trades"] = trades
        view["trade_count"] = max(int(count), len(trades))
        view.pop("trade_history", None)
        if view["trade_count"] == len(trades):
            view["trade_history"] = trades
        if realized is None and view["trade_count"] == len(trades):
            amounts = [t["pnl_usd"] for t in trades]
            if all(a is not None for a in amounts):
                view["dashboard_realized"] = sum(amounts)

    series = None
    for key in ("equity_series", "equity_per_tick", "equity_curve", "equity_history"):
        if isinstance(data.get(key), list):
            series = data[key]
            break
    if series is None and isinstance(data.get("tick_history"), list):
        candidate = data["tick_history"]
        if any(isinstance(p, dict) and _number(p.get("equity")) is not None for p in candidate):
            series = candidate
    normalized_series = []
    if series is not None:
        for index, point in enumerate(series):
            tick = index
            value = None
            if isinstance(point, dict):
                value = _number(_pick(point, "equity", "capital", "value"))
                tick_value = _number(_pick(point, "tick", "t", default=index))
                tick = int(tick_value or 0)
            elif isinstance(point, (list, tuple)) and len(point) >= 2:
                t = _number(point[0])
                tick = int(t or 0)
                value = _number(point[1])
            else:
                value = _number(point)
            if value is not None:
                normalized_series.append({"tick": tick, "capital": value})
        if normalized_series and series and not isinstance(series[0], (dict, list, tuple)):
            # Numeric series may start at tick 1 rather than at the initial balance.
            first_tick = view["ticks"] - len(series) + 1
            if first_tick > 0:
                for index, point in enumerate(normalized_series):
                    point["tick"] = first_tick + index
        view["equity_history"] = normalized_series
    view["authoritative_equity"] = marked and bool(normalized_series)

    for key in ("per_agent_votes", "agent_votes"):
        votes = data.get(key)
        if isinstance(votes, dict) and votes:
            bots = []
            for ident, vote in votes.items():
                item = dict(vote) if isinstance(vote, dict) else {}
                item["bot"] = str(ident)
                item["side"] = vote if isinstance(vote, str) else _pick(item, "vote", "side", "action", default="")
                bots.append(item)
            bots = [b for b in bots if not isinstance(b["side"], (int, float))]
            if bots:
                view["bots"] = bots
                break
        elif isinstance(votes, list) and votes:
            bots = []
            for vote in votes:
                if not isinstance(vote, dict):
                    continue
                ident = _pick(vote, "bot", "id", "agent", "agent_id")
                if ident:
                    bots.append({**vote, "bot": str(ident), "side": _pick(vote, "vote", "side", "action", default="")})
            if bots:
                view["bots"] = bots
                break

    if view.get("total_votes") is None:
        bots = view.get("bots")
        if isinstance(bots, list) and bots:
            view["total_votes"] = len(bots)
    view["dashboard_normalized"] = True
    return view


ROOT_DIR = Path(__file__).resolve().parent
VOTE_KINDS = ("buy", "sell", "pass", "hold", "stand_down")
AGENT_IDS = {
    "SCOUT": "lyta-grok-desk-scout",
    "FILTER": "lyta-grok-desk-filter",
    "ANALYST": "lyta-grok-desk-analyst",
    "DEV_WATCH": "lyta-grok-desk-pumpchaser",
    "CONVICTION": "lyta-grok-desk-conviction",
    "MOMENTUM": "lyta-grok-desk-momentum",
    "SCALPER": "lyta-grok-desk-scalper",
    "CONTRARIAN": "lyta-grok-desk-contrarian",
    "TREND": "lyta-grok-desk-trend",
    "RESEARCHER": "lyta-grok-desk-researcher",
    "PORTFOLIO": "lyta-grok-desk-portfolio",
    "EXECUTOR": "lyta-grok-desk-executor",
}
IMAGE_TYPES = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".gif": "image/gif",
    ".svg": "image/svg+xml",
}


def _number(value, default=None):
    try:
        result = float(value)
    except (TypeError, ValueError):
        return default
    return result if math.isfinite(result) else default


def _read_json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, ValueError):
        return None


def _agent_key(value) -> str:
    key = re.sub(r"[^A-Z0-9]+", "_", str(value or "").upper()).strip("_")
    if key.startswith("LYTA_GROK_DESK_"):
        key = key[len("LYTA_GROK_DESK_"):]
    return "DEV_WATCH" if key == "PUMPCHASER" else key


class AgentDirectory:
    """Read display names and local avatars without changing agent configuration."""

    def __init__(self, root: Path = ROOT_DIR, openbot_home: Path | None = None):
        self.root = root
        self.openbot_home = openbot_home
        self._installer_stamp = None
        self._installer_agents: dict[str, dict] = {}
        self._installer_original = {
            "SCOUT": "LYTA Scout",
            "FILTER": "LYTA Filter",
            "ANALYST": "LYTA Analyst",
            "DEV_WATCH": "LYTA Pumpchaser",
            "CONVICTION": "LYTA Conviction",
            "MOMENTUM": "LYTA Momentum",
            "SCALPER": "LYTA Scalper",
            "CONTRARIAN": "LYTA Contrarian",
            "TREND": "LYTA Trend",
            "RESEARCHER": "LYTA Researcher",
            "PORTFOLIO": "LYTA Portfolio",
            "EXECUTOR": "LYTA Executor",
        }

    def _metadata(self, source: dict) -> dict:
        result = {}
        for field in ("display_name", "name", "title"):
            if isinstance(source.get(field), str) and source[field].strip():
                result["name"] = source[field].strip()
                break
        for field in ("avatar", "avatar_path", "avatar_url", "image"):
            if isinstance(source.get(field), str) and source[field].strip():
                result["avatar"] = source[field].strip()
                break
        return result

    def _collect(self, value, result: dict, depth: int = 0):
        if depth > 3:
            return
        if isinstance(value, (tuple, list)):
            if (
                len(value) >= 2
                and isinstance(value[0], str)
                and isinstance(value[1], str)
                and value[0].startswith("lyta-grok-desk-")
            ):
                result[_agent_key(value[0])] = {"name": value[1]}
                return
            for item in value:
                self._collect(item, result, depth + 1)
        elif isinstance(value, dict):
            ident = value.get("id") or value.get("bot") or value.get("agent_id")
            if ident and _agent_key(ident) in AGENT_IDS:
                result[_agent_key(ident)] = self._metadata(value)
                return
            for key, item in value.items():
                agent = _agent_key(key)
                if agent in AGENT_IDS:
                    if isinstance(item, dict):
                        result[agent] = self._metadata(item)
                    elif isinstance(item, str):
                        result[agent] = {"name": item}
                    elif isinstance(item, (list, tuple)) and item and isinstance(item[0], str):
                        result[agent] = {"name": item[0]}
                else:
                    self._collect(item, result, depth + 1)

    def _installer(self) -> dict:
        path = self.root / "scripts" / "install_openbot_desk.py"
        try:
            stat = path.stat()
        except OSError:
            return {}
        stamp = (stat.st_mtime_ns, stat.st_size)
        if stamp != self._installer_stamp:
            found: dict[str, dict] = {}
            try:
                tree = ast.parse(path.read_text(encoding="utf-8"))
                for node in tree.body:
                    if not isinstance(node, (ast.Assign, ast.AnnAssign)):
                        continue
                    targets = node.targets if isinstance(node, ast.Assign) else [node.target]
                    names = [t.id for t in targets if isinstance(t, ast.Name)]
                    if not any("AGENT" in n.upper() for n in names) or node.value is None:
                        continue
                    try:
                        value = ast.literal_eval(node.value)
                    except (ValueError, TypeError, SyntaxError):
                        continue
                    self._collect(value, found)
            except (OSError, UnicodeDecodeError, SyntaxError):
                return self._installer_agents
            self._installer_agents = found
            self._installer_stamp = stamp
        return self._installer_agents

    def _installed(self, agent: str) -> tuple[dict, Path | None]:
        if self.openbot_home is None:
            return {}, None
        folder = self.openbot_home / "agents" / AGENT_IDS.get(agent, "")
        try:
            text = (folder / "AGENT.md").read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            return {}, None
        fields = {}
        if text.startswith("---"):
            for line in text.splitlines()[1:]:
                if line.strip() == "---":
                    break
                match = re.match(r"^(name|display_name|avatar|avatar_path|image):\s*(.+)$", line)
                if match:
                    fields[match.group(1)] = match.group(2).strip().strip("\"'")
        result = self._metadata(fields)
        # Installer changes take effect before the next OpenBot reinstall.
        if result.get("name") == self._installer_original.get(agent):
            result.pop("name", None)
        if not result.get("avatar"):
            for suffix in IMAGE_TYPES:
                candidate = folder / ("avatar" + suffix)
                if candidate.is_file():
                    result["avatar"] = str(candidate)
                    break
        return result, folder

    def resolve(self, data: dict) -> tuple[list[dict], dict[str, Path]]:
        entries: list[dict] = []
        votes = data.get("votes") if isinstance(data.get("votes"), dict) else {}
        bots = data.get("bots") if isinstance(data.get("bots"), list) else []
        if bots:
            for bot in bots:
                if isinstance(bot, dict) and (bot.get("bot") or bot.get("id")):
                    item = dict(bot)
                    item["id"] = str(bot.get("bot") or bot.get("id"))
                    vote = bot.get("side", votes.get(item["id"], ""))
                    item["vote"] = vote.get("side", "") if isinstance(vote, dict) else vote
                    entries.append(item)
        else:
            for key, value in votes.items():
                if isinstance(value, (int, float)):
                    continue
                item = dict(value) if isinstance(value, dict) else {}
                item["id"] = str(key)
                item["vote"] = item.get("side", item.get("vote", "")) if item else value
                entries.append(item)

        overrides: dict[str, dict] = {}
        extra = data.get("agents")
        if isinstance(extra, list):
            for item in extra:
                if isinstance(item, dict):
                    ident = item.get("bot") or item.get("id") or item.get("agent_id")
                    if ident:
                        overrides[_agent_key(ident)] = self._metadata(item)
        elif isinstance(extra, dict):
            for ident, item in extra.items():
                if isinstance(item, dict):
                    overrides[_agent_key(ident)] = self._metadata(item)
                elif isinstance(item, str):
                    overrides[_agent_key(ident)] = {"name": item}

        installer = self._installer()
        profiles: dict[str, dict] = {}
        profile_data = _read_json(self.root / "lyta-grok-desk" / "agent_profiles.json")
        self._collect(profile_data, profiles)

        mapping = _read_json(self.root / "dashboard_agents.json")
        if not isinstance(mapping, dict):
            mapping = {}
        mapped: dict[str, dict] = {}
        self._collect(mapping, mapped)

        agents = []
        files: dict[str, Path] = {}
        for entry in entries:
            ident = entry["id"]
            key = _agent_key(ident)
            installed, folder = self._installed(key)
            repo = dict(installer.get(key, {}))
            if repo.get("name") == self._installer_original.get(key):
                repo.pop("name", None)
            meta = {"name": ident.replace("_", " ").title()}
            for layer in (installed, repo, profiles.get(key, {}), mapped.get(key, {}), self._metadata(entry),
                          overrides.get(key, {})):
                meta.update(layer)

            avatar = meta.get("avatar", "")
            if not avatar:
                slug = AGENT_IDS.get(key, ident.lower())
                for directory in (
                    self.root / "assets" / "agents",
                self.root / "lyta-grok-desk" / "openbot" / "avatars",
                    self.root / "lyta-grok-desk" / "avatars",
                    self.root / "assets" / "avatars",
                ):
                    for stem in dict.fromkeys((ident, ident.lower(), slug)):
                        for suffix in IMAGE_TYPES:
                            candidate = directory / (stem + suffix)
                            if candidate.is_file():
                                avatar = str(candidate)
                                break
                        if avatar:
                            break
                    if avatar:
                        break

            served = ""
            if avatar:
                if re.match(r"^https?://", avatar, re.IGNORECASE) or re.match(
                    r"^data:image/(png|jpeg|webp|gif);base64,", avatar, re.IGNORECASE
                ):
                    served = avatar
                else:
                    raw = Path(avatar).expanduser()
                    candidates = [raw] if raw.is_absolute() else [self.root / raw]
                    if folder is not None and not raw.is_absolute():
                        candidates.append(folder / raw)
                    for candidate in candidates:
                        try:
                            resolved = candidate.resolve()
                            allowed = resolved.is_relative_to(self.root.resolve()) or (
                                folder is not None and resolved.is_relative_to(folder.resolve())
                            )
                            if allowed and resolved.is_file() and resolved.suffix.lower() in IMAGE_TYPES:
                                safe = re.sub(r"[^A-Za-z0-9_-]", "_", ident)
                                files[safe] = resolved
                                stamp = resolved.stat().st_mtime_ns
                                served = f"/avatars/{safe}?v={stamp}"
                                break
                        except OSError:
                            continue
            agents.append({
                "id": ident,
                "name": meta["name"],
                "avatar": served,
                "vote": str(entry.get("vote") or ""),
            })
        return agents, files


class DashboardHistory:
    """Accumulate display history in memory, separate from the runner's state."""

    def __init__(self, cache: Path | None = None, seed: Path | None = None,
                 log: Path | None = None):
        self.cache = cache
        self.seed = seed
        self.log = log
        self._initialized = False
        self.reset()

    def reset(self):
        self.trades: dict[int, dict] = {}
        self.points: dict[int, float] = {}
        self.ticks = 0
        self.trade_count = 0
        self.starting = None
        self._log_points: dict[int, float] = {}
        self._log_signature = None
        self._last_saved = None

    def _merge(self, data: dict):
        count = int(_number(data.get("trade_count"), 0) or 0)
        full = data.get("trade_history")
        if isinstance(full, list):
            for index, trade in enumerate(full):
                if isinstance(trade, dict):
                    self.trades[index] = dict(trade)
        elif isinstance(data.get("trades"), list):
            trades = data["trades"]
            offset = max(0, count - len(trades))
            for index, trade in enumerate(trades):
                if isinstance(trade, dict):
                    self.trades[offset + index] = dict(trade)
        for key in ("equity_history", "tick_history"):
            series = data.get(key)
            if isinstance(series, list):
                for point in series:
                    if not isinstance(point, dict):
                        continue
                    tick = _number(point.get("tick"))
                    capital = _number(point.get("capital"))
                    if tick is not None and capital is not None:
                        self.points[int(tick)] = capital

    def _read_log(self) -> None:
        if self.log is None:
            return
        try:
            stat = self.log.stat()
            signature = (stat.st_size, stat.st_mtime_ns)
            if signature == self._log_signature:
                return
            # Read incrementally; only consume complete lines.
            offset = getattr(self, "_log_offset", 0)
            inode = stat.st_ino
            if offset > stat.st_size or getattr(self, "_log_inode", inode) != inode:
                offset = 0
                self._log_points = {}
            with self.log.open("rb") as handle:
                handle.seek(offset)
                chunk = handle.read()
            end = chunk.rfind(b"\n") + 1
            self._log_offset = offset + end
            self._log_inode = inode
            self._log_signature = signature
        except OSError:
            return
        current = getattr(self, "_log_tick", None)
        for line in chunk[:end].decode("utf-8", errors="replace").splitlines():
            tick_match = re.match(r"^\[\d\d:\d\d:\d\d\] Tick (\d+) ", line)
            if tick_match:
                current = int(tick_match.group(1))
                continue
            cap_match = re.match(r"^\s+Capital: \$([-\d.]+) \| Stand-downs:", line)
            if cap_match and current is not None:
                capital = _number(cap_match.group(1))
                if capital is not None:
                    self._log_points[current] = capital
        self._log_tick = current

    def _compatible(self, saved: dict, data: dict) -> bool:
        if not isinstance(saved, dict):
            return False
        if (_number(saved.get("ticks"), 0) or 0) > (_number(data.get("ticks"), 0) or 0):
            return False
        if (_number(saved.get("trade_count"), 0) or 0) > (
            _number(data.get("trade_count"), 0) or 0
        ):
            return False
        if saved.get("starting_capital") != data.get("starting_capital"):
            return False
        saved_trades = saved.get("trade_history", saved.get("trades", []))
        current = data.get("trades", [])
        if not isinstance(saved_trades, list) or not isinstance(current, list):
            return False
        if not saved_trades:
            return True
        full_offset = 0 if "trade_history" in saved else max(
            0, int(saved.get("trade_count") or 0) - len(saved_trades)
        )
        old = {full_offset + i: t for i, t in enumerate(saved_trades)}
        offset = max(0, int(data.get("trade_count") or 0) - len(current))
        common = [(old[offset + i], t) for i, t in enumerate(current) if offset + i in old]
        return bool(common) and all(
            isinstance(a, dict) and isinstance(b, dict)
            and (a.get("tick"), a.get("time"), a.get("symbol"))
            == (b.get("tick"), b.get("time"), b.get("symbol"))
            for a, b in common
        )

    def _save(self, data: dict):
        if self.cache is None:
            return
        signature = (self.ticks, self.trade_count, data.get("capital"))
        if signature == self._last_saved:
            return
        ordered = [self.trades[i] for i in sorted(self.trades)]
        # Store only contiguous full trade lists under trade_history.
        payload = {
            "ticks": self.ticks,
            "trade_count": self.trade_count,
            "starting_capital": data.get("starting_capital"),
            "capital": data.get("capital"),
            "equity_history": [
                {"tick": tick, "capital": self.points[tick]} for tick in sorted(self.points)
            ],
        }
        if sorted(self.trades) == list(range(self.trade_count)):
            payload["trade_history"] = ordered
            payload["trades"] = ordered
        else:
            suffix = []
            index = self.trade_count - 1
            while index in self.trades:
                suffix.append(self.trades[index])
                index -= 1
            payload["trades"] = list(reversed(suffix))
        try:
            self.cache.parent.mkdir(parents=True, exist_ok=True)
            temp = self.cache.with_name(self.cache.name + ".tmp")
            temp.write_text(json.dumps(payload), encoding="utf-8")
            os.replace(temp, self.cache)
            self._last_saved = signature
        except OSError:
            pass

    def update(self, data: dict) -> dict:
        ticks = _number(data.get("ticks"))
        capital = _number(data.get("capital"))
        starting = _number(data.get("starting_capital"))
        if ticks is None or capital is None or starting is None or starting <= 0:
            return {}
        ticks = int(ticks)
        count = int(_number(data.get("trade_count"), len(data.get("trades") or [])) or 0)
        if not self._initialized:
            self._initialized = True
            for path in (self.seed, self.cache):
                if path is not None:
                    saved = _read_json(path)
                    if isinstance(saved, dict) and self._compatible(saved, data):
                        self._merge(saved)
        if ticks < self.ticks or count < self.trade_count or (
            self.starting is not None and self.starting != starting
        ):
            self.reset()
            self.log = None
        self.ticks = ticks
        self.trade_count = count
        self.starting = starting
        self._merge(data)
        self.trades = {i: t for i, t in self.trades.items() if i < count}
        self.points[0] = starting
        self.points = {t: c for t, c in self.points.items() if t <= ticks}
        self.points[ticks] = capital

        complete = sorted(self.trades) == list(range(count)) and all(
            _number(t.get("pnl_usd")) is not None
            and (_number(t.get("tick")) is not None or data.get("mark_to_market"))
            for t in self.trades.values()
        )
        self._read_log()
        for tick, value in self._log_points.items():
            if 0 < tick <= ticks:
                self.points.setdefault(tick, value)

        trade_equity: dict[int, float] = {}
        if complete:
            running = starting
            by_tick: dict[int, float] = {}
            for index in range(count):
                trade = self.trades[index]
                running += float(trade["pnl_usd"])
                if trade.get("tick") is None:
                    continue
                tick = int(trade["tick"])
                by_tick[tick] = running
                trade_equity[tick] = running
            # Each runner trade opens and closes on one tick. Fill unobserved ticks
            # only when the recorded trades account for the current capital.
            if not data.get("mark_to_market") and abs(running - capital) <= max(0.01, count * 0.0001):
                first_kept = self._first_visible_tick(ticks)
                previous = starting
                for tick in sorted(by_tick):
                    if tick < first_kept:
                        previous = by_tick[tick]
                for tick in range(first_kept, ticks + 1):
                    if tick in by_tick:
                        previous = by_tick[tick]
                    if tick != ticks:
                        self.points.setdefault(tick, previous)
                    elif ticks in by_tick:
                        trade_equity[ticks] = capital

        self._save(data)
        series = sorted(self.points.items())
        peak = starting
        max_dd = 0.0
        for _, value in series:
            peak = max(peak, value)
            if peak > 0:
                max_dd = max(max_dd, (peak - value) / peak * 100)
        metrics = {}
        if len(series) >= 2 and (count > 0 or (data.get("mark_to_market") and ticks > 0)):
            metrics["drawdown"] = (peak - capital) / peak * 100 if peak > 0 else 0.0
            metrics["max_drawdown"] = max_dd
        if complete and count >= 5:
            pnls = [float(self.trades[i]["pnl_usd"]) for i in range(count)]
            metrics["win_rate"] = sum(p > 0 for p in pnls) / count * 100
            metrics["expectancy"] = sum(pnls) / count

        if data.get("mark_to_market"):
            if count >= 5:
                nested = data.get("metrics") if isinstance(data.get("metrics"), dict) else {}
                win = _number(_pick(data, "win_rate", default=nested.get("win_rate")))
                expectancy = _number(_pick(data, "expectancy", default=nested.get("expectancy")))
                if "win_rate" not in metrics and win is not None:
                    # The runner may report a fraction or a percentage; compute from
                    # closed trades whenever they are available.
                    metrics["win_rate"] = win
                if "expectancy" not in metrics and expectancy is not None:
                    metrics["expectancy"] = expectancy
            provided = _number(data.get("max_drawdown"))
            if "max_drawdown" in metrics and provided is not None:
                metrics["max_drawdown"] = max(metrics["max_drawdown"], provided)

        # Bound the response size for continuous sessions while keeping trade ticks.
        visible_start = self._first_visible_tick(ticks)
        visible = [(t, c) for t, c in series if t >= visible_start]
        if len(visible) > 1200:
            step = math.ceil(len(visible) / 1200)
            visible = [
                p for i, p in enumerate(visible)
                if i % step == 0 or i == len(visible) - 1 or p[0] in trade_equity
            ]
            if len(visible) > 2400:
                visible = visible[-2400:]

        result = {
            "equity_history": [{"tick": t, "capital": c} for t, c in visible],
            "dashboard_metrics": metrics,
        }
        if complete:
            result["trade_history"] = [
                self.trades[i] for i in range(count)
                if self.trades[i].get("tick") is None or int(self.trades[i]["tick"]) >= visible_start
            ][-1200:]
            result["trade_history_complete"] = True
        return result

    @staticmethod
    def _first_visible_tick(ticks: int) -> int:
        return 0 if ticks <= 5000 else ticks - 4999


def find_trading_desk() -> str | None:
    """Find trading_desk.py."""
    for p in [Path.cwd(), Path(__file__).parent]:
        candidate = p / "lyta-grok-desk" / "trading_desk.py"
        if candidate.exists():
            return str(candidate)
    current = Path.cwd()
    for _ in range(5):
        if (current / "lyta-grok-desk" / "trading_desk.py").exists():
            return str(current / "lyta-grok-desk" / "trading_desk.py")
        current = current.parent
    return None


def _paper_run_command(paper_run: str) -> list[str]:
    """The exact command the dashboard would hand to the OS."""
    return ["python3", paper_run, "--minutes", "60", "--interval", "10"]


def check_spawn(command: list[str], *, policy: str | Path | None = None):
    """Run the deterministic paper-only guard before launching the runner.

    Returns ``(allowed, decision)``. Fails closed: a missing guard package,
    unreadable policy, or any non-allow decision blocks the launch, so the
    dashboard can never start a runner that the guard did not explicitly allow.
    """
    try:
        from guard.guard import Guard, PolicyError
    except Exception as exc:  # pragma: no cover - broken/partial install
        print(f"⚠️  Guard unavailable ({exc}); refusing to launch unattended.")
        return False, None

    root = Path(__file__).resolve().parent
    env_policy = os.environ.get("LYTA_GUARD_POLICY", "").strip()
    if policy is not None:
        policy_path = Path(policy)
    elif env_policy:
        policy_path = Path(env_policy)
    else:
        policy_path = root / "guard" / "policy.json"
    try:
        # mode="enforce" makes the gate fail-closed: an unmatched command is
        # blocked rather than falling through to the policy's shadow default.
        guard = Guard(
            policy_path,
            mode="enforce",
            audit_path=root / "guard_audit.jsonl",
        )
        decision = guard.check("subprocess", {"command": " ".join(command)})
    except PolicyError as exc:
        print(f"⛔ Guard policy error: {exc}; refusing to launch unattended.")
        return False, None

    return bool(decision.allowed), decision


class TradingDeskServer:
    def __init__(
        self,
        port: int = 8080,
        paper_run: str | None = None,
        attach: bool = False,
        open_browser: bool = True,
        live_data: bool = False,
    ):
        self.attach = attach
        self.open_browser = open_browser
        self.live_data = live_data
        self.port = port
        self.paper_run = paper_run or find_paper_run()
        self.trading_desk = find_trading_desk()
        self.state_file = Path("trading_desk_state.json")
        self._state = {
            "capital": 100.0, "asset": "GOBLIN", "ticks": 0,
            "positions": 0, "total_votes": 0, "last_update": "",
            "session_running": False, "alerts": [],
            "votes": {"buy": 0, "sell": 0, "pass": 0, "hold": 0, "stand_down": 0},
            "bots": [], "error": None
        }
        self._lock = None
        self._display_lock = threading.RLock()
        self._history = DashboardHistory()
        self._agents = AgentDirectory()
        self._avatar_files: dict[str, Path] = {}

    def get_state(self) -> dict:
        if self.state_file.exists():
            try:
                import json
                data = json.loads(self.state_file.read_text())
                if isinstance(data, dict):
                    self._state = data
                    data = dict(data)
                    proc = getattr(self, "_proc", None)
                    if proc is not None and proc.poll() is not None:
                        data["session_running"] = False
                    return data
            except (OSError, UnicodeDecodeError, ValueError):
                pass
            # Keep the last complete snapshot if a write is incomplete.
            return dict(self._state)
        return {
            "capital": 100.0, "asset": "GOBLIN", "ticks": 0,
            "positions": 0, "total_votes": 0, "last_update": "",
            "session_running": False, "alerts": [],
            "votes": {"buy": 0, "sell": 0, "pass": 0, "hold": 0, "stand_down": 0},
            "bots": [], "error": None
        }

    def get_dashboard_state(self) -> dict:
        """Return live state plus read-only display history and agent details."""
        with self._display_lock:
            data = self.get_state()
            if not self.state_file.exists():
                return data
            view = normalize_dashboard_data(data)
            history = self._history.update(view)
            view.update(history)
            agents, files = self._agents.resolve(view)
            self._avatar_files = files
            view["dashboard_agents"] = agents
            manager = {"name": "Performance Manager", "avatar": ""}
            root = self._agents.root
            profiles = _read_json(root / "lyta-grok-desk" / "agent_profiles.json")
            manager_path = root / "assets" / "agents" / "performance-manager.png"
            if isinstance(profiles, list):
                for profile in profiles:
                    if isinstance(profile, dict) and profile.get("slug") == "performance-manager":
                        manager["name"] = str(profile.get("name") or manager["name"])
                        if isinstance(profile.get("avatar"), str) and profile["avatar"]:
                            candidate = (root / profile["avatar"]).resolve()
                            if candidate.is_relative_to(root.resolve()):
                                manager_path = candidate
                        break
            manager_path = manager_path.resolve()
            if (manager_path.is_relative_to(root.resolve()) and manager_path.is_file()
                    and manager_path.suffix.lower() in IMAGE_TYPES):
                files["performance-manager"] = manager_path
                manager["avatar"] = f"/avatars/performance-manager?v={manager_path.stat().st_mtime_ns}"
            view["dashboard_manager"] = manager
            if not view["mark_to_market"]:
                data.update(history)
            data["dashboard_agents"] = agents
            data["dashboard_view"] = {
                k: v for k, v in view.items()
                if k not in ("tick_history", "bots", "alerts")
            }
            return data

    def get_avatar(self, name: str) -> bytes | None:
        if name not in self._avatar_files:
            self.get_dashboard_state()
        path = self._avatar_files.get(name)
        if path is None:
            return None
        try:
            return path.read_bytes()
        except OSError:
            return None

    def update_state(self, updates: dict):
        """Write state to JSON file for web server consumption."""
        import json
        state = self.get_state()
        state.update(updates)
        state["last_update"] = datetime.now().strftime("%H:%M:%S")
        self.state_file.write_text(json.dumps(state, indent=2))

    def render_dashboard(self) -> str:
        return DASHBOARD_HTML

    def start(self):
        if not self.paper_run:
            print("⚠️  Could not find paper_run.py. Running without live updates.")
        if not self.trading_desk:
            print("⚠️  Could not find trading_desk.py")

        print("=" * 56)
        print("  LYTA Trading Desk Web Server")
        print("=" * 56)
        print(f"  Paper runner: {self.paper_run or 'not found'}")
        print(f"  Dashboard:    http://localhost:{self.port}")
        print(f"  State API:    http://localhost:{self.port}/api/state")
        print(f"  Docs:         http://localhost:{self.port}/trading_desk.html")
        print("=" * 56)
        print("  Press Ctrl+C to stop.")
        print()

        # Launch the paper runner in a background thread if found
        if self.paper_run or self.attach:
            import subprocess

            command = _paper_run_command(self.paper_run or str(Path(__file__).with_name("paper_run.py")))
            if self.live_data:
                command.append("--live-data")
            allowed, decision = check_spawn(command)
            if not allowed:
                print("  → ⛔ Blocked by the paper-only guard. Runner not started.")
                if decision is not None:
                    print(
                        f"     rule={decision.rule_id} level={decision.level} :: "
                        f"{decision.message}"
                    )
                raise SystemExit(1)
            print(
                f"  → Guard approved: "
                f"{', '.join(decision.matched_rules) if decision else 'allow'}"
            )
            if self.attach:
                print("  → Attached to an existing paper runner.")
                self._serve()
                return
            print(f"  → Launching paper runner: {' '.join(command)}")
            print()
            # Use Popen with new session so Ctrl+C doesn't propagate
            proc = subprocess.Popen(
                command,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
                env={**os.environ, "PYTHONUNBUFFERED": "1"}
            )
            # Stream output to console
            import threading

            def stream_output():
                for line in proc.stdout:
                    print(line, end="")
                    sys.stdout.flush()

            threading.Thread(target=stream_output, daemon=True).start()
            self._proc = proc

        self._serve()

    def _serve(self):
        try:
            # Simple HTTP server
            import threading
            from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

            class Handler(BaseHTTPRequestHandler):
                # Close idle browser preconnections instead of holding a worker.
                timeout = 5

                def do_GET(self):
                    path = self.path.split('?')[0]
                    try:
                        if path == '/':
                            self.serve_dashboard()
                        elif path == '/trading_desk.html':
                            self.send_file('trading_desk.html')
                        elif path == '/api/state':
                            self.send_json(self.server.desk.get_dashboard_state())
                        elif path.startswith('/avatars/'):
                            name = path[len('/avatars/'):]
                            content = self.server.desk.get_avatar(name)
                            file = self.server.desk._avatar_files.get(name)
                            if content is None or file is None:
                                self.send_error(404)
                            else:
                                self.send_body(content, IMAGE_TYPES[file.suffix.lower()])
                        else:
                            self.send_error(404)
                    except (BrokenPipeError, ConnectionResetError, TimeoutError):
                        self.close_connection = True

                def send_body(self, body: bytes, content_type: str):
                    self.send_response(200)
                    self.send_header('Content-Type', content_type)
                    self.send_header('Content-Length', str(len(body)))
                    self.send_header('Cache-Control', 'no-store')
                    self.end_headers()
                    self.wfile.write(body)

                def serve_dashboard(self):
                    self.send_body(DASHBOARD_HTML.encode('utf-8'), 'text/html; charset=utf-8')

                def send_file(self, filename):
                    try:
                        content = Path(filename).read_bytes()
                    except FileNotFoundError:
                        self.send_error(404)
                        return
                    self.send_body(content, 'text/html; charset=utf-8')

                def send_json(self, data):
                    import json
                    self.send_body(json.dumps(data).encode('utf-8'), 'application/json')

                def log_message(self, fmt, *args):
                    pass  # Suppress logs

            # Attach server to desk for access from handler
            class Server(ThreadingHTTPServer):
                daemon_threads = True
                allow_reuse_address = True

                def __init__(self, *args, **kwargs):
                    super().__init__(*args, **kwargs)
                    self.desk = self.__dict__.get('desk', self)

            # Create server with desk reference
            server = Server(('127.0.0.1', self.port), Handler)
            server.desk = self
            self._server = server

            print(f"  Server running at http://localhost:{self.port}")
            print("  Open in your browser to see the live trading desk.")
            print()
            if self.open_browser:
                # Open after serve_forever starts so the browser never blocks listening.
                timer = threading.Timer(
                    0.2, webbrowser.open, args=(f"http://localhost:{self.port}",)
                )
                timer.daemon = True
                timer.start()

            # Run
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                print("\n\nShutting down...")
                if hasattr(server, 'desk') and hasattr(server.desk, '_proc'):
                    server.desk._proc.terminate()
                server.server_close()
        except Exception as e:
            print(f"❌ Error: {e}")
            import traceback
            traceback.print_exc()
            raise SystemExit(1) from e


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="LYTA Trading Desk Web Server")
    parser.add_argument("--port", "-P", type=int, default=8080, help="Port to listen on")
    parser.add_argument("--paper-run", "-p", type=str, help="Path to paper_run.py")
    parser.add_argument("--no-open", action="store_true", help="Do not open browser")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--attach", action="store_true", help="Display a separately started paper runner"
    )
    mode.add_argument(
        "--live-data", action="store_true", help="Start the paper runner with public DexScreener data"
    )
    parser.add_argument("--history-seed", type=Path, help="Earlier saved state from the same paper session")
    parser.add_argument("--history-cache", type=Path, help="Save dashboard history here across dashboard restarts")
    parser.add_argument("--history-log", type=Path, help="Read earlier ticks from an attached paper runner log")
    parser.add_argument("--openbot-home", type=Path, help="Read installed OpenBot agent names and avatars")
    args = parser.parse_args()

    server = TradingDeskServer(
        port=args.port,
        paper_run=args.paper_run,
        attach=args.attach,
        open_browser=not args.no_open,
        live_data=args.live_data,
    )
    server._history = DashboardHistory(
        cache=args.history_cache, seed=args.history_seed, log=args.history_log
    )
    server._agents = AgentDirectory(openbot_home=args.openbot_home)
    server.start()
