import math
from collections import defaultdict
from datetime import date, timedelta

from app.core.time import in_ny_window, parse_hhmm, to_ny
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


class _Window:
    """Running high/low of one time window per trading day."""

    def __init__(self, start: str, end: str, high_type: LiquidityType, low_type: LiquidityType) -> None:
        self.start, self.end = start, end
        self.high_type, self.low_type = high_type, low_type
        self.day: date | None = None
        self.high = 0.0
        self.low = 0.0
        self.pending = False

    def add(self, day: date, candle: Candle) -> None:
        if day != self.day:
            self.day, self.high, self.low = day, candle.high, candle.low
        else:
            self.high = max(self.high, candle.high)
            self.low = min(self.low, candle.low)
        self.pending = True

    def levels(self, candle: Candle) -> list[LiquidityLevel]:
        return [
            LiquidityLevel(candle.symbol, candle.timeframe, self.high_type, self.high, candle.timestamp, 1.0),
            LiquidityLevel(candle.symbol, candle.timeframe, self.low_type, self.low, candle.timestamp, 1.0),
        ]


class SessionLevelTracker:
    """Previous-day, premarket and session highs/lows, one candle at a time.

    - Previous day: high/low of the last trading day, published at the first candle of
      the next one. A trading day starts at `trading_day_start` NY time ("18:00" follows
      the CME Globex session; "00:00" is the calendar day).
    - Premarket: with premarket_mode="final" one PMH/PML is published at the first candle
      after the window, with the window's final values (spec §12). "running" publishes
      the running high/low at every candle inside the window.
    - Sessions: each (start, end) window publishes SESSION_HIGH/SESSION_LOW at the first
      candle after it ends.
    """

    def __init__(
        self,
        premarket_start: str = "04:00",
        premarket_end: str = "09:29",
        trading_day_start: str = "00:00",
        premarket_mode: str = "running",
        sessions: list[tuple[str, str]] | None = None,
    ) -> None:
        start = parse_hhmm(trading_day_start)
        self._day_offset = timedelta(hours=start.hour, minutes=start.minute)
        self.premarket_mode = premarket_mode
        self._premarket = _Window(premarket_start, premarket_end, LiquidityType.PREMARKET_HIGH, LiquidityType.PREMARKET_LOW)
        self._sessions = [_Window(a, b, LiquidityType.SESSION_HIGH, LiquidityType.SESSION_LOW) for a, b in sessions or []]
        self._day: date | None = None
        self._day_high = 0.0
        self._day_low = 0.0

    def trading_day(self, candle: Candle) -> date:
        local = to_ny(candle.timestamp)
        if not self._day_offset:
            return local.date()
        return (local - self._day_offset).date() + timedelta(days=1)

    def update(self, candle: Candle) -> list[LiquidityLevel]:
        levels: list[LiquidityLevel] = []
        day = self.trading_day(candle)
        if self._day is None or day != self._day:
            if self._day is not None:
                levels.append(LiquidityLevel(candle.symbol, candle.timeframe, LiquidityType.PREVIOUS_DAY_HIGH, self._day_high, candle.timestamp, 1.0))
                levels.append(LiquidityLevel(candle.symbol, candle.timeframe, LiquidityType.PREVIOUS_DAY_LOW, self._day_low, candle.timestamp, 1.0))
            self._day, self._day_high, self._day_low = day, candle.high, candle.low
        else:
            self._day_high = max(self._day_high, candle.high)
            self._day_low = min(self._day_low, candle.low)

        premarket = self._premarket
        if in_ny_window(candle.timestamp, premarket.start, premarket.end):
            premarket.add(day, candle)
            if self.premarket_mode == "running":
                levels.extend(premarket.levels(candle))
        elif premarket.pending and self.premarket_mode == "final":
            levels.extend(premarket.levels(candle))
            premarket.pending = False

        for session in self._sessions:
            if in_ny_window(candle.timestamp, session.start, session.end):
                session.add(day, candle)
            elif session.pending:
                levels.extend(session.levels(candle))
                session.pending = False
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
