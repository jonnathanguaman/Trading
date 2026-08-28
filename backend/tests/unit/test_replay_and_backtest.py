from datetime import UTC, datetime, timedelta

import pytest

from app.backtest.engine import BacktestEngine
from app.core.config import StrategyConfig
from app.market_data.replay_provider import ReplayProvider
from app.strategy.entities import Candle


def c(i: int, o: float, h: float, l: float, cl: float) -> Candle:
    return Candle("NQ", "1m", datetime(2026, 8, 20, 13, 30, tzinfo=UTC) + timedelta(minutes=i), o, h, l, cl, 100)


@pytest.mark.asyncio
async def test_replay_provider_is_deterministic():
    candles = [c(i, 100 + i, 101 + i, 99 + i, 100 + i) for i in range(3)]
    provider = ReplayProvider(candles, "MAX")
    first = [bar async for bar in provider.stream_bars("NQ", "1m")]
    second = [bar async for bar in provider.stream_bars("NQ", "1m")]
    assert first == second == candles


def test_backtest_same_input_same_output():
    candles = [c(i, 100 + i, 101 + i, 99 + i, 100 + i) for i in range(30)]
    cfg = StrategyConfig()
    one = BacktestEngine(cfg).run("NQ", candles, "fixed")
    two = BacktestEngine(cfg).run("NQ", candles, "fixed")
    assert one.metrics == two.metrics
    assert len(one.setups) == len(two.setups)
