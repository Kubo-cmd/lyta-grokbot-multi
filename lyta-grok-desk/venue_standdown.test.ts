import { describe, expect, test } from "bun:test";
import { run } from "./index.ts";

// The fixture below carries no v2 data fields, so pin the legacy rules: this
// test is about the venue floor, and its 10/1 tally is the old 7-agent tally.
process.env.LYTA_VOTE_RULES = "v1";

function makeAgent(opts: { collateral: string; change24h: number; liq: number; rugScore: number }) {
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
    allocation: { balances: [{ symbol: "USDC", quantity: opts.collateral }] },
    portfolio: { balances: [{ symbol: "USDC", quantity: opts.collateral }] },
    papertrade: {
      markets: {
        list: async () => [
          {
            asset: "MEME",
            price: 0.002,
            change24h: opts.change24h,
            volume: 200_000,
            liq: opts.liq,
            rugScore: opts.rugScore,
          },
        ],
      },
      account: {
        retrieve: async () => ({
          collateral: opts.collateral,
          positions: [],
        }),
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

describe("venue-floor stand-down", () => {
  test("10/1 long consensus with $6 collateral stands down before opening", async () => {
    const { agent, log, openCalls } = makeAgent({
      collateral: "6.00",
      change24h: 6.5,
      liq: 5_000,
      rugScore: 0.1,
    });

    await run(agent);
    const text = log.join("\n");

    expect(text).toContain("[TALLY] long=10 short=1 pass=1 (of 12)");
    expect(text).toContain("[STAND DOWN] Size below Papertrade minimums.");
    expect(text).toContain("Required (venue floor): $10 margin / $10000 notional");
    expect(text).toContain("Reason: Below minimum size");
    expect(text).not.toContain("✅ TINY OPEN");
    expect(openCalls()).toBe(0);
  });

  test("venue mock rejects a below-minimum order even when called directly", async () => {
    const { agent } = makeAgent({
      collateral: "6.00",
      change24h: 6.5,
      liq: 5_000,
      rugScore: 0.1,
    });

    await expect(
      agent.papertrade.positions.open({
        asset: "MEME",
        side: "long",
        margin: "9.99",
        leverage: 5,
      })
    ).rejects.toThrow("minimum order size");
  });
});