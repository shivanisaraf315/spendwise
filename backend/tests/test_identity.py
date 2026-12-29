import os
from unittest.mock import patch
from uuid import uuid4

import pytest
from app.config import Settings
from app.identity.authentication import Identity, authenticate
from app.identity.profile import Profile
from app.infrastructure.database import database_engine, metadata
from app.main import create_app
from firebase_admin import auth
from httpx import ASGITransport, AsyncClient
from pydantic import ValidationError
from sqlalchemy import text
from sqlalchemy.schema import CreateSchema, DropSchema


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
def api():
    application = create_app(Settings(_env_file=None, app_env="test"))
    application.state.firebase = object()
    return application


def client(api):
    return AsyncClient(transport=ASGITransport(app=api), base_url="http://test")


@pytest.mark.anyio
async def test_credentials(api):
    async with client(api) as http:
        assert (await http.get("/api/v1/me")).status_code == 401
        http.headers["Authorization"] = "Bearer test-only"
        for exception in [auth.InvalidIdTokenError, auth.ExpiredIdTokenError,
                          auth.RevokedIdTokenError, auth.UserDisabledError]:
            failure = exception("private", None) if exception == auth.ExpiredIdTokenError else exception("private")
            with patch("app.identity.authentication.auth.verify_id_token",
                       side_effect=failure) as verify:
                result = await http.post("/api/v1/me/sync")
                assert result.status_code == 401
                assert "private" not in result.text
                assert verify.call_args.kwargs["check_revoked"]
        claims = {"uid": "one", "email": "one@example.com", "email_verified": False}
        with patch("app.identity.authentication.auth.verify_id_token", return_value=claims):
            assert (await http.get("/api/v1/me")).status_code == 403
            with patch("app.identity.routes.auth.revoke_refresh_tokens") as revoke:
                assert (await http.post("/api/v1/auth/logout")).status_code == 204
                revoke.assert_called_once_with("one", app=api.state.firebase)


@pytest.mark.parametrize("payload", [
    {"uid": "someone"}, {"email": "other@example.com"}, {"currency": "USD"},
    {"timezone": "../private"}, {"income": "-1"}, {"debt": "1.234"},
    {"display_name": "x" * 101}, {"reserve": True}, {"essential": "NaN"},
])
def test_invalid_profile(payload):
    with pytest.raises(ValidationError):
        Profile.model_validate(payload)


@pytest.mark.anyio
@pytest.mark.skipif(os.getenv("RUN_NEON_TESTS") != "1", reason="explicit Neon opt-in")
async def test_postgres_ownership_and_restore(api):
    settings = Settings()
    assert settings.app_env == "development"
    engine = database_engine(settings)
    schema = "test_" + uuid4().hex
    isolated = engine.execution_options(schema_translate_map={None: schema})
    with isolated.begin() as conn:
        conn.execute(CreateSchema(schema))
        metadata.create_all(conn, checkfirst=False)
    try:
        with isolated.connect() as conn:
            api.state.engine = isolated
            async with client(api) as http:
                def sign_in(uid, email):
                    api.dependency_overrides[authenticate] = lambda: Identity(uid, email, True)

                sign_in("one", "one@example.com")
                initial = await http.post("/api/v1/me/sync")
                assert initial.status_code == 200
                assert (await http.post("/api/v1/me/sync")).json() == initial.json()
                draft = dict(initial.json(), income="0.00", savings="123.45", as_of="2026-01-01")
                assert (await http.put("/api/v1/me", json=draft)).status_code == 200
                assert (await http.put("/api/v1/me", json=draft)).status_code == 409
                sign_in("two", "one@example.com")
                assert (await http.post("/api/v1/me/sync")).status_code == 409
                sign_in("two", "two@example.com")
                assert (await http.post("/api/v1/me/sync")).json()["savings"] is None
                assert (await http.get("/api/v1/me?uid=one")).json()["income"] is None
                assert (await http.put("/api/v1/me", json={"uid": "one"})).status_code == 422
                assert (await http.get("/api/v1/me/one")).status_code == 404
                sign_in("one", "one@example.com")
                saved = (await http.post("/api/v1/me/sync")).json()
                assert saved["savings"] == "123.45" and saved["income"] == "0.00"
                assert saved["reserve"] is None and not saved["completed"]
                partial = {key: value for key, value in saved.items() if key != "savings"}
                assert (await http.put("/api/v1/me", json=partial)).status_code == 422
                assert (await http.get("/api/v1/me")).json() == saved
                saved.update(completed=True, display_name="Synthetic")
                assert (await http.put("/api/v1/me", json=saved)).status_code == 200
                completed = (await http.get("/api/v1/me")).json()
                assert completed["completed"] and completed["savings"] == "123.45"
                completed.update(display_name="Edited", essential="456.78")
                updated = (await http.put("/api/v1/me", json=completed)).json()
                assert updated["revision"] == completed["revision"] + 1
                assert updated["essential"] == "456.78" and updated["display_name"] == "Edited"
                assert (await http.post("/api/v1/me/sync")).json() == updated
                record = conn.execute(text(
                    f"SELECT display_name, essential, completed FROM {schema}.sw_profiles WHERE uid='one'"
                )).one()
                assert record.display_name == "Edited" and str(record.essential) == "456.78" and record.completed
                assert conn.scalar(text(f"SELECT count(*) FROM {schema}.sw_profiles")) == 2
    finally:
        with isolated.begin() as conn:
            metadata.drop_all(conn, checkfirst=False)
            conn.execute(DropSchema(schema))
        engine.dispose()
