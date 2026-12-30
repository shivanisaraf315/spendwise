import asyncio
import csv
import os
from datetime import date
from decimal import Decimal
from time import perf_counter, process_time
from unittest.mock import patch
from uuid import uuid4

import pytest
import sqlalchemy as sa
from app.analytics.service import dates, ratio
from app.config import Settings
from app.identity.authentication import Identity, authenticate
from app.identity.tables import profiles, users
from app.imports import repository
from app.imports.service import (
    MAX_BYTES,
    Upload,
    duplicates,
    money,
    parse,
    parse_date,
    read_csv,
)
from app.infrastructure.database import database_engine, metadata
from app.ledger.tables import accounts, transactions
from app.main import create_app
from httpx import ASGITransport, AsyncClient
from sqlalchemy.schema import CreateSchema, DropSchema


@pytest.mark.parametrize(
    ("raw", "expected"),
    [("₹1,23,456.78", "123456.78"), ("(Rs. 10.02)", "-10.02"), ("INR 5", "5")],
)
def test_amount(raw, expected):
    assert money(raw) == Decimal(expected)


@pytest.mark.parametrize("raw", ["1.234", "1,00", "NaN", "=SUM(1)", "$1", "1e2"])
def test_invalid_amount(raw):
    with pytest.raises(ValueError):
        money(raw)


@pytest.mark.parametrize(
    "raw",
    [
        "",
        "a,b\n1",
        "a,a\n1,2",
        "a,b\n1,2,3",
        'a,b\n"unterminated,2',
        "a,b\n" + "1,2\n" * 5001,
    ],
)
def test_malformed(raw):
    with pytest.raises((ValueError, csv.Error)):
        read_csv(raw)


def test_size_limit():
    with pytest.raises(ValueError):
        read_csv("a,b\n" + "x" * MAX_BYTES)


def test_split_currency_and_reference():
    from types import SimpleNamespace

    text = "Date,Narration,Debit,Credit,Currency,Ref\n31/01/2025,Tea,25,,INR,A1\n2025-02-01,Trip,,300,USD,A2\n2025-02-02,Coffee,25,,INR,A1\n2025-02-03,Ambiguous,1,2,INR,A3"
    upload = Upload(
        text=text,
        account=uuid4(),
        convention="split",
        mapping={
            "date": 0,
            "description": 1,
            "debit": 2,
            "credit": 3,
            "currency": 4,
            "reference": 5,
        },
    )
    rows = parse(
        upload,
        SimpleNamespace(as_of=date(2025, 1, 1)),
        {},
        date(2025, 3, 1),
        *read_csv(text),
    )
    duplicates(rows, [])
    assert rows[0]["entry"]["amount"] == 25 and rows[0]["entry"]["kind"] == "expense"
    assert rows[1]["error"] == "INR only"
    assert rows[2]["flags"] == ["Possible duplicate"]
    assert "positive debit" in rows[3]["error"]


def test_dates_and_ratios():
    with pytest.raises(ValueError):
        parse_date("01/02/2025", "auto")
    assert parse_date("01/02/2025", "dmy") == date(2025, 2, 1)
    assert parse_date("01/02/2025", "mdy") == date(2025, 1, 2)
    assert dates("last", date(2024, 3, 20), None, None)[1] == date(2024, 2, 29)
    assert ratio(Decimal(-2), Decimal(3)) == Decimal("-66.67")
    assert ratio(Decimal(0), Decimal(0)) is None


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.mark.anyio
async def test_phase4_requires_verified_owner():
    api = create_app(Settings(_env_file=None, app_env="test"))
    async with AsyncClient(
        transport=ASGITransport(app=api), base_url="http://test/api/v1/"
    ) as client:
        for status in (401, 403):
            assert (await client.get("analytics")).status_code == status
            assert (await client.post("imports", json={})).status_code == status
            assert (await client.get("imports")).status_code == status
            assert (await client.get("imports/sample")).status_code == status
            api.dependency_overrides[authenticate] = lambda: Identity(
                "a", "a@example.com", False
            )


@pytest.fixture
def isolated():
    if os.getenv("RUN_NEON_TESTS") != "1":
        pytest.skip("Opt-in PostgreSQL only")
    settings = Settings()
    assert settings.app_env == "development"
    engine = database_engine(settings)
    assert engine.url.host.endswith(".neon.tech")
    schema = "test_" + uuid4().hex
    engine = engine.execution_options(schema_translate_map={None: schema})
    with engine.begin() as conn:
        conn.execute(CreateSchema(schema))
        metadata.create_all(conn, checkfirst=False)
    try:
        yield engine
    finally:
        with engine.begin() as conn:
            metadata.drop_all(conn, checkfirst=False)
            conn.execute(DropSchema(schema))
        engine.dispose()


