import profiles from "./agent_profiles.json";
import type { RunFunction, AgentContext } from "paper:sdk";
import { tallyVotes, type Vote } from "./consensus";

// === LYTA Trading Desk — 12-Agent Desk (Micro Capital Edition) ===
// Designed for tiny starting budgets ($2–$6 paper on Paper Papertrade).
// Extremely conservative sizing + heavy logging so you can watch exactly what happens.

type BotName =
  | "SCOUT" | "FILTER" | "ANALYST" | "DEV_WATCH" | "CONVICTION"
  | "MOMENTUM" | "SCALPER" | "CONTRARIAN" | "TREND"
  | "RESEARCHER" | "PORTFOLIO" | "EXECUTOR";

interface BotProfile {
  name: BotName;
  conviction: number;
  hardStop: number;
  positionMult: number;
  contrarian?: boolean;
  bias: (market: MarketState) => boolean;
}

interface MarketState {
  asset: string;
  price: number;
  change24h: number;
  volume: number;
  liq: number;
  rugScore: number;
  synthetic?: boolean;
}

const BOTS: BotProfile[] = [
  { name: "SCOUT", conviction: 0.75, hardStop: -0.07, positionMult: 1.15, bias: (m) => Math.abs(m.change24h) > 3 && m.liq > 1500 && m.rugScore < 0.55 },
  { name: "FILTER", conviction: 0.65, hardStop: -0.04, positionMult: 0.75, bias: (m) => Math.abs(m.change24h) > 1.5 && m.volume > 80000 },
  { name: "ANALYST", conviction: 0.60, hardStop: -0.06, positionMult: 0.90, bias: (m) => m.rugScore < 0.4 && m.liq > 1500 },
  { name: "DEV_WATCH", conviction: 0.85, hardStop: -0.09, positionMult: 1.25, bias: (m) => Math.abs(m.change24h) > 8 && m.volume > 120000 },
  { name: "CONVICTION", conviction: 0.55, hardStop: -0.05, positionMult: 0.80, bias: (m) => m.rugScore < 0.35 && m.liq > 2000 },
  { name: "MOMENTUM", conviction: 0.70, hardStop: -0.06, positionMult: 1.05, bias: (m) => Math.abs(m.change24h) > 4 && m.volume > 60000 },
  { name: "SCALPER", conviction: 0.80, hardStop: -0.035, positionMult: 0.65, bias: (m) => Math.abs(m.change24h) > 2.5 },
  { name: "CONTRARIAN", conviction: 0.50, hardStop: -0.08, positionMult: 0.70, contrarian: true, bias: (m) => Math.abs(m.change24h) > 6 && m.rugScore < 0.5 },
  { name: "TREND", conviction: 0.60, hardStop: -0.045, positionMult: 1.00, bias: (m) => Math.abs(m.change24h) > 5 && m.volume > 90000 },
  { name: "RESEARCHER", conviction: 0.70, hardStop: -0.055, positionMult: 0.90, bias: (m) => m.liq > 2000 && m.rugScore < 0.28 && Math.abs(m.change24h) > 1 },
  { name: "PORTFOLIO", conviction: 0.65, hardStop: -0.08, positionMult: 0.55, bias: (m) => m.rugScore < 0.35 && m.liq > 1800 },
  { name: "EXECUTOR", conviction: 0.72, hardStop: -0.04, positionMult: 0.85, bias: (m) => m.liq > 1800 && m.rugScore < 0.22 && Math.abs(m.change24h) > 1 },
];

const MAJOR_ASSETS = new Set(["BTC", "ETH", "SOL", "USDC", "USDT"]);

function isMemecoinAsset(asset: unknown): boolean {
  const name = String(asset ?? "").toUpperCase();
  return Boolean(name) && !MAJOR_ASSETS.has(name);
}

function formatPrice(price: number): string {
  return price >= 1 ? price.toFixed(2) : price.toFixed(6);
}

