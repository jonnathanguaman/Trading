from datetime import datetime
from zoneinfo import ZoneInfo

from app.strategy.entities import Candle, LiquidityType
from app.strategy.liquidity import SessionLevelTracker

NY = ZoneInfo("America/New_York")


def ny_bar(day: int, hh: int, mm: int, high: float, low: float) -> Candle:
    ts = datetime(2026, 8, day, hh, mm, tzinfo=NY)
    return Candle("NQ", "5m", ts, (high + low) / 2, high, low, (high + low) / 2, 1)


def collect(tracker: SessionLevelTracker, bars: list[Candle]) -> list[tuple]:
    out = []
    for bar in bars:
        out.extend((level.type, level.price, level.created_at) for level in tracker.update(bar))
    return out


def test_premarket_final_publishes_one_level_after_the_window():
    tracker = SessionLevelTracker(trading_day_start="18:00", premarket_mode="final")
    bars = [ny_bar(20, 4, 0, 101, 99), ny_bar(20, 6, 0, 105, 98), ny_bar(20, 9, 25, 103, 100), ny_bar(20, 9, 30, 104, 101)]
    levels = [l for l in collect(tracker, bars) if l[0] in (LiquidityType.PREMARKET_HIGH, LiquidityType.PREMARKET_LOW)]
    assert levels == [
        (LiquidityType.PREMARKET_HIGH, 105, bars[3].timestamp),
        (LiquidityType.PREMARKET_LOW, 98, bars[3].timestamp),
    ]


def test_premarket_running_publishes_every_new_extreme():
    tracker = SessionLevelTracker(premarket_mode="running")
    bars = [ny_bar(20, 4, 0, 101, 99), ny_bar(20, 6, 0, 105, 98)]
    highs = [l[1] for l in collect(tracker, bars) if l[0] == LiquidityType.PREMARKET_HIGH]
    assert highs == [101, 105]


def test_globex_trading_day_starts_at_18():
    tracker = SessionLevelTracker(trading_day_start="18:00")
    assert tracker.trading_day(ny_bar(20, 17, 55, 1, 1)).day == 20
    assert tracker.trading_day(ny_bar(20, 18, 0, 1, 1)).day == 21
    assert tracker.trading_day(ny_bar(21, 9, 30, 1, 1)).day == 21
    # The evening session high (19:00) belongs to the 21st, so it is not in the PDH
    # published when the 21st ends.
    bars = [ny_bar(20, 10, 0, 100, 90), ny_bar(20, 19, 0, 200, 95), ny_bar(21, 10, 0, 150, 96), ny_bar(21, 18, 0, 140, 130)]
    pdh = [l for l in collect(tracker, bars) if l[0] == LiquidityType.PREVIOUS_DAY_HIGH]
    assert [p[1] for p in pdh] == [100, 200]


def test_session_levels_published_when_window_ends():
    tracker = SessionLevelTracker(trading_day_start="18:00", sessions=[("02:00", "04:59")])
    bars = [ny_bar(20, 2, 0, 110, 100), ny_bar(20, 4, 55, 112, 101), ny_bar(20, 5, 0, 120, 90)]
    levels = [l for l in collect(tracker, bars) if l[0] in (LiquidityType.SESSION_HIGH, LiquidityType.SESSION_LOW)]
    assert levels == [
        (LiquidityType.SESSION_HIGH, 112, bars[2].timestamp),
        (LiquidityType.SESSION_LOW, 100, bars[2].timestamp),
    ]
    later = tracker.update(ny_bar(20, 5, 5, 120, 90))
    assert not [l for l in later if l.type in (LiquidityType.SESSION_HIGH, LiquidityType.SESSION_LOW)]
