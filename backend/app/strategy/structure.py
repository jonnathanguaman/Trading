from app.core.config import MSSConfig
from app.strategy.entities import Candle, Direction, Displacement, MarketStructureShift, SwingPoint


def detect_mss(
    candle: Candle,
    swings: list[SwingPoint],
    displacement: Displacement | None,
    config: MSSConfig,
) -> MarketStructureShift | None:
    if config.require_displacement and displacement is None:
        return None
    lows = [s for s in swings if s.kind == "LOW" and s.timestamp < candle.timestamp]
    highs = [s for s in swings if s.kind == "HIGH" and s.timestamp < candle.timestamp]
    if lows and candle.close < lows[-1].price:
        if not displacement or displacement.direction == Direction.BEARISH:
            return MarketStructureShift(candle.symbol, candle.timeframe, Direction.BEARISH, lows[-1].price, candle.timestamp, lows[-1].timestamp)
    if highs and candle.close > highs[-1].price:
        if not displacement or displacement.direction == Direction.BULLISH:
            return MarketStructureShift(candle.symbol, candle.timeframe, Direction.BULLISH, highs[-1].price, candle.timestamp, highs[-1].timestamp)
    return None
