"""Owner-scoped stress assumptions only."""

from alembic import op

revision = "0007_stress"
down_revision = "0006_purchases"


def upgrade():
    op.execute("""CREATE TABLE sw_stress_scenarios (
      uid VARCHAR(128) NOT NULL REFERENCES sw_users(uid),
      id UUID NOT NULL,
      inputs JSONB NOT NULL,
      assumptions JSONB NOT NULL,
      created_at TIMESTAMPTZ DEFAULT now() NOT NULL,
      PRIMARY KEY (uid,id)
    )""")


def downgrade():
    raise RuntimeError("Preserve saved stress scenarios")
