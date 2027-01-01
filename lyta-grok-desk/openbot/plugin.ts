// OpenBot 0.6.x runtime plugin for the LYTA paper desk.
// OpenBot loads compiled JavaScript from ~/.openbot/plugins/<id>/dist/index.js.
// This source is compiled by `tsc`; the repo does not commit the JS output.
//
// Paper only: this plugin never imports a wallet, signs a transaction, or
// opens a real position. It reads live DexScreener quotes through
// scripts/openbot_desk_bridge.py and writes paper-only desk state.

import { execFile, spawn } from "node:child_process";
import { existsSync } from "node:fs";
import { homedir } from "node:os";
import { basename, dirname, join } from "node:path";
import { runVote } from "../index";
import profiles from "../agent_profiles.json";
import { run as signalRun } from "../_signal_agent";
import { run as analystRun } from "../_analyst_agent";
import { run as traderRun } from "../_trader_agent";
import { run as riskRun } from "../_risk_agent";
import { run as devwatchRun } from "../_devwatch_agent";
import { run as trencherRun } from "../_trencher_agent";
import { run as routerRun } from "../_grok_router";

type BotName = Parameters<typeof runVote>[1];

interface LiveFeed {
  market: Record<string, unknown>;
  quotes: Record<string, unknown>[];
  data_source: string;
  fallback_reason: string;
}

interface MarketState {
  asset: string;
  price: number;
  change24h: number;
  volume: number;
  liq: number;
  rugScore: number;
  synthetic?: boolean;
  change5m?: number | null;
  change1h?: number | null;
  change6h?: number | null;
  buysM5?: number | null;
  sellsM5?: number | null;
  buysH1?: number | null;
  sellsH1?: number | null;
  buysH6?: number | null;
  sellsH6?: number | null;
  volumeH1?: number | null;
  pairCreatedAt?: number | null;
  dexLiquidityUsd?: number | null;
  dexVolumeUsd?: number | null;
  nowMs?: number;
}

const PROFILES = new Map(profiles.map((profile) => [profile.id, profile]));
const MANAGER_ID = "lyta-grok-desk-manager";
const ROUTER_DISABLED =
  "[ROUTER] Grok Bot control-plane routing is disabled (optional; set LYTA_GROK_ROUTER_ENABLED=1 to enable).";
const BOT_ORDER: BotName[] = [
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
];

// ── Live market bridge ─────────────────────────────────────────────────────
function bridgePath(): string | null {
  const configured = process.env.LYTA_BRIDGE;
  if (configured) return configured;
  const root = process.env.LYTA_REPO_ROOT;
  if (root) {
    const candidate = join(root, "scripts", "openbot_desk_bridge.py");
    if (existsSync(candidate)) return candidate;
  }
  // Installed layout: <openbot-home>/plugins/lyta-desk/dist/index.js. Walk up
  // to a checkout that contains the bridge script.
  let dir = __dirname;
  for (let depth = 0; depth < 6; depth += 1) {
    const candidate = join(dir, "scripts", "openbot_desk_bridge.py");
    if (existsSync(candidate)) return candidate;
    const parent = dirname(dir);
    if (parent === dir) break;
    dir = parent;
  }
  return null;
}

function runBridge(args: string[], input?: string, timeout = 20000): Promise<string> {
  const bridge = bridgePath();
  if (!bridge) return Promise.reject(new Error("desk bridge not installed"));
  const python = process.env.LYTA_PYTHON || "python3";
  return new Promise((resolve, reject) => {
    const child = spawn(python, [bridge, ...args], { stdio: ["pipe", "pipe", "pipe"] });
    let stdout = "";
    let stderr = "";
    const timer = setTimeout(() => {
      child.kill();
      reject(new Error("desk bridge timed out"));
    }, timeout);
    child.stdout.on("data", (chunk: Buffer) => {
      stdout += chunk.toString();
    });
    child.stderr.on("data", (chunk: Buffer) => {
      stderr += chunk.toString();
    });
    child.on("error", (error) => {
      clearTimeout(timer);
      reject(new Error(String(stderr || error.message).trim()));
    });
    child.on("close", (code) => {
      clearTimeout(timer);
      if (code === 0) resolve(stdout);
      else reject(new Error(String(stderr || `desk bridge exited ${code}`)));
    });
    if (input) child.stdin.write(input);
    child.stdin.end();
  });
}

async function fetchLive(): Promise<LiveFeed | null> {
  if (!bridgePath()) return null;
  try {
    const stdout = await runBridge(["fetch-market", "--advance", "--budget", "8"], undefined, 20000);
    const payload = JSON.parse(stdout) as LiveFeed;
    if (payload && payload.market) return payload;
  } catch {
    return null;
  }
  return null;
}

