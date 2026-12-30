"""Add owner-scoped planning tables without rewriting ledger records."""

from alembic import op

revision = "0005_planning"
down_revision = "0004_review"


def upgrade():
    op.execute("""CREATE TABLE sw_goals (
    uid VARCHAR(128) NOT NULL,
    id UUID NOT NULL,
    revision INTEGER DEFAULT '1' NOT NULL,
    archived BOOLEAN DEFAULT false NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    name VARCHAR(80) NOT NULL,
    target NUMERIC(16, 2) NOT NULL,
    deadline DATE NOT NULL,
    priority VARCHAR(8) NOT NULL,
    monthly NUMERIC(16, 2) NOT NULL,
    PRIMARY KEY (uid, id),
    CHECK (target>0 AND monthly>=0 AND priority IN ('high','medium','low')),
    FOREIGN KEY(uid) REFERENCES sw_users (uid)
)""")
    op.execute("""CREATE TABLE sw_allocations (
    uid VARCHAR(128) NOT NULL,
    id UUID NOT NULL,
    revision INTEGER DEFAULT '1' NOT NULL,
    archived BOOLEAN DEFAULT false NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    goal UUID NOT NULL,
    amount NUMERIC(16, 2) NOT NULL,
    PRIMARY KEY (uid, id),
    FOREIGN KEY(uid, goal) REFERENCES sw_goals (uid, id),
    CHECK (amount<>0),
    FOREIGN KEY(uid) REFERENCES sw_users (uid)
)""")
    op.execute("""CREATE INDEX ix_alloc_goal ON sw_allocations (uid, goal)""")
    op.execute("""CREATE TABLE sw_reserves (
    uid VARCHAR(128) NOT NULL,
    revision INTEGER NOT NULL,
    months INTEGER NOT NULL,
    designated NUMERIC(16, 2) NOT NULL,
    essential NUMERIC(16, 2),
    debt NUMERIC(16, 2),
    monthly NUMERIC(16, 2) NOT NULL,
    target NUMERIC(16, 2),
    PRIMARY KEY (uid),
    CHECK (months>0 AND designated>=0 AND essential>=0 AND debt>=0 AND monthly>=0 AND target>0),
    FOREIGN KEY(uid) REFERENCES sw_users (uid)
)""")
    op.execute("""CREATE TABLE sw_loans (
    uid VARCHAR(128) NOT NULL,
    id UUID NOT NULL,
    revision INTEGER DEFAULT '1' NOT NULL,
    archived BOOLEAN DEFAULT false NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    name VARCHAR(80) NOT NULL,
    principal NUMERIC(16, 2) NOT NULL,
    opening NUMERIC(16, 2) NOT NULL,
    rate NUMERIC(8, 4),
    payment NUMERIC(16, 2),
    tenure INTEGER NOT NULL,
    remaining INTEGER NOT NULL,
    start DATE NOT NULL,
    PRIMARY KEY (uid, id),
    CHECK (principal>0 AND opening BETWEEN 0 AND principal AND rate>=0 AND remaining BETWEEN 1 AND tenure AND tenure<=600 AND (rate IS NOT NULL OR payment>0 AND payment IS NOT NULL)),
    FOREIGN KEY(uid) REFERENCES sw_users (uid)
)""")
    op.execute("""CREATE TABLE sw_payments (
    uid VARCHAR(128) NOT NULL,
    id UUID NOT NULL,
    revision INTEGER DEFAULT '1' NOT NULL,
    archived BOOLEAN DEFAULT false NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    loan UUID NOT NULL,
    entry UUID NOT NULL,
    principal NUMERIC(16, 2) NOT NULL,
    interest NUMERIC(16, 2) NOT NULL,
    prepay BOOLEAN NOT NULL,
    sequence INTEGER NOT NULL,
    PRIMARY KEY (uid, id),
    FOREIGN KEY(uid, loan) REFERENCES sw_loans (uid, id),
    FOREIGN KEY(uid, entry) REFERENCES sw_transactions (uid, id),
    UNIQUE (uid, entry),
    UNIQUE (uid, loan, sequence),
    CHECK (principal>=0 AND interest>=0 AND principal+interest>0),
    FOREIGN KEY(uid) REFERENCES sw_users (uid)
)""")


def downgrade():
    raise RuntimeError("Preserve planning history")
