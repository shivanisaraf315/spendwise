import asyncio
from datetime import date
from decimal import Decimal as D
from time import perf_counter
from types import SimpleNamespace
from uuid import uuid4

import pytest
import test_phase4
from app.budgets.repository import suggestions
from app.budgets.schemas import Preferences
from app.budgets.service import inr, next_due, occurrence, report, risks, status
from app.planning.service import shift

isolated_db = test_phase4.isolated
month = date(2026, 1, 1)


def tx(category, value, kind="expense", day=1, principal="0"):
    return SimpleNamespace(
        id=uuid4(),
        category=category,
        amount=D(value),
        kind=kind,
        date=month.replace(day=day),
        principal=D(principal),
    )


def calc(entries, today=date(2026, 1, 31), linked=None):
    return report(
        month,
        today,
        D(30000),
        dict(enumerate(map(D, [15000, 6000, 4000, 5000]))),
        dict(enumerate(["Rent", "Groceries", "Shopping", "Other"])),
        entries,
        Preferences(),
        linked or set(),
        D(50),
    )


def test_independent_reference():
    rows = [tx(i, v) for i, v in enumerate([15000, 5000, 4500, 1500])]
    r = calc(rows)
    assert (r["spent"], r["remaining"], r["percent"], r["allowance"]) == (
        26000,
        4000,
        D("86.67"),
        4000,
    )
    by = {x["name"]: x for x in r["rows"]}
    assert by["Rent"]["percent"] == 100 and by["Rent"]["status"] == "Budget reached"
    assert by["Groceries"]["percent"] == D("83.33")
    assert (by["Shopping"]["percent"], by["Shopping"]["over"]) == (D("112.50"), 500)
    r = calc(rows + [tx(2, 1000, "refund")])
    s = next(x for x in r["rows"] if x["id"] == 2)
    assert (r["spent"], r["remaining"], s["spent"], s["percent"], s["over"]) == (
        25000,
        5000,
        3500,
        D("87.50"),
        0,
    )


def test_rules_and_pace():
    assert calc([])["projection"] is None
    assert calc([], shift(month, -1))["allowance"] == D("967.74")
    assert calc([], shift(month, 1))["allowance"] is None
    r = calc(
        [
            tx(1, 10, "refund"),
            tx(0, 10, "income"),
            tx(0, 50, "transfer"),
            tx(None, 120, principal=100),
        ]
    )
    assert r["unbudgeted"] == 20 and r["spent"] == 10
    entries = [tx(1, 10, day=i) for i in range(1, 4)] + [tx(1, 500)]
    assert calc(entries, month.replace(day=10))["projection"] is None
    assert calc(entries, month.replace(day=10), {entries[-1].id})["projection"] == 643
    assert status(D(5000), D(6000), Preferences())["percent"] == 120


@pytest.mark.parametrize(
    "freq,n,expected",
    [
        ("monthly", 1, "2024-02-29"),
        ("monthly", 2, "2024-03-31"),
        ("quarterly", 1, "2024-04-30"),
        ("weekly", 1, "2024-02-07"),
    ],
)
def test_dates(freq, n, expected):
    assert occurrence(date(2024, 1, 31), freq, n).isoformat() == expected
    assert occurrence(date(2024, 2, 29), "yearly", 4) == date(2028, 2, 29)


def test_alert_preferences_and_planning():
    plan = {
        "today": month,
        "reserve": {"gap": D(1)},
        "loans": [
            {"id": "loan", "name": "Loan", "due": shift(month, -1), "archived": False}
        ],
        "goals": [
            {
                "id": "goal",
                "name": "Goal",
                "status": "Behind schedule",
                "archived": False,
            }
        ],
    }
    r = calc([tx(1, 6000)])
    assert len(risks(r, Preferences(), plan, [])) == 4
    assert (
        risks(r, Preferences(budget=False, payments=False, planning=False), plan, [])
        == {}
    )
    assert status(D(100), D(65), Preferences(early=60))["status"] == "Approaching limit"
    assert inr(D("12345678.99")) == "1,23,45,678.99"


def test_suggestion_acceptance_and_end():
    rows = [tx(1, 10, day=n) for n in (1, 8, 15)]
    for row in rows:
        row.account = "bank"
        row.description = "Synthetic"
        row.interest = None
    (candidate,) = suggestions([], rows, [], set())
    assert candidate["anchor"] == date(2026, 1, 22)
    assert not list(
        suggestions([SimpleNamespace(event=f"ignore:{rows[-1].id}")], rows, [], set())
    )
    assert not list(suggestions([], rows, [SimpleNamespace(**candidate)], set()))
    bill = SimpleNamespace(**candidate, until=date(2026, 1, 24))
    assert next_due(bill, {candidate["anchor"]}) is None


def test_posting_month():
    prior = tx(2, 70)
    prior.date = shift(month, -1)
    r = calc([prior, tx(2, 40, "refund")])
    assert r["previous"] == 70 and r["spent"] == -40 and r["remaining"] == 30040


