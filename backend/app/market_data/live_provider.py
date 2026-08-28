from collections.abc import AsyncIterator

from app.strategy.entities import Candle


class LiveProvider:
    def __init__(self, api_key: str = "", api_secret: str = "") -> None:
        self.api_key = api_key
        self.api_secret = api_secret

    async def stream_trades(self, symbol: str) -> AsyncIterator[dict]:
        raise NotImplementedError("Configure a concrete broker/data adapter before live use")
        if False:
            yield {}

    async def stream_bars(self, symbol: str, timeframe: str) -> AsyncIterator[Candle]:
        raise NotImplementedError("Configure a concrete broker/data adapter before live use")
        if False:
            yield Candle(symbol=symbol, timeframe=timeframe, timestamp=None, open=0, high=0, low=0, close=0)

    async def get_historical_bars(self, symbol: str, timeframe: str) -> list[Candle]:
        raise NotImplementedError("Configure a concrete broker/data adapter before live use")
