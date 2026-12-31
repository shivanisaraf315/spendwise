from datetime import date, timedelta
from decimal import Decimal as D
from time import perf_counter
from types import SimpleNamespace as Row
from uuid import uuid4

import pytest
import test_phase4
from app.analytics.service import month
from app.forecast.models import fit, scores
from app.forecast.review import review
from app.forecast.service import forecast
from app.infrastructure.database import metadata
from app.ledger.service import calculate

isolated_db = test_phase4.isolated
now = date(2026, 12, 31)


def entry(offset, amount, kind="expense", **kw):
    values = {
        "id": uuid4(),
        "date": month(now, offset),
        "kind": kind,
        "account": 1,
        "category": 2,
        "description": "Sample",
        "amount": D(amount),
        "original": None,
        "interest": None,
        "principal": None,
        "destination": None,
    }
    return Row(**(values | kw))


def setup(n=0):
    return {
        "today": now,
        "entries": [
            t for i in range(-n, 0) for t in [entry(i, 100), entry(i, 300, "income")]
        ],
        "names": {2: "Test"},
        "liquid": D(1000),
        "card_due": D(0),
        "has_cash": True,
        "goals": [],
        "reserve": None,
        "allocated": D(0),
        "bills": [],
        "events": [],
        "loans": [],
        "budgets": {},
        "limits": {},
        "alerts": True,
    }


@pytest.mark.parametrize("n", [0, 1, 2])
def test_insufficient(n):
    result = forecast(setup(n), 6)
    assert result["expense"]["months"] == n
    assert result["months"][0]["closing"] is None
    assert result["months"][0]["expenses"] is None
    assert not result["categories"]


@pytest.mark.parametrize(
    "n,checks", [(3, 0), (4, 1), (5, 2), (6, 3), (8, 5), (9, 3), (35, 12), (36, 12)]
)
def test_selection_thresholds(n, checks):
    r = fit([D(100)] * (n - 3) + [D(110)] * 3, 3)
    assert fit([D(100)] * (n - 3) + [D(109)] * 3, 3)["pattern"] is None
    assert r["folds"] == checks
    assert ("Last month" in r["scores"]) == (n >= 4)
    assert bool(r["pattern"]) == (n >= 6)
    assert ("Linear trend" in r["scores"]) == (n >= 9)
    assert ("Last year" in r["scores"]) == (n >= 36)


def test_validation_and_zeros():
    assert fit([D(100), None, D(30), D(0)], 1)["method"] is None
    assert fit([D(0)] * 3, 1)["folds"] == 0
    assert fit([D(0)] * 4, 3)["scores"]["Mean"]["wape"] is None
    assert fit([D(100)] * 6 + [D(10000)], 1)["values"] == [D(100)]
    series = list(map(D, [100, 120, 90, 130, 110, 170]))
    result = fit(series, 3)
    print("variable fixture", result)
    assert result["scores"]["Last month"] == scores(series[3:], series[2:-1])
    assert result["scores"]["Mean"] == scores(
        series[3:], list(map(D, ["103.33", "110", "110"]))
    )
    assert result["folds"] == 3
    assert result["scores"]["Last month"]["mae"] == 40
    assert result["scores"]["Last month"]["rmse"] == D("43.20")
    assert result["scores"]["Last month"]["wape"] == D("29.27")
    assert fit([D(i) for i in range(1, 13)], 3)["values"] == [13, 14, 15]
    assert fit([D(i) for i in range(12, 0, -1)], 3)["values"] == [0, 0, 0]
    assert fit([D(i % 12 + 1) for i in range(36)], 6)["method"] == "Last year"


