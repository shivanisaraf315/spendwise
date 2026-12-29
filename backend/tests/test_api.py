from contextlib import asynccontextmanager
from unittest.mock import Mock

import pytest
from app.config import Settings
from app.main import create_app, get_engine
from httpx import ASGITransport, AsyncClient
from sqlalchemy.exc import SQLAlchemyError

pytestmark = pytest.mark.anyio


@pytest.fixture
def anyio_backend():
    return "asyncio"


@asynccontextmanager
async def client(env="development", engine=None):
    app = create_app(Settings(_env_file=None, app_env=env, database_url=None, cors_origins=None))
    if engine is not None:
        app.dependency_overrides[get_engine] = lambda: engine
    async with (
        app.router.lifespan_context(app),
        AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as api,
    ):
        yield api


async def test_unconfigured():
    async with client() as api:
        response = await api.get("/api/v1/health", headers={"Origin": "http://localhost:5173"})
        assert response.json() == {"status": "ok", "database": "not_configured"}
        assert response.headers["access-control-allow-origin"] == "http://localhost:5173"
        assert (await api.get("/docs")).status_code == 200
        paths = (await api.get("/openapi.json")).json()["paths"]
        assert "/api/v1/health" in paths
        for path, operations in paths.items():
            if path != "/api/v1/health":
                assert all(op.get("security") for op in operations.values())


async def test_failure_is_sanitized():
    engine = Mock()
    engine.connect.side_effect = SQLAlchemyError("sensitive")
    async with client(engine=engine) as api:
        response = await api.get("/api/v1/health")
        assert response.status_code == 503
        assert response.json() == {"status": "degraded", "database": "unavailable"}


async def test_unexpected_errors_are_sanitized(caplog):
    engine = Mock()
    engine.connect.side_effect = RuntimeError("sensitive")
    async with client(engine=engine) as api:
        response = await api.get("/api/v1/health")
        assert response.status_code == 500
        assert "sensitive" not in response.text
        assert "sensitive" not in caplog.text


async def test_private_by_default():
    async with client("production") as api:
        response = await api.get("/api/v1/health", headers={"Origin": "http://localhost:5173"})
        assert "access-control-allow-origin" not in response.headers
        assert (await api.get("/api/v1/accounts")).status_code == 404
        assert (await api.post("/api/v1/health")).json()["error"]["code"] == 405
