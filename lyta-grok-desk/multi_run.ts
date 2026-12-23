// Multi-run simulation: realistic BTC/ETH market data
import { run } from "./index.ts";

interface MockAccount {
  collateral: string;
  positions: any[];
}

interface MockMarket {
  asset: string;
  price: number;
  change24h: number;
  volume: number;
  liq: number;
  rugScore: number;
}

function createMockAgent(btcChange: number, ethChange: number, collateral: string = "6.00"): any {
  // Realistic BTC/ETH data: high volume/liq, low rugScore (BTC/ETH are not rugs)
  const mockPapertrade: any = {
    markets: {
      list: async (): Promise<MockMarket[]> => [
        // BTC: ~$62k, high volume/liq, low rugScore
        { asset: "BTC", price: 62000 + Math.random() * 1800, change24h: btcChange, volume: 1800000 + Math.random() * 1200000, liq: 5200 + Math.random() * 2800, rugScore: 0.04 + Math.random() * 0.06 },
        // ETH: ~$3.2k, high volume/liq, low rugScore
        { asset: "ETH", price: 3200 + Math.random() * 200, change24h: ethChange, volume: 850000 + Math.random() * 600000, liq: 3100 + Math.random() * 1900, rugScore: 0.03 + Math.random() * 0.05 },
      ],
    },
    account: {
      retrieve: async (): Promise<MockAccount> => ({
        collateral,
        positions: [],
      }),
    },
    positions: {
      open: async (params: any): Promise<any> => {
        console.log(`  → [SIMULATED OPEN] ${params.side} ${params.asset} | margin $${params.margin} @ ${params.leverage}x`);
        return { success: true, ...params };
      },
    },
  };

  return {
    log: async (message: string) => {
      console.log(message);
    },
    settings: {
      desk_risk_pct: 3,
      risk_per_trade: 3,
      max_leverage: 5,
      consensus_bar: 7,
    },
    papertrade: mockPapertrade,
    allocation: { balances: [{ symbol: "USDC", quantity: collateral }] },
    portfolio: { balances: [{ symbol: "USDC", quantity: collateral }] },
  };
}

// Test scenarios with realistic BTC/ETH data
const scenarios: [number, number, string, string][] = [
  [5, 4, "6.00", "Strong bull"],
  [-5, -4, "6.00", "Strong bear"],
  [0.5, 0.3, "6.00", "Mild bull"],
  [-0.5, -0.3, "6.00", "Mild bear"],
  [20, 15, "6.00", "Extreme bull"],
  [-20, -15, "6.00", "Extreme bear"],
  [8, -2, "6.00", "BTC up ETH down"],
  [-8, 2, "6.00", "BTC down ETH up"],
  [1, 1, "2.00", "Tiny capital bull"],
  [-1, -1, "2.00", "Tiny capital bear"],
  [15, 10, "0.50", "Micro capital bull"],
  [100, 80, "6.00", "Panic rally"],
  [-100, -80, "6.00", "Panic dump"],
];

console.log("=== MULTI-RUN SIMULATION (realistic BTC/ETH): LYTA 12-agent desk ===");
console.log("Testing across 13 market scenarios with realistic BTC/ETH data\n");

let trades = 0;
let standdowns = 0;

for (const [btcChange, ethChange, collateral, desc] of scenarios) {
  console.log(`--- Scenario: ${desc} (BTC ${btcChange>0?"+":""}${btcChange}%, ETH ${ethChange>0?"+":""}${ethChange}%, collateral $${collateral}) ---`);
  const agent = createMockAgent(btcChange, ethChange, collateral);
  try {
    await run(agent);
  } catch (e: any) {
    console.log(`  [ERROR] ${e?.message ?? e}`);
  }
  console.log("");
}

console.log("=== SIMULATION COMPLETE ===");
