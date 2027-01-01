// Local simulation harness for LYTA paper desk
// Mocks the Paper SDK and runs the 12-agent logic with simulated memecoin data
import { run } from "./index.ts";

interface MockPosition {
  asset: string;
  priceUsd: string;
  side: string;
  margin: string;
  leverage: number;
}

interface MockAccount {
  collateral: string;
  positions: MockPosition[];
}

interface MockMarket {
  asset: string;
  price: number;
  change24h: number;
  volume: number;
  liq: number;
  rugScore: number;
}

const mockPapertrade: any = {
  markets: {
    list: async (): Promise<MockMarket[]> => {
      // Return pump.fun style memecoins with simulated data
      return [
        { asset: "MEME", price: 0.001 + Math.random() * 0.004, change24h: (Math.random() - 0.48) * 14, volume: 45000 + Math.random() * 180000, liq: 1200 + Math.random() * 2200, rugScore: Math.random() * 0.7 },
        { asset: "PUMP", price: 0.0004 + Math.random() * 0.002, change24h: (Math.random() - 0.48) * 14, volume: 30000 + Math.random() * 120000, liq: 800 + Math.random() * 1800, rugScore: Math.random() * 0.7 },
      ];
    },
  },
  account: {
    retrieve: async (): Promise<MockAccount> => ({
      collateral: "6.00",
      positions: [],
    }),
  },
  positions: {
    open: async (params: any): Promise<any> => {
      // Model the real venue floor. If the desk ever lets a below-minimum order
      // through, the mock must reject it instead of pretending the fill happened.
      const margin = Number(params.margin);
      const notional = margin * Number(params.leverage);
      if (margin < 10 || notional < 10_000) {
        throw new Error(
          `Papertrade minimum order size: margin >= $10 and notional >= $10,000 (got $${margin.toFixed(2)} / $${notional.toFixed(2)})`
        );
      }
      console.log(`[SIMULATED OPEN] ${params.side} ${params.asset} | margin $${params.margin} @ ${params.leverage}x`);
      return { success: true, ...params };
    },
  },
};

// Mock agent context
const mockAgent: any = {
  log: async (message: string, options?: any) => {
    console.log(message);
  },
  settings: {
    desk_risk_pct: 3,
    risk_per_trade: 3,
    max_leverage: 5,
    consensus_bar: 7,
  },
  papertrade: mockPapertrade,
  allocation: { balances: [{ symbol: "USDC", quantity: "6.00" }] },
  portfolio: { balances: [{ symbol: "USDC", quantity: "6.00" }] },
};

// Run the agent
console.log("=== LOCAL SIMULATION: LYTA 12-agent desk on memecoins ===");
console.log("Paper trading mode — simulated markets, no real orders\n");
console.log("Starting simulation...\n");

try {
  await run(mockAgent);
  console.log("\n=== SIMULATION COMPLETE ===");
} catch (e: any) {
  console.log(`\n[SIMULATION ERROR] ${e?.message ?? e}`);
}
