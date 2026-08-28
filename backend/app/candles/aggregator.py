from datetime import datetime, timedelta

from app.core.time import ensure_utc
from app.strategy.entities import Candle


def timeframe_to_timedelta(timeframe: str) -> timedelta:
    if timeframe.endswith("m"):
        return timedelta(minutes=int(timeframe[:-1]))
    if timeframe.endswith("h"):
        return timedelta(hours=int(timeframe[:-1]))
    raise ValueError(f"Unsupported timeframe {timeframe}")


def floor_timestamp(timestamp: datetime, timeframe: str) -> datetime:
    value = ensure_utc(timestamp)
    delta = timeframe_to_timedelta(timeframe)
    seconds = int(delta.total_seconds())
    epoch = int(value.timestamp())
    floored = epoch - (epoch % seconds)
    return datetime.fromtimestamp(floored, tz=value.tzinfo)


class CandleAggregator:
    def __init__(self, target_timeframe: str) -> None:
        self.target_timeframe = target_timeframe
        self._current: list[Candle] = []
        self._bucket_start: datetime | None = None

    def update(self, candle: Candle) -> Candle | None:
        bucket = floor_timestamp(candle.timestamp, self.target_timeframe)
        if self._bucket_start is None:
            self._bucket_start = bucket
        if bucket != self._bucket_start:
            completed = self._build()
            self._current = [candle]
            self._bucket_start = bucket
            return completed
        self._current.append(candle)
        return None

    def flush(self) -> Candle | None:
        return self._build() if self._current else None

    def _build(self) -> Candle:
        first = self._current[0]
        last = self._current[-1]
        return Candle(
            symbol=first.symbol,
            timeframe=self.target_timeframe,
            timestamp=self._bucket_start or first.timestamp,
            open=first.open,
            high=max(c.high for c in self._current),
            low=min(c.low for c in self._current),
            close=last.close,
            volume=sum(c.volume or 0 for c in self._current),
        )
