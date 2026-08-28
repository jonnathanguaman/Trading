from fastapi import APIRouter

router = APIRouter()


@router.get("/market/{symbol}/state")
async def market_state(symbol: str):
    return {"symbol": symbol, "status": "ready", "timeframes": ["1m", "5m", "15m"]}


@router.get("/market/{symbol}/zones")
async def active_zones(symbol: str):
    return {"symbol": symbol, "liquidity": [], "fvgs": [], "ifvgs": []}
