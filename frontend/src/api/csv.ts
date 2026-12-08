import type { Candle } from "../types/domain";

const REQUIRED = ["timestamp", "open", "high", "low", "close"];

export function parseCandleCsv(text: string, symbol: string): Candle[] {
  const rows = text.trim().split(/\r?\n/).filter(Boolean);
  if (rows.length < 2) {
    throw new Error("CSV must include headers and at least one candle");
  }
  const headers = rows[0].split(",").map((header) => header.trim());
  for (const required of REQUIRED) {
    if (!headers.includes(required)) {
      throw new Error(`Missing required column: ${required}`);
    }
  }
  return rows.slice(1).map((row, index) => {
    const values = row.split(",").map((value) => value.trim());
    const record = Object.fromEntries(headers.map((header, i) => [header, values[i] ?? ""]));
    const timestamp = new Date(record.timestamp);
    if (Number.isNaN(timestamp.valueOf())) {
      throw new Error(`Invalid timestamp on row ${index + 2}`);
    }
    const candle = {
      symbol: record.symbol || symbol,
      timeframe: record.timeframe || "1m",
      timestamp: timestamp.toISOString(),
      open: Number(record.open),
      high: Number(record.high),
      low: Number(record.low),
      close: Number(record.close),
      volume: record.volume ? Number(record.volume) : null
    };
    for (const field of ["open", "high", "low", "close"] as const) {
      if (!Number.isFinite(candle[field])) {
        throw new Error(`Invalid ${field} on row ${index + 2}`);
      }
    }
    return candle;
  });
}

export async function hashText(text: string): Promise<string> {
  const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(text));
  return Array.from(new Uint8Array(digest))
    .map((byte) => byte.toString(16).padStart(2, "0"))
    .join("");
}
