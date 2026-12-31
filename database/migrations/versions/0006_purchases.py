"""Owner-scoped purchase assumptions only."""

from alembic import op

revision = "0006_purchases"
down_revision = "0005_planning"


def upgrade():
    op.execute("""CREATE TABLE sw_purchase_scenarios (
      uid VARCHAR(128) NOT NULL REFERENCES sw_users(uid),
      id UUID NOT NULL,
      inputs JSONB NOT NULL,
      assumptions JSONB NOT NULL,
      created_at TIMESTAMPTZ DEFAULT now() NOT NULL,
      PRIMARY KEY (uid,id)
    )""")


def downgrade():
    raise RuntimeError("Preserve saved purchase scenarios")
