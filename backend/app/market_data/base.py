from collections.abc import AsyncIterator, Iterable
from typing import Protocol

from app.strategy.entities import Candle


class MarketDataProvider(Protocol):
    async def stream_trades(self, symbol: str) -> AsyncIterator[dict]: ...
    async def stream_bars(self, symbol: str, timeframe: str) -> AsyncIterator[Candle]: ...
    async def get_historical_bars(self, symbol: str, timeframe: str) -> list[Candle]: ...


class StaticBarsProvider:
    def __init__(self, candles: Iterable[Candle]) -> None:
        self.candles = list(candles)

    async def stream_trades(self, symbol: str) -> AsyncIterator[dict]:
        if False:
            yield {}

    async def stream_bars(self, symbol: str, timeframe: str) -> AsyncIterator[Candle]:
        for candle in self.candles:
            if candle.symbol == symbol and candle.timeframe == timeframe:
                yield candle

    async def get_historical_bars(self, symbol: str, timeframe: str) -> list[Candle]:
        return [c for c in self.candles if c.symbol == symbol and c.timeframe == timeframe]
