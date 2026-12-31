// OpenBot 0.6.x runtime plugin for the LYTA paper desk.
// OpenBot loads compiled JavaScript from ~/.openbot/plugins/<id>/dist/index.js.
// This source is compiled by `tsc`; the repo does not commit the JS output.

import { run as deskRun } from "../index";
import { run as scoutRun } from "../_scout_agent";
import { run as signalRun } from "../_signal_agent";
import { run as analystRun } from "../_analyst_agent";
import { run as traderRun } from "../_trader_agent";
import { run as riskRun } from "../_risk_agent";
import { run as devwatchRun } from "../_devwatch_agent";
import { run as trencherRun } from "../_trencher_agent";
import { run as routerRun } from "../_grok_router";

type AgentRunner = (agent: any) => Promise<void>;

const RUNNERS: Record<string, AgentRunner> = {
  "lyta-grok-desk": deskRun,
  "lyta-grok-desk-scout": scoutRun,
  "lyta-grok-desk-filter": signalRun,
  "lyta-grok-desk-analyst": analystRun,
  "lyta-grok-desk-pumpchaser": traderRun,
  "lyta-grok-desk-conviction": riskRun,
  "lyta-grok-desk-momentum": traderRun,
  "lyta-grok-desk-scalper": riskRun,
  "lyta-grok-desk-contrarian": devwatchRun,
  "lyta-grok-desk-trend": signalRun,
  "lyta-grok-desk-researcher": signalRun,
  "lyta-grok-desk-portfolio": traderRun,
  "lyta-grok-desk-executor": traderRun,
  "lyta-grok-desk-signal": signalRun,
  "lyta-grok-desk-trader": traderRun,
  "lyta-grok-desk-risk": riskRun,
  "lyta-grok-desk-devwatch": devwatchRun,
  "lyta-grok-desk-trencher": trencherRun,
  "grok-bot": routerRun,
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
          await runner(paperAgent(context.agentId, logs, context.config ?? {}));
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
