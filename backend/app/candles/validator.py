from collections.abc import Iterable
from decimal import Decimal, ROUND_HALF_UP

from app.strategy.entities import Candle


class CandleValidationError(ValueError):
    pass


def normalize_price(price: float, tick_size: Decimal) -> float:
    decimal_price = Decimal(str(price))
    ticks = (decimal_price / tick_size).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    return float(ticks * tick_size)


def validate_candle(candle: Candle, tick_size: Decimal) -> Candle:
    if candle.high < candle.low:
        raise CandleValidationError("high cannot be lower than low")
    if not candle.low <= candle.open <= candle.high:
        raise CandleValidationError("open must be inside candle range")
    if not candle.low <= candle.close <= candle.high:
        raise CandleValidationError("close must be inside candle range")
    return Candle(
        symbol=candle.symbol,
        timeframe=candle.timeframe,
        timestamp=candle.timestamp,
        open=normalize_price(candle.open, tick_size),
        high=normalize_price(candle.high, tick_size),
        low=normalize_price(candle.low, tick_size),
        close=normalize_price(candle.close, tick_size),
        volume=candle.volume,
    )


def validate_sequence(candles: Iterable[Candle], tick_size: Decimal) -> list[Candle]:
    seen = set()
    previous = None
    output = []
    for candle in candles:
        validated = validate_candle(candle, tick_size)
        if validated.timestamp in seen:
            raise CandleValidationError(f"duplicate timestamp: {validated.timestamp.isoformat()}")
        if previous and validated.timestamp <= previous.timestamp:
            raise CandleValidationError("candles must be sorted in strictly ascending order")
        seen.add(validated.timestamp)
        previous = validated
        output.append(validated)
    return output
