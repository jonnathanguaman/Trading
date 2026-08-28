import argparse
import asyncio
import hashlib
import json
from pathlib import Path

from app.backtest.engine import BacktestEngine
from app.core.config import load_strategy_config
from app.market_data.csv_provider import CSVProvider


async def import_data(args: argparse.Namespace) -> None:
    provider = CSVProvider(args.path, args.symbol, args.timeframe)
    candles = await provider.get_historical_bars(args.symbol, args.timeframe)
    print(f"validated {len(candles)} candles from {args.path}")


async def backtest(args: argparse.Namespace) -> None:
    config = load_strategy_config(args.config)
    provider = CSVProvider(args.path, args.symbol, "1m")
    candles = await provider.get_historical_bars(args.symbol, "1m")
    dataset_hash = hashlib.sha256(Path(args.path).read_bytes()).hexdigest()
    result = BacktestEngine(config).run(args.symbol, candles, dataset_hash)
    print(json.dumps({"metrics": result.metrics, "setups": len(result.setups)}, indent=2))


async def replay(args: argparse.Namespace) -> None:
    await backtest(args)


async def validate_data(args: argparse.Namespace) -> None:
    await import_data(args)


def main() -> None:
    parser = argparse.ArgumentParser("NASDAQ IFVG Alerts V3")
    sub = parser.add_subparsers(dest="command", required=True)
    for command in ("import-data", "replay", "backtest", "validate-data"):
        p = sub.add_parser(command)
        p.add_argument("--path", required=True)
        p.add_argument("--symbol", default="NQ")
        p.add_argument("--timeframe", default="1m")
        p.add_argument("--config", default="config/strategy.default.yaml")
    args = parser.parse_args()
    handlers = {
        "import-data": import_data,
        "replay": replay,
        "backtest": backtest,
        "validate-data": validate_data,
    }
    asyncio.run(handlers[args.command](args))


if __name__ == "__main__":
    main()
