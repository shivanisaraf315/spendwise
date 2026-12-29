"""Verified users and private onboarding profiles."""
from alembic import op

revision = "0001_identity"
down_revision = None


def upgrade():
    op.execute("""
        CREATE TABLE sw_users (
            uid varchar(128) PRIMARY KEY,
            email varchar(320) NOT NULL UNIQUE,
            verified boolean NOT NULL,
            CHECK (email = lower(email) AND length(uid) > 0),
            created_at timestamptz NOT NULL DEFAULT now(),
            updated_at timestamptz NOT NULL DEFAULT now()
        )
    """)
    op.execute("""
        CREATE TABLE sw_profiles (
            uid varchar(128) PRIMARY KEY REFERENCES sw_users(uid),
            display_name varchar(100) NOT NULL,
            timezone varchar(64) NOT NULL,
            theme varchar(5) NOT NULL,
            currency varchar(3) NOT NULL,
            as_of date,
            income numeric(16,2) CHECK (income >= 0),
            savings numeric(16,2) CHECK (savings >= 0),
            essential numeric(16,2) CHECK (essential >= 0),
            discretionary numeric(16,2) CHECK (discretionary >= 0),
            debt numeric(16,2) CHECK (debt >= 0),
            reserve numeric(16,2) CHECK (reserve >= 0),
            completed boolean NOT NULL,
            revision integer NOT NULL,
            CHECK (revision >= 0 AND currency = 'INR' AND theme IN ('light','dark')),
            CHECK (NOT completed OR as_of IS NOT NULL),
            created_at timestamptz NOT NULL DEFAULT now(),
            updated_at timestamptz NOT NULL DEFAULT now()
        )
    """)


def downgrade():
    raise RuntimeError("Identity data requires an approved recovery plan before removal")
