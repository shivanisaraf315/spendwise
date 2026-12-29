from app.config import Settings
from sqlalchemy import MetaData, create_engine
from sqlalchemy.engine import Engine, make_url

metadata = MetaData()


def database_engine(settings: Settings) -> Engine | None:
    if not settings.database_url:
        return None
    url = make_url(settings.database_url.get_secret_value())
    if url.drivername not in {"postgresql", "postgresql+psycopg"}:
        raise ValueError("Expected a PostgreSQL URL")
    return create_engine(
        url.set(drivername="postgresql+psycopg"),
        connect_args={"connect_timeout": 3},
        pool_pre_ping=True, pool_timeout=3, hide_parameters=True,
    )
