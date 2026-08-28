import type { BacktestResult, Candle, Setup, SummaryStats } from "../types/domain";

const API_BASE = import.meta.env.VITE_API_BASE ?? "/api/v1";

async function getJson<T>(path: string): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`);
  if (!response.ok) {
    throw new Error(`API error ${response.status}`);
  }
  return response.json();
}

async function postJson<T>(path: string, body: unknown): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body)
  });
  if (!response.ok) {
    const message = await response.text();
    throw new Error(message || `API error ${response.status}`);
  }
  return response.json();
}

export const api = {
  health: () => getJson<{ status: string }>("/health"),
  setups: () => getJson<Setup[]>("/setups"),
  summary: () => getJson<SummaryStats>("/statistics/summary"),
  config: () => getJson<Record<string, unknown>>("/config"),
  runBacktest: (symbol: string, candles: Candle[], datasetHash: string) =>
    postJson<BacktestResult>("/backtests", { symbol, candles, dataset_hash: datasetHash })
};
