from dataclasses import dataclass

from app.analytics.outcome_tracker import update_outcome
from app.analytics.statistics import summary
from app.core.config import StrategyConfig
from app.strategy.entities import Candle, Setup
from app.strategy.setup_engine import SetupEngine


@dataclass
class BacktestResult:
    symbol: str
    dataset_hash: str
    config_hash: str
    setups: list[Setup]
    metrics: dict
    events: list[dict]


class BacktestEngine:
    def __init__(self, config: StrategyConfig) -> None:
        self.config = config

    def run(self, symbol: str, candles: list[Candle], dataset_hash: str = "synthetic") -> BacktestResult:
        engine = SetupEngine(self.config)
        all_setups: list[Setup] = []
        for candle in candles:
            engine.process_1m(candle)
            state = engine.states[symbol]
            for setup in state.setups:
                if setup not in all_setups:
                    all_setups.append(setup)
                update_outcome(setup, candle, self.config.backtest.ambiguous_bar_policy)
        engine.flush()
        return BacktestResult(
            symbol=symbol,
            dataset_hash=dataset_hash,
            config_hash=self.config.config_hash(),
            setups=all_setups,
            metrics=summary(all_setups),
            events=[e.__dict__ for e in engine.events],
        )
