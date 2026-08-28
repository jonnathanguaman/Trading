import type { SummaryStats } from "../types/domain";

export function MetricStrip({ stats }: { stats?: SummaryStats }) {
  const values = [
    ["Setups", stats?.total_setups ?? 0],
    ["Win rate", `${(((stats?.win_rate ?? 0) * 100)).toFixed(1)}%`],
    ["Expectancy", `${(stats?.expectancy_r ?? 0).toFixed(2)}R`]
  ];
  return (
    <section className="metrics">
      {values.map(([label, value]) => (
        <div className="metric" key={label}>
          <span>{label}</span>
          <strong>{value}</strong>
        </div>
      ))}
    </section>
  );
}
