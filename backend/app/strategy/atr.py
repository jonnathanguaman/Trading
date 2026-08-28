from app.strategy.entities import Candle


def true_range(candle: Candle, previous: Candle | None) -> float:
    if previous is None:
        return candle.high - candle.low
    return max(
        candle.high - candle.low,
        abs(candle.high - previous.close),
        abs(candle.low - previous.close),
    )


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
