import csv
import json
from pathlib import Path

from app.backtest.engine import BacktestResult


def export_json(result: BacktestResult, path: str | Path) -> None:
    payload = {
        "symbol": result.symbol,
        "dataset_hash": result.dataset_hash,
        "config_hash": result.config_hash,
        "metrics": result.metrics,
        "setups": [setup.__dict__ for setup in result.setups],
    }
    Path(path).write_text(json.dumps(payload, default=str, indent=2), encoding="utf-8")


def export_csv(result: BacktestResult, path: str | Path) -> None:
    with Path(path).open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=["id", "symbol", "direction", "created_at", "score", "rr", "outcome"])
        writer.writeheader()
        for setup in result.setups:
            writer.writerow(
                {
                    "id": setup.id,
                    "symbol": setup.symbol,
                    "direction": setup.direction.value,
                    "created_at": setup.created_at,
                    "score": setup.score,
                    "rr": setup.rr,
                    "outcome": setup.outcome.value,
                }
            )
