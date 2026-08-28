from decimal import Decimal

from app.core.config import SweepConfig
from app.strategy.entities import Candle, Direction, LiquidityLevel, LiquiditySweep, LiquidityType


def detect_sweeps(
    candle: Candle,
    levels: list[LiquidityLevel],
    tick_size: Decimal,
    config: SweepConfig,
) -> list[LiquiditySweep]:
    output = []
    min_penetration = float(tick_size * config.min_penetration_ticks)
    upper_types = {LiquidityType.PREVIOUS_DAY_HIGH, LiquidityType.PREMARKET_HIGH, LiquidityType.SESSION_HIGH, LiquidityType.SWING_HIGH, LiquidityType.EQUAL_HIGHS}
    for level in levels:
        if not level.active or level.symbol != candle.symbol:
            continue
        if level.type in upper_types:
            penetrated = candle.high > level.price + min_penetration
            rejected = candle.close < level.price if config.require_close_back_inside else True
            if penetrated and rejected:
                level.active = False
                level.swept_at = candle.timestamp
                output.append(LiquiditySweep(level.id, Direction.BEARISH, candle.high, candle.timestamp, candle.timestamp, (candle.high - level.price) / float(tick_size)))
        else:
            penetrated = candle.low < level.price - min_penetration
            rejected = candle.close > level.price if config.require_close_back_inside else True
            if penetrated and rejected:
                level.active = False
                level.swept_at = candle.timestamp
                output.append(LiquiditySweep(level.id, Direction.BULLISH, candle.low, candle.timestamp, candle.timestamp, (level.price - candle.low) / float(tick_size)))
    return output
