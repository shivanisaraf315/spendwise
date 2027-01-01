import asyncio
import csv
import io
import os
from datetime import date
from decimal import Decimal as D
from pathlib import Path
from time import perf_counter
from uuid import uuid4

import httpx
import pytest
import test_phase4
from app.budgets.tables import budgets, limits
from app.config import Settings
from app.infrastructure.database import metadata
from app.ledger.tables import accounts, categories, transactions
from app.main import create_app
from app.planning.tables import allocations, goals, loans, payments, reserves
from app.reports.export import raw
from app.reports.service import TITLES, Options, dates
from pypdf import PdfReader

isolated_db = test_phase4.isolated
DAY = date(2026, 12, 1)
USER = "reports_fixture"
spec = {"period": "custom", "start": "2026-12-01", "end": "2026-12-31"}


@pytest.mark.parametrize(
    ("p", "first", "end"),
    [
        ("month", "2024-02-01", "2024-02-29"),
        ("last", "2024-01-01", "2024-01-31"),
        ("fy", "2023-04-01", "2024-02-29"),
        ("prevfy", "2022-04-01", "2023-03-31"),
        ("three", "2023-12-01", "2024-02-29"),
        ("six", "2023-09-01", "2024-02-29"),
        ("twelve", "2023-03-01", "2024-02-29"),
        ("year", "2024-01-01", "2024-02-29"),
        ("previous", "2023-01-01", "2023-12-31"),
    ],
)
def test_ranges(p, first, end):
    a, b, *_ = dates(Options(sections=["summary"], period=p), date(2024, 2, 29))
    assert (a.isoformat(), b.isoformat()) == (first, end)


def test_cells():
    for value in ["=1", " +cmd", "-2", "\t@url", "\n=run", "＝1"]:
        assert raw(value).startswith("'")
    assert raw(D("-10.50")) == "-10.50"


@pytest.mark.anyio
async def test_auth(monkeypatch):
    app = create_app(Settings(_env_file=None, app_env="test"))
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test/api/v1/"
    ) as c:
        for path in ["preview", "pdf", "csv"]:
            assert (
                await c.post("reports/" + path, json={"sections": ["summary"]})
            ).status_code == 401
        assert (await c.get("reports/options")).status_code == 401
        from firebase_admin import auth

        def expired(*args, **kwargs):
            raise auth.ExpiredIdTokenError("Expired", ValueError())

        app.state.firebase = object()
        monkeypatch.setattr(auth, "verify_id_token", expired)
        assert (
            await c.post(
                "reports/csv",
                json={"sections": ["statement"]},
                headers={"Authorization": "Bearer expired"},
            )
        ).status_code == 401


def seed(engine):
    bank, wallet, loan, budget = [uuid4() for _ in range(4)]
    cats = [uuid4() for _ in range(4)]
    with engine.begin() as conn:

        def add(t, **data):
            k = uuid4()
            conn.execute(t.insert().values(uid=USER, id=k, **data))
            return k

        for key, name, kind in [
            (bank, "Demo Bank", "bank"),
            (wallet, "Demo Wallet", "wallet"),
        ]:
            conn.execute(
                accounts.insert().values(
                    uid=USER,
                    id=key,
                    name=name,
                    kind=kind,
                    as_of=date(2026, 11, 30),
                    opening=0,
                )
            )
        for i, name in enumerate(["Salary", "Rent", "Groceries", "Shopping"]):
            conn.execute(
                categories.insert().values(
                    uid=USER,
                    id=cats[i],
                    name=name,
                    kind="expense" if i else "income",
                    classification=("essential" if i < 3 else "discretionary")
                    if i
                    else None,
                )
            )

        def post(day, kind, n, cat=None, **kwargs):
            return add(
                transactions,
                account=bank,
                kind=kind,
                amount=n,
                date=DAY.replace(day=day),
                category=cat,
                description="Synthetic " + kind,
                **kwargs,
            )

        post(1, "income", 55000, cats[0])
        post(2, "expense", 15000, cats[1])
        post(3, "expense", 5000, cats[2])
        purchase = post(4, "expense", 3000, cats[3])
        post(5, "refund", 500, cats[3], original=purchase)
        post(6, "transfer", 5000, destination=wallet)
        tx = post(7, "expense", 1000)
        loan = add(
            loans,
            name="Synthetic loan",
            principal=12000,
            opening=12000,
            rate=0,
            tenure=12,
            remaining=12,
            start=DAY.replace(day=7),
        )
        add(
            payments,
            loan=loan,
            entry=tx,
            principal=1000,
            interest=0,
            prepay=False,
            sequence=1,
        )
        budget = add(budgets, month=DAY, amount=25000)
        for k, v in zip(cats[1:], [15000, 6000, 4000], strict=True):
            conn.execute(
                limits.insert().values(uid=USER, budget=budget, category=k, amount=v)
            )
    return bank, wallet, cats


