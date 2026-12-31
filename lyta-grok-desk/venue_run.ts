// Multi-cycle venue-faithful paper run for the real LYTA desk.
// Uses the actual index.ts (12 bots, 7/12 gate, venue-floor stand-down) and a
// mock Papertrade SDK that rejects below-minimum orders. No real orders.
import { run } from "./index.ts";

interface Scenario {
  label: string;
  change24h: number;
  liq: number;
  rugScore: number;
  volume: number;
}

const scenarios: Scenario[] = [
  { label: "MEME +8.5%", change24h: 8.5, liq: 8_000, rugScore: 0.05, volume: 200_000 },
  { label: "MEME -8.5%", change24h: -8.5, liq: 8_000, rugScore: 0.05, volume: 200_000 },
  { label: "MEME +3.5%", change24h: 3.5, liq: 6_000, rugScore: 0.08, volume: 150_000 },
  { label: "MEME -3.5%", change24h: -3.5, liq: 6_000, rugScore: 0.08, volume: 150_000 },
  { label: "MEME +1.5%", change24h: 1.5, liq: 4_000, rugScore: 0.12, volume: 100_000 },
  { label: "MEME +0.5%", change24h: 0.5, liq: 4_000, rugScore: 0.12, volume: 100_000 },
  { label: "MEME +2.0%", change24h: 2.0, liq: 4_000, rugScore: 0.12, volume: 100_000 },
  { label: "MEME +2.6%", change24h: 2.6, liq: 4_000, rugScore: 0.12, volume: 100_000 },
  { label: "MEME -2.6%", change24h: -2.6, liq: 4_000, rugScore: 0.12, volume: 100_000 },
  { label: "MEME +6.2%", change24h: 6.2, liq: 8_000, rugScore: 0.05, volume: 200_000 },
  { label: "MEME -6.2%", change24h: -6.2, liq: 8_000, rugScore: 0.05, volume: 200_000 },
  { label: "MEME +7.5%", change24h: 7.5, liq: 9_000, rugScore: 0.04, volume: 220_000 },
];

function makeAgent(scenario: Scenario, collateral: string) {
  const log: string[] = [];
  let openCalls = 0;

  const agent: any = {
    log: async (message: string) => {
      log.push(message);
    },
    settings: {
      desk_risk_pct: 3,
      risk_per_trade: 3,
      max_leverage: 5,
      consensus_bar: 7,
    },
    allocation: { balances: [{ symbol: "USDC", quantity: collateral }] },
    portfolio: { balances: [{ symbol: "USDC", quantity: collateral }] },
    papertrade: {
      markets: {
        list: async () => [
          {
            asset: "MEME",
            price: 0.002,
            change24h: scenario.change24h,
            volume: scenario.volume,
            liq: scenario.liq,
            rugScore: scenario.rugScore,
          },
        ],
      },
      account: {
        retrieve: async () => ({ collateral, positions: [] }),
      },
      positions: {
        open: async (params: any) => {
          openCalls += 1;
          const margin = Number(params.margin);
          const notional = margin * Number(params.leverage);
          if (margin < 10 || notional < 10_000) {
            throw new Error(
              `Papertrade minimum order size: margin >= $10 and notional >= $10,000 (got $${margin.toFixed(2)} / $${notional.toFixed(2)})`
            );
          }
          return { success: true, ...params };
        },
      },
    },
  };

  return { agent, log, openCalls: () => openCalls };
}

const rows: Array<{
  label: string;
  tally: string;
  outcome: string;
  reason: string;
  opens: number;
}> = [];

console.log("=== VENUE-FAITHFUL MULTI-CYCLE PAPER RUN ===");
console.log("Real index.ts logic | 12 bots | 7/12 gate | Papertrade floor: $10 margin / $10,000 notional");
console.log(`Account: $6.00 | Cycles: ${scenarios.length} | Real orders: 0\n`);

for (const scenario of scenarios) {
  const { agent, log, openCalls } = makeAgent(scenario, "6.00");
  await run(agent);
  const text = log.join("\n");
  if (process.argv.includes("--verbose")) {
    console.log("\n--- " + scenario.label + " ---");
    console.log(text);
  }
  const tally = text.match(/\[TALLY\].*/)?.[0]?.replace(/^\[TALLY\] /, "") ?? "no tally";
  const filled = openCalls() > 0;
  const reason = text.includes("Reason: Below minimum size")
    ? "Size below Papertrade minimums."
    : text.includes("Reason: Insufficient consensus")
      ? "Insufficient consensus"
      : "";

  rows.push({
    label: scenario.label,
    tally,
    outcome: filled ? "FILLED" : "STAND DOWN",
    reason,
    opens: openCalls(),
  });
  console.log(`${scenario.label.padEnd(14)} | ${tally.padEnd(28)} | ${(filled ? "FILLED" : "STAND DOWN").padEnd(11)} | opens=${openCalls()}`);
  if (reason) console.log(`  ${reason}`);
}

const fills = rows.filter((r) => r.outcome === "FILLED").length;
const sizeStanddowns = rows.filter((r) => r.reason.includes("Size below")).length;
const consensusStanddowns = rows.filter((r) => r.reason.includes("Insufficient consensus")).length;

console.log("\n=== SUMMARY ===");
console.log(`${rows.length} cycles | ${fills} fills | ${sizeStanddowns} size stand-downs | ${consensusStanddowns} consensus stand-downs | 0 real orders`);
console.log("Expected at $6: every consensus cycle must stand down at the Papertrade floor.");
console.log("This is a venue-faithful observation run, not a fabricated fill.");