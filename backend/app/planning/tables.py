import sqlalchemy as sa
from app.identity.tables import users
from app.infrastructure.database import metadata
from app.ledger.tables import common


def money(name, required=True):
    return sa.Column(name, sa.Numeric(16, 2), nullable=not required)


def link(field, table):
    return [
        sa.Column(field, sa.UUID, nullable=False),
        sa.ForeignKeyConstraint(["uid", field], [table + ".uid", table + ".id"]),
    ]


goals = sa.Table(
    "sw_goals",
    metadata,
    *common(),
    sa.Column("name", sa.String(80), nullable=False),
    money("target"),
    sa.Column("deadline", sa.Date, nullable=False),
    sa.Column("priority", sa.String(8), nullable=False),
    money("monthly"),
    sa.CheckConstraint(
        "target>0 AND monthly>=0 AND priority IN ('high','medium','low')"
    ),
)

allocations = sa.Table(
    "sw_allocations",
    metadata,
    *common(),
    *link("goal", "sw_goals"),
    money("amount"),
    sa.CheckConstraint("amount<>0"),
    sa.Index("ix_alloc_goal", "uid", "goal"),
)

reserves = sa.Table(
    "sw_reserves",
    metadata,
    sa.Column("uid", sa.ForeignKey(users.c.uid), primary_key=True),
    sa.Column("revision", sa.Integer, nullable=False),
    sa.Column("months", sa.Integer, nullable=False),
    money("designated"),
    money("essential", False),
    money("debt", False),
    money("monthly"),
    money("target", False),
    sa.CheckConstraint(
        "months>0 AND designated>=0 AND essential>=0 AND debt>=0 AND monthly>=0 AND target>0"
    ),
)

loans = sa.Table(
    "sw_loans",
    metadata,
    *common(),
    sa.Column("name", sa.String(80), nullable=False),
    money("principal"),
    money("opening"),
    sa.Column("rate", sa.Numeric(8, 4)),
    money("payment", False),
    sa.Column("tenure", sa.Integer, nullable=False),
    sa.Column("remaining", sa.Integer, nullable=False),
    sa.Column("start", sa.Date, nullable=False),
    sa.CheckConstraint(
        "principal>0 AND opening BETWEEN 0 AND principal AND rate>=0 AND remaining BETWEEN 1 AND tenure AND tenure<=600 AND (rate IS NOT NULL OR payment>0 AND payment IS NOT NULL)"
    ),
)

payments = sa.Table(
    "sw_payments",
    metadata,
    *common(),
    *link("loan", "sw_loans"),
    *link("entry", "sw_transactions"),
    money("principal"),
    money("interest"),
    sa.Column("prepay", sa.Boolean, nullable=False),
    sa.Column("sequence", sa.Integer, nullable=False),
    sa.UniqueConstraint("uid", "entry"),
    sa.UniqueConstraint("uid", "loan", "sequence"),
    sa.CheckConstraint("principal>=0 AND interest>=0 AND principal+interest>0"),
)
