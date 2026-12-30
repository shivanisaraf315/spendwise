from unittest.mock import patch

import dns.exception
import pytest
from app.config import Settings
from app.infrastructure.database import database_engine
from sqlalchemy.exc import SQLAlchemyError


def test_neon_resolver_keeps_identity_and_channel_binding():
    settings = Settings(
        _env_file=None,
        database_url="postgresql://example.neon.tech/neondb?sslmode=require&channel_binding=require",
        neon_dns_resolver="resolver.invalid",
    )
    engine = database_engine(settings)
    with (
        patch(
            "app.infrastructure.database.neon_addresses",
            return_value=["192.0.2.1", "192.0.2.2"],
        ),
        patch.object(
            engine.dialect, "connect", side_effect=RuntimeError("probe")
        ) as connect,
        pytest.raises(RuntimeError, match="probe"),
    ):
        engine.connect()
    options = connect.call_args.kwargs
    assert options["host"] == "example.neon.tech,example.neon.tech"
    assert options["hostaddr"] == "192.0.2.1,192.0.2.2"
    assert options["sslmode"] == "verify-full"
    assert options["sslrootcert"]
    assert options["channel_binding"] == "require"


def test_dns_failure_stops_before_connection():
    engine = database_engine(
        Settings(
            _env_file=None,
            database_url="postgresql://example.neon.tech/neondb",
            neon_dns_resolver="resolver.invalid",
        )
    )
    with (
        patch("socket.gethostbyname_ex", side_effect=dns.exception.Timeout),
        patch.object(engine.dialect, "connect") as connect,
        pytest.raises(SQLAlchemyError, match="Database DNS lookup failed"),
    ):
        engine.connect()
    connect.assert_not_called()
