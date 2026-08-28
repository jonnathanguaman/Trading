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
  win_rate: number;
  expectancy_r: number;
}
