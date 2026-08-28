from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.repositories.setups import SetupRepository
from app.db.session import get_session

router = APIRouter()


@router.get("/setups")
async def list_setups(
    symbol: str | None = None,
    direction: str | None = None,
    min_score: int | None = Query(default=None, ge=0, le=100),
    state: str | None = None,
    session: AsyncSession = Depends(get_session),
):
    rows = await SetupRepository(session).list(symbol, direction, min_score, state)
    return [row.__dict__ for row in rows]


@router.get("/setups/{setup_id}")
async def get_setup(setup_id: str, session: AsyncSession = Depends(get_session)):
    rows = await SetupRepository(session).list()
    return next(row.__dict__ for row in rows if row.id == setup_id)
