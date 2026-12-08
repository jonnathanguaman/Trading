from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from app.analytics.outcome_tracker import update_outcome
from app.core.config import BacktestConfig, StrategyConfig
from app.strategy.entities import Candle, Direction, Outcome, Setup, SetupState, SwingPoint
from app.strategy.setup_engine import PendingEntry, SetupEngine

T0 = datetime(2026, 8, 20, 14, 0, tzinfo=UTC)


def short_setup() -> Setup:
    return Setup(
        symbol="NQ", direction=Direction.SHORT, state=SetupState.TRIGGERED, created_at=T0, ifvg_id=uuid4(),
        score=80, reasons=[], entry=100.0, stop=110.0, targets=[90.0, 80.0, 70.0], rr=2.0,
        liquidity_type=None, htf_bias="NEUTRAL", config_hash="t", strategy_version="t",
    )


def m1(minute: int, high: float, low: float, close: float) -> Candle:
    return Candle("NQ", "1m", T0 + timedelta(minutes=minute), close, high, low, close, 1)


def engine_with_pending(swing_low: float | None = 98.0, swing_minute: int = 1, mode: str = "confirmation"):
    config = StrategyConfig()
    config = config.model_copy(update={"entry": config.entry.model_copy(update={"mode": mode, "confirmation_timeout_bars": 3})})
    engine = SetupEngine(config)
    state = engine.states["NQ"]
    if swing_low is not None:
        state.swings["1m"].append(SwingPoint("NQ", "1m", T0 + timedelta(minutes=swing_minute), swing_low, 0, "LOW"))
    setup = short_setup()
    state.pending_entries.append(PendingEntry(setup, micro_swing_from=T0 - timedelta(minutes=10)))
    return engine, state, setup


def test_close_below_micro_swing_low_confirms_at_close():
    engine, state, setup = engine_with_pending()
    events = engine._check_pending_entries(state, m1(5, 101, 96, 97))
    assert [e.type for e in events] == ["setup_triggered"]
    assert state.setups == [setup] and not state.pending_entries
    assert setup.entry == 97 and setup.zone_entry == 100 and setup.entry_type == "market"
    assert setup.targets == [84.0, 71.0, 58.0]  # risk = 110 - 97 = 13
    assert setup.created_at == setup.track_after == T0 + timedelta(minutes=5)


def test_no_micro_swing_means_no_confirmation_and_timeout():
    engine, state, _ = engine_with_pending(swing_low=None)
    for minute in (5, 6):
        assert engine._check_pending_entries(state, m1(minute, 101, 90, 91)) == []
    events = engine._check_pending_entries(state, m1(7, 101, 90, 91))
    assert [e.type for e in events] == ["retest_without_confirmation"]
    assert not state.pending_entries and not state.setups


def test_swing_older_than_lookback_does_not_count():
    engine, state, _ = engine_with_pending(swing_minute=-20)
    assert engine._check_pending_entries(state, m1(5, 101, 90, 91)) == []


def test_stop_touch_cancels_before_confirmation():
    engine, state, _ = engine_with_pending()
    events = engine._check_pending_entries(state, m1(5, 111, 96, 97))
    assert [e.type for e in events] == ["retest_invalidated"]
    assert not state.setups


def test_same_candle_is_checked_once():
    engine, state, _ = engine_with_pending(swing_low=None)
    candle = m1(5, 101, 99, 100)
    engine._check_pending_entries(state, candle)
    engine._check_pending_entries(state, candle)
    assert state.pending_entries[0].bars == 1


def test_tracking_starts_after_the_confirmation_candle():
    engine, state, setup = engine_with_pending()
    confirm = m1(5, 109, 96, 97)  # high near the stop happened before the entry
    engine._check_pending_entries(state, confirm)
    config = BacktestConfig(commission_per_contract_usd=0, slippage_ticks=0)
    update_outcome(setup, confirm, config)
    assert setup.outcome == Outcome.OPEN and setup.bars_held == 0
    update_outcome(setup, m1(6, 98, 83, 84), config)
    assert setup.outcome == Outcome.WIN_TP1
    assert setup.realized_r == pytest.approx(1.0)


def test_market_entry_pays_entry_slippage():
    engine, state, setup = engine_with_pending()
    engine._check_pending_entries(state, m1(5, 101, 96, 97))
    config = BacktestConfig(commission_per_contract_usd=0, slippage_ticks=1)
    update_outcome(setup, m1(6, 98, 83, 84), config, point_value=20.0, tick_size=0.25)
    assert setup.net_r == pytest.approx(1.0 - 0.25 / 13)


def test_retest_stop_is_set_at_confirmation_from_the_retest_high():
    from app.strategy.entities import IFVG

    config = StrategyConfig()
    config = config.model_copy(update={
        "entry": config.entry.model_copy(update={"mode": "midpoint"}),
        "risk": config.risk.model_copy(update={"stop_mode": "retest", "stop_buffer_ticks": 4}),
    })
    engine = SetupEngine(config)
    state = engine.states["NQ"]
    state.swings["1m"].append(SwingPoint("NQ", "1m", T0 + timedelta(minutes=1), 98.0, 0, "LOW"))
    setup = short_setup()  # entry 100 (IFVG midpoint), initial stop 110
    ifvg = IFVG(uuid4(), "NQ", "5m", Direction.BEARISH, 95.0, 105.0, 100.0, T0, T0, 0)
    state.pending_entries.append(PendingEntry(setup, micro_swing_from=T0 - timedelta(minutes=10), ifvg=ifvg, retest_extreme=104.0))
    engine._check_pending_entries(state, m1(5, 106, 96, 97))  # new high 106, closes below 98
    assert setup.entry == 100.0 and setup.entry_type == "limit"
    assert setup.stop == 107.0  # max(IFVG top 105, retest high 106) + 1 point buffer
    assert setup.targets == [93.0, 86.0, 79.0]