@pytest.mark.anyio
async def test_budget_workflow(isolated_db):
    async with (
        test_phase4.http(isolated_db, "budget_a") as a,
        test_phase4.http(isolated_db, "budget_b") as b,
    ):
        for c in [a, b]:
            (await c.post("me/sync")).raise_for_status()

        async def load():
            start = perf_counter()
            data = (await a.get("budgets")).raise_for_status().json()
            print("budget ms", round((perf_counter() - start) * 1000))
            return data

        d = await load()
        day = d["today"]
        cat = d["categories"][0]["id"]
        bank = str(uuid4())
        (
            await a.put(
                f"accounts/{bank}?revision=0",
                json={
                    "kind": "credit",
                    "name": "Synthetic",
                    "as_of": "2020-01-01",
                    "opening": "0",
                },
            )
        ).raise_for_status()
        key = "budgets/months/" + str(uuid4())
        body = {
            "month": d["report"]["month"],
            "amount": "100",
            "limits": [{"category": cat, "amount": "100"}],
        }
        assert (await b.put(key + "?revision=0", json=body)).status_code == 422
        (await a.put(key + "?revision=0", json=body)).raise_for_status()
        assert (
            await a.put("budgets/months/" + str(uuid4()) + "?revision=0", json=body)
        ).status_code == 409
        entry = str(uuid4())
        path = "transactions/" + entry
        data = {
            "kind": "expense",
            "amount": "85",
            "date": day,
            "category": cat,
            "account": bank,
        }
        (await a.put(path + "?revision=0", json=data)).raise_for_status()
        x, y = await asyncio.gather(load(), load())
        assert len(x["alerts"]) == 2 and {i["id"] for i in x["alerts"]} == {
            i["id"] for i in y["alerts"]
        }
        note = x["alerts"][0]["id"]
        assert (
            await b.post("budgets/notifications/read?key=" + note)
        ).status_code == 404
        (await a.post("budgets/notifications/read?key=" + note)).raise_for_status()
        assert any(n["seen"] for n in (await load())["alerts"])
        (await a.post("budgets/notifications/dismiss?key=" + note)).raise_for_status()
        assert len((await load())["alerts"]) == 1
        for rev, value in enumerate(["91", "100", "110"], 1):
            (
                await a.put(path + f"?revision={rev}", json=data | {"amount": value})
            ).raise_for_status()
            assert len((await load())["alerts"]) == 2
        refund = "transactions/" + str(uuid4())
        (
            await a.put(
                refund + "?revision=0",
                json=data | {"kind": "refund", "original": entry, "amount": "40"},
            )
        ).raise_for_status()
        assert not (await load())["alerts"]
        (await a.delete(refund + "?revision=1")).raise_for_status()
        assert len((await load())["alerts"]) == 2
        bill = "budgets/bills/" + str(uuid4())
        plan = {
            "name": "Bill",
            "account": bank,
            "category": cat,
            "amount": "110",
            "frequency": "monthly",
            "start": day,
            "anchor": day,
        }
        assert (await b.put(bill + "?revision=0", json=plan)).status_code == 422
        (await a.put(bill + "?revision=0", json=plan)).raise_for_status()
        pay = {"due": day, "action": "link", "entry": entry}
        (await a.post(bill + "?revision=1", json=pay)).raise_for_status()
        assert (await a.post(bill + "?revision=1", json=pay)).status_code == 409
        assert D((await load())["report"]["spent"]) == 110
        (await a.delete(path + "?revision=4")).raise_for_status()
        assert D((await load())["report"]["spent"]) == 0
        record = {"due": day, "action": "record"}
        assert (await a.post(bill + "?revision=2", json=record)).status_code == 422
        (
            await a.post(bill + "?revision=2", json=record | {"confirmed": True})
        ).raise_for_status()
        due = (await load())["bills"][0]["due"]
        (
            await a.put(bill + "?revision=3", json=plan | {"paused": True})
        ).raise_for_status()
        skip = {"due": due, "action": "skip"}
        assert (await a.post(bill + "?revision=4", json=skip)).status_code == 409
        (await a.put(bill + "?revision=4", json=plan)).raise_for_status()
        (await a.post(bill + "?revision=5", json=skip)).raise_for_status()
        (
            await a.put(key + "?revision=1", json=body | {"amount": "200"})
        ).raise_for_status()
        (await a.delete(key + "?revision=2")).raise_for_status()
        assert not (await load())["report"]["amount"]
        assert (
            await a.put("budgets/preferences", json={"early": 90, "near": 85})
        ).status_code == 422
        (
            await a.put(
                "budgets/preferences", json={"budget": False, "payments": False}
            )
        ).raise_for_status()
        assert not (await load())["alerts"]
        for offset in [-1, 1]:
            target = shift(date.fromisoformat(body["month"]), offset).isoformat()
            newkey = "budgets/months/" + str(uuid4())
            (
                await a.put(newkey + "?revision=0", json=body | {"month": target})
            ).raise_for_status()
            snapshot = (
                (await a.get("budgets?month=" + target)).raise_for_status().json()
            )
            assert snapshot["report"]["month"] == target
            assert D(snapshot["report"]["spent"]) == 0
            assert snapshot["report"]["projection"] is None
            assert (snapshot["report"]["allowance"] is None) == (offset < 0)
            assert (
                not (await b.get("budgets?month=" + target))
                .raise_for_status()
                .json()["report"]["amount"]
            )
        (await a.delete(bill + "?revision=6")).raise_for_status()
        assert not (await load())["bills"]
