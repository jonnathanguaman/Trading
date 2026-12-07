from fastapi import APIRouter, Depends

from app.api.deps import get_config
from app.api.schemas import BacktestRequest
from app.backtest.engine import BacktestEngine
from app.core.config import StrategyConfig
from app.strategy.entities import Candle

router = APIRouter()
RUNS: dict[str, dict] = {}


@router.post("/backtests")
async def run_backtest(request: BacktestRequest, config: StrategyConfig = Depends(get_config)):
    candles = [Candle(**candle.model_dump()) for candle in request.candles]
    result = BacktestEngine(config).run(request.symbol, candles, request.dataset_hash)
    run_id = f"{request.symbol}:{request.dataset_hash}:{result.config_hash[:12]}"
    payload = {
        "id": run_id,
        "symbol": result.symbol,
        "dataset_hash": result.dataset_hash,
        "config_hash": result.config_hash,
        "metrics": result.metrics,
        "setups": [_setup_payload(s) for s in result.setups],
        "events": result.events,
    }
    RUNS[run_id] = payload
    return payload


@router.get("/backtests/{run_id}")
async def get_backtest(run_id: str):
    return RUNS[run_id]


@router.get("/backtests/{run_id}/trades")
async def get_backtest_trades(run_id: str):
    return RUNS[run_id]["setups"]


def _setup_payload(setup):
    return {
        "id": str(setup.id),
        "symbol": setup.symbol,
        "direction": setup.direction.value,
        "state": setup.state.value,
        "created_at": setup.created_at,
        "score": setup.score,
        "entry": setup.entry,
        "stop": setup.stop,
        "targets": setup.targets,
        "rr": setup.rr,
        "htf_bias": setup.htf_bias,
        "outcome": setup.outcome.value,
        "filled_at": setup.filled_at,
        "exit_at": setup.exit_at,
        "exit_price": setup.exit_price,
        "realized_r": setup.realized_r,
        "net_r": setup.net_r,
        "ambiguous": setup.ambiguous,
        "reasons": [r.__dict__ for r in setup.reasons],
    }