function optionalNumber(source: Record<string, unknown>, key: string): number | null {
  const raw = source[key];
  if (raw === undefined || raw === null) return null;
  const value = Number(raw);
  return Number.isFinite(value) ? value : null;
}

export function toMarketState(market: Record<string, unknown>): MarketState {
  const dexLiquidity = Number(market.dex_liquidity_usd ?? 0);
  const dexVolume = Number(market.dex_volume_usd ?? 0);
  const liquidity = Number(market.liquidity ?? 0);
  const volume = Number(market.volume ?? 0);
  return {
    asset: String(market.symbol ?? "MEME"),
    price: Number(market.price ?? 0),
    change24h: Number(market.change24h ?? 0),
    volume: dexVolume > 0 ? dexVolume : volume * 500_000,
    liq: dexLiquidity > 0 ? dexLiquidity : liquidity * 150_000,
    rugScore: Number(market.rug_risk ?? 0.5),
    synthetic: market.data_source !== "dexscreener",
    change5m: optionalNumber(market, "change5m"),
    change1h: optionalNumber(market, "change1h"),
    change6h: optionalNumber(market, "change6h"),
    buysM5: optionalNumber(market, "buys_m5"),
    sellsM5: optionalNumber(market, "sells_m5"),
    buysH1: optionalNumber(market, "buys_h1"),
    sellsH1: optionalNumber(market, "sells_h1"),
    buysH6: optionalNumber(market, "buys_h6"),
    sellsH6: optionalNumber(market, "sells_h6"),
    volumeH1: optionalNumber(market, "volume_h1_usd"),
    pairCreatedAt: optionalNumber(market, "pair_created_at"),
    dexLiquidityUsd: optionalNumber(market, "dex_liquidity_usd"),
    dexVolumeUsd: optionalNumber(market, "dex_volume_usd"),
    nowMs: Date.now(),
  };
}

function fallbackMarket(): MarketState {
  // Used only when the bridge is unavailable or DexScreener is unreachable.
  return {
    asset: "MEME",
    price: 0.002,
    change24h: 6.5,
    volume: 200_000,
    liq: 5_000,
    rugScore: 0.1,
    synthetic: true,
  };
}

function voteAgentFor(market: MarketState, logs: string[]): any {
  return {
    agentId: "lyta-grok-desk",
    settings: {
      desk_risk_pct: 3,
      risk_per_trade: 3,
      max_leverage: 5,
      consensus_bar: 7,
      paper_only: true,
    },
    log: async (message: string) => {
      logs.push(String(message));
    },
    allocation: { balances: [{ symbol: "USDC", quantity: "0.00" }] },
    portfolio: { balances: [{ symbol: "USDC", quantity: "0.00" }] },
    papertrade: {
      markets: { list: async () => [market] },
      account: { retrieve: async () => ({ collateral: "0", positions: [] }) },
      positions: {
        open: async () => {
          throw new Error("paper-only desk refuses live opens from the OpenBot shim");
        },
      },
    },
  };
}

function parseVote(logs: string[]): "buy" | "sell" | "pass" {
  for (let index = logs.length - 1; index >= 0; index -= 1) {
    const match = /\(([A-Z_]+)\) → (LONG|SHORT|PASS)/.exec(logs[index]);
    if (match) return match[2] === "LONG" ? "buy" : match[2] === "SHORT" ? "sell" : "pass";
  }
  return "pass";
}

function isGrokRouterEnabled(config: Record<string, unknown> | undefined): boolean {
  return (
    process.env.LYTA_GROK_ROUTER_ENABLED === "1" || config?.grok_router_enabled === true
  );
}

// ── Agent runners ──────────────────────────────────────────────────────────
type AgentRunner = (
  agent: any,
  event?: any,
  config?: Record<string, unknown>,
) => Promise<void>;

function reportVote(bot: string): AgentRunner {
  return async (agent: any, _event?: any, _config?: Record<string, unknown>) => {
    const logs: string[] = [];
    const feed = await fetchLive();
    if (feed) {
      await runVote(voteAgentFor(toMarketState(feed.market), logs), bot as BotName);
      return;
    }
    // Give individual voters market reads only (legacy shim fallback).
    const voteContext = {
      agentId: agent.agentId,
      log: agent.log,
      papertrade: { markets: agent.papertrade.markets },
    };
    await runVote(voteContext, bot as BotName);
  };
}

