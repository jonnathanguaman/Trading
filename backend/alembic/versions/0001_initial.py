"""initial schema

Revision ID: 0001_initial
Revises:
Create Date: 2026-08-28
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0001_initial"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "candles",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("symbol", sa.String(length=16), nullable=False),
        sa.Column("timeframe", sa.String(length=8), nullable=False),
        sa.Column("timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("open", sa.Float(), nullable=False),
        sa.Column("high", sa.Float(), nullable=False),
        sa.Column("low", sa.Float(), nullable=False),
        sa.Column("close", sa.Float(), nullable=False),
        sa.Column("volume", sa.Float(), nullable=True),
        sa.UniqueConstraint("symbol", "timeframe", "timestamp"),
    )
    op.create_index("ix_candles_symbol", "candles", ["symbol"])
    op.create_index("ix_candles_timeframe", "candles", ["timeframe"])
    op.create_index("ix_candles_timestamp", "candles", ["timestamp"])
    op.create_table(
        "setups",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("symbol", sa.String(length=16), nullable=False),
        sa.Column("direction", sa.String(length=16), nullable=False),
        sa.Column("state", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ifvg_id", sa.String(length=36), nullable=False),
        sa.Column("score", sa.Integer(), nullable=False),
        sa.Column("reasons", sa.JSON(), nullable=False),
        sa.Column("entry", sa.Float(), nullable=False),
        sa.Column("stop", sa.Float(), nullable=False),
        sa.Column("targets", sa.JSON(), nullable=False),
        sa.Column("rr", sa.Float(), nullable=False),
        sa.Column("liquidity_type", sa.String(length=64), nullable=True),
        sa.Column("htf_bias", sa.String(length=16), nullable=False),
        sa.Column("config_hash", sa.String(length=64), nullable=False),
        sa.Column("strategy_version", sa.String(length=16), nullable=False),
        sa.Column("outcome", sa.String(length=32), nullable=False),
        sa.Column("mfe", sa.Float(), nullable=False, server_default="0"),
        sa.Column("mae", sa.Float(), nullable=False, server_default="0"),
    )
    op.create_index("ix_setups_symbol", "setups", ["symbol"])
    op.create_index("ix_setups_direction", "setups", ["direction"])
    op.create_index("ix_setups_state", "setups", ["state"])
    op.create_index("ix_setups_created_at", "setups", ["created_at"])
    op.create_index("ix_setups_ifvg_id", "setups", ["ifvg_id"])
    op.create_index("ix_setups_score", "setups", ["score"])
    op.create_index("ix_setups_config_hash", "setups", ["config_hash"])


def downgrade() -> None:
    op.drop_table("setups")
    op.drop_table("candles")
