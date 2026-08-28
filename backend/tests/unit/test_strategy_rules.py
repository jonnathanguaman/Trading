from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

from app.candles.aggregator import CandleAggregator
from app.candles.validator import CandleValidationError, normalize_price, validate_sequence
from app.core.config import StrategyConfig
from app.core.time import in_ny_window
from app.strategy.displacement import detect_displacement
from app.strategy.entities import Candle, Direction, LiquidityLevel, LiquidityType, ZoneStatus
from app.strategy.fvg import detect_fvg, update_fvg, update_ifvg
from app.strategy.liquidity import equal_levels
from app.strategy.scorer import score_setup
from app.strategy.structure import detect_mss
from app.strategy.swings import confirmed_swings, newly_confirmed_swing
from app.strategy.sweeps import detect_sweeps
from app.strategy.targets import build_risk_plan


def c(i: int, o: float, h: float, l: float, cl: float, tf: str = "5m") -> Candle:
    return Candle("NQ", tf, datetime(2026, 8, 20, 13, 30, tzinfo=UTC) + timedelta(minutes=5 * i), o, h, l, cl, 100)


def test_bullish_and_bearish_fvg_detection():
    cfg = StrategyConfig()
    bullish = [c(0, 100, 101, 99, 100), c(1, 100, 106, 100, 105), c(2, 106, 108, 103, 107)]
    bearish = [c(0, 110, 111, 109, 110), c(1, 110, 109, 103, 104), c(2, 103, 107, 101, 102)]
    assert detect_fvg(bullish, 2, 10, Decimal("0.25"), cfg.fvg, True).direction == Direction.BULLISH
    assert detect_fvg(bearish, 2, 10, Decimal("0.25"), cfg.fvg, True).direction == Direction.BEARISH


def test_no_false_fvg_and_min_gap():
    cfg = StrategyConfig()
    assert detect_fvg([c(0, 100, 101, 99, 100), c(1, 100, 101, 99, 100), c(2, 100, 101, 99, 100)], 2, 10, Decimal("0.25"), cfg.fvg, True) is None
    tiny = [c(0, 100, 101, 99, 100), c(1, 101, 102, 100, 101), c(2, 101.5, 102, 101.5, 102)]
    assert detect_fvg(tiny, 2, 10, Decimal("0.25"), cfg.fvg, True) is None


def test_fvg_mitigation_invalidation_and_ifvg_retest():
    cfg = StrategyConfig()
    fvg = detect_fvg([c(0, 100, 101, 99, 100), c(1, 100, 106, 100, 105), c(2, 106, 108, 103, 107)], 2, 10, Decimal("0.25"), cfg.fvg, True)
    assert fvg
    assert update_fvg(fvg, c(3, 104, 104, 102, 103), 3, cfg.ifvg) is None
    assert fvg.status == ZoneStatus.PARTIALLY_MITIGATED
    ifvg = update_fvg(fvg, c(4, 102, 103, 98, 99), 4, cfg.ifvg)
    assert ifvg and ifvg.direction == Direction.BEARISH
    assert not update_ifvg(ifvg, c(4, 99, 101, 98, 100), 4, cfg.ifvg)
    assert update_ifvg(ifvg, c(5, 99, 101, 98, 100), 5, cfg.ifvg)
    assert ifvg.retest_count == 1


def test_expired_ifvg():
    cfg = StrategyConfig()
    ifvg = update_fvg(
        detect_fvg([c(0, 100, 101, 99, 100), c(1, 100, 106, 100, 105), c(2, 106, 108, 103, 107)], 2, 10, Decimal("0.25"), cfg.fvg, True),
        c(4, 102, 103, 98, 99),
        4,
        cfg.ifvg,
    )
    assert ifvg
    assert not update_ifvg(ifvg, c(60, 90, 91, 89, 90), 60, cfg.ifvg)
    assert ifvg.status == "EXPIRED"


