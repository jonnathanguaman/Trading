from datetime import UTC, datetime

from fastapi import APIRouter

router = APIRouter()


@router.get("/health")
async def health():
    return {
        "status": "ok",
        "timestamp": datetime.now(UTC),
        "db": "configured",
        "provider": "configured",
        "telegram": "configured",
        "last_market_data_at": None,
        "market_data_lag_seconds": None,
        "last_strategy_event_at": None,
        "alerts_sent_today": 0,
    }
