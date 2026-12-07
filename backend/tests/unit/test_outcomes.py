from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from app.analytics.outcome_tracker import update_outcome
from app.analytics.statistics import summary
from app.core.config import BacktestConfig
from app.strategy.entities import Candle, Direction, Outcome, Setup, SetupState

T0 = datetime(2026, 8, 20, 14, 0, tzinfo=UTC)
NO_COSTS = BacktestConfig(commission_per_contract_usd=0, slippage_ticks=0)


def short_setup(entry=100.0, stop=110.0) -> Setup:
    risk = stop - entry
    return Setup(
        symbol="NQ",
        direction=Direction.SHORT,
        state=SetupState.TRIGGERED,
        created_at=T0,
        ifvg_id=uuid4(),
        score=80,
        reasons=[],
        entry=entry,
        stop=stop,
        targets=[entry - risk, entry - 2 * risk, entry - 3 * risk],
        rr=2.0,
        liquidity_type=None,
        htf_bias="BEARISH",
        config_hash="test",
        strategy_version="test",
    )


def bar(i: int, high: float, low: float, close: float | None = None) -> Candle:
    close = (high + low) / 2 if close is None else close
    return Candle("NQ", "1m", T0 + timedelta(minutes=i), close, high, low, close, 1)


def run(setup: Setup, bars: list[Candle], config: BacktestConfig = NO_COSTS) -> Setup:
    for candle in bars:
        update_outcome(setup, candle, config, point_value=20.0, tick_size=0.25)
    return setup


def test_tp1_win_is_worth_one_r_not_the_headline_rr():
    setup = run(short_setup(), [bar(1, 101, 98), bar(2, 99, 89)])
    assert setup.outcome == Outcome.WIN_TP1
    assert setup.realized_r == pytest.approx(1.0)
    assert setup.filled_at == T0 + timedelta(minutes=1)


def test_entry_never_reached_is_no_trigger_even_if_target_hit():
    setup = run(short_setup(), [bar(1, 99, 95), bar(2, 97, 89)])
    assert setup.outcome == Outcome.NO_TRIGGER
    assert setup.filled_at is None
    assert summary([setup])["closed_setups"] == 0


def test_entry_expires_after_configured_bars():
    config = BacktestConfig(entry_expiry_bars=3, commission_per_contract_usd=0, slippage_ticks=0)
    setup = run(short_setup(), [bar(i, 99, 95) for i in range(1, 5)], config)
    assert setup.outcome == Outcome.NO_TRIGGER
    assert setup.bars_waiting == 3


def test_target_on_fill_bar_is_not_counted():
    # The bar reaches the entry and TP1, but the target may have come first.
    setup = run(short_setup(), [bar(1, 101, 89)])
    assert setup.filled_at is not None
    assert setup.outcome == Outcome.OPEN


def test_stop_on_fill_bar_is_a_loss():
    setup = run(short_setup(), [bar(1, 111, 99)])
    assert setup.outcome == Outcome.LOSS
    assert setup.realized_r == pytest.approx(-1.0)


def test_ambiguous_bar_follows_policy():
    bars = [bar(1, 101, 99), bar(2, 111, 89)]
    conservative = run(short_setup(), bars)
    assert conservative.outcome == Outcome.LOSS and conservative.ambiguous
    optimistic = run(short_setup(), bars, BacktestConfig(ambiguous_bar_policy="target_first", commission_per_contract_usd=0, slippage_ticks=0))
    assert optimistic.outcome == Outcome.WIN_TP1 and optimistic.ambiguous


def test_exit_target_two_waits_for_tp2():
    config = BacktestConfig(exit_target=2, commission_per_contract_usd=0, slippage_ticks=0)
    setup = run(short_setup(), [bar(1, 101, 99), bar(2, 99, 89), bar(3, 92, 79)], config)
    assert setup.outcome == Outcome.WIN_TP2
    assert setup.realized_r == pytest.approx(2.0)


def test_max_hold_closes_at_market():
    config = BacktestConfig(max_hold_bars=2, commission_per_contract_usd=0, slippage_ticks=0)
    setup = run(short_setup(), [bar(1, 101, 99), bar(2, 100, 96), bar(3, 99, 95, close=95)], config)
    assert setup.outcome == Outcome.EXPIRED
    assert setup.realized_r == pytest.approx(0.5)


def test_costs_reduce_net_r():
    # 10 points of risk on NQ = $200; $5 commission = 0.025R; 1 tick slippage on the stop.
    config = BacktestConfig(commission_per_contract_usd=5.0, slippage_ticks=1)
    loss = run(short_setup(), [bar(1, 101, 99), bar(2, 111, 100)], config)
    assert loss.realized_r == pytest.approx(-1.025)
    assert loss.net_r == pytest.approx(-1.05)
    win = run(short_setup(), [bar(1, 101, 99), bar(2, 99, 89)], config)
    assert win.realized_r == pytest.approx(1.0)
    assert win.net_r == pytest.approx(0.975)


def test_summary_uses_realized_r():
    win = run(short_setup(), [bar(1, 101, 99), bar(2, 99, 89)])
    loss = run(short_setup(), [bar(1, 101, 99), bar(3, 111, 100)])
    skipped = run(short_setup(), [bar(1, 99, 89)])
    stats = summary([win, loss, skipped])
    assert stats["total_setups"] == 3
    assert stats["triggered_setups"] == 2
    assert stats["no_trigger"] == 1
    assert stats["win_rate"] == pytest.approx(0.5)
    assert stats["expectancy_r"] == pytest.approx(0.0)
    assert stats["profit_factor_r"] == pytest.approx(1.0)
    assert stats["max_drawdown_r"] == pytest.approx(1.0)
