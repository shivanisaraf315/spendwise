"""Register confirmed CSV batches and associate optional transaction provenance."""

from alembic import op

revision = "0003_imports"
down_revision = "0002_ledger"


def upgrade():
    op.execute("""CREATE TABLE sw_imports (
        uid VARCHAR(128) NOT NULL REFERENCES sw_users(uid),
        id UUID NOT NULL, account UUID NOT NULL, digest VARCHAR(64) NOT NULL,
        accepted INTEGER NOT NULL, total INTEGER NOT NULL,
        created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
        PRIMARY KEY(uid,id), UNIQUE(uid,account,digest),
        FOREIGN KEY(uid,account) REFERENCES sw_accounts(uid,id),
        CHECK(accepted > 0 AND accepted <= total AND total <= 5000))""")
    op.execute("CREATE INDEX ix_import_history ON sw_imports(uid,created_at)")
    op.execute("""ALTER TABLE sw_transactions ADD COLUMN import_id UUID,
        ADD FOREIGN KEY(uid,import_id) REFERENCES sw_imports(uid,id)""")
    op.execute("CREATE INDEX ix_tx_import_id ON sw_transactions(uid,import_id)")


def downgrade():
    raise RuntimeError("Import history must be preserved")