def test_commitments_and_consistency():
    p = setup(6)
    first = month(now, 1)
    p["bills"] = [
        Row(
            id=3,
            anchor=first,
            until=None,
            frequency="monthly",
            amount=D(60),
            name="Rent",
            account=1,
            category=2,
        )
    ]
    p["events"] = [Row(bill=3, due=month(now, 2), entry=None)]
    for i in range(-6, 0):
        t = entry(i, 60, description="Rent")
        p["entries"] += [
            t,
            entry(i, 20, "refund"),
            entry(i, 70, "transfer", destination=2, category=None),
            entry(i, 50, interest=D(5), principal=D(45)),
        ]
        p["events"].append(Row(bill=3, due=t.date, entry=t.id))
    p["loans"] = [
        {
            "archived": False,
            "outstanding": D(45),
            "due": first,
            "name": "Loan",
            "schedule": [{"date": first, "amount": D(50), "interest": D(5)}],
        }
    ]
    p["budgets"] = {first: Row(id=1, amount=D(145))}
    p["limits"] = {(1, 2): D(110)}
    p["card_due"] = D(20)
    p["reserve"] = {
        "designated": D(50),
        "required": D(100),
        "monthly": D(10),
        "outflows": D(20),
    }
    p["goals"] = [
        {
            "name": "Save",
            "monthly": D(100),
            "gap": D(200),
            "priority": "high",
            "eta": None,
            "deadline": first,
            "archived": False,
        }
    ]
    r = forecast(p, 3)
    a, b, _ = r["months"]
    bank = {
        k: Row(
            opening=D(0), kind="bank" if k == 1 else "credit", as_of=date(2020, 1, 1)
        )
        for k in [1, 2]
    }
    actual = calculate(bank, p["entries"], month(now, -1), now)[1]
    assert r["history"][-1]["spent"] == actual["expenses"] == 145
    assert r["stable"] == 300
    assert a["income"] == 300 and a["expenses"] == 145 and a["outflow"] == 190
    assert a["opening"] == 980 and b["opening"] == a["closing"]
    assert a["unscheduled"] == 80 and a["principal"] == 45 and a["interest"] == 5
    for row in r["months"]:
        assert row["principal"] + row["interest"] == row["emi"]
        assert row["expenses"] == row["unscheduled"] + row["bills"] + row["interest"]
        assert row["expenses"] + row["principal"] == row["outflow"]
        assert row["closing"] == row["opening"] + row["income"] - row["outflow"]
        assert row["capacity"] == max(0, row["income"] - row["outflow"])
    assert a["closing"] == 1090 and a["coverage"] == 3 and a["goals"] == 100
    assert b["bills"] == 0 and b["expenses"] == 80 and b["closing"] == 1310
    assert r["goals"][0]["eta"] == date(2027, 2, 28) and r["goals"][0]["delay"]
    assert len([x for x in r["alerts"] if x["label"].startswith("Predicted")]) == 1
    assert r["categories"][0]["total"][0] == 140
    assert not forecast(p | {"has_cash": False}, 1)["months"][0]["closing"]


def test_unlinked_recurring_and_shortfall():
    p = setup(4)
    p["bills"] = [
        Row(
            id=3,
            anchor=month(now, 1),
            until=None,
            frequency="monthly",
            amount=D(500),
            name="Sample",
            account=1,
            category=2,
        )
    ]
    r = forecast(p, 6)
    assert r["months"][0]["expenses"] == 500 and r["months"][0]["flow"] == -200
    assert r["months"][-1]["closing"] == -200
    assert any(x["label"] == "Negative closing cash" for x in r["alerts"])


def test_unknown_split_and_paid_bill():
    p = setup(4)
    first = month(now, 1)
    p["bills"] = [
        Row(
            id=8,
            name="Bill",
            category=2,
            account=1,
            amount=D(12),
            frequency="monthly",
            anchor=first,
            until=first,
        )
    ]
    p["events"] = [Row(bill=8, due=first, entry=uuid4())]
    p["loans"] = [
        {
            "name": "Loan",
            "archived": False,
            "outstanding": D(400),
            "due": first,
            "schedule": [],
            "tenure": 2,
            "count": 2,
            "start": first,
            "due_amount": D(80),
            "emi": D(210),
        }
    ]
    a, b, c = forecast(p, 3)["months"]
    assert a["bills"] == 0 and a["emi"] == 80 and b["emi"] == 210
    assert a["outflow"] == 180 and a["closing"] == 1120
    assert a["interest"] is None and a["principal"] is None
    assert a["expenses"] is None and c["expenses"] == 100


