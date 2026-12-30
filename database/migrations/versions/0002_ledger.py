"""Add private INR ledger."""

from alembic import op

revision = "0002_ledger"
down_revision = "0001_identity"


def upgrade():
    op.execute("""CREATE TABLE sw_accounts (
	uid VARCHAR(128) NOT NULL,
	id UUID NOT NULL,
	revision INTEGER DEFAULT '1' NOT NULL,
	archived BOOLEAN DEFAULT false NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	name VARCHAR(80) NOT NULL,
	kind VARCHAR(12) NOT NULL,
	opening NUMERIC(16, 2) NOT NULL,
	as_of DATE NOT NULL,
	currency VARCHAR(3) DEFAULT 'INR' NOT NULL,
	PRIMARY KEY (uid, id),
	CHECK (currency='INR' AND kind IN ('bank','cash','wallet','credit')),
	FOREIGN KEY(uid) REFERENCES sw_users (uid)
)""")
    op.execute("""CREATE TABLE sw_categories (
	uid VARCHAR(128) NOT NULL,
	id UUID NOT NULL,
	revision INTEGER DEFAULT '1' NOT NULL,
	archived BOOLEAN DEFAULT false NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	name VARCHAR(80) NOT NULL,
	kind VARCHAR(12) NOT NULL,
	builtin BOOLEAN DEFAULT false NOT NULL,
	PRIMARY KEY (uid, id),
	CHECK (kind IN ('income','expense')),
	FOREIGN KEY(uid) REFERENCES sw_users (uid)
)""")
    op.execute(
        """CREATE UNIQUE INDEX unique_category ON sw_categories (uid, kind, lower(name))"""
    )
    op.execute("""CREATE TABLE sw_transactions (
	uid VARCHAR(128) NOT NULL,
	id UUID NOT NULL,
	revision INTEGER DEFAULT '1' NOT NULL,
	archived BOOLEAN DEFAULT false NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	kind VARCHAR(12) NOT NULL,
	amount NUMERIC(16, 2) NOT NULL,
	date DATE NOT NULL,
	description VARCHAR(300) NOT NULL,
	external_id VARCHAR(100),
	account UUID NOT NULL,
	destination UUID,
	category UUID,
	original UUID,
	PRIMARY KEY (uid, id),
	FOREIGN KEY(uid, account) REFERENCES sw_accounts (uid, id),
	FOREIGN KEY(uid, destination) REFERENCES sw_accounts (uid, id),
	FOREIGN KEY(uid, category) REFERENCES sw_categories (uid, id),
	FOREIGN KEY(uid, original) REFERENCES sw_transactions (uid, id),
	CHECK (amount > 0 AND kind IN ('income','expense','transfer','refund')
AND (kind='transfer')=(destination IS NOT NULL) AND destination IS DISTINCT FROM account
AND (kind='refund')=(original IS NOT NULL) AND (kind!='transfer' OR category IS NULL)),
	FOREIGN KEY(uid) REFERENCES sw_users (uid)
)""")
    op.execute("""CREATE INDEX ix_tx_account ON sw_transactions (uid, account)""")
    op.execute("""CREATE INDEX ix_tx_history ON sw_transactions (uid, date, id)""")
    op.execute("""CREATE INDEX ix_tx_category ON sw_transactions (uid, category)""")
    op.execute("""CREATE INDEX ix_tx_original ON sw_transactions (uid, original)""")
    op.execute(
        """CREATE INDEX ix_tx_destination ON sw_transactions (uid, destination)"""
    )


def downgrade():
    raise RuntimeError("Ledger data must be preserved")
