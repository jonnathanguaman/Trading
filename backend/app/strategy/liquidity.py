from collections import defaultdict
from datetime import date

from app.core.time import in_ny_window, to_ny
from app.strategy.entities import Candle, LiquidityLevel, LiquidityType, SwingPoint


def previous_day_levels(candles: list[Candle]) -> list[LiquidityLevel]:
    by_day: dict[date, list[Candle]] = defaultdict(list)
    for candle in candles:
        by_day[to_ny(candle.timestamp).date()].append(candle)
    days = sorted(by_day)
    levels: list[LiquidityLevel] = []
    for previous, current in zip(days, days[1:], strict=False):
        prev_candles = by_day[previous]
        first_current = by_day[current][0]
        levels.append(
            LiquidityLevel(
                first_current.symbol,
                first_current.timeframe,
                LiquidityType.PREVIOUS_DAY_HIGH,
                max(c.high for c in prev_candles),
                first_current.timestamp,
                1.0,
            )
        )
        levels.append(
            LiquidityLevel(
                first_current.symbol,
                first_current.timeframe,
                LiquidityType.PREVIOUS_DAY_LOW,
                min(c.low for c in prev_candles),
                first_current.timestamp,
                1.0,
            )
        )
    return levels


def premarket_levels(candles: list[Candle], start: str = "04:00", end: str = "09:29") -> list[LiquidityLevel]:
    by_day: dict[date, list[Candle]] = defaultdict(list)
    for candle in candles:
        if in_ny_window(candle.timestamp, start, end):
            by_day[to_ny(candle.timestamp).date()].append(candle)
    levels: list[LiquidityLevel] = []
    for day_candles in by_day.values():
        if not day_candles:
            continue
        created = day_candles[-1].timestamp
        sample = day_candles[-1]
        levels.append(LiquidityLevel(sample.symbol, sample.timeframe, LiquidityType.PREMARKET_HIGH, max(c.high for c in day_candles), created, 1.0))
        levels.append(LiquidityLevel(sample.symbol, sample.timeframe, LiquidityType.PREMARKET_LOW, min(c.low for c in day_candles), created, 1.0))
    return levels


def swing_liquidity(swings: list[SwingPoint]) -> list[LiquidityLevel]:
    output = []
    for swing in swings:
        output.append(
            LiquidityLevel(
                swing.symbol,
                swing.timeframe,
                LiquidityType.SWING_HIGH if swing.kind == "HIGH" else LiquidityType.SWING_LOW,
                swing.price,
                swing.timestamp,
                0.7,
            )
        )
    return output


def equal_levels(
    candles: list[Candle],
    tick_size: float,
    tolerance_ticks: int = 4,
    min_touches: int = 2,
    max_age_bars: int = 100,
) -> list[LiquidityLevel]:
    tolerance = tick_size * tolerance_ticks
    recent = candles[-max_age_bars:]
    levels: list[LiquidityLevel] = []
    for attr, level_type in (("high", LiquidityType.EQUAL_HIGHS), ("low", LiquidityType.EQUAL_LOWS)):
        clusters: list[list[Candle]] = []
        for candle in recent:
            price = getattr(candle, attr)
            for cluster in clusters:
                avg = sum(getattr(c, attr) for c in cluster) / len(cluster)
                if abs(price - avg) <= tolerance:
                    cluster.append(candle)
                    break
            else:
                clusters.append([candle])
        for cluster in clusters:
            if len(cluster) >= min_touches:
                sample = cluster[-1]
                price = sum(getattr(c, attr) for c in cluster) / len(cluster)
                levels.append(LiquidityLevel(sample.symbol, sample.timeframe, level_type, price, sample.timestamp, min(len(cluster) / 4, 1.0)))
    return levels