def read_csv(data):
    return list(csv.reader(io.StringIO(data.decode("utf-8-sig"))))


async def get(c, fmt, **kwargs):
    response = await c.post("reports/" + fmt, json=spec | kwargs)
    assert response.status_code == 200, (fmt, kwargs["sections"], response.status_code)
    assert "no-store" in response.headers["cache-control"]
    return response


@pytest.mark.anyio
async def test_reports(isolated_db):
    async with (
        test_phase4.http(isolated_db, USER) as a,
        test_phase4.http(isolated_db, "other_reports") as b,
    ):
        for client in (a, b):
            (await client.post("me/sync")).raise_for_status()
        bank, wallet, cats = seed(isolated_db)

        def state():
            with isolated_db.connect() as c:
                return [
                    c.execute(t.select().order_by(*t.primary_key.columns)).all()
                    for t in metadata.sorted_tables
                ]

        with isolated_db.begin() as c:
            for kind, amount in [("income", 50000), ("expense", 19000)]:
                c.execute(
                    transactions.insert().values(
                        uid=USER,
                        id=uuid4(),
                        date=date(2026, 11, 15),
                        kind=kind,
                        account=bank,
                        amount=amount,
                        description="Prior synthetic",
                    )
                )
        before = state()
        filtered = {
            "sections": ["statement"],
            "accounts": [str(bank)],
            "categories": [str(cats[2])],
            "kind": "spending",
        }
        for options, label in [
            (filtered, "Filtered"),
            ({"sections": ["summary"]}, "Summary"),
        ]:
            preview = (await get(a, "preview", **options)).json()
            options["version"] = preview["version"]
            csv_file = await get(a, "csv", **options)
            pdf_file = await get(a, "pdf", **options)
            for file in [csv_file, pdf_file]:
                assert "private" in file.headers["cache-control"]
                assert file.headers["content-disposition"].startswith(
                    'attachment; filename="SpendWise_'
                )
            data = read_csv(csv_file.content)
            pdf_text = " ".join(
                page.extract_text()
                for page in PdfReader(io.BytesIO(pdf_file.content)).pages
            )
            if label == "Filtered":
                assert D(preview["cards"]["Net expenses INR"]) == 5000
                assert len(data) == 2 and len(data[0]) == len(data[1])
                assert data[1][1:5] == [
                    "2026-12-03",
                    "Demo Bank",
                    "expense",
                    "Groceries",
                ]
                assert D(data[1][6]) == 5000 and "\u20b95,000.00" in pdf_text
            else:
                rate = preview["tables"][0]["rows"][-1]
                assert list(map(D, rate[1:])) == [
                    D("59.09"),
                    62,
                    D("-2.91"),
                    D("-4.69"),
                ]
                assert "-2.91 pp" in pdf_text and "-4.69%" in pdf_text
                assert any(row == rate for row in data)
                assert "01/11/2026" in pdf_text and "30/11/2026" in pdf_text
                bridge = next(
                    t["rows"]
                    for t in preview["tables"]
                    if t["title"] == "Surplus to cash flow"
                )
                assert list(map(D, bridge[-1][1:])) == [32500, -1000, 31500]
            if os.getenv("SAMPLE_REPORTS"):
                directory = Path("../output/pdf")
                directory.mkdir(parents=True, exist_ok=True)
                for ext, file in [("csv", csv_file), ("pdf", pdf_file)]:
                    (
                        directory / f"SpendWise_{label}_Synthetic_2026-12.{ext}"
                    ).write_bytes(file.content)
        for name in TITLES:
            result = (await get(a, "preview", sections=[name])).json()
            assert result["tables"]
            if name not in ("summary", "activity", "statement"):
                exported = await get(
                    a, "pdf", sections=[name], version=result["version"]
                )
                assert (
                    TITLES[name]
                    in PdfReader(io.BytesIO(exported.content)).pages[0].extract_text()
                )
                rows = read_csv(
                    (
                        await get(a, "csv", sections=[name], version=result["version"])
                    ).content
                )
                assert rows[1][0] == TITLES[name]
            if name == "position":
                assert D(result["tables"][1]["rows"][-1][1]) == 20500
        body = {"sections": ["summary", "activity", "statement", "budget"]}
        view = (await get(a, "preview", **body)).json()
        assert [D(x) for x in view["cards"].values()] == [
            55000,
            23000,
            500,
            22500,
            32500,
            31500,
            D("59.09"),
        ]
        table = next(t for t in view["tables"] if t["title"] == "Budget performance")
        assert list(map(D, table["rows"][0][3:5])) == [2500, 90]
        body["version"] = view["version"]
        pdf, export = await asyncio.gather(
            *(get(a, kind, **body) for kind in ("pdf", "csv"))
        )
        text = " ".join(
            p.extract_text() for p in PdfReader(io.BytesIO(pdf.content)).pages
        )
        records = read_csv(export.content)
        for v in [
            "23,000.00",
            "500.00",
            "22,500.00",
            "32,500.00",
            "31,500.00",
            "2,500.00",
            "59.09%",
            "90.00%",
        ]:
            assert (v if "%" in v else "₹" + v) in text, v
            assert any(v.replace(",", "").rstrip("%") in r for r in records)
        if os.getenv("SAMPLE_REPORTS"):
            path = Path("../output/pdf")
            path.mkdir(parents=True, exist_ok=True)
            for ext, r in [("pdf", pdf), ("csv", export)]:
                (path / ("SpendWise_Synthetic_2026-12." + ext)).write_bytes(r.content)
        assert (await b.post("reports/pdf", json=body)).status_code == 409
        assert (
            await b.post(
                "reports/preview",
                json={"accounts": [str(bank)], "sections": ["summary"]},
            )
        ).status_code == 422
        assert (
            await a.post("reports/preview", json={"uid": "x", "sections": ["summary"]})
        ).status_code == 422
        assert not (await get(b, "preview", sections=["statement"])).json()["tables"][
            0
        ]["rows"]
        for selected, flow in [
            ([bank], 26500),
            ([wallet], 5000),
            ([bank, wallet], 31500),
        ]:
            d = (
                await get(
                    a,
                    "preview",
                    sections=["summary"],
                    accounts=list(map(str, selected)),
                )
            ).json()
            assert D(d["cards"]["Net cash flow INR"]) == flow
        d = (
            await get(
                a,
                "preview",
                sections=["statement"],
                categories=[str(cats[3])],
                kind="spending",
            )
        ).json()
        assert (
            len(d["tables"][0]["rows"]) == 2
            and D(d["cards"]["Net expenses INR"]) == 2500
        )
        assert state() == before
        with isolated_db.begin() as c:
            card, goal = uuid4(), uuid4()
            c.execute(
                accounts.insert().values(
                    uid=USER,
                    id=card,
                    kind="credit",
                    name="Synthetic card",
                    as_of=DAY,
                    opening=1000,
                )
            )
            c.execute(
                transactions.insert().values(
                    uid=USER,
                    id=uuid4(),
                    kind="transfer",
                    account=bank,
                    destination=card,
                    date=DAY.replace(day=10),
                    description="Card payment",
                    amount=400,
                )
            )
            c.execute(
                goals.insert().values(
                    uid=USER,
                    id=goal,
                    name="Synthetic goal",
                    target=5000,
                    monthly=500,
                    deadline=date(2027, 6, 30),
                    priority="high",
                )
            )
            c.execute(
                allocations.insert().values(
                    uid=USER, id=uuid4(), goal=goal, amount=2000
                )
            )
            c.execute(
                reserves.insert().values(
                    uid=USER,
                    revision=1,
                    months=3,
                    designated=3000,
                    essential=2000,
                    debt=0,
                    monthly=100,
                )
            )
        current = (
            await get(
                a, "preview", sections=["summary", "goals", "position", "forecast"]
            )
        ).json()
        blocks = {t["title"]: t["rows"] for t in current["tables"]}
        assert D(current["cards"]["Net cash flow INR"]) == 31100
        assert D(current["cards"]["Net expenses INR"]) == 22500
        assert D(blocks["Savings goals"][0][2]) == 2000
        assert list(map(D, blocks["Emergency reserve"][0])) == [
            3000,
            6000,
            D("1.5"),
            3000,
        ]
        assert D(blocks["Current financial position"][-1][1]) == 19500
        assert "Projected cash flow" in blocks
        earlier = (
            await get(
                a, "preview", sections=["summary"], start="2026-12-02", end="2026-12-02"
            )
        ).json()
        assert earlier["cards"]["Savings rate %"] is None
        assert D(earlier["cards"]["Net cash flow INR"]) == -15000
        balances = next(
            t for t in earlier["tables"] if t["title"] == "Historical balances"
        )
        assert list(
            map(D, next(r for r in balances["rows"] if r[0] == "Demo Bank")[2:4])
        ) == [55000, 40000]
        with isolated_db.begin() as c:
            c.execute(
                transactions.insert(),
                [
                    {
                        "uid": USER,
                        "id": uuid4(),
                        "kind": "expense",
                        "amount": 1,
                        "description": ' =cmd,"test"\n' + ("x" * 280),
                        "date": DAY,
                        "account": bank,
                    }
                    for _ in range(110)
                ],
            )
        assert (await a.post("reports/csv", json=spec | body)).status_code == 409
        arg = {"sections": ["statement"]}
        d = (await get(a, "preview", **arg)).json()
        arg["version"] = d["version"]
        rows = read_csv((await get(a, "csv", **arg)).content)
        assert len(rows) == 119 and any(
            r[5].startswith("' =cmd") and "\n" in r[5] for r in rows
        )
        assert (
            len((await get(a, "preview", page=3, **arg)).json()["tables"][0]["rows"])
            == 18
        )
        pdf = (await get(a, "pdf", **arg)).content
        pages = PdfReader(io.BytesIO(pdf)).pages
        assert len(pages) > 3 and all(
            "Transaction statement" in page.extract_text() for page in pages
        )
        if os.getenv("SAMPLE_REPORTS"):
            Path("../.cache/long.pdf").write_bytes(pdf)


