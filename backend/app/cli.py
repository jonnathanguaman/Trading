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

# Roll-adjusted continuous data written by `adjust-rolls`; raw NQ.v.0 jumps at every contract roll.
DEFAULT_DATA_PATH = "../data/NQ_1m_2021-2026_adj.csv"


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


async def adjust_rolls(args: argparse.Namespace) -> None:
    from app.market_data import rolls as r

    gaps_path = Path(args.gaps)
    known = [] if args.refresh or not gaps_path.is_file() else r.load_rolls(gaps_path)
    front = r.front_contract(args.dbn)
    missing = r.unmeasured(r.find_rolls(front), known)
    print(f"{len(known)} rolls already measured in {gaps_path}; {len(missing)} new in these files")
    if missing:
        cost = r.estimate_cost(missing, args.window_minutes)
        print(f"new-contract windows of {args.window_minutes} min for {len(missing)} rolls cost ${cost:.4f} USD")
        if args.estimate_only:
            return
        if not args.yes:
            answer = input("Download and pay this amount? [y/N] ").strip().lower()
            if answer not in {"y", "yes", "s", "si"}:
                print("cancelled")
                return
        nxt = r.fetch_next_contract(missing, args.window_minutes)
        known = r.merge_rolls(known, r.measure_gaps(front, nxt, missing, args.window_minutes))
        r.save_rolls(known, gaps_path)
    elif args.estimate_only:
        return
    measured = known
    for roll in measured:
        print(f"  {roll.at:%Y-%m-%d %H:%M} {roll.old_id}->{roll.new_id} gap {roll.gap:+.2f} ({roll.method}, n={roll.samples})")
    for dbn in args.dbn:
        src = Path(str(dbn).replace(".dbn.zst", ".csv"))
        dst = src.with_name(src.stem + "_adj.csv")
        shifted = r.back_adjust(src, dst, measured)
        print(f"wrote {dst} ({shifted:,} bars shifted)")


def main() -> None:
    parser = argparse.ArgumentParser("NASDAQ IFVG Alerts V3")
    sub = parser.add_subparsers(dest="command", required=True)
    for command in ("import-data", "replay", "backtest", "validate-data"):
        p = sub.add_parser(command)
        p.add_argument("--path", default=DEFAULT_DATA_PATH,
                       help="1m CSV (default: roll-adjusted NQ 2021-2026, see adjust-rolls)")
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
    a = sub.add_parser("adjust-rolls", help="Back-adjust continuous-contract CSVs for roll gaps")
    a.add_argument("--dbn", nargs="+", required=True, help="Raw .dbn.zst files; each has a .csv beside it")
    a.add_argument("--gaps", default="../data/NQ_roll_gaps.csv", help="Measured gaps (reused if present)")
    a.add_argument("--window-minutes", type=int, default=60)
    a.add_argument("--refresh", action="store_true", help="Measure every roll again, not only those missing from --gaps")
    a.add_argument("--estimate-only", action="store_true")
    a.add_argument("--yes", action="store_true")
    args = parser.parse_args()
    handlers = {
        "import-data": import_data,
        "replay": replay,
        "backtest": backtest,
        "validate-data": validate_data,
        "download-databento": download_databento,
        "adjust-rolls": adjust_rolls,
    }
    asyncio.run(handlers[args.command](args))


if __name__ == "__main__":
    main()
