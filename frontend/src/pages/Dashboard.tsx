import { Activity, Bell, Settings } from "lucide-react";
import { useQuery } from "@tanstack/react-query";
import { api } from "../api/client";
import { MarketChart } from "../charts/MarketChart";
import { MetricStrip } from "../components/MetricStrip";
import { SetupTable } from "../components/SetupTable";

export function Dashboard() {
  const stats = useQuery({ queryKey: ["stats"], queryFn: api.summary });
  const setups = useQuery({ queryKey: ["setups"], queryFn: api.setups });
  const health = useQuery({ queryKey: ["health"], queryFn: api.health, refetchInterval: 10000 });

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
      <MetricStrip stats={stats.data} />
      <section className="workspace">
        <MarketChart />
        <aside>
          <h2>Setup Quality</h2>
          <p>Only alerts with score above threshold are triggered; each setup stores score reasons and config hash.</p>
          <div className="statusLine"><span /> No auto execution</div>
          <div className="statusLine"><span /> UTC storage, NY sessions</div>
          <div className="statusLine"><span /> Replay/backtest deterministic</div>
        </aside>
      </section>
      <SetupTable setups={setups.data} />
    </main>
  );
}
