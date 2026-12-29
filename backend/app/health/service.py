from typing import Literal

from pydantic import BaseModel
from sqlalchemy import Engine
from sqlalchemy.exc import SQLAlchemyError


class Health(BaseModel):
    status: Literal["ok", "degraded"]
    database: Literal["not_configured", "connected", "unavailable"]


def check_health(engine: Engine | None) -> Health:
    if engine is None:
        return Health(status="ok", database="not_configured")
    try:
        with engine.connect() as connection:
            connection.exec_driver_sql("SELECT 1").scalar_one()
    except SQLAlchemyError:
        # Driver errors can contain connection details.
        return Health(status="degraded", database="unavailable")
    return Health(status="ok", database="connected")
