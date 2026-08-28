import { Activity, Bell, Settings } from "lucide-react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { api } from "../api/client";
import { MarketChart } from "../charts/MarketChart";
import { BacktestPanel } from "../components/BacktestPanel";
import { MetricStrip } from "../components/MetricStrip";
import { SetupTable } from "../components/SetupTable";
import type { BacktestResult, Candle } from "../types/domain";

export function Dashboard() {
  const [loadedCandles, setLoadedCandles] = useState<Candle[]>([]);
  const [backtest, setBacktest] = useState<BacktestResult | null>(null);
  const [runError, setRunError] = useState("");
  const stats = useQuery({ queryKey: ["stats"], queryFn: api.summary });
  const setups = useQuery({ queryKey: ["setups"], queryFn: api.setups });
  const health = useQuery({ queryKey: ["health"], queryFn: api.health, refetchInterval: 10000 });
  const runBacktest = useMutation({
    mutationFn: ({ symbol, candles, datasetHash }: { symbol: string; candles: Candle[]; datasetHash: string }) =>
      api.runBacktest(symbol, candles, datasetHash),
    onSuccess: (result, variables) => {
      setBacktest(result);
      setLoadedCandles(variables.candles);
      setRunError("");
    },
    onError: (error) => setRunError(error instanceof Error ? error.message : "Backtest failed")
  });

  const activeStats = backtest?.metrics ?? stats.data;
  const activeSetups = backtest?.setups ?? setups.data ?? [];

  return (
    <main>
      <header>
        <div>
          <h1>NASDAQ IFVG Alerts V3</h1>
          <p>NQ/MNQ monitoring, replay, backtest, alerts and journal.</p>
        </div>
        <nav>
          <button title="Live status"><Activity size={18} />{health.data?.status ?? "..."}</button>
          <button title="Alerts"><Bell size={18} />Alerts</button>
          <button title="Settings"><Settings size={18} />Config</button>
        </nav>
      </header>
      <BacktestPanel
        isRunning={runBacktest.isPending}
        onRun={(symbol, candles, datasetHash) => runBacktest.mutateAsync({ symbol, candles, datasetHash })}
      />
      {runError && <p className="errorText">{runError}</p>}
      {backtest && (
        <section className="runSummary">
          <span>Run {backtest.id}</span>
          <code>{backtest.config_hash.slice(0, 12)}</code>
          <strong>{backtest.events.length} events</strong>
        </section>
      )}
      <MetricStrip stats={activeStats} />
      <section className="workspace">
        <MarketChart candles={loadedCandles} setups={activeSetups} />
        <aside>
          <h2>Setup Quality</h2>
          <p>Load a CSV, run the backend backtest, and inspect generated setups with score reasons, entry, SL and targets.</p>
          <div className="statusLine"><span /> No auto execution</div>
          <div className="statusLine"><span /> UTC storage, NY sessions</div>
          <div className="statusLine"><span /> Replay/backtest deterministic</div>
          {activeSetups[0] && (
            <div className="reasonList">
              <h2>Latest Reasons</h2>
              {activeSetups[0].reasons.map((reason) => (
                <div key={`${reason.type}-${reason.score}`}>
                  <strong>{reason.type}</strong>
                  <span>+{reason.score}</span>
                  <p>{reason.detail}</p>
                </div>
              ))}
            </div>
          )}
        </aside>
      </section>
      <SetupTable setups={activeSetups} />
    </main>
  );
}
