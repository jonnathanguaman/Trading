from datetime import UTC, datetime
from decimal import Decimal
from uuid import uuid4

import pytest

from app.core.config import RiskConfig
from app.strategy.entities import Direction, IFVG, SwingPoint
from app.strategy.targets import build_risk_plan, protective_stop

T = datetime(2026, 8, 20, 14, 0, tzinfo=UTC)
TICK = Decimal("0.25")


def bearish_ifvg() -> IFVG:
    return IFVG(uuid4(), "NQ", "5m", Direction.BEARISH, 100.0, 110.0, 105.0, T, T, 10)


def bullish_ifvg() -> IFVG:
    return IFVG(uuid4(), "NQ", "5m", Direction.BULLISH, 100.0, 110.0, 105.0, T, T, 10)


def stop(mode: str, direction=Direction.SHORT, extreme=None, atr=None, swings=(), **risk) -> float:
    ifvg = bearish_ifvg() if direction == Direction.SHORT else bullish_ifvg()
    cfg = RiskConfig(stop_mode=mode, stop_buffer_ticks=4, **risk)
    return protective_stop(direction, ifvg, ifvg.midpoint, list(swings), TICK, cfg, extreme, atr)


def test_swing_mode_uses_the_rejection_extreme():
    assert stop("swing", extreme=125.0) == 126.0
    assert stop("swing", extreme=108.0) == 111.0  # IFVG top is higher
    assert stop("swing", Direction.LONG, extreme=90.0) == 89.0


def test_zone_mode_ignores_swings():
    assert stop("zone", extreme=125.0) == 111.0
    assert stop("zone", Direction.LONG) == 99.0


def test_last_swings_mode_uses_last_three_swings():
    swings = [SwingPoint("NQ", "5m", T, p, i, "HIGH") for i, p in enumerate([200.0, 120.0, 115.0, 112.0])]
    assert stop("last_swings", swings=swings) == 121.0


def test_atr_mode():
    assert stop("atr", atr=10.0, stop_atr_multiple=1.5) == 120.0
    assert stop("atr", Direction.LONG, atr=10.0, stop_atr_multiple=1.5) == 90.0


def test_min_stop_distance_widens():
    assert stop("zone", min_stop_ticks=80) == 125.0  # entry 105 + 20 points


def test_risk_plan_targets_follow_the_stop():
    entry, sl, targets, rr = build_risk_plan(
        Direction.SHORT, bearish_ifvg(), [], TICK, RiskConfig(stop_mode="zone", stop_buffer_ticks=4)
    )
    assert (entry, sl) == (105.0, 111.0)
    assert targets == [99.0, 93.0, 87.0]
    assert rr == pytest.approx(2.0)
