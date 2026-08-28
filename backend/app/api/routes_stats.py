from fastapi import APIRouter

router = APIRouter()


@router.get("/statistics/summary")
async def statistics_summary():
    return {"total_setups": 0, "win_rate": 0, "expectancy_r": 0}


@router.get("/statistics/by-hour")
async def statistics_by_hour():
    return {}


@router.get("/statistics/by-score")
async def statistics_by_score():
    return {}


@router.get("/statistics/by-liquidity")
async def statistics_by_liquidity():
    return {}
