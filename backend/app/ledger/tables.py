import sqlalchemy as sa
from app.identity.tables import timestamps, users
from app.infrastructure.database import metadata


def common():
    return [
        sa.Column("uid", sa.ForeignKey(users.c.uid), primary_key=True),
        sa.Column("id", sa.UUID, primary_key=True),
        sa.Column("revision", sa.Integer, nullable=False, server_default="1"),
        sa.Column("archived", sa.Boolean, nullable=False, server_default=sa.false()),
        *timestamps(),
    ]


def named():
    return [
        *common(),
        sa.Column("name", sa.String(80), nullable=False),
        sa.Column("kind", sa.String(12), nullable=False),
    ]


accounts = sa.Table(
    "sw_accounts",
    metadata,
    *named(),
    sa.Column("opening", sa.Numeric(16, 2), nullable=False),
    sa.Column("as_of", sa.Date, nullable=False),
    sa.Column("currency", sa.String(3), nullable=False, server_default="INR"),
    sa.CheckConstraint("currency='INR' AND kind IN ('bank','cash','wallet','credit')"),
)

categories = sa.Table(
    "sw_categories",
    metadata,
    *named(),
    sa.Column("builtin", sa.Boolean, nullable=False, server_default=sa.false()),
    sa.Column("classification", sa.String(16)),
    sa.CheckConstraint(
        "classification IS NULL OR (kind='expense' AND classification IN ('essential','discretionary'))"
    ),
    sa.CheckConstraint("kind IN ('income','expense')"),
)
sa.Index(
    "unique_category",
    categories.c.uid,
    categories.c.kind,
    sa.func.lower(categories.c.name),
    unique=True,
)


def reference(key, table, required=False):
    return [
        sa.Column(key, sa.UUID, nullable=not required),
        sa.ForeignKeyConstraint(["uid", key], [table + ".uid", table + ".id"]),
        sa.Index("ix_tx_" + key, "uid", key),
    ]


imports = sa.Table(
    "sw_imports",
    metadata,
    sa.Column("uid", sa.ForeignKey(users.c.uid), primary_key=True),
    sa.Column("id", sa.UUID, primary_key=True),
    sa.Column("account", sa.UUID, nullable=False),
    sa.Column("digest", sa.String(64), nullable=False),
    sa.Column("accepted", sa.Integer, nullable=False),
    sa.Column("accepted_rows", sa.ARRAY(sa.Integer)),
    sa.CheckConstraint("accepted_rows IS NULL OR cardinality(accepted_rows)=accepted"),
    sa.Column("total", sa.Integer, nullable=False),
    sa.Column(
        "created_at",
        sa.DateTime(timezone=True),
        nullable=False,
        server_default=sa.func.now(),
    ),
    sa.ForeignKeyConstraint(["uid", "account"], ["sw_accounts.uid", "sw_accounts.id"]),
    sa.UniqueConstraint("uid", "account", "digest"),
    sa.CheckConstraint("accepted > 0 AND accepted <= total AND total <= 5000"),
    sa.Index("ix_import_history", "uid", "created_at"),
)

transactions = sa.Table(
    "sw_transactions",
    metadata,
    *common(),
    sa.Column("kind", sa.String(12), nullable=False),
    sa.Column("amount", sa.Numeric(16, 2), nullable=False),
    sa.Column("date", sa.Date, nullable=False),
    sa.Column("description", sa.String(300), nullable=False),
    sa.Column("external_id", sa.String(100)),
    *reference("account", "sw_accounts", True),
    *reference("destination", "sw_accounts"),
    *reference("category", "sw_categories"),
    *reference("original", "sw_transactions"),
    *reference("import_id", "sw_imports"),
    sa.Index("ix_tx_history", "uid", "date", "id"),
    sa.CheckConstraint("""amount > 0 AND kind IN ('income','expense','transfer','refund')
AND (kind='transfer')=(destination IS NOT NULL) AND destination IS DISTINCT FROM account
AND (kind='refund')=(original IS NOT NULL) AND (kind!='transfer' OR category IS NULL)"""),
)