async function deskRunLive(
  agent: any,
  event: any,
  config: Record<string, unknown> = {},
): Promise<void> {
  const logs: string[] = [];
  const supplied = event?.data?.market;
  let feed: LiveFeed | null = null;
  if (supplied && typeof supplied === "object") {
    feed = {
      market: supplied as Record<string, unknown>,
      quotes: Array.isArray(supplied.quotes)
        ? (supplied.quotes as Record<string, unknown>[])
        : [],
      data_source: String(supplied.data_source ?? "dexscreener"),
      fallback_reason: String(supplied.fallback_reason ?? ""),
    };
  } else {
    feed = await fetchLive();
  }

  // Keep the raw bridge market (token_address, dex_liquidity_usd, data_source)
  // for the paper tick; the display shape is only for the voters.
  const rawMarket: Record<string, unknown> | null =
    feed && typeof feed.market === "object" ? (feed.market as Record<string, unknown>) : null;
  const rawQuotes: Record<string, unknown>[] = feed && Array.isArray(feed.quotes) ? feed.quotes : [];
  let market = rawMarket ? toMarketState(rawMarket) : null;
  if (!market) {
    market = fallbackMarket();
    logs.push("[MARKET] live feed unavailable; using synthetic fallback.");
  }

  // One pinned live snapshot for all twelve voters.
  const voteAgent = voteAgentFor(market, logs);
  const votes: Record<string, "buy" | "sell" | "pass"> = {};
  for (const bot of BOT_ORDER) {
    await runVote(voteAgent, bot);
    votes[bot] = parseVote(logs);
  }

  const buys = BOT_ORDER.filter((bot) => votes[bot] === "buy").length;
  const sells = BOT_ORDER.filter((bot) => votes[bot] === "sell").length;
  const passes = BOT_ORDER.length - buys - sells;
  logs.push(`[TALLY] long=${buys} short=${sells} pass=${passes} (of ${BOT_ORDER.length})`);

  const writeState =
    process.env.LYTA_OPENBOT_WRITE_STATE === "1" ||
    event?.data?.writeState === true ||
    config?.write_state === true;

  if (writeState) {
    const engineMeta = {
      engine: "openbot",
      openbot_version: process.env.LYTA_OPENBOT_VERSION || "0.6.1",
      openbot_pid: process.pid,
      openbot_url: process.env.LYTA_OPENBOT_URL || "",
      grok_router_enabled: isGrokRouterEnabled(config),
      grok_router_url: process.env.LYTA_GROK_ROUTER_URL || "",
    };
    const args = ["tick"];
    if (event?.data?.reset === true) args.push("--reset");
    try {
      const stdout = await runBridge(
        args,
        JSON.stringify({
          market: rawMarket ?? market,
          quotes: rawMarket ? rawQuotes : [market],
          votes,
          engine_meta: engineMeta,
          interval: 5,
        }),
        60000,
      );
      const summary = JSON.parse(stdout) as Record<string, unknown>;
      logs.push(
        `[DESK] tick ${String(summary.tick)} ${String(summary.symbol)} ${String(summary.data_source)} opened=${String(summary.opened)} closed=${String(summary.closed)} equity=${Number(summary.equity).toFixed(2)}`,
      );
    } catch {
      logs.push("[DESK] state write skipped: desk bridge unavailable.");
    }
  }

  await agent.log(logs.join("\n"));
}

async function grokBotRunner(
  agent: any,
  _event?: any,
  config?: Record<string, unknown>,
): Promise<void> {
  if (!isGrokRouterEnabled(config)) {
    await agent.log(ROUTER_DISABLED);
    return;
  }
  await routerRun(agent);
}

function bookPath(): string | null {
  const roots = [process.env.LYTA_REPO_ROOT];
  const bridge = bridgePath();
  if (bridge) roots.push(dirname(dirname(bridge)));
  for (const root of roots) {
    if (!root) continue;
    const candidate = join(root, "run-logs", "openbot_book_state.json");
    if (existsSync(candidate)) return candidate;
  }
  return null;
}

function managerRun(agent: any): Promise<void> {
  const dir = typeof agent.settings?.manager_dir === "string"
    ? agent.settings.manager_dir
    : managerHome();
  const python = typeof agent.settings?.manager_python === "string"
    ? agent.settings.manager_python
    : "python3";
  const args = [join(dir, "lyta_manager.py")];
  const book = bookPath();
  if (book) args.push("--book", book);
  return new Promise<void>((resolve, reject) => {
    execFile(python, args, { timeout: 30000, maxBuffer: 1024 * 1024 }, (error, stdout, stderr) => {
      if (error) reject(new Error(String(stderr || error.message).trim()));
      else resolve(void agent.log(String(stdout).trimEnd()));
    });
  });
}

