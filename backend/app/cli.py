import argparse
import asyncio
import hashlib
import json
import time
from pathlib import Path

from app.backtest.engine import BacktestEngine
from app.core.config import load_strategy_config
from app.market_data.csv_provider import CSVProvider
from app.market_data.databento_provider import download_ohlcv_1m_csv, estimate_ohlcv_1m


async def import_data(args: argparse.Namespace) -> None:
    provider = CSVProvider(args.path, args.symbol, args.timeframe)
    candles = await provider.get_historical_bars(args.symbol, args.timeframe)
    print(f"validated {len(candles)} candles from {args.path}")


async def backtest(args: argparse.Namespace) -> None:
    config = load_strategy_config(args.config)
    provider = CSVProvider(args.path, args.symbol, "1m")
    candles = (c for c in provider.iter_candles() if c.symbol == args.symbol and c.timeframe == "1m")
    dataset_hash = _file_sha256(Path(args.path))
    started = time.perf_counter()
    result = BacktestEngine(config).run(args.symbol, candles, dataset_hash, keep_events=False)
    elapsed = time.perf_counter() - started
    print(
        json.dumps(
            {
                "metrics": result.metrics,
                "setups": len(result.setups),
                "events": result.event_count,
                "dataset_hash": dataset_hash,
                "config_hash": result.config_hash,
                "elapsed_seconds": round(elapsed, 1),
            },
            indent=2,
        )
    )


def _file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


async def replay(args: argparse.Namespace) -> None:
    await backtest(args)


async def validate_data(args: argparse.Namespace) -> None:
    await import_data(args)


async def download_databento(args: argparse.Namespace) -> None:
    estimate = estimate_ohlcv_1m(
        symbol=args.databento_symbol,
        start=args.start,
        end=args.end,
        dataset=args.dataset,
        stype_in=args.stype_in,
    )
    print(
        f"{estimate.symbol} {estimate.start} -> {estimate.end}: "
        f"{estimate.record_count:,} bars, {estimate.billable_bytes / 1_048_576:.2f} MiB, "
        f"estimated cost ${estimate.cost_usd:.2f} USD"
    )
    if args.estimate_only:
        return
    if not args.yes:
        answer = input("Download and pay this amount? [y/N] ").strip().lower()
        if answer not in {"y", "yes", "s", "si"}:
            print("cancelled")
            return
    path = download_ohlcv_1m_csv(
        symbol=args.databento_symbol,
        start=args.start,
        end=args.end,
        output=args.output,
        dataset=args.dataset,
        stype_in=args.stype_in,
    )
    print(f"downloaded {args.databento_symbol} OHLCV-1m to {path}")


def main() -> None:
    parser = argparse.ArgumentParser("NASDAQ IFVG Alerts V3")
    sub = parser.add_subparsers(dest="command", required=True)
    for command in ("import-data", "replay", "backtest", "validate-data"):
        p = sub.add_parser(command)
        p.add_argument("--path", required=True)
        p.add_argument("--symbol", default="NQ")
        p.add_argument("--timeframe", default="1m")
        p.add_argument("--config", default="config/strategy.default.yaml")
    d = sub.add_parser("download-databento")
    d.add_argument("--databento-symbol", default="NQ.v.0")
    d.add_argument("--start", required=True)
    d.add_argument("--end", required=True)
    d.add_argument("--output", default="../data/NQ_databento_1m.csv")
    d.add_argument("--dataset", default="GLBX.MDP3")
    d.add_argument("--stype-in", default="continuous")
    d.add_argument("--estimate-only", action="store_true", help="Print the cost estimate and exit")
    d.add_argument("--yes", action="store_true", help="Skip the cost confirmation prompt")
    args = parser.parse_args()
    handlers = {
        "import-data": import_data,
        "replay": replay,
        "backtest": backtest,
        "validate-data": validate_data,
        "download-databento": download_databento,
    }
    asyncio.run(handlers[args.command](args))


if __name__ == "__main__":
    main()
