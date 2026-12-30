"""Record logical row numbers and optional explicit spending classification."""

from alembic import op

revision = "0004_review"
down_revision = "0003_imports"


def upgrade():
    op.execute("""ALTER TABLE sw_imports ADD COLUMN accepted_rows integer[],
        ADD CHECK (accepted_rows IS NULL OR cardinality(accepted_rows)=accepted)""")
    op.execute("""ALTER TABLE sw_categories ADD COLUMN classification varchar(16),
        ADD CHECK (classification IS NULL OR (kind='expense' AND classification IN ('essential','discretionary')))""")


def downgrade():
    raise RuntimeError("Preserve import and classification metadata")
