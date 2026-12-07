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
  filled_at?: string | null;
  exit_at?: string | null;
  exit_price?: number | null;
  realized_r?: number | null;
  net_r?: number | null;
  ambiguous?: boolean;
  reasons: ScoreReason[];
}

export interface SummaryStats {
  total_setups: number;
  triggered_setups?: number;
  no_trigger?: number;
  closed_setups?: number;
  wins?: number;
  losses?: number;
  expired?: number;
  expectancy_r_gross?: number;
  total_r?: number;
  max_drawdown_r?: number;
  max_consecutive_losses?: number;
  setup_frequency_per_day?: number;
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