def http(engine, uid):
    app = create_app(Settings(_env_file=None, app_env="test"))
    app.state.engine = engine
    app.dependency_overrides[authenticate] = lambda: Identity(
        uid, uid + "@example.com", True
    )
    return AsyncClient(transport=ASGITransport(app=app), base_url="http://test/api/v1/")


def sample(account):
    return {
        "account": account,
        "text": "Date,Description,Amount\n2025-04-01,Deposit,500\n2025-04-02,Lunch,-50.50\n2025-04-02,Lunch,-50.50\n01/02/2025,Bad,-1\n2025-04-05,Refund,100\n2025-04-06,Self transfer,-10\n2025-03-01,Earlier,-10\n",
        "mapping": {"date": 0, "description": 1, "amount": 2},
        "convention": "signed",
    }


@pytest.mark.anyio
async def test_report_and_import(isolated):
    async with http(isolated, "one") as client, http(isolated, "two") as other:
        for c in [client, other]:
            (await c.post("me/sync")).raise_for_status()
        empty = (await client.get("analytics")).raise_for_status().json()
        assert not empty["count"] and empty["summary"]["rate"] is None
        bank, card = str(uuid4()), str(uuid4())
        for key, kind in [(bank, "bank"), (card, "credit")]:
            (
                await client.put(
                    f"accounts/{key}?revision=0",
                    json={
                        "name": kind,
                        "kind": kind,
                        "opening": "0",
                        "as_of": "2025-03-31",
                    },
                )
            ).raise_for_status()
        upload = sample(bank)
        assert (await other.post("imports", json=upload)).status_code == 404
        assert (await other.get("analytics?account=" + bank)).status_code == 404
        preview = (await client.post("imports", json=upload)).raise_for_status().json()
        rows = preview["rows"]
        assert rows[2]["flags"] == ["Possible duplicate"]
        assert all("error" in r for r in rows[3:6])
        assert rows[-1]["flags"]
        assert (await client.get("ledger")).json()["count"] == 0
        confirm = dict(
            upload, preview=preview["preview"], confirm=True, selected=[2, 3, 4, 8]
        )
        save = repository.save

        def fail(*args):
            save(*args)
            raise sa.exc.SQLAlchemyError

        with patch.object(repository, "save", fail):
            assert (await client.post("imports", json=confirm)).status_code == 503
        assert not (await client.get("imports")).json()["batches"]
        results = await asyncio.gather(
            *(client.post("imports", json=confirm) for _ in range(2))
        )
        assert sorted(r.raise_for_status().json()["accepted"] for r in results) == [
            0,
            4,
        ]
        assert (await client.post("imports", json=confirm)).json()["duplicate"]
        assert not (await other.get("imports")).json()["batches"]
        expense = str(uuid4())
        for key, body in [
            (expense, {"kind": "expense", "account": card, "amount": "100"}),
            (
                uuid4(),
                {
                    "kind": "refund",
                    "account": card,
                    "amount": "30",
                    "original": expense,
                },
            ),
            (
                uuid4(),
                {
                    "kind": "transfer",
                    "account": bank,
                    "destination": card,
                    "amount": "20",
                },
            ),
        ]:
            (
                await client.put(
                    f"transactions/{key}?revision=0", json=dict(body, date="2025-04-03")
                )
            ).raise_for_status()
        report = (
            (
                await client.get(
                    "analytics?period=custom&start=2025-04-01&end=2025-04-30"
                )
            )
            .raise_for_status()
            .json()
        )
        assert report["summary"] == {
            "income": "500.00",
            "expenses": "171.00",
            "refunds": "30.00",
            "surplus": "329.00",
            "cash_flow": "379.00",
            "rate": "65.80",
            "net": "329.00",
            "assets": "379.00",
            "debt": "50.00",
        }
        assert (
            report["series"][0]["expenses"]
            == report["spending"][0]["amount"]
            == "171.00"
        )
        # April contains 30 days, so the equal-length preceding range starts March 2.
        assert report["previous"] is None
        assert report["changes"] == {}
        march = (
            await client.get("analytics?period=custom&start=2025-04-01&end=2025-05-01")
        ).json()
        assert march["previous"]["expenses"] == "10.00"
        assert march["changes"]["expenses"] == "161.00"
        assert march["changes"]["surplus"] == "339.00"
        assert "rate" not in march["changes"]
        assert (
            await client.get("analytics?period=custom&start=2025-04-01&end=2025-04-01")
        ).json()["summary"]["net"] == "500.00"
        assert (
            await client.get("analytics?period=custom&start=2025-04-03&end=2025-04-01")
        ).status_code == 422
        assert (await client.get("analytics?period=all&account=" + card)).json()[
            "summary"
        ]["cash_flow"] == "0.00"
        (
            await client.put(
                f"transactions/{uuid4()}?revision=0",
                json={
                    "kind": "refund",
                    "account": card,
                    "amount": "70",
                    "original": expense,
                    "date": "2025-04-05",
                },
            )
        ).raise_for_status()
        full = (await client.get("analytics?period=all&account=" + card)).json()
        assert full["summary"]["expenses"] == "0.00"
        assert full["summary"]["debt"] == "0.00" and full["summary"]["net"] == "20.00"
        assert full["summary"]["rate"] is None
        assert full["daily"]["2025-04-03"] == "70.00"
        assert full["highest"] == "2025-04-03"
        assert full["average"] == "0.00"
        assert report["monthly_change"]["amount"] == "161.00"
        assert report["daily"]["2025-04-01"] == "0.00"
        assert not empty["daily"] and empty["average"] is None
        retry = dict(upload, retry=True, order="dmy")
        remaining = (await client.post("imports", json=retry)).raise_for_status().json()
        assert [r["number"] for r in remaining["rows"]] == [5, 6, 7]
        payload = dict(retry, preview=remaining["preview"], selected=[5], confirm=True)
        result = (await client.post("imports", json=payload)).raise_for_status().json()
        assert result["accepted"] == 1 and result["previously_imported"] == 4
        assert result["invalid"] == 2 and len(result["skipped"]) == 2
        assert (await client.post("imports", json=payload)).status_code == 409