@pytest.mark.anyio
@pytest.mark.skipif(not os.getenv("BENCH_REPORTS"), reason="Opt-in report benchmark")
async def test_report_benchmark(isolated_db):
    import ctypes

    def memory():
        info = (ctypes.c_size_t * 9)()
        assert ctypes.windll.psapi.GetProcessMemoryInfo(
            ctypes.c_void_p(-1),
            ctypes.byref(info),
            ctypes.sizeof(info),
        )
        return round(info[2] / 1048576, 1)

    async with test_phase4.http(isolated_db, USER) as a:
        (await a.post("me/sync")).raise_for_status()
        bank, _, _ = seed(isolated_db)
        previous = 7
        for n in (100, 1000, 5000):
            with isolated_db.begin() as c:
                c.execute(
                    transactions.insert(),
                    [
                        {
                            "uid": USER,
                            "id": uuid4(),
                            "account": bank,
                            "amount": D("12.34"),
                            "date": DAY,
                            "kind": "expense",
                            "description": "Synthetic payment",
                        }
                        for _ in range(n - previous)
                    ],
                )
            previous = n
            opts = {"sections": ["statement"]}
            for fmt in ("preview", "pdf", "csv"):
                rss = memory()
                start = perf_counter()
                r = await get(a, fmt, **opts)
                print(
                    n,
                    fmt,
                    round(perf_counter() - start, 3),
                    len(r.content),
                    rss,
                    memory(),
                )
                if fmt == "pdf" and n == 5000 and os.getenv("SAMPLE_REPORTS"):
                    Path("../.cache/large.pdf").write_bytes(r.content)
                if fmt == "preview":
                    assert r.json()["tables"][0]["total"] == n
                    opts["version"] = r.json()["version"]
                if fmt == "csv":
                    assert len(read_csv(r.content)) == n + 1