def test_swings_and_no_lookahead():
    candles = [c(0, 10, 10, 8, 9), c(1, 9, 12, 8, 11), c(2, 11, 15, 10, 14), c(3, 14, 13, 9, 10)]
    assert newly_confirmed_swing(candles, 2, 2) == []
    candles.append(c(4, 10, 12, 9, 11))
    swings = newly_confirmed_swing(candles, 2, 2)
    assert len(swings) == 1
    assert swings[0].kind == "HIGH"


def test_equal_highs_and_lows():
    levels = equal_levels([c(0, 100, 105, 98, 101), c(1, 101, 105.5, 98.25, 102)], 0.25, 4, 2, 100)
    assert any(level.type == LiquidityType.EQUAL_HIGHS for level in levels)
    assert any(level.type == LiquidityType.EQUAL_LOWS for level in levels)


def test_bullish_and_bearish_sweep():
    cfg = StrategyConfig()
    high = LiquidityLevel("NQ", "5m", LiquidityType.PREMARKET_HIGH, 100, c(0, 1, 1, 1, 1).timestamp, 1)
    low = LiquidityLevel("NQ", "5m", LiquidityType.PREMARKET_LOW, 90, c(0, 1, 1, 1, 1).timestamp, 1)
    assert detect_sweeps(c(1, 99, 101, 98, 99), [high], Decimal("0.25"), cfg.sweep)[0].direction == Direction.BEARISH
    assert detect_sweeps(c(2, 91, 92, 89, 91), [low], Decimal("0.25"), cfg.sweep)[0].direction == Direction.BULLISH


def test_displacement_and_mss():
    cfg = StrategyConfig()
    displacement = detect_displacement(c(1, 110, 111, 100, 101), 8, cfg.displacement)
    assert displacement and displacement.direction == Direction.BEARISH
    swings = confirmed_swings([c(0, 100, 103, 99, 102), c(1, 102, 104, 98, 103), c(2, 103, 106, 101, 105), c(3, 105, 104, 97, 98), c(4, 98, 99, 95, 96)], 1, 1)
    mss = detect_mss(c(5, 97, 98, 90, 94), swings, displacement, cfg.mss)
    assert mss and mss.direction == Direction.BEARISH


def test_score_rr_session_timezone_and_dst():
    cfg = StrategyConfig()
    ifvg = update_fvg(
        detect_fvg([c(0, 100, 101, 99, 100), c(1, 100, 106, 100, 105), c(2, 106, 108, 103, 107)], 2, 10, Decimal("0.25"), cfg.fvg, True),
        c(4, 102, 103, 98, 99),
        4,
        cfg.ifvg,
    )
    assert ifvg
    ifvg.retest_count = 1
    ifvg.first_retest_at = datetime(2026, 3, 9, 14, 0, tzinfo=UTC)
    entry, stop, targets, rr = build_risk_plan(Direction.SHORT, ifvg, [], Decimal("0.25"), cfg.risk)
    assert entry < stop and targets[1] < entry and rr >= 2
    score, reasons = score_setup(Direction.SHORT, ifvg, None, None, True, "BEARISH", rr, cfg)
    assert score >= 50
    assert in_ny_window(datetime(2026, 3, 9, 14, 0, tzinfo=UTC), "09:30", "11:30")
    assert normalize_price(100.13, Decimal("0.25")) == 100.25


def test_validation_and_aggregation():
    with pytest.raises(CandleValidationError):
        validate_sequence([c(0, 100, 99, 101, 100)], Decimal("0.25"))
    agg = CandleAggregator("5m")
    completed = None
    for i in range(6):
        completed = agg.update(Candle("NQ", "1m", datetime(2026, 8, 20, 13, 30, tzinfo=UTC) + timedelta(minutes=i), 100, 101 + i, 99, 100 + i, 1))
    assert completed
    assert completed.timeframe == "5m"
    assert completed.high == 105