async function getMarketStateProxy(agent: any): Promise<MarketState> {
  // Try to get real data from Papertrade first
  try {
    const markets = await (agent as any).papertrade?.markets?.list?.();
    if (markets && Array.isArray(markets) && markets.length > 0) {
      // Prefer a Solana / pump.fun memecoin over majors.
      const target = markets.find((m: any) => isMemecoinAsset(m.asset)) || null;
      if (!target) {
        await agent.log("[MARKET] No memecoin market listed; using SYNTHETIC memecoin fallback.");
      } else {
        const asset = target.asset || "MEME";

        // Try to get a realistic price (fall back to market price or approximate)
        let price = target.price ?? 0.001;
        try {
          const acct = await (agent as any).papertrade?.account?.retrieve?.();
          if (acct?.positions) {
            const pos = acct.positions.find((p: any) => p.asset === asset);
            if (pos?.priceUsd) price = parseFloat(pos.priceUsd);
          }
        } catch (_) {
          await agent.log("[MARKET] INCOMPLETE: could not read account price.");
        }

        // Use real market data when available; synthesize only missing fields
        const synthesized = typeof target.change24h !== "number"
          || typeof target.volume !== "number"
          || typeof target.liq !== "number"
          || typeof target.rugScore !== "number";
        const change = typeof target.change24h === "number" ? target.change24h : (Math.random() - 0.48) * 14;
        const volume = typeof target.volume === "number" ? target.volume : 45000 + Math.random() * 180000;
        const liq = typeof target.liq === "number" ? target.liq : 1200 + Math.random() * 2200;
        const rugScore = typeof target.rugScore === "number" ? target.rugScore : Math.random() * 0.7;
        if (synthesized) {
          await agent.log("[SYNTHETIC] missing market fields were generated; this is not a live market result.");
        }

        return {
          asset,
          price,
          change24h: change,
          volume,
          liq,
          rugScore,
          synthetic: synthesized,
        };
      }
    }
  } catch (e) {
    await agent.log(`[MARKET] INCOMPLETE: market list failed (${String(e)}); using SYNTHETIC fallback.`);
  }

  // Fallback synthetic memecoin data (used in --simulated or when API not ready)
  const basePrice = 0.001 + Math.random() * 0.004;
  const change = (Math.random() - 0.48) * 14;
  await agent.log("[SYNTHETIC] market fallback is generated; this is not a live market result.");
  return {
    asset: "MEME",
    price: basePrice,
    change24h: change,
    volume: 45000 + Math.random() * 180000,
    liq: 1200 + Math.random() * 2200,
    rugScore: Math.random() * 0.7,
    synthetic: true,
  };
}

function decideAction(bot: BotProfile, market: MarketState): { shouldOpen: boolean; side: "long" | "short"; sizeMult: number } | null {
  const wants = bot.bias(market);
  if (!wants) return null;

  // Bots vote with the trend; CONTRARIAN votes against it. Side always follows market direction (or its inverse).
  const side: "long" | "short" = bot.contrarian
    ? (market.change24h > 0 ? "short" : "long")
    : (market.change24h > 0 ? "long" : "short");
  return {
    shouldOpen: true,
    side,
    sizeMult: bot.positionMult,
  };
}

// Read-only report of one agent's existing consensus vote. Never opens positions.
export async function runVote(agent: any, botName: BotName): Promise<void> {
  const bot = BOTS.find((candidate) => candidate.name === botName);
  if (!bot) throw new Error("Unknown desk voter: " + botName);
  const market = await getMarketStateProxy(agent);
  const action = decideAction(bot, market);
  await agent.log(
    `[MARKET] ${market.asset} | 24h: ${market.change24h.toFixed(1)}% | volume ${market.volume} | liquidity ${market.liq} | rug score ${market.rugScore}${market.synthetic ? " | SYNTHETIC" : ""}`
  );
  const profile = profiles.find((candidate) => candidate.bot === botName);
  await agent.log(
    `[VOTE] ${profile ? profile.name : bot.name} (${bot.name}) → ${action ? action.side.toUpperCase() : "PASS"}`
  );
  await agent.log("[VOTE] Paper-only vote report. No position opened.");
}

