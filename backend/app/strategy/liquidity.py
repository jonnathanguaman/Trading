import math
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


class SessionLevelTracker:
    """Incremental previous_day_levels + premarket_levels.

    Feeding candles one by one yields, at each candle, the levels that a full
    recomputation over all candles so far would add for the first time.
    """

    def __init__(self, premarket_start: str = "04:00", premarket_end: str = "09:29") -> None:
        self.premarket_start = premarket_start
        self.premarket_end = premarket_end
        self._day: date | None = None
        self._day_high = 0.0
        self._day_low = 0.0
        self._premarket_day: date | None = None
        self._premarket_high = 0.0
        self._premarket_low = 0.0

    def update(self, candle: Candle) -> list[LiquidityLevel]:
        levels: list[LiquidityLevel] = []
        day = to_ny(candle.timestamp).date()
        if self._day is None or day != self._day:
            if self._day is not None:
                levels.append(LiquidityLevel(candle.symbol, candle.timeframe, LiquidityType.PREVIOUS_DAY_HIGH, self._day_high, candle.timestamp, 1.0))
                levels.append(LiquidityLevel(candle.symbol, candle.timeframe, LiquidityType.PREVIOUS_DAY_LOW, self._day_low, candle.timestamp, 1.0))
            self._day, self._day_high, self._day_low = day, candle.high, candle.low
        else:
            self._day_high = max(self._day_high, candle.high)
            self._day_low = min(self._day_low, candle.low)
        if in_ny_window(candle.timestamp, self.premarket_start, self.premarket_end):
            if day != self._premarket_day:
                self._premarket_day, self._premarket_high, self._premarket_low = day, candle.high, candle.low
            else:
                self._premarket_high = max(self._premarket_high, candle.high)
                self._premarket_low = min(self._premarket_low, candle.low)
            levels.append(LiquidityLevel(candle.symbol, candle.timeframe, LiquidityType.PREMARKET_HIGH, self._premarket_high, candle.timestamp, 1.0))
            levels.append(LiquidityLevel(candle.symbol, candle.timeframe, LiquidityType.PREMARKET_LOW, self._premarket_low, candle.timestamp, 1.0))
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


def _cluster_prices(candles: list[Candle], attr: str, tolerance: float) -> list[list]:
    """Greedy first-fit clustering: each price joins the oldest cluster whose average
    is within tolerance, otherwise it starts a new one.

    Each cluster is [running total, touches, last candle, average]. Adding prices in
    arrival order gives the same float as sum() over the cluster. Clusters are indexed
    by bucket = floor(average / tolerance), so a price only checks the nearby buckets.
    """
    clusters: list[list] = []
    if tolerance <= 0:
        for candle in candles:
            price = getattr(candle, attr)
            for cluster in clusters:
                if abs(price - cluster[3]) <= tolerance:
                    cluster[0] += price
                    cluster[1] += 1
                    cluster[2] = candle
                    cluster[3] = cluster[0] / cluster[1]
                    break
            else:
                clusters.append([0 + price, 1, candle, price])
        return clusters

    floor = math.floor
    buckets: dict[int, list[int]] = {}
    for candle in candles:
        price = getattr(candle, attr)
        key = floor(price / tolerance)
        best = -1
        # +-2 buckets instead of +-1 guards against float rounding at bucket edges.
        for k in (key - 2, key - 1, key, key + 1, key + 2):
            members = buckets.get(k)
            if members:
                for i in members:
                    if (best < 0 or i < best) and abs(price - clusters[i][3]) <= tolerance:
                        best = i
        if best >= 0:
            cluster = clusters[best]
            old_key = floor(cluster[3] / tolerance)
            cluster[0] += price
            cluster[1] += 1
            cluster[2] = candle
            cluster[3] = cluster[0] / cluster[1]
            new_key = floor(cluster[3] / tolerance)
            if new_key != old_key:
                buckets[old_key].remove(best)
                buckets.setdefault(new_key, []).append(best)
        else:
            clusters.append([0 + price, 1, candle, price])
            buckets.setdefault(key, []).append(len(clusters) - 1)
    return clusters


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
        clusters = _cluster_prices(recent, attr, tolerance)
        for total, touches, sample, _ in clusters:
            if touches >= min_touches:
                levels.append(LiquidityLevel(sample.symbol, sample.timeframe, level_type, total / touches, sample.timestamp, min(touches / 4, 1.0)))
    return levels
