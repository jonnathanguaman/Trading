export type Direction = "LONG" | "SHORT";

export interface ScoreReason {
  type: string;
  score: number;
  detail: string;
}

export interface Setup {
  id: string;
  symbol: string;
  direction: Direction;
  state: string;
  created_at: string;
  score: number;
  entry: number;
  stop: number;
  targets: number[];
  rr: number;
  htf_bias: string;
  outcome?: string;
  reasons: ScoreReason[];
}

export interface SummaryStats {
  total_setups: number;
  closed_setups?: number;
  win_rate: number;
  avg_rr?: number;
  median_rr?: number;
  expectancy_r: number;
  profit_factor_r?: number | null;
  avg_mfe?: number;
  avg_mae?: number;
}

export interface Candle {
  symbol: string;
  timeframe: string;
  timestamp: string;
  open: number;
  high: number;
  low: number;
  close: number;
  volume?: number | null;
}

export interface BacktestResult {
  id: string;
  symbol: string;
  dataset_hash: string;
  config_hash: string;
  metrics: SummaryStats;
  setups: Setup[];
  events: Array<Record<string, unknown>>;
}
