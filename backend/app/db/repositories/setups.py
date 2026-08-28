from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.setup import SetupORM
from app.strategy.entities import Setup


def setup_to_orm(setup: Setup) -> SetupORM:
    return SetupORM(
        id=str(setup.id),
        symbol=setup.symbol,
        direction=setup.direction.value,
        state=setup.state.value,
        created_at=setup.created_at,
        ifvg_id=str(setup.ifvg_id),
        score=setup.score,
        reasons=[r.__dict__ for r in setup.reasons],
        entry=setup.entry,
        stop=setup.stop,
        targets=setup.targets,
        rr=setup.rr,
        liquidity_type=setup.liquidity_type.value if setup.liquidity_type else None,
        htf_bias=setup.htf_bias,
        config_hash=setup.config_hash,
        strategy_version=setup.strategy_version,
        outcome=setup.outcome.value,
        mfe=setup.mfe,
        mae=setup.mae,
    )


class SetupRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def add(self, setup: Setup) -> None:
        await self.session.merge(setup_to_orm(setup))

    async def list(
        self,
        symbol: str | None = None,
        direction: str | None = None,
        min_score: int | None = None,
        state: str | None = None,
    ) -> list[SetupORM]:
        stmt = select(SetupORM).order_by(SetupORM.created_at.desc())
        if symbol:
            stmt = stmt.where(SetupORM.symbol == symbol)
        if direction:
            stmt = stmt.where(SetupORM.direction == direction)
        if min_score is not None:
            stmt = stmt.where(SetupORM.score >= min_score)
        if state:
            stmt = stmt.where(SetupORM.state == state)
        return list((await self.session.scalars(stmt)).all())
