import type { Setup, SummaryStats } from "../types/domain";

const API_BASE = import.meta.env.VITE_API_BASE ?? "/api/v1";

async function getJson<T>(path: string): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`);
  if (!response.ok) {
    throw new Error(`API error ${response.status}`);
  }
  return response.json();
}

export const api = {
  health: () => getJson<{ status: string }>("/health"),
  setups: () => getJson<Setup[]>("/setups"),
  summary: () => getJson<SummaryStats>("/statistics/summary"),
  config: () => getJson<Record<string, unknown>>("/config")
};
