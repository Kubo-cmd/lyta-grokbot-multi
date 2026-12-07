export {};
declare module "paper:sdk" {
  interface AgentSettings {
    consensus_bar?: number;
    stop_loss_pct?: number;
    take_profit_pct?: number;
    min_liquidity_usd?: number;
    max_h1_pump_pct?: number;
    max_leverage?: number;
    desk_risk_pct?: number;
    risk_per_trade?: number;
    paper_only?: boolean;
  }
}