function managerHome(): string {
  // Installed layout: <openbot-home>/plugins/lyta-desk/dist/index.js
  if (
    basename(__dirname) === "dist" &&
    basename(dirname(__dirname)) === "lyta-desk" &&
    basename(dirname(dirname(__dirname))) === "plugins"
  ) {
    return join(dirname(dirname(dirname(__dirname))), "agents", MANAGER_ID);
  }
  return join(process.env.OPENBOT_HOME || join(homedir(), ".openbot"), "agents", MANAGER_ID);
}

type AgentRunnerMap = Record<string, AgentRunner>;

const RUNNERS: AgentRunnerMap = {
  "lyta-grok-desk": deskRunLive,
  "lyta-grok-desk-scout": reportVote("SCOUT"),
  "lyta-grok-desk-filter": reportVote("FILTER"),
  "lyta-grok-desk-analyst": reportVote("ANALYST"),
  "lyta-grok-desk-pumpchaser": reportVote("DEV_WATCH"),
  "lyta-grok-desk-conviction": reportVote("CONVICTION"),
  "lyta-grok-desk-momentum": reportVote("MOMENTUM"),
  "lyta-grok-desk-scalper": reportVote("SCALPER"),
  "lyta-grok-desk-contrarian": reportVote("CONTRARIAN"),
  "lyta-grok-desk-trend": reportVote("TREND"),
  "lyta-grok-desk-researcher": reportVote("RESEARCHER"),
  "lyta-grok-desk-portfolio": reportVote("PORTFOLIO"),
  "lyta-grok-desk-executor": reportVote("EXECUTOR"),
  "lyta-grok-desk-signal": signalRun,
  "lyta-grok-desk-trader": traderRun,
  "lyta-grok-desk-risk": riskRun,
  "lyta-grok-desk-devwatch": devwatchRun,
  "lyta-grok-desk-trencher": trencherRun,
  "grok-bot": grokBotRunner,
  "lyta-grok-desk-manager": managerRun,
};

function paperAgent(agentId: string, logs: string[], settings: Record<string, unknown>) {
  return {
    agentId,
    timestamp: new Date().toISOString(),
    settings: {
      desk_risk_pct: 3,
      risk_per_trade: 3,
      max_leverage: 5,
      consensus_bar: 7,
      paper_only: true,
      ...settings,
    },
    log: async (message: string) => {
      logs.push(String(message));
    },
    allocation: { balances: [{ symbol: "USDC", quantity: "6.00" }] },
    portfolio: { balances: [{ symbol: "USDC", quantity: "6.00" }] },
    papertrade: {
      markets: {
        list: async () => {
          const feed = await fetchLive();
          return feed ? [toMarketState(feed.market)] : [fallbackMarket()];
        },
      },
      account: {
        retrieve: async () => ({ collateral: "6.00", positions: [] }),
      },
      positions: {
        open: async () => {
          throw new Error("paper-only desk refuses live opens from the OpenBot shim");
        },
      },
    },
  };
}

const plugin = {
  name: "LYTA paper desk",
  description: "Runs the LYTA 12-agent memecoin paper desk inside OpenBot 0.6.x.",
  factory: (context: { agentId: string; config?: Record<string, unknown> }) => (builder: any) => {
    builder.on("agent:invoke", async function* (event: any) {
      const target = event?.data?.agentId;
      if (target && target !== context.agentId) return;

      const runner = RUNNERS[context.agentId];
      const logs: string[] = [];
      if (!runner) {
        logs.push(`[LYTA] No paper runner mapped for agent ${context.agentId}.`);
      } else {
        try {
          const profile = PROFILES.get(context.agentId);
          if (profile) {
            logs.push(`${profile.emoji} ${profile.name}: ${profile.description}`);
            logs.push(`Voice: ${profile.persona}`);
          }
          if (context.agentId === MANAGER_ID) {
            await managerRun({
              agentId: MANAGER_ID,
              settings: context.config ?? {},
              log: async (message: string) => {
                logs.push(String(message));
              },
            });
          } else {
            await runner(
              paperAgent(context.agentId, logs, { ...(context.config ?? {}), paper_only: true }),
              event,
              context.config ?? {},
            );
          }
        } catch (error: any) {
          logs.push(`[LYTA] Paper run stopped: ${error?.message ?? error}`);
        }
      }

      yield {
        type: "agent:output",
        data: { content: logs.join("\n") || "[LYTA] Paper run finished with no log lines." },
        meta: { agentId: context.agentId },
      };
    });
  },
};

export default plugin;
export { plugin };