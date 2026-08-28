import { Play, Upload } from "lucide-react";
import { useState } from "react";
import { hashText, parseCandleCsv } from "../api/csv";
import type { Candle } from "../types/domain";

interface Props {
  onRun: (symbol: string, candles: Candle[], datasetHash: string) => Promise<unknown>;
  isRunning: boolean;
}

export function BacktestPanel({ onRun, isRunning }: Props) {
  const [symbol, setSymbol] = useState("NQ");
  const [fileName, setFileName] = useState("");
  const [candles, setCandles] = useState<Candle[]>([]);
  const [datasetHash, setDatasetHash] = useState("");
  const [error, setError] = useState("");

  async function handleFile(file?: File) {
    if (!file) return;
    setError("");
    try {
      const text = await file.text();
      const parsed = parseCandleCsv(text, symbol);
      setCandles(parsed);
      setDatasetHash(await hashText(text));
      setFileName(file.name);
    } catch (err) {
      setCandles([]);
      setDatasetHash("");
      setFileName("");
      setError(err instanceof Error ? err.message : "Could not parse CSV");
    }
  }

  async function run() {
    if (!candles.length || !datasetHash) {
      setError("Load a valid candle CSV first");
      return;
    }
    setError("");
    await onRun(symbol, candles, datasetHash);
  }

  return (
    <section className="backtestPanel">
      <div className="controlGroup">
        <label>
          Symbol
          <select value={symbol} onChange={(event) => setSymbol(event.target.value)}>
            <option value="NQ">NQ</option>
            <option value="MNQ">MNQ</option>
          </select>
        </label>
        <label className="fileInput">
          <Upload size={18} />
          <span>{fileName || "Load CSV"}</span>
          <input type="file" accept=".csv,text/csv" onChange={(event) => handleFile(event.target.files?.[0])} />
        </label>
        <button type="button" onClick={run} disabled={isRunning || !candles.length} title="Run backtest">
          <Play size={18} />
          {isRunning ? "Running" : "Backtest"}
        </button>
      </div>
      <div className="panelMeta">
        <span>{candles.length ? `${candles.length} candles loaded` : "CSV format: timestamp,open,high,low,close,volume"}</span>
        {datasetHash && <code>{datasetHash.slice(0, 12)}</code>}
      </div>
      {error && <p className="errorText">{error}</p>}
    </section>
  );
}
