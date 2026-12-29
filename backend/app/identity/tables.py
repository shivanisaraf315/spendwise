import sqlalchemy as sa
from app.infrastructure.database import metadata


def timestamps():
    return [
        sa.Column(key, sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now())
        for key in ("created_at", "updated_at")
    ]


users = sa.Table(
    "sw_users", metadata,
    sa.Column("uid", sa.String(128), primary_key=True),
    sa.Column("email", sa.String(320), nullable=False, unique=True),
    sa.Column("verified", sa.Boolean, nullable=False),
    sa.CheckConstraint("email = lower(email) AND length(uid) > 0"),
    *timestamps(),
)

profiles = sa.Table(
    "sw_profiles", metadata,
    sa.Column("uid", sa.String(128), sa.ForeignKey("sw_users.uid"), primary_key=True),
    sa.Column("display_name", sa.String(100), nullable=False),
    sa.Column("timezone", sa.String(64), nullable=False),
    sa.Column("theme", sa.String(5), nullable=False),
    sa.Column("currency", sa.String(3), nullable=False),
    sa.Column("as_of", sa.Date),
    *(sa.Column(key, sa.Numeric(16, 2), sa.CheckConstraint(f"{key} >= 0"))
      for key in ("income", "savings", "essential", "discretionary", "debt", "reserve")),
    sa.Column("completed", sa.Boolean, nullable=False),
    sa.Column("revision", sa.Integer, nullable=False),
    sa.CheckConstraint("revision >= 0 AND currency = 'INR' AND theme IN ('light','dark')"),
    sa.CheckConstraint("NOT completed OR as_of IS NOT NULL"),
    *timestamps(),
)