def test_labeled_amounts():
    baseline = [entry(0, 100, date=now - timedelta(days=i)) for i in range(1, 11)]
    truth = [False, False, False, False, False, True, True, True, True]
    actual = []
    for value in [90, 100, 115, 125, 150, 151, 180, 300, 1000]:
        flags = review(baseline + [entry(0, value, date=now)], {}, now)
        actual.append(any(f["label"] == "Large expense" for f in flags))
    assert actual == truth


def test_irregular_income_and_missing_month():
    p = setup(6)
    p["entries"][-1].amount = D(400)
    p["entries"] = [
        t for t in p["entries"] if t.date != month(now, -3) or t.kind == "income"
    ]
    r = forecast(p, 1)
    assert r["stable"] is None and r["income"]["method"]
    assert r["expense"]["months"] == 2 and r["months"][0]["closing"] is None


def test_review_threshold_and_duplicates():
    sample = [entry(0, 100, date=now - timedelta(days=i)) for i in range(1, 11)]
    normal = entry(0, 105, date=now)
    large = entry(0, 400, date=now)
    assert not review(sample[:-1] + [large], {}, now)
    assert not review(sample + [normal], {}, now)
    assert [r["label"] for r in review(sample + [large], {}, now)] == ["Large expense"]
    assert [r["label"] for r in review(sample + [normal, normal], {}, now)] == [
        "Possible duplicate"
    ]
    prior = [
        entry(-i, 100, description=str(j))
        for i in [4, 3, 2, 1]
        for j in range(10 if i == 1 else 4)
    ]
    assert {r["label"] for r in review(prior, {}, now)} == {
        "Higher purchase frequency",
        "Category spending spike",
    }
    income = [
        entry(0, 300, "income", date=now - timedelta(days=i)) for i in range(1, 11)
    ]
    assert (
        review(income + [entry(0, 80, "income", date=now)], {}, now)[0]["label"]
        == "Smaller income"
    )


@pytest.mark.anyio
async def test_owner_forecast(isolated_db):
    async with (
        test_phase4.http(isolated_db, "forecast_a") as a,
        test_phase4.http(isolated_db, "forecast_b") as b,
    ):
        for c in [a, b]:
            (await c.post("me/sync")).raise_for_status()
        assert (await a.get("forecast?horizon=2")).status_code == 422
        account = str(uuid4())
        (
            await a.put(
                f"accounts/{account}?revision=0",
                json={
                    "kind": "bank",
                    "name": "Synthetic",
                    "opening": "10",
                    "as_of": "2020-01-01",
                },
            )
        ).raise_for_status()
        today = date.fromisoformat(
            (await a.get("forecast")).raise_for_status().json()["today"]
        )
        for i in range(-3, 0):
            for kind, value in [("expense", "25.05"), ("income", "70.15")]:
                (
                    await a.put(
                        f"transactions/{uuid4()}?revision=0",
                        json={
                            "kind": kind,
                            "date": month(today, i).isoformat(),
                            "account": account,
                            "amount": value,
                        },
                    )
                ).raise_for_status()

        def records():
            with isolated_db.connect() as c:
                return [
                    c.execute(t.select().order_by(*t.primary_key.columns)).all()
                    for t in metadata.sorted_tables
                ]

        before = records()
        start = perf_counter()
        r = (await a.get("forecast?horizon=6")).raise_for_status().json()
        print("forecast seconds", perf_counter() - start)
        assert len(r["months"]) == 6 and r["months"][0]["closing"] == "190.40"
        assert (await b.get("forecast")).raise_for_status().json()["months"][0][
            "income"
        ] is None
        assert records() == before
