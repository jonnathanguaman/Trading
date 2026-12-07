from app.strategy.entities import Candle, SwingPoint


def _swings_at(candles: list[Candle], i: int, pivot_left: int, pivot_right: int, offset: int = 0) -> list[SwingPoint]:
    candle = candles[i]
    left = candles[i - pivot_left : i]
    right = candles[i + 1 : i + 1 + pivot_right]
    swings: list[SwingPoint] = []
    if all(candle.high > c.high for c in left) and all(candle.high >= c.high for c in right):
        swings.append(SwingPoint(candle.symbol, candle.timeframe, candle.timestamp, candle.high, offset + i, "HIGH"))
    if all(candle.low < c.low for c in left) and all(candle.low <= c.low for c in right):
        swings.append(SwingPoint(candle.symbol, candle.timeframe, candle.timestamp, candle.low, offset + i, "LOW"))
    return swings


def confirmed_swings(candles: list[Candle], pivot_left: int = 2, pivot_right: int = 2) -> list[SwingPoint]:
    swings: list[SwingPoint] = []
    for i in range(pivot_left, len(candles) - pivot_right):
        swings.extend(_swings_at(candles, i, pivot_left, pivot_right))
    return swings


def newly_confirmed_swing(candles: list[Candle], pivot_left: int, pivot_right: int, offset: int = 0) -> list[SwingPoint]:
    """Swings confirmed by the latest candle: only the bar `pivot_right` back can become one.

    `offset` is the global bar index of candles[0] when the caller keeps a trimmed history.
    """
    index = len(candles) - pivot_right - 1
    if index < pivot_left:
        return []
    return _swings_at(candles, index, pivot_left, pivot_right, offset)


def last_swings(swings: list[SwingPoint], kind: str, count: int) -> list[SwingPoint]:
    """The last `count` swings of one kind, oldest first, without scanning the whole history."""
    found: list[SwingPoint] = []
    for swing in reversed(swings):
        if swing.kind == kind:
            found.append(swing)
            if len(found) == count:
                break
    found.reverse()
    return found
