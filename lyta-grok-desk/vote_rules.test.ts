// Regression tests for the 7 independent v2 vote rules (paper only).
//
// Each rule votes on its own data and always LONG when it passes. Missing
// fields vote PASS. LYTA_VOTE_RULES=v1 restores the original logic.

import { afterEach, beforeEach, describe, expect, test } from "bun:test";
import {
  BOTS,
  decideAction,
  runVote,
  voteRulesVersion,
  voteV2,
  type MarketState,
} from "./index";
import { toMarketState } from "./openbot/plugin";

const NOW_MS = 1_800_000_000_000;

const VOTE_ENV_KEYS = [
  "LYTA_VOTE_SCOUT_MIN_AGE_H",
  "LYTA_VOTE_SCOUT_MIN_LIQ",
  "LYTA_VOTE_FILTER_MIN_VOL_LIQ",
  "LYTA_VOTE_FILTER_MAX_VOL_LIQ",
  "LYTA_VOTE_FILTER_MIN_LIQ",
  "LYTA_VOTE_ANALYST_MIN_BUY_SHARE",
  "LYTA_VOTE_ANALYST_MAX_RUG",
  "LYTA_VOTE_ANALYST_MIN_TXNS",
  "LYTA_VOTE_CONVICTION_MIN_LIQ",
  "LYTA_VOTE_SCALPER_MOVE_MULT",
  "LYTA_VOTE_ROUND_TRIP_COST_PCT",
  "LYTA_VOTE_SCALPER_MIN_M5",
  "LYTA_VOTE_CONTRARIAN_MIN_DROP_H1",
  "LYTA_VOTE_CONTRARIAN_MIN_M5",
  "LYTA_VOTE_CONTRARIAN_MIN_M5_BUY_SHARE",
  "LYTA_VOTE_CONTRARIAN_MIN_M5_TXNS",
  "LYTA_VOTE_PORTFOLIO_MIN_H6",
  "LYTA_VOTE_PORTFOLIO_MAX_H24",
  "LYTA_VOTE_PORTFOLIO_MAX_M5",
] as const;

const NEW_RULE_BOTS = [
  "SCOUT",
  "FILTER",
  "ANALYST",
  "CONVICTION",
  "SCALPER",
  "CONTRARIAN",
  "PORTFOLIO",
] as const;

const UNCHANGED_BOTS = ["DEV_WATCH", "MOMENTUM", "TREND", "RESEARCHER", "EXECUTOR"] as const;

function bot(name: string) {
  const found = BOTS.find((candidate) => candidate.name === name);
  if (!found) throw new Error(`unknown bot: ${name}`);
  return found;
}

function market(overrides: Partial<MarketState> = {}): MarketState {
  return {
    asset: "TEST",
    price: 0.001,
    change24h: 10,
    volume: 1_000_000,
    liq: 200_000,
    rugScore: 0.1,
    change5m: 1,
    change1h: 5,
    change6h: 8,
    buysM5: 100,
    sellsM5: 50,
    buysH1: 200,
    sellsH1: 100,
    buysH6: 0,
    sellsH6: 0,
    volumeH1: 500_000,
    pairCreatedAt: NOW_MS - 48 * 3_600_000,
    dexLiquidityUsd: 200_000,
    dexVolumeUsd: 1_000_000,
    nowMs: NOW_MS,
    ...overrides,
  };
}

function oldBias(botName: string, m: MarketState): boolean {
  switch (botName) {
    case "SCOUT":
      return Math.abs(m.change24h) > 3 && m.liq > 1500 && m.rugScore < 0.55;
    case "FILTER":
      return Math.abs(m.change24h) > 1.5 && m.volume > 80000;
    case "ANALYST":
      return m.rugScore < 0.4 && m.liq > 1500;
    case "CONVICTION":
      return m.rugScore < 0.35 && m.liq > 2000;
    case "SCALPER":
      return Math.abs(m.change24h) > 2.5;
    case "CONTRARIAN":
      return Math.abs(m.change24h) > 6 && m.rugScore < 0.5;
    case "PORTFOLIO":
      return m.rugScore < 0.35 && m.liq > 1800;
    default:
      return false;
  }
}

function oldSide(botName: string, m: MarketState): "long" | "short" {
  if (botName === "CONTRARIAN") return m.change24h > 0 ? "short" : "long";
  return m.change24h > 0 ? "long" : "short";
}

beforeEach(() => {
  delete process.env.LYTA_VOTE_RULES;
  for (const key of VOTE_ENV_KEYS) delete process.env[key];
});

afterEach(() => {
  delete process.env.LYTA_VOTE_RULES;
  for (const key of VOTE_ENV_KEYS) delete process.env[key];
});

describe("v2 independent rules", () => {
  test("SCOUT passes on an old liquid pair and fails on a young or illiquid one", () => {
    expect(voteV2("SCOUT", market())).toBe("long");
    expect(voteV2("SCOUT", market({ pairCreatedAt: NOW_MS - 1 * 3_600_000 }))).toBe("pass");
    expect(voteV2("SCOUT", market({ dexLiquidityUsd: 5_000 }))).toBe("pass");
    expect(voteV2("SCOUT", market({ pairCreatedAt: null, dexLiquidityUsd: null, liq: 0 }))).toBe("pass");
  });

  test("FILTER passes on a moderate turnover and fails on extreme turnover or thin liquidity", () => {
    expect(voteV2("FILTER", market())).toBe("long"); // 1,000,000 / 200,000 = 5
    expect(voteV2("FILTER", market({ dexVolumeUsd: 4_000_000 }))).toBe("pass"); // turnover 20
    expect(voteV2("FILTER", market({ dexVolumeUsd: 200_000 }))).toBe("pass"); // turnover 1
    expect(voteV2("FILTER", market({ dexLiquidityUsd: 5_000, dexVolumeUsd: 50_000 }))).toBe("pass");
    expect(
      voteV2("FILTER", market({ dexVolumeUsd: null, volume: 0, dexLiquidityUsd: null, liq: 0 })),
    ).toBe("pass");
  });

  test("ANALYST passes on strong h1 buy pressure with safe rug and enough txns", () => {
    expect(voteV2("ANALYST", market())).toBe("long"); // 200/300 = 0.667, rug 0.1, 300 txns
    expect(voteV2("ANALYST", market({ buysH1: 100, sellsH1: 200 }))).toBe("pass"); // share 0.333
    expect(voteV2("ANALYST", market({ rugScore: 0.7 }))).toBe("pass");
    expect(voteV2("ANALYST", market({ buysH1: null, sellsH1: null }))).toBe("pass");
    expect(voteV2("ANALYST", market({ buysH1: 0, sellsH1: 0 }))).toBe("pass");
  });

  test("CONVICTION passes only at or above the liquidity floor", () => {
    expect(voteV2("CONVICTION", market())).toBe("long"); // 200k
    expect(voteV2("CONVICTION", market({ dexLiquidityUsd: 100_000 }))).toBe("long");
    expect(voteV2("CONVICTION", market({ dexLiquidityUsd: 99_999 }))).toBe("pass");
    expect(voteV2("CONVICTION", market({ dexLiquidityUsd: null, liq: 0 }))).toBe("pass");
  });

  test("SCALPER passes when the 1h move beats costs and 5m moves", () => {
    expect(voteV2("SCALPER", market({ change1h: 4, change5m: 0.5 }))).toBe("long"); // 4 >= 3.75
    expect(voteV2("SCALPER", market({ change1h: 3, change5m: 0.5 }))).toBe("pass"); // 3 < 3.75
    expect(voteV2("SCALPER", market({ change1h: 5, change5m: 0.2 }))).toBe("pass");
    expect(voteV2("SCALPER", market({ change1h: -4, change5m: -1 }))).toBe("long"); // abs moves
    expect(voteV2("SCALPER", market({ change1h: null }))).toBe("pass");
  });

  test("CONTRARIAN passes on a 1h dip with a 5m turn and buy pressure", () => {
    expect(voteV2("CONTRARIAN", market({ change1h: -5, change5m: 1 }))).toBe("long");
    expect(voteV2("CONTRARIAN", market({ change1h: -2, change5m: 1 }))).toBe("pass");
    expect(voteV2("CONTRARIAN", market({ change1h: -5, change5m: 0 }))).toBe("pass");
    expect(voteV2("CONTRARIAN", market({ change1h: -5, change5m: 1, buysM5: 100, sellsM5: 200 }))).toBe("pass");
    expect(voteV2("CONTRARIAN", market({ change1h: -5, change5m: 1, buysM5: 1, sellsM5: 100 }))).toBe("pass");
    expect(
      voteV2("CONTRARIAN", market({ change1h: -5, change5m: 1, buysM5: null, sellsM5: null })),
    ).toBe("pass");
  });

  test("PORTFOLIO passes on a steady uptrend that is not overheated", () => {
    expect(voteV2("PORTFOLIO", market({ change6h: 8, change24h: 10, change5m: 1 }))).toBe("long");
    expect(voteV2("PORTFOLIO", market({ change6h: 8, change24h: 80, change5m: 1 }))).toBe("pass");
    expect(voteV2("PORTFOLIO", market({ change6h: 8, change24h: -10, change5m: 1 }))).toBe("pass");
    expect(voteV2("PORTFOLIO", market({ change6h: 8, change24h: 10, change5m: 4 }))).toBe("pass");
    expect(voteV2("PORTFOLIO", market({ change6h: 0, change24h: 10, change5m: 1 }))).toBe("pass");
    expect(voteV2("PORTFOLIO", market({ change6h: null }))).toBe("pass");
  });

  test("every passing v2 rule votes LONG", () => {
    // CONTRARIAN needs a 1h dip; the other six need an uptrend.
    const allLong = market({ change1h: -5, change5m: 1 });
    for (const name of NEW_RULE_BOTS) {
      expect(decideAction(bot(name), allLong)?.side).toBe("long");
    }
  });

  test("v2 never shorts: a falling token with age and liquidity still goes LONG", () => {
    const falling = market({
      change24h: -20,
      change1h: -5,
      change5m: 1,
      buysH1: 200,
      sellsH1: 100,
      buysM5: 100,
      sellsM5: 50,
    });
    expect(decideAction(bot("SCOUT"), falling)?.side).toBe("long");
    expect(decideAction(bot("CONTRARIAN"), falling)?.side).toBe("long");
  });

  test("missing fields vote PASS for the 7", () => {
    expect(voteV2("SCOUT", market({ pairCreatedAt: null }))).toBe("pass");
    expect(voteV2("FILTER", market({ dexVolumeUsd: null, volume: 0 }))).toBe("pass");
    expect(voteV2("ANALYST", market({ buysH1: null, sellsH1: null }))).toBe("pass");
    expect(voteV2("CONVICTION", market({ dexLiquidityUsd: null, liq: 0 }))).toBe("pass");
    expect(voteV2("SCALPER", market({ change1h: null }))).toBe("pass");
    expect(voteV2("CONTRARIAN", market({ buysM5: null, sellsM5: null }))).toBe("pass");
    expect(voteV2("PORTFOLIO", market({ change6h: null }))).toBe("pass");
  });

  test("environment overrides change a threshold", () => {
    process.env.LYTA_VOTE_SCOUT_MIN_AGE_H = "1000";
    expect(voteV2("SCOUT", market())).toBe("pass");
    process.env.LYTA_VOTE_SCOUT_MIN_AGE_H = "1";
    expect(voteV2("SCOUT", market())).toBe("long");

    process.env.LYTA_VOTE_CONVICTION_MIN_LIQ = "500000";
    expect(voteV2("CONVICTION", market())).toBe("pass");

    process.env.LYTA_VOTE_SCALPER_MOVE_MULT = "2";
    process.env.LYTA_VOTE_ROUND_TRIP_COST_PCT = "2.5";
    expect(voteV2("SCALPER", market({ change1h: 4 }))).toBe("pass"); // 4 < 5
  });

  test("invalid environment values fall back to defaults", () => {
    process.env.LYTA_VOTE_SCOUT_MIN_AGE_H = "not-a-number";
    expect(voteV2("SCOUT", market())).toBe("long");
    process.env.LYTA_VOTE_SCOUT_MIN_LIQ = "";
    expect(voteV2("SCOUT", market())).toBe("long");
  });

  test("LYTA_VOTE_RULES=v1 reproduces the original rules exactly", () => {
    process.env.LYTA_VOTE_RULES = "v1";
    expect(voteRulesVersion()).toBe("v1");
    const samples = [
      market(),
      market({ change24h: -8, liq: 2000, rugScore: 0.6, dexLiquidityUsd: 2000 }),
      market({ change24h: 1, liq: 50_000, rugScore: 0.1, dexLiquidityUsd: 50_000 }),
      market({ change24h: 0.5, liq: 100_000, rugScore: 0.3, dexLiquidityUsd: 100_000 }),
      market({ change24h: 12, liq: 3000, rugScore: 0.55, dexLiquidityUsd: 3000 }),
    ];
    for (const name of NEW_RULE_BOTS) {
      for (const sample of samples) {
        const action = decideAction(bot(name), sample);
        const expected = oldBias(name, sample)
          ? { shouldOpen: true, side: oldSide(name, sample), sizeMult: bot(name).positionMult }
          : null;
        expect(action).toEqual(expected);
      }
    }
  });

  test("LYTA_VOTE_RULES unset runs v2 and the 7 never vote SHORT", () => {
    expect(voteRulesVersion()).toBe("v2");
    const action = decideAction(bot("SCOUT"), market({ change24h: -20 }));
    expect(action?.side).toBe("long");
  });

  test("the other 5 agents are unchanged between v1 and v2", () => {
    const samples = [
      market(),
      market({ change24h: -9, liq: 1200, rugScore: 0.7 }),
      market({ change24h: 3, liq: 5000, rugScore: 0.2 }),
      market({ change24h: 20, liq: 300_000, rugScore: 0.05 }),
    ];
    for (const name of UNCHANGED_BOTS) {
      for (const sample of samples) {
        process.env.LYTA_VOTE_RULES = "v1";
        const v1 = decideAction(bot(name), sample);
        delete process.env.LYTA_VOTE_RULES;
        const v2 = decideAction(bot(name), sample);
        expect(v2).toEqual(v1);
      }
    }
  });

  test("runVote keeps the [VOTE] <name> (<BOT>) → LONG|SHORT|PASS line", async () => {
    const logs: string[] = [];
    const agent = {
      log: async (message: string) => {
        logs.push(String(message));
      },
      papertrade: {
        markets: { list: async () => [market()] },
        account: { retrieve: async () => ({ collateral: "6.00", positions: [] }) },
      },
    };
    await runVote(agent, "SCOUT");
    const line = logs.find((entry) => entry.includes("(SCOUT) →"));
    expect(line).toMatch(/\[VOTE\] .+ \(SCOUT\) → LONG$/);
  });

  test("plugin toMarketState passes every v2 field through and nulls missing ones", () => {
    const state = toMarketState({
      symbol: "TEST",
      price: 0.00123,
      change24h: 12.5,
      volume: 900_000,
      liquidity: 500_000,
      rug_risk: 0.1,
      data_source: "dexscreener",
      change5m: 0.8,
      change1h: 4.2,
      change6h: 9.1,
      buys_m5: 120,
      sells_m5: 80,
      buys_h1: 500,
      sells_h1: 250,
      buys_h6: 900,
      sells_h6: 400,
      volume_h1_usd: 300_000,
      pair_created_at: 1_700_000_000_000,
      dex_liquidity_usd: 250_000,
      dex_volume_usd: 1_200_000,
    });
    expect(state.change5m).toBe(0.8);
    expect(state.change1h).toBe(4.2);
    expect(state.change6h).toBe(9.1);
    expect(state.buysM5).toBe(120);
    expect(state.sellsM5).toBe(80);
    expect(state.buysH1).toBe(500);
    expect(state.sellsH1).toBe(250);
    expect(state.buysH6).toBe(900);
    expect(state.sellsH6).toBe(400);
    expect(state.volumeH1).toBe(300_000);
    expect(state.pairCreatedAt).toBe(1_700_000_000_000);
    expect(state.dexLiquidityUsd).toBe(250_000);
    expect(state.dexVolumeUsd).toBe(1_200_000);
    expect(typeof state.nowMs).toBe("number");

    const sparse = toMarketState({
      symbol: "X",
      price: 1,
      change24h: 1,
      volume: 1,
      liquidity: 1,
      rug_risk: 0.2,
      data_source: "dexscreener",
    });
    expect(sparse.change6h).toBeNull();
    expect(sparse.buysH1).toBeNull();
    expect(sparse.pairCreatedAt).toBeNull();
  });
});