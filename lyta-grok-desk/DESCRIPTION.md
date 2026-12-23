## Thesis
Ultra-conservative 12-agent spot trading desk on Paper Papertrade for paper trading (Phase 1 for the LYTA Trading Desk project).

## Strategy
- **Consensus:** Needs 7 of 12 agents on one side before any trade opens.
- **Sizing:** 3% risk, micro-sizing $0.20–$0.85, leverage capped at 5x.
- **Exit:** Stands down below 7 consensus or $1.50 collateral.

## Exposure
- **Holds:** Tiny USDC — paper only.
- **Venue:** Paper Papertrade — spot only.
- **Leverage:** 5x — paper cap.
- **Costs:** Paper fees + slippage — open/close.
- **Data:** Paper + 12-bot votes — consensus.
- **On unwind:** Closes positions — returns USDC.