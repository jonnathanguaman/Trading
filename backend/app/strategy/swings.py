from app.strategy.entities import Candle, SwingPoint


def confirmed_swings(candles: list[Candle], pivot_left: int = 2, pivot_right: int = 2) -> list[SwingPoint]:
    swings: list[SwingPoint] = []
    total = len(candles)
    for i in range(pivot_left, total - pivot_right):
        candle = candles[i]
        left = candles[i - pivot_left : i]
        right = candles[i + 1 : i + 1 + pivot_right]
        if all(candle.high > c.high for c in left) and all(candle.high >= c.high for c in right):
            swings.append(SwingPoint(candle.symbol, candle.timeframe, candle.timestamp, candle.high, i, "HIGH"))
        if all(candle.low < c.low for c in left) and all(candle.low <= c.low for c in right):
            swings.append(SwingPoint(candle.symbol, candle.timeframe, candle.timestamp, candle.low, i, "LOW"))
    return swings


def newly_confirmed_swing(candles: list[Candle], pivot_left: int, pivot_right: int) -> list[SwingPoint]:
    index = len(candles) - pivot_right - 1
    if index < pivot_left:
        return []
    return [s for s in confirmed_swings(candles, pivot_left, pivot_right) if s.index == index]
