from collections.abc import Iterable
from dataclasses import dataclass

from app.analytics.outcome_tracker import update_outcome
from app.analytics.statistics import summary
from app.core.config import StrategyConfig
from app.strategy.entities import Candle, Outcome, Setup
from app.strategy.setup_engine import SetupEngine


@dataclass
class BacktestResult:
    symbol: str
    dataset_hash: str
    config_hash: str
    setups: list[Setup]
    metrics: dict
    events: list[dict]
    event_count: int = 0


class BacktestEngine:
    def __init__(self, config: StrategyConfig) -> None:
        self.config = config

    def run(
        self,
        symbol: str,
        candles: Iterable[Candle],
        dataset_hash: str = "synthetic",
        keep_events: bool = True,
    ) -> BacktestResult:
        """Replay candles through the live engine. `candles` may be a generator, so a
        multi-year file never has to sit in memory; pass keep_events=False to only count
        events."""
        engine = SetupEngine(self.config, keep_events=keep_events)
        all_setups: list[Setup] = []
        open_setups: list[Setup] = []
        execution = self.config.backtest
        spec = self.config.symbol(symbol)
        point_value, tick_size = float(spec.point_value), float(spec.tick_size)
        for candle in candles:
            engine.process_1m(candle)
            state = engine.states[symbol]
            # state.setups is append-only: anything past what we have seen is new.
            new_setups = state.setups[len(all_setups):]
            all_setups.extend(new_setups)
            open_setups.extend(new_setups)
            if open_setups:
                for setup in open_setups:
                    update_outcome(setup, candle, execution, point_value, tick_size)
                open_setups = [s for s in open_setups if s.outcome == Outcome.OPEN]
        engine.flush()
        return BacktestResult(
            symbol=symbol,
            dataset_hash=dataset_hash,
            config_hash=self.config.config_hash(),
            setups=all_setups,
            metrics=summary(all_setups),
            events=[e.__dict__ for e in engine.events],
            event_count=engine.event_count,
        )
