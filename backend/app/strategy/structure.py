from app.core.config import MSSConfig
from app.strategy.entities import Candle, Direction, Displacement, MarketStructureShift, SwingPoint


def _last_before(swings: list[SwingPoint], kind: str, candle: Candle) -> SwingPoint | None:
    return next((s for s in reversed(swings) if s.kind == kind and s.timestamp < candle.timestamp), None)


def detect_mss(
    candle: Candle,
    swings: list[SwingPoint],
    displacement: Displacement | None,
    config: MSSConfig,
) -> MarketStructureShift | None:
    if config.require_displacement and displacement is None:
        return None
    last_low = _last_before(swings, "LOW", candle)
    last_high = _last_before(swings, "HIGH", candle)
    if last_low and candle.close < last_low.price:
        if not displacement or displacement.direction == Direction.BEARISH:
            return MarketStructureShift(candle.symbol, candle.timeframe, Direction.BEARISH, last_low.price, candle.timestamp, last_low.timestamp)
    if last_high and candle.close > last_high.price:
        if not displacement or displacement.direction == Direction.BULLISH:
            return MarketStructureShift(candle.symbol, candle.timeframe, Direction.BULLISH, last_high.price, candle.timestamp, last_high.timestamp)
    return None
