from datetime import datetime
from uuid import UUID

from sqlalchemy import DateTime, Float, Integer, JSON, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class SetupORM(Base):
    __tablename__ = "setups"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    symbol: Mapped[str] = mapped_column(String(16), index=True)
    direction: Mapped[str] = mapped_column(String(16), index=True)
    state: Mapped[str] = mapped_column(String(32), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    ifvg_id: Mapped[str] = mapped_column(String(36), index=True)
    score: Mapped[int] = mapped_column(Integer, index=True)
    reasons: Mapped[list[dict]] = mapped_column(JSON)
    entry: Mapped[float] = mapped_column(Float)
    stop: Mapped[float] = mapped_column(Float)
    targets: Mapped[list[float]] = mapped_column(JSON)
    rr: Mapped[float] = mapped_column(Float)
    liquidity_type: Mapped[str | None] = mapped_column(String(64), nullable=True)
    htf_bias: Mapped[str] = mapped_column(String(16))
    config_hash: Mapped[str] = mapped_column(String(64), index=True)
    strategy_version: Mapped[str] = mapped_column(String(16))
    outcome: Mapped[str] = mapped_column(String(32))
    mfe: Mapped[float] = mapped_column(Float, default=0)
    mae: Mapped[float] = mapped_column(Float, default=0)

    @staticmethod
    def uuid(value: UUID) -> str:
        return str(value)
