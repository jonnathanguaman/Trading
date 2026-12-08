from collections import deque

from app.strategy.entities import Candle


def true_range(candle: Candle, previous: Candle | None) -> float:
    if previous is None:
        return candle.high - candle.low
    return max(
        candle.high - candle.low,
        abs(candle.high - previous.close),
        abs(candle.low - previous.close),
    )


class IncrementalATR:
    """Same values as atr_series, one candle at a time, in O(1) per candle."""

    def __init__(self, period: int = 14) -> None:
        self.period = period
        self._window: deque[float] = deque(maxlen=period)
        self._count = 0
        self._previous: Candle | None = None
        self.value: float | None = None

    def update(self, candle: Candle) -> float | None:
        tr = true_range(candle, self._previous)
        self._previous = candle
        self._window.append(tr)
        self._count += 1
        if self._count < self.period:
            self.value = None
        elif self._count == self.period:
            self.value = sum(self._window) / self.period
        else:
            prior = self.value or sum(self._window) / self.period
            self.value = ((prior * (self.period - 1)) + tr) / self.period
        return self.value


def atr_series(candles: list[Candle], period: int = 14) -> list[float | None]:
    ranges: list[float] = []
    values: list[float | None] = []
    previous = None
    for candle in candles:
        ranges.append(true_range(candle, previous))
        previous = candle
        if len(ranges) < period:
            values.append(None)
        elif len(ranges) == period:
            values.append(sum(ranges[-period:]) / period)
        else:
            prior = values[-1] or sum(ranges[-period:]) / period
            values.append(((prior * (period - 1)) + ranges[-1]) / period)
    return values
