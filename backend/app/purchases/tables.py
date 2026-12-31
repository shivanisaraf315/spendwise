import sqlalchemy as sa
from app.identity.tables import users
from app.infrastructure.database import metadata
from sqlalchemy.dialects.postgresql import JSONB

scenarios = sa.Table(
    "sw_purchase_scenarios",
    metadata,
    sa.Column("uid", sa.ForeignKey(users.c.uid), primary_key=True),
    sa.Column("id", sa.UUID, primary_key=True),
    sa.Column("inputs", JSONB, nullable=False),
    sa.Column("assumptions", JSONB, nullable=False),
    sa.Column(
        "created_at",
        sa.DateTime(timezone=True),
        nullable=False,
        server_default=sa.func.now(),
    ),
)