@pytest.mark.anyio
@pytest.mark.skipif(os.getenv("RUN_BENCHMARK") != "1", reason="opt-in load measurement")
async def test_benchmark(isolated):
    from contextlib import AsyncExitStack

    keys = [uuid4() for i in range(10)]
    with isolated.begin() as c:
        c.execute(
            users.insert(),
            [
                {"uid": str(i), "email": f"{i}@example.com", "verified": True}
                for i in range(10)
            ],
        )
        c.execute(
            profiles.insert(),
            [
                {
                    "uid": str(i),
                    "display_name": "Synthetic",
                    "theme": "light",
                    "timezone": "Asia/Kolkata",
                    "revision": 0,
                    "completed": False,
                    "currency": "INR",
                }
                for i in range(10)
            ],
        )
        c.execute(
            accounts.insert(),
            [
                {
                    "uid": str(i),
                    "id": k,
                    "name": "Synthetic",
                    "as_of": date(2024, 12, 31),
                    "opening": 0,
                    "kind": "bank",
                }
                for i, k in enumerate(keys)
            ],
        )
    async with AsyncExitStack() as stack:
        clients = [
            await stack.enter_async_context(http(isolated, str(i))) for i in range(10)
        ]
        upload = sample(str(keys[0]))
        upload["text"] = "Date,Description,Amount\n" + "".join(
            f"2025-{i % 12 + 1:02}-10,Purchase {i},-10.01\n" for i in range(5000)
        )
        cpu = process_time()
        start = perf_counter()
        header = (
            (
                await clients[0].post(
                    "imports",
                    json={"text": upload["text"], "account": upload["account"]},
                )
            )
            .raise_for_status()
            .json()
        )
        assert header["total"] == 5000
        preview = (
            (await clients[0].post("imports", json=upload)).raise_for_status().json()
        )
        result = (
            (
                await clients[0].post(
                    "imports",
                    json=dict(
                        upload,
                        confirm=True,
                        preview=preview["preview"],
                        selected=list(range(2, 5002)),
                    ),
                )
            )
            .raise_for_status()
            .json()
        )
        elapsed = perf_counter() - start
        assert result["accepted"] == 5000
        print(f"BENCH CSV {elapsed:.3f}s CPU {process_time() - cpu:.3f}s")
        with isolated.begin() as c:
            for i in range(1, 10):
                c.execute(
                    transactions.insert().from_select(
                        [
                            "uid",
                            "id",
                            "account",
                            "date",
                            "description",
                            "amount",
                            "kind",
                        ],
                        sa.select(
                            sa.literal(str(i)),
                            transactions.c.id,
                            sa.literal(keys[i]),
                            transactions.c.date,
                            transactions.c.description,
                            transactions.c.amount,
                            transactions.c.kind,
                        ).where(transactions.c.uid == "0"),
                    )
                )

        async def measure(client):
            start = perf_counter()
            result = (
                (await client.get("analytics?period=all")).raise_for_status().json()
            )
            assert (
                result["count"] == 5000 and result["summary"]["expenses"] == "50050.00"
            )
            return perf_counter() - start

        async def wave():
            return await asyncio.gather(*map(measure, clients))

        cpu = process_time()
        cold = await wave()
        print(f"BENCH first wave max {max(cold):.3f}s")
        samples = []
        for _ in range(5):
            samples.extend(await wave())
        print(f"BENCH dashboard CPU {process_time() - cpu:.3f}s")
        print(
            f"BENCH warm p95 {sorted(samples)[47]:.3f}s max {max(samples):.3f}s errors 0/50"
        )