@pytest.mark.parametrize(
    "start,end,prior,through",
    [
        ("2026-12-01", "2026-12-31", "2026-11-01", "2026-11-30"),
        ("2024-03-01", "2024-03-31", "2024-02-01", "2024-02-29"),
        ("2025-01-01", "2025-01-31", "2024-12-01", "2024-12-31"),
        ("2024-01-01", "2024-12-31", "2023-01-01", "2023-12-31"),
        ("2024-04-01", "2025-03-31", "2023-04-01", "2024-03-31"),
        ("2024-01-01", "2024-03-31", "2023-10-01", "2023-12-31"),
        ("2024-03-02", "2024-03-04", "2024-02-28", "2024-03-01"),
    ],
)
def test_calendar(start, end, prior, through):
    *_, a, b = dates(
        Options(sections=["summary"], period="custom", start=start, end=end),
        date(2027, 1, 1),
    )
    assert (a.isoformat(), b.isoformat()) == (prior, through)


def test_rate_precision():
    assert dates(Options(sections=["summary"], period="year"), date(2026, 1, 31))[
        2:
    ] == (date(2025, 1, 1), date(2025, 1, 31))
    from app.reports.service import rate_changes

    def values(x, y):
        return {"Income INR": D(x), "Economic surplus INR": D(y)}

    assert rate_changes(values(30000, 10001), values(30000, 9999)) == (
        D("0.01"),
        D("0.02"),
    )
    assert rate_changes(values(100, 5), values(100, 0)) == (5, None)
    assert rate_changes(values(100, -5), values(100, -10)) == (5, 50)
    assert rate_changes(values(0, -5), values(100, 10)) == (None, None)
    assert dates(Options(sections=["summary"], period="year"), date(2024, 2, 29))[
        2:
    ] == (date(2023, 1, 1), date(2023, 2, 28))


def test_export_limit():
    from unittest.mock import Mock

    from app.reports.routes import build
    from fastapi import HTTPException

    repo = Mock(timezone="Asia/Kolkata")
    repo.rows.return_value = {}
    repo.conn.scalar.return_value = 25001
    with pytest.raises(HTTPException) as exc:
        build(repo, Options(sections=["statement"]))
    assert exc.value.status_code == 413
    repo.entries.assert_not_called()


def test_text_only_pdf():
    from app.reports.export import pdf_bytes
    from app.reports.service import table

    label = "\u03a9 \u0416 \u010c"
    pdf = pdf_bytes(
        {
            "title": "Synthetic",
            "start": DAY,
            "end": DAY,
            "generated": "test",
            "coverage": "test",
            "scope": label,
            "cards": {},
            "tables": [table("Sample", "Text", [[label]])],
        }
    )
    page = PdfReader(io.BytesIO(pdf)).pages[0]
    assert label in page.extract_text()
    assert not list(page.images)
