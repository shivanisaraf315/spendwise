from alembic import context
from app.budgets import tables as budget_tables  # noqa: F401
from app.config import Settings
from app.identity import tables  # noqa: F401
from app.infrastructure.database import database_engine, metadata
from app.ledger import tables as ledger_tables  # noqa: F401
from app.planning import tables as planning_tables  # noqa: F401
from app.purchases import tables as purchase_tables  # noqa: F401
from app.stress import tables as stress_tables  # noqa: F401

engine = database_engine(Settings())
if engine is None:
    raise RuntimeError("Configure DATABASE_URL before running migrations")

if context.is_offline_mode():
    context.configure(url=engine.url, target_metadata=metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()
else:
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=metadata)
        with context.begin_transaction():
            context.run_migrations()
    engine.dispose()
