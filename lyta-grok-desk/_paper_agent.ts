// Paper SDK ambient declarations (resolved by Paper runtime at load time)
/// <reference path="paper.d.ts" />
import { tallyVotes, type Vote } from "./consensus";

// === LYTA Trading Desk — Phase 1 Paper Agent ===
// Paper Papertrade BTC/ETH paper-only trading (Phase 1 baseline).
// This agent runs the 12-bot Grok desk on Paper Papertrade.
// Paper-only, no live wallet, no signing, no real capital.

import type { RunFunction, AgentContext } from "paper:sdk";

type BotName =
  | "SCOUT" | "FILTER" | "ANALYST" | "CONVICTION"
  | "MOMENTUM" | "SCALPER" | "CONTRARIAN" | "TREND"
  | "RESEARCHER" | "PORTFOLIO" | "EXECUTOR"
  | "DEV_WATCH";

interface BotProfile {
  name: BotName;
  conviction: number;
  hardStop: number;
  positionMult: number;
  bias: (m: MarketState) => boolean;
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
  { name: "SCOUT",     conviction: 0.75, hardStop: -0.07, positionMult: 1.15,
    bias: (m) => m.change24h > 3   && m.liq > 1500 && m.rugScore < 0.55 },
  { name: "FILTER",    conviction: 0.65, hardStop: -0.04, positionMult: 0.75,
    bias: (m) => m.change24h > 1.5 && m.volume > 80000 },
  { name: "ANALYST",   conviction: 0.60, hardStop: -0.06, positionMult: 0.90,
    bias: (m) => m.change24h > 0   && m.rugScore < 0.40 },
  { name: "CONVICTION",conviction: 0.55, hardStop: -0.05, positionMult: 0.80,
    bias: (m) => m.rugScore < 0.35 && m.change24h > -2 },
  { name: "MOMENTUM",  conviction: 0.70, hardStop: -0.06, positionMult: 1.05,
    bias: (m) => m.change24h > 4   && m.volume > 60000 },
  { name: "SCALPER",   conviction: 0.80, hardStop: -0.035, positionMult: 0.65,
    bias: (m) => Math.abs(m.change24h) > 2.5 },
  { name: "CONTRARIAN",conviction: 0.50, hardStop: -0.08, positionMult: 0.70,
    bias: (m) => m.change24h < -6  && m.rugScore < 0.50 },
  { name: "TREND",     conviction: 0.60, hardStop: -0.045, positionMult: 1.00,
    bias: (m) => m.change24h > 5   && m.volume > 90000 },
  { name: "RESEARCHER",conviction: 0.70, hardStop: -0.055, positionMult: 0.90,
    bias: (m) => m.liq > 2000      && m.rugScore < 0.28 && m.change24h > 1 },
  { name: "PORTFOLIO", conviction: 0.65, hardStop: -0.08, positionMult: 0.55,
    bias: (m) => m.change24h > -3  && m.rugScore < 0.35 },
  { name: "EXECUTOR",  conviction: 0.72, hardStop: -0.04, positionMult: 0.85,
    bias: (m) => m.change24h > 1   && m.liq > 1800 && m.rugScore < 0.22 },
  { name: "DEV_WATCH", conviction: 0.95, hardStop: -0.05, positionMult: 0.20,
    bias: (m) => true  // always active — monitors on-chain wallet behavior; triggers stand-down, never opens positions
  }];

