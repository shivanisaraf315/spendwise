import socket
from ipaddress import IPv4Address

import certifi
import dns.exception
import dns.resolver
from app.config import Settings
from sqlalchemy import MetaData, create_engine, event
from sqlalchemy.engine import Engine, make_url
from sqlalchemy.exc import SQLAlchemyError

metadata = MetaData()


def neon_addresses(host: str, resolver_name: str) -> list[str]:
    """Resolve fresh public addresses for each physical connection."""
    try:
        resolver = dns.resolver.Resolver(configure=False)
        resolver.nameservers = socket.gethostbyname_ex(resolver_name)[2]
        answers = resolver.resolve(host, "A", lifetime=4)
        addresses = [r.address for r in answers if IPv4Address(r.address).is_global]
        if not addresses:
            raise ValueError
        return addresses
    except (dns.exception.DNSException, OSError, ValueError):
        raise SQLAlchemyError("Database DNS lookup failed") from None


def database_engine(settings: Settings) -> Engine | None:
    if not settings.database_url:
        return None
    url = make_url(settings.database_url.get_secret_value())
    if url.drivername not in {"postgresql", "postgresql+psycopg"}:
        raise ValueError("Expected a PostgreSQL URL")
    engine = create_engine(
        url.set(drivername="postgresql+psycopg"),
        connect_args={"connect_timeout": 3},
        pool_pre_ping=True,
        pool_timeout=3,
        hide_parameters=True,
    )
    resolver_name = settings.neon_dns_resolver
    host = url.host
    if resolver_name and host and host.endswith(".neon.tech"):

        @event.listens_for(engine, "do_connect")
        def resolve_neon(dialect, connection_record, args, params):
            addresses = neon_addresses(host, resolver_name)
            # hostaddr selects the route. Keep host for SNI and certificate checks.
            options = dict(params)
            options.update(
                host=",".join([host] * len(addresses)),
                hostaddr=",".join(addresses),
                sslmode="verify-full",
            )
            options.setdefault("sslrootcert", certifi.where())
            return dialect.connect(*args, **options)

    return engine
