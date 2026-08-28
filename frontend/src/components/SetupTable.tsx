import type { Setup } from "../types/domain";

export function SetupTable({ setups }: { setups?: Setup[] }) {
  return (
    <section className="tableWrap">
      <table>
        <thead>
          <tr>
            <th>Time</th>
            <th>Symbol</th>
            <th>Side</th>
            <th>Score</th>
            <th>Entry</th>
            <th>SL</th>
            <th>TP2</th>
            <th>RR</th>
            <th>Outcome</th>
          </tr>
        </thead>
        <tbody>
          {(setups ?? []).map((setup) => (
            <tr key={setup.id}>
              <td>{new Date(setup.created_at).toLocaleString()}</td>
              <td>{setup.symbol}</td>
              <td className={setup.direction === "LONG" ? "long" : "short"}>{setup.direction}</td>
              <td>{setup.score}</td>
              <td>{setup.entry.toFixed(2)}</td>
              <td>{setup.stop.toFixed(2)}</td>
              <td>{setup.targets[1]?.toFixed(2)}</td>
              <td>{setup.rr.toFixed(2)}</td>
              <td>{setup.outcome ?? "OPEN"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}
