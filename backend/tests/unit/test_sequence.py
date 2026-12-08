from datetime import UTC, datetime
from uuid import uuid4

from app.strategy.entities import Direction, Displacement, LiquiditySweep, LiquidityType, MarketStructureShift
from app.strategy.sequence import SequenceTracker

T = datetime(2026, 8, 20, 14, 0, tzinfo=UTC)
BEAR = Direction.BEARISH


def sweep(direction=BEAR) -> LiquiditySweep:
    return LiquiditySweep(uuid4(), direction, 100.0, T, T, 4.0)


def mss(direction=BEAR) -> MarketStructureShift:
    return MarketStructureShift("NQ", "5m", direction, 95.0, T, T)


def disp(direction=BEAR) -> Displacement:
    return Displacement("NQ", "5m", T, direction, 1.5, 2.0, 0.8, 0.9)


def tracker() -> SequenceTracker:
    return SequenceTracker(max_bars_after_sweep=20, max_bars_sweep_to_ifvg=20, horizon_bars=200)


def test_full_chain_matches():
    seq = tracker()
    seq.add_sweep(100, sweep(), LiquidityType.PREMARKET_HIGH)
    seq.add_displacement(102, disp())
    seq.add_mss(103, mss())
    ifvg = uuid4()
    assert seq.link_ifvg(ifvg, BEAR, 104) is not None
    match = seq.match(ifvg, BEAR, 104, 110)
    assert match.sweep.liquidity_type == LiquidityType.PREMARKET_HIGH
    assert match.mss is not None and match.mss_bar_index == 103
    assert match.has_displacement


def test_sweep_too_old_is_not_linked():
    seq = tracker()
    seq.add_sweep(100, sweep(), LiquidityType.SWING_HIGH)
    ifvg = uuid4()
    assert seq.link_ifvg(ifvg, BEAR, 121) is None
    assert seq.match(ifvg, BEAR, 121, 125).sweep is None


def test_opposite_direction_sweep_is_ignored():
    seq = tracker()
    seq.add_sweep(100, sweep(Direction.BULLISH), LiquidityType.SWING_LOW)
    assert seq.link_ifvg(uuid4(), BEAR, 105) is None


def test_mss_before_sweep_or_after_window_does_not_count():
    seq = tracker()
    seq.add_mss(99, mss())
    seq.add_sweep(100, sweep(), LiquidityType.SWING_HIGH)
    seq.add_mss(121, mss())
    ifvg = uuid4()
    seq.link_ifvg(ifvg, BEAR, 105)
    assert seq.match(ifvg, BEAR, 105, 130).mss is None


def test_mss_after_retest_does_not_count():
    seq = tracker()
    seq.add_sweep(100, sweep(), LiquidityType.SWING_HIGH)
    seq.add_mss(110, mss())
    ifvg = uuid4()
    seq.link_ifvg(ifvg, BEAR, 104)
    assert seq.match(ifvg, BEAR, 104, 108).mss is None
    assert seq.match(ifvg, BEAR, 104, 110).mss is not None


def test_latest_sweep_wins_and_future_sweeps_are_ignored():
    seq = tracker()
    seq.add_sweep(100, sweep(), LiquidityType.SWING_HIGH)
    seq.add_sweep(103, sweep(), LiquidityType.PREVIOUS_DAY_HIGH)
    seq.add_sweep(106, sweep(), LiquidityType.EQUAL_HIGHS)
    link = seq.link_ifvg(uuid4(), BEAR, 104)
    assert link.bar_index == 103 and link.liquidity_type == LiquidityType.PREVIOUS_DAY_HIGH


def test_prune_drops_old_events():
    seq = tracker()
    seq.add_sweep(10, sweep(), LiquidityType.SWING_HIGH)
    seq.prune(300)
    assert seq.link_ifvg(uuid4(), BEAR, 15) is None
