from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class CandleIn(BaseModel):
    symbol: str
    timeframe: str = "1m"
    timestamp: datetime
    open: float
    high: float
    low: float
    close: float
    volume: float | None = None


class BacktestRequest(BaseModel):
    symbol: str = "NQ"
    candles: list[CandleIn]
    dataset_hash: str = "api"


class SetupOut(BaseModel):
    id: UUID | str
    symbol: str
    direction: str
    state: str
    created_at: datetime
    score: int
    entry: float
    stop: float
    targets: list[float]
    rr: float
    htf_bias: str
    outcome: str | None = None
    reasons: list[dict]
