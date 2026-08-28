import asyncio
from collections.abc import AsyncIterator, Iterable

from app.strategy.entities import Candle


class ReplayProvider:
    def __init__(self, candles: Iterable[Candle], speed: str = "MAX") -> None:
        self.candles = list(candles)
        self.speed = speed.upper()

    async def stream_trades(self, symbol: str) -> AsyncIterator[dict]:
        if False:
            yield {}

    async def stream_bars(self, symbol: str, timeframe: str) -> AsyncIterator[Candle]:
        previous = None
        for candle in self.candles:
            if candle.symbol != symbol or candle.timeframe != timeframe:
                continue
            if previous and self.speed != "MAX":
                multiplier = float(self.speed.replace("X", ""))
                delay = max((candle.timestamp - previous.timestamp).total_seconds() / multiplier, 0)
                await asyncio.sleep(delay)
            previous = candle
            yield candle

    async def get_historical_bars(self, symbol: str, timeframe: str) -> list[Candle]:
        return [c for c in self.candles if c.symbol == symbol and c.timeframe == timeframe]
