import csv
from collections.abc import AsyncIterator, Iterator
from datetime import datetime
from pathlib import Path

from app.core.time import ensure_utc
from app.strategy.entities import Candle


class CSVProvider:
    def __init__(self, path: str | Path, symbol: str = "NQ", timeframe: str = "1m") -> None:
        self.path = Path(path)
        self.symbol = symbol
        self.timeframe = timeframe

    def iter_candles(self) -> Iterator[Candle]:
        """Stream candles from disk one row at a time."""
        with self.path.open(newline="", encoding="utf-8-sig") as handle:
            for row in csv.DictReader(handle):
                yield Candle(
                    symbol=row.get("symbol") or self.symbol,
                    timeframe=row.get("timeframe") or self.timeframe,
                    timestamp=ensure_utc(datetime.fromisoformat(row["timestamp"].replace("Z", "+00:00"))),
                    open=float(row["open"]),
                    high=float(row["high"]),
                    low=float(row["low"]),
                    close=float(row["close"]),
                    volume=float(row["volume"]) if row.get("volume") else None,
                )

    def _read(self) -> list[Candle]:
        return list(self.iter_candles())

    async def stream_trades(self, symbol: str) -> AsyncIterator[dict]:
        if False:
            yield {}

    async def stream_bars(self, symbol: str, timeframe: str) -> AsyncIterator[Candle]:
        for candle in self._read():
            if candle.symbol == symbol and candle.timeframe == timeframe:
                yield candle

    async def get_historical_bars(self, symbol: str, timeframe: str) -> list[Candle]:
        return [c for c in self._read() if c.symbol == symbol and c.timeframe == timeframe]
