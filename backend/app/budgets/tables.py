import sqlalchemy as sa
from app.infrastructure.database import metadata
from app.ledger.tables import common


def ref(key, target, optional=False):
    return [
        sa.Column(key, sa.UUID, nullable=optional),
        sa.ForeignKeyConstraint(["uid", key], [f"sw_{target}.uid", f"sw_{target}.id"]),
    ]


def positive():
    return sa.Column(
        "amount", sa.Numeric(16, 2), sa.CheckConstraint("amount>0"), nullable=False
    )


budgets = sa.Table(
    "sw_budgets",
    metadata,
    *common(),
    sa.Column("month", sa.Date, nullable=False),
    positive(),
    sa.CheckConstraint("extract(day from month)=1"),
    sa.Index(
        "one_month",
        "uid",
        "month",
        unique=True,
        postgresql_where=sa.text("NOT archived"),
    ),
)
limits = sa.Table(
    "sw_budget_limits",
    metadata,
    sa.Column("uid", sa.String(128)),
    *ref("budget", "budgets"),
    *ref("category", "categories"),
    positive(),
    sa.PrimaryKeyConstraint("uid", "budget", "category"),
)
bills = sa.Table(
    "sw_bills",
    metadata,
    *common(),
    *ref("category", "categories"),
    *ref("account", "accounts"),
    positive(),
    sa.Column("name", sa.String(80), nullable=False),
    sa.Column("notes", sa.String(300), nullable=False),
    sa.Column("frequency", sa.String(10), nullable=False),
    sa.Column("start", sa.Date, nullable=False),
    sa.Column("anchor", sa.Date, nullable=False),
    sa.Column("until", sa.Date),
    sa.Column("reminder", sa.Integer, nullable=False),
    sa.Column("paused", sa.Boolean, nullable=False),
    sa.CheckConstraint(
        "anchor>=start AND (until IS NULL OR until>=anchor) AND reminder BETWEEN 0 AND 90 AND frequency IN ('weekly','monthly','quarterly','yearly')"
    ),
)
events = sa.Table(
    "sw_bill_events",
    metadata,
    sa.Column("uid", sa.String(128)),
    *ref("bill", "bills"),
    sa.Column("due", sa.Date, nullable=False),
    *ref("entry", "transactions", True),
    sa.PrimaryKeyConstraint("uid", "bill", "due"),
    sa.UniqueConstraint("uid", "entry"),
)
prefs = sa.Table(
    "sw_alert_settings",
    metadata,
    sa.Column("uid", sa.ForeignKey("sw_users.uid"), primary_key=True),
    sa.Column("early", sa.Integer, nullable=False),
    sa.Column("near", sa.Integer, nullable=False),
    sa.CheckConstraint("0<early AND early<near AND near<100"),
    *[
        sa.Column(k, sa.Boolean, nullable=False)
        for k in ("budget", "payments", "planning")
    ],
)
alerts = sa.Table(
    "sw_alerts",
    metadata,
    *common(),
    sa.Column("event", sa.String(200), nullable=False),
    sa.Column("message", sa.Text, nullable=False),
    sa.Column("path", sa.String(100), nullable=False),
    sa.Column("seen", sa.Boolean, nullable=False),
    sa.Column("dismissed", sa.Boolean, nullable=False),
    sa.UniqueConstraint("uid", "event"),
)
tables = [budgets, limits, bills, events, prefs, alerts]
