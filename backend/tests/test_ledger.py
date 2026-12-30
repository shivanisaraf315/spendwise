import asyncio
import os
from decimal import Decimal
from uuid import uuid4

import pytest
from app.config import Settings
from app.identity.authentication import Identity, authenticate
from app.infrastructure.database import database_engine, metadata
from app.ledger.service import Account, Entry, calculate
from app.main import create_app
from httpx import ASGITransport, AsyncClient
from pydantic import ValidationError
from sqlalchemy.schema import CreateSchema, DropSchema


@pytest.mark.parametrize(
    "amount", ["0", "-1", "0.001", "1.000", "1e5", "NaN", True, 1.01, "100000000000000"]
)
def test_reject_amount(amount):
    with pytest.raises(ValidationError):
        Entry(kind="income", account=uuid4(), date="2025-01-01", amount=amount)


@pytest.mark.parametrize("bad", ["2025-02-29", "2999-01-01", "20250101", 0])
def test_calendar_date(bad):
    with pytest.raises(ValidationError):
        Account(kind="wallet", name="Wallet", opening="0", as_of=bad)


def test_cutoff():
    key = uuid4()
    a = Account(kind="cash", name="Test", opening="-2.25", as_of="2025-01-02")
    entries = [
        Entry(kind="income", date=f"2025-01-0{i}", account=key, amount="0.01")
        for i in (1, 2, 3)
    ]
    balances, summary = calculate({key: a}, entries)
    assert balances[key] == Decimal("-2.24")
    assert summary["income"] == Decimal("0.03")


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.mark.anyio
async def test_ledger_auth():
    api = create_app(Settings(_env_file=None, app_env="test"))
    async with AsyncClient(
        transport=ASGITransport(app=api), base_url="http://test"
    ) as http:
        assert (await http.get("/api/v1/ledger")).status_code == 401
        api.dependency_overrides[authenticate] = lambda: Identity(
            "x", "x@example.com", False
        )
        assert (await http.get("/api/v1/ledger")).status_code == 403


@pytest.mark.anyio
@pytest.mark.skipif(
    os.getenv("RUN_NEON_TESTS") != "1", reason="Development PostgreSQL only"
)
async def test_ledger_postgres():
    settings = Settings()
    assert settings.app_env == "development"
    api = create_app(Settings(_env_file=None, app_env="test"))
    schema = "test_" + uuid4().hex
    engine = database_engine(settings).execution_options(
        schema_translate_map={None: schema}
    )
    api.state.engine = engine
    with engine.begin() as conn:
        conn.execute(CreateSchema(schema))
        metadata.create_all(conn, checkfirst=False)
    try:
        async with AsyncClient(
            transport=ASGITransport(app=api), base_url="http://test/api/v1/"
        ) as http:

            async def login(uid):
                api.dependency_overrides[authenticate] = lambda: Identity(
                    uid, uid + "@example.com", True
                )
                assert (await http.post("me/sync")).status_code == 200

            async def put(path, data, revision=0):
                return (
                    await http.put(path, params={"revision": revision}, json=data)
                ).status_code

            async def snapshot():
                return (await http.get("ledger")).raise_for_status().json()

            await login("one")
            bank, card, cat, expense = [str(uuid4()) for _ in range(4)]
            a = {
                "kind": "bank",
                "opening": "100.00",
                "name": "A",
                "as_of": "2025-01-01",
            }
            assert await put("accounts/" + bank, a) == 200
            assert await put("accounts/" + bank, dict(a, name="Edited"), 1) == 200
            assert (
                await put("accounts/" + card, dict(a, kind="credit", opening="0"))
                == 200
            )
            c = {"name": "Travel", "kind": "expense"}
            assert await put("categories/" + cat, c) == 200
            assert await put("categories/" + cat, dict(c, name="Trips"), 1) == 200
            path = "transactions/" + expense
            t = {
                "kind": "expense",
                "amount": "50.25",
                "date": "2025-01-02",
                "account": card,
                "category": cat,
            }
            assert await asyncio.gather(put(path, t), put(path, t)) == [200, 200]
            assert (await snapshot())["count"] == 1
            update = dict(t, amount="60.25")
            assert sorted(
                await asyncio.gather(put(path, update, 1), put(path, update, 1))
            ) == [200, 409]

            def post(**fields):
                return put("transactions/" + str(uuid4()), dict(t, **fields))

            assert (
                await post(
                    kind="transfer",
                    category=None,
                    account=bank,
                    destination=card,
                    amount="30",
                )
                == 200
            )

            async def refund():
                return await post(kind="refund", original=expense, amount="40")

            assert sorted(await asyncio.gather(refund(), refund())) == [200, 409]
            assert (await http.delete(path + "?revision=2")).status_code == 409
            data = await snapshot()
            assert {r["id"]: r["balance"] for r in data["accounts"]} == {
                bank: "70.00",
                card: "-9.75",
            }
            assert data["summary"]["expenses"] == "20.25"
            assert data["summary"]["cash_flow"] == "-30.00"
            assert (await http.get("ledger?q=Trips")).json()["count"] == 2
            await login("two")
            assert (await snapshot())["count"] == 0
            assert await put("categories/" + cat, c, 2) == 404
            assert await post() == 404
            other = str(uuid4())
            assert await put("accounts/" + other, a) == 200
            assert await post(account=other) == 404
            await login("one")
            for kind in ["refund", "transfer", "expense"]:
                r = next(r for r in data["transactions"] if r["kind"] == kind)
                assert (
                    await http.delete(
                        "transactions/" + r["id"] + "?revision=" + str(r["revision"])
                    )
                ).status_code == 200
            assert all(
                r["balance"] == r["opening"] for r in (await snapshot())["accounts"]
            )
            assert await post(kind="transfer", destination=card, category=None) == 422
            assert await post(kind="income", category=cat) == 422
            for i in range(1, 12):
                assert (
                    await post(
                        kind="income", category=None, account=bank, amount=str(i)
                    )
                    == 200
                )
            first = (await http.get("ledger?kind=income&sort=highest")).json()
            second = (await http.get("ledger?kind=income&sort=highest&page=2")).json()
            assert first["summary"]["income"] == "66.00"
            assert first["transactions"][0]["amount"] == "11.00"
            assert len(first["transactions"]) == 10
            assert [r["amount"] for r in second["transactions"]] == ["1.00"]
            assert (await http.get("ledger?start=2025-01-03")).json()["count"] == 0
            assert (
                await http.get("ledger?start=2025-01-03&end=2025-01-02")
            ).status_code == 422
            for resource in ["categories/" + cat, "accounts/" + bank]:
                assert (await http.delete(resource + "?revision=2")).status_code == 200
            assert await post() == 422
            assert await post(account=bank, category=None) == 409
    finally:
        with engine.begin() as conn:
            metadata.drop_all(conn, checkfirst=False)
            conn.execute(DropSchema(schema))
        engine.dispose()