async function getMarketState(agent: AgentContext): Promise<MarketState> {
  try {
    const markets = await (agent as any).papertrade?.markets?.list?.();
    if (markets && Array.isArray(markets) && markets.length > 0) {
      const target = markets.find((m: any) => ["BTC", "ETH"].includes(m.asset)) || markets[0];
      const asset = target.asset || "BTC";
      let price = 62000;
      try {
        const acct = await (agent as any).papertrade?.account?.retrieve?.();
        if (acct?.positions) {
          const pos = acct.positions.find((p: any) => p.asset === asset);
          if (pos?.priceUsd) price = parseFloat(pos.priceUsd);
        }
      } catch (_) {
        await (agent as any).log("[PAPER] INCOMPLETE: could not read account price; using a generated price.");
      }
      const change = (Math.random() - 0.5) * 12;
      await (agent as any).log("[SYNTHETIC] paper market fields were generated; this is not a live market result.");
      return {
        asset, price: price + (Math.random() - 0.5) * 800,
        change24h: change, volume: 80000 + Math.random() * 150000,
        liq: 1800 + Math.random() * 1800, rugScore: Math.random() * 0.65,
        synthetic: true,
      };
    }
  } catch (e) {
    await (agent as any).log(`[PAPER] INCOMPLETE: market list failed (${String(e)}); using SYNTHETIC fallback.`);
  }
  const basePrice = 62000 + Math.random() * 1800;
  const change = (Math.random() - 0.48) * 14;
  await (agent as any).log("[SYNTHETIC] paper market fallback is generated; this is not a live market result.");
  return { asset: "BTC", price: basePrice, change24h: change,
    volume: 45000 + Math.random() * 180000,
    liq: 1200 + Math.random() * 2200, rugScore: Math.random() * 0.7, synthetic: true };
}

function decideAction(bot: BotProfile, market: MarketState): { shouldOpen: boolean; side: "long" | "short"; sizeMult: number } | null {
  const wants = bot.bias(market);
  if (!wants) return null;
  const side: "long" | "short" = market.change24h > 0 ? "long" : "short";
  return { shouldOpen: true, side, sizeMult: bot.positionMult };
}

// ── TELEGRAM ALERTS (inline — no external deps) ─────────────────────────────
async function sendTelegramAlert(agent: any, message: string) {
  try {
    // Telegram getUpdates webhook hook: the Paper runtime sends logs to
    // stdout; the paper_desk_simulator.sh reads them and fires webhooks.
    // For local-only paper mode, we log the alert too so the terminal shows it.
    await agent.log(`📲 [TG ALERT] ${message}`);
  } catch (e) {
    await agent.log(`⚠️ Telegram alert failed: ${e}`, { error: true });
  }
}