export const run = async (agent: any) => {
  // === MICRO CAPITAL SAFETY LAYER ===
  await agent.log("=== LYTA Trading Desk (12-agent desk) — PAPER TRADING mode on Paper Papertrade | Tiny $2-$6 capital | Survival + observation first ===");

  // Try to read real Papertrade balance
  let collateral = 0;
  try {
    const acct = await (agent as any).papertrade?.account?.retrieve?.();
    if (acct?.collateral) {
      collateral = parseFloat(acct.collateral);
    } else {
      const alloc: any = (agent as any).allocation || (agent as any).portfolio;
      if (alloc?.balances) {
        const bal = alloc.balances.find((b: any) => (b.symbol || "").includes("USDC") || b.asset === "0");
        if (bal) collateral = parseFloat(bal.quantity || bal.amount || "0");
      }
    }
  } catch (_) {
    await agent.log("[BALANCE] INCOMPLETE: collateral read failed.");
  }

  if (collateral > 0) {
    await agent.log(`[BALANCE] Current Papertrade collateral: $${collateral.toFixed(2)}`);
  } else {
    await agent.log(`[BALANCE] Could not read exact collateral — assuming micro capital (≤$6)`);
    collateral = 6.0; // safe assumption for your case
  }

  // Hard stop for extremely tiny budgets
  if (collateral < 1.5) {
    await agent.log("Desk: Collateral too low (< $1.50). Standing down completely.");
    return;
  }

  const market = await getMarketStateProxy(agent);
  const riskPct = (agent.settings?.desk_risk_pct as number) ?? (agent.settings?.risk_per_trade as number) ?? 3;
  const maxLev = Math.min((agent.settings?.max_leverage as number) ?? 5, 5);
  const consensusBar = (agent.settings?.consensus_bar as number) ?? 7;

  // === REAL VENUE FLOOR ===
  // Papertrade paper requires at least $10 margin and $10,000 notional per open.
  // The desk's $0.20-$0.85 micro sizing is intentionally below this, so a tiny
  // account must stand down instead of pretending to open a below-minimum order.
  const VENUE_MIN_MARGIN = 10;
  const VENUE_MIN_NOTIONAL = 10_000;

  await agent.log(`[MARKET] ${market.asset} | Price ~${formatPrice(market.price)} | 24h: ${market.change24h.toFixed(1)}%${market.synthetic ? " | SYNTHETIC" : ""}`);

  // Run the 12-bot vote (paper trading style)
  const votes: Vote[] = [];

  for (const bot of BOTS) {
    const action = decideAction(bot, market);
    if (action) {
      votes.push({
        side: action.side,
        conviction: bot.conviction,
        positionMult: action.sizeMult,
      });
      await agent.log(`  ${bot.name} → ${action.side.toUpperCase()}`);
    } else {
      votes.push({ side: "pass", conviction: 0, positionMult: 0 });
      await agent.log(`  ${bot.name} → PASS`);
    }
  }

  const tally = tallyVotes(votes, consensusBar);
  await agent.log(
    `[TALLY] long=${tally.long} short=${tally.short} pass=${tally.pass} (of ${tally.total})`
  );

  // Tightened 7/12 — do not loosen
  // Require a qualified majority on ONE side, not 7 active bots.
  if (tally.side === "pass" || tally.sideVotes < consensusBar) {
    await agent.log(
      `[STAND DOWN] Only ${tally.long} long / ${tally.short} short (need ${consensusBar}+ on one side).`
    );
    await agent.log("Reason: Insufficient consensus");
    return;
  }

  const side = tally.side;
  const conviction = tally.conviction;
  const lev = Math.max(2, Math.min(Math.floor(3 + conviction * (maxLev - 3)), maxLev));

  // === BEST SIZING FOR TINY MONEY ===
  // Goal: survive and collect data, not make money yet.
  // Base margin is tiny, then scaled down further for small balances.
  let margin = 0.35 * (riskPct / 3);   // ~$0.35 base at 3% risk

  if (collateral > 0 && collateral < 20) {
    // Dynamic scaling — the less money you have, the smaller we go
    const safeFraction = collateral < 4 ? 0.12 : 0.18;
    const maxSafeMargin = collateral * safeFraction;
    margin = Math.min(margin, maxSafeMargin);
  }

  // Hard absolute caps for $2-$6 range
  margin = Math.max(0.2, Math.min(margin, 0.85));  // $0.20 – $0.85 margin max

  const notional = margin * lev;

  await agent.log(
    `[CONSENSUS] ${side.toUpperCase()} | Conviction ${conviction.toFixed(2)} | ${lev}x | Margin $${margin.toFixed(2)} | Notional ~$${notional.toFixed(2)}`
  );

  // Final safety gate for tiny capital. This is the real venue floor, not a
  // simulator convention: below $10 margin / $10,000 notional, Papertrade will
  // reject the order, so the desk must stand down instead of logging a fake open.
  if (
    margin < VENUE_MIN_MARGIN ||
    notional < VENUE_MIN_NOTIONAL ||
    collateral < 2.0
  ) {
    await agent.log(`[STAND DOWN] Size below Papertrade minimums.`);
    await agent.log(`  Calculated: $${margin.toFixed(2)} margin / $${notional.toFixed(2)} notional`);
    await agent.log(`  Required (venue floor): $${VENUE_MIN_MARGIN} margin / $${VENUE_MIN_NOTIONAL} notional`);
    await agent.log(
      `  Reason: Below minimum size (expected with ${collateral.toFixed(2)} collateral and the desk's $0.20-$0.85 micro sizing)`
    );
    return;
  }

  try {
    // Correct Papertrade open shape per Paper docs: { asset, side, margin, leverage }
    await (agent as any).papertrade.positions.open({
      asset: market.asset,
      side,
      margin: margin.toFixed(2),
      leverage: lev,
    });

    await agent.log(
      `✅ TINY OPEN ${side} ${market.asset} | margin $${margin.toFixed(2)} @ ${lev}x | ${tally.sideVotes}/${tally.total} bots | collateral $${collateral.toFixed(2)} | (optimized for tiny budget)`
    );
  } catch (e: any) {
    await agent.log(`Papertrade open failed: ${e?.message ?? e}`, { error: true });
  }
};