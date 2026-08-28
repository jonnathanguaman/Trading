from app.core.config import DisplacementConfig
from app.strategy.entities import Candle, Direction, Displacement


def detect_displacement(
    candle: Candle,
    atr: float | None,
    config: DisplacementConfig,
) -> Displacement | None:
    if not atr or atr <= 0 or candle.range <= 0:
        return None
    body_ratio = candle.body / candle.range
    direction = Direction.BULLISH if candle.close > candle.open else Direction.BEARISH
    close_location = (
        (candle.close - candle.low) / candle.range
        if direction == Direction.BULLISH
        else (candle.high - candle.close) / candle.range
    )
    body_atr = candle.body / atr
    range_atr = candle.range / atr
    if (
        body_atr >= config.body_atr_multiplier
        and range_atr >= config.range_atr_multiplier
        and body_ratio >= config.min_body_ratio
        and close_location >= config.min_close_location
    ):
        return Displacement(
            symbol=candle.symbol,
            timeframe=candle.timeframe,
            timestamp=candle.timestamp,
            direction=direction,
            body_atr=body_atr,
            range_atr=range_atr,
            body_ratio=body_ratio,
            close_location=close_location,
        )
    return None