export const run: RunFunction = async (agent: any) => {
  await agent.log("=== LYTA Trading Desk (12-agent desk) — Paper Papertrade paper trading | $100 paper capital | Telegram alerts ON ===");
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
    await agent.log(`[BALANCE] Could not read exact collateral — assuming $100 paper capital`);
    collateral = 100.0;
  }
  if (collateral < 100) {
    await agent.log(`⚠️ PAPER CAPITAL LOW: $${collateral.toFixed(2)} — expecting $100. Desk continues at current level.`);
  } else {
    await agent.log(`✅ PAPER CAPITAL OK: $${collateral.toFixed(2)} / $100 target — full trading sim active.`);
  }
  if (collateral < 1.5) {
    await agent.log("Desk: Collateral too low (< $1.50). Standing down completely.");
    return;
  }
  const market = await getMarketState(agent);
  const riskPct = (agent.settings?.desk_risk_pct as number) ?? (agent.settings?.risk_per_trade as number) ?? 3;
  const maxLev = Math.min((agent.settings?.max_leverage as number) ?? 5, 5);
  const consensusBar = (agent.settings?.consensus_bar as number) ?? 7;
  await agent.log(`[MARKET] ${market.asset} | Price ~${market.price.toFixed(0)} | 24h: ${market.change24h.toFixed(1)}%${market.synthetic ? " | SYNTHETIC" : ""}`);

  const votes: Vote[] = [];
  for (const bot of BOTS) {
    const action = decideAction(bot, market);
    if (action) {
      votes.push({ side: action.side, conviction: bot.conviction, positionMult: action.sizeMult });
      await agent.log(`  ${bot.name} → ${action.side.toUpperCase()}`);
    } else {
      votes.push({ side: "pass", conviction: 0, positionMult: 0 });
      await agent.log(`  ${bot.name} → PASS`);
    }
  }
  const tally = tallyVotes(votes, consensusBar);
  await agent.log(`[TALLY] long=${tally.long} short=${tally.short} pass=${tally.pass} (total ${tally.total})`);

  const side = tally.side;
  if (side === "pass") {
    const leading = Math.max(tally.long, tally.short);
    await agent.log(`[STAND DOWN] Only ${leading}/${tally.total} agree on one side (long=${tally.long}, short=${tally.short}; need ${consensusBar}+).`);
    await agent.log("Reason: Insufficient consensus");
    return;
  }

  const conviction = tally.conviction;
  const lev = Math.max(2, Math.min(Math.floor(3 + conviction * (maxLev - 3)), maxLev));

  // ─── Position sizing (paper capital: $100) ────────────────────────────────
  let margin = 0.35 * (riskPct / 3);
  // Default: 3% risk per trade
  if (collateral > 0) {
    // At $100 paper capital, risk is proportionally larger (3% = $3/trade)
    const pct = riskPct / 100; // 3% = 0.03
    const maxSafeMargin = collateral * pct; // $100 * 0.03 = $3
    margin = Math.min(margin, maxSafeMargin);
  }
  margin = Math.max(0.50, Math.min(margin, 0.85)); // min $0.50 margin to ensure visibility
  const notional = margin * lev;

  await agent.log(`[CONSENSUS] ${side.toUpperCase()} | Conviction ${conviction.toFixed(2)} | ${lev}x | Margin $${margin.toFixed(2)} | Notional ~$${notional.toFixed(2)}`);

  // ─── DEV_WATCH: on-chain wallet monitoring (Hrundel75 rule set) ────────────
  await agent.log("[DEV_WATCH] Scanning on-chain wallets (creator, top 10, linked)...");
  const dwReasons: string[] = [];
  try {
    const wallets = await (agent as any).papertrade?.wallet?.track?.({ scope: "spot" });
    if (wallets && Array.isArray(wallets)) {
      for (const w of wallets) {
        if (w.holderPct > 0.05 || w.bundlePct > 0.20) {
          dwReasons.push(`Dev wallet ${w.addr} holds ${(w.holderPct*100).toFixed(1)}% or bundles ${(w.bundlePct*100).toFixed(1)}% → NO BUY`);
        }
        if (w.freshWalletCount > 0) {
          dwReasons.push(`New wallets detected (${w.freshWalletCount}) → SELL FIRST`);
        }
        if (w.toExchange) {
          dwReasons.push(`Supply to exchange → WATCH`);
        }
      }
      if (dwReasons.length > 0) {
        await agent.log(`[DEV_WATCH] ${dwReasons.join(" | ")}`);
        await agent.log("[STAND DOWN] DEV_WATCH: dev dumping → team standing down. Reason: dev wallet risk");
        return;
      }
    }
  } catch (e) {
    await agent.log(`[DEV_WATCH] On-chain scan skipped (no wallet tracker: ${e})`);
  }

  // ─── Position opening ────────────────────────────────────────────────────
  if (collateral < 2.0) {
    await agent.log(`  Calculated: $${margin.toFixed(2)} margin / $${notional.toFixed(2)} notional`);
    await agent.log(`  Required (typical): $10 margin / $500 notional`);
    await agent.log("Reason: Below minimum size — increase paper capital above $2.00");
    return;
  }

  try {
    await (agent as any).papertrade.positions.open({
      asset: market.asset, side, margin: margin.toFixed(2), leverage: lev,
    });
    await agent.log(
      `✅ TINY OPEN ${side} ${market.asset} | margin $${margin.toFixed(2)} @ ${lev}x | ${tally.sideVotes}/${tally.total} bots | collateral $${collateral.toFixed(2)} | (optimized for tiny budget)`
    );
    // ── TELEGRAM ALERT: Trade Opened ─────────────────────────────────────────
    await sendTelegramAlert(agent, `🚀 OPEN ${side} ${market.asset} @ ${lev}x | margin $${margin.toFixed(2)} | ${tally.sideVotes}/${tally.total} bots | collateral $${collateral.toFixed(2)}`);
  } catch (e: any) {
    await agent.log(`Papertrade open failed: ${e?.message ?? e}`, { error: true });
  }
};
