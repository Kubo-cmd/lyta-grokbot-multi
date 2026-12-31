// OpenBot 0.6.x runtime plugin for the LYTA paper desk.
// OpenBot loads compiled JavaScript from ~/.openbot/plugins/<id>/dist/index.js.
// This source is compiled by `tsc`; the repo does not commit the JS output.

import { execFile } from "node:child_process";
import { homedir } from "node:os";
import { basename, dirname, join } from "node:path";
import { run as deskRun, runVote } from "../index";
import profiles from "../agent_profiles.json";
import { run as signalRun } from "../_signal_agent";
import { run as analystRun } from "../_analyst_agent";
import { run as traderRun } from "../_trader_agent";
import { run as riskRun } from "../_risk_agent";
import { run as devwatchRun } from "../_devwatch_agent";
import { run as trencherRun } from "../_trencher_agent";
import { run as routerRun } from "../_grok_router";

type BotName = Parameters<typeof runVote>[1];

const PROFILES = new Map(profiles.map((profile) => [profile.id, profile]));
const MANAGER_ID = "lyta-grok-desk-manager";

function reportVote(bot: string): AgentRunner {
  return async (agent: any) => {
    // Give individual voters market reads only.
    const voteContext = {
      agentId: agent.agentId,
      log: agent.log,
      papertrade: { markets: agent.papertrade.markets },
    };
    await runVote(voteContext, bot as BotName);
  };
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

async function managerRun(agent: any): Promise<void> {
  const dir = typeof agent.settings?.manager_dir === "string"
    ? agent.settings.manager_dir
    : managerHome();
  const python = typeof agent.settings?.manager_python === "string"
    ? agent.settings.manager_python
    : "python3";
  const args = [
    join(dir, "lyta_manager.py"),
    "--input", join(dir, "daily_input.csv"),
    "--log", join(dir, "performance_log.csv"),
  ];
  const result = await new Promise<string>((resolve, reject) => {
    execFile(python, args, { timeout: 30000, maxBuffer: 1024 * 1024 }, (error, stdout, stderr) => {
      if (error) reject(new Error(String(stderr || error.message).trim()));
      else resolve(String(stdout).trimEnd());
    });
  });
  await agent.log(result);
}

type AgentRunner = (agent: any) => Promise<void>;

const RUNNERS: Record<string, AgentRunner> = {
  "lyta-grok-desk": deskRun,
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
  "grok-bot": routerRun,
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
        list: async () => [
          {
            asset: "MEME",
            price: 0.002,
            change24h: 6.5,
            volume: 200_000,
            liq: 5_000,
            rugScore: 0.1,
          },
        ],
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
              log: async (message: string) => { logs.push(String(message)); },
            });
          } else {
            if (context.agentId === "lyta-grok-desk") {
              logs.push("[DATA] OpenBot plugin uses a fixed demo market (MEME); these votes are not real market data.");
            } else if (profile?.bot) {
              logs.push("[DATA] OpenBot plugin uses a fixed demo market (MEME); this vote is not real market data.");
            }
            await runner(paperAgent(context.agentId, logs, { ...(context.config ?? {}), paper_only: true }));
          }
        } catch (error: any) {
          logs.push(`[LYTA] Paper run failed: ${error?.message ?? error}`);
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
