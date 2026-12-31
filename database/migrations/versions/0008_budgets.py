"""Monthly limits, recurring obligations and in-app alerts."""

from alembic import op

revision = "0008_budgets"
down_revision = "0007_stress"


def upgrade():
    op.execute("""CREATE TABLE sw_budgets (
    uid VARCHAR(128) NOT NULL,
    id UUID NOT NULL,
    revision INTEGER DEFAULT '1' NOT NULL,
    archived BOOLEAN DEFAULT false NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    month DATE NOT NULL,
    amount NUMERIC(16, 2) NOT NULL CHECK (amount>0),
    PRIMARY KEY (uid, id),
    CHECK (extract(day from month)=1),
    FOREIGN KEY(uid) REFERENCES sw_users (uid)
)""")
    op.execute(
        """CREATE UNIQUE INDEX one_month ON sw_budgets (uid, month) WHERE NOT archived"""
    )
    op.execute("""CREATE TABLE sw_budget_limits (
    uid VARCHAR(128) NOT NULL,
    budget UUID NOT NULL,
    category UUID NOT NULL,
    amount NUMERIC(16, 2) NOT NULL CHECK (amount>0),
    PRIMARY KEY (uid, budget, category),
    FOREIGN KEY(uid, budget) REFERENCES sw_budgets (uid, id),
    FOREIGN KEY(uid, category) REFERENCES sw_categories (uid, id)
)""")
    op.execute("""CREATE TABLE sw_bills (
    uid VARCHAR(128) NOT NULL,
    id UUID NOT NULL,
    revision INTEGER DEFAULT '1' NOT NULL,
    archived BOOLEAN DEFAULT false NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    category UUID NOT NULL,
    account UUID NOT NULL,
    amount NUMERIC(16, 2) NOT NULL CHECK (amount>0),
    name VARCHAR(80) NOT NULL,
    notes VARCHAR(300) NOT NULL,
    frequency VARCHAR(10) NOT NULL,
    start DATE NOT NULL,
    anchor DATE NOT NULL,
    until DATE,
    reminder INTEGER NOT NULL,
    paused BOOLEAN NOT NULL,
    PRIMARY KEY (uid, id),
    FOREIGN KEY(uid, category) REFERENCES sw_categories (uid, id),
    FOREIGN KEY(uid, account) REFERENCES sw_accounts (uid, id),
    CHECK (anchor>=start AND (until IS NULL OR until>=anchor) AND reminder BETWEEN 0 AND 90 AND frequency IN ('weekly','monthly','quarterly','yearly')),
    FOREIGN KEY(uid) REFERENCES sw_users (uid)
)""")
    op.execute("""CREATE TABLE sw_bill_events (
    uid VARCHAR(128) NOT NULL,
    bill UUID NOT NULL,
    due DATE NOT NULL,
    entry UUID,
    PRIMARY KEY (uid, bill, due),
    FOREIGN KEY(uid, bill) REFERENCES sw_bills (uid, id),
    FOREIGN KEY(uid, entry) REFERENCES sw_transactions (uid, id),
    UNIQUE (uid, entry)
)""")
    op.execute("""CREATE TABLE sw_alert_settings (
    uid VARCHAR(128) NOT NULL,
    early INTEGER NOT NULL,
    near INTEGER NOT NULL,
    budget BOOLEAN NOT NULL,
    payments BOOLEAN NOT NULL,
    planning BOOLEAN NOT NULL,
    PRIMARY KEY (uid),
    CHECK (0<early AND early<near AND near<100),
    FOREIGN KEY(uid) REFERENCES sw_users (uid)
)""")
    op.execute("""CREATE TABLE sw_alerts (
    uid VARCHAR(128) NOT NULL,
    id UUID NOT NULL,
    revision INTEGER DEFAULT '1' NOT NULL,
    archived BOOLEAN DEFAULT false NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    event VARCHAR(200) NOT NULL,
    message TEXT NOT NULL,
    path VARCHAR(100) NOT NULL,
    seen BOOLEAN NOT NULL,
    dismissed BOOLEAN NOT NULL,
    PRIMARY KEY (uid, id),
    UNIQUE (uid, event),
    FOREIGN KEY(uid) REFERENCES sw_users (uid)
)""")


def downgrade():
    raise RuntimeError("Preserve budget and payment history")
