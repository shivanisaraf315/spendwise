from datetime import date
from decimal import Decimal as D
from time import perf_counter
from types import SimpleNamespace
from uuid import uuid4

import pytest
import test_phase4
from app.infrastructure.database import metadata
from app.planning.service import shift
from app.purchases.repository import baseline
from app.purchases.schemas import Purchase
from app.purchases.service import evaluate

isolated_db = test_phase4.isolated
day = date(2026, 1, 31)
base = {
    "name": "Laptop",
    "category": "Study",
    "priority": "planned",
    "method": "cash",
    "planned": str(day),
    "price": "70000",
}


def sample():
    return {
        "today": day,
        "values": {
            "liquid": D(60000),
            "income": D(50000),
            "essential": D(25000),
            "discretionary": D(15000),
            "debt": D(0),
            "reserve": D(40000),
            "months": 0,
        },
        "sources": {},
        "warnings": [],
        "accounts": [],
        "dated": [],
        "tracked": D(0),
        "designated": D(40000),
        "allocated": D(0),
        "goals": [],
        "cards": D(0),
        "fixed": True,
    }


def run(data=None, **changes):
    p = Purchase(**(base | changes))
    return evaluate(p, data or sample())


def test_reference():
    r = run()
    option = r["options"][0]
    assert option["verdict"] == "Better to wait"
    assert option["gap"] == 50000 and r["context"]["cash_limit"] == 20000
    assert option["wait"] == 5 and option["earliest"] == date(2026, 6, 30)
    assert run(planned="2026-04-30")["options"][0]["post"] == 20000
    actual = run(planned="2026-06-30")["options"][0]
    assert actual["post"] == 40000 and actual["gap"] == 0
    assert run(price="10000")["options"][0]["verdict"] == "Affordable"


def test_income():
    s = sample()
    s["values"]["income"] = None
    assert run(s)["verdict"] == "Insufficient financial information"
    opt = run(s, overrides={"income": "0"})["options"][0]
    assert (
        opt["verdict"] == "Currently unaffordable"
        and opt["dti"] is None
        and not opt["earliest"]
    )
    s["values"].update(income=D(39999), liquid=D(200000))
    assert run(s)["options"][0]["verdict"] == "Affordable with caution"


def test_emi():
    options = run(
        price="12000",
        term=12,
        rate="0",
        method="split",
        down="2000",
        fee="350",
        charges="50",
    )["options"]
    cash, emi, split = options
    assert cash["cost"] == 12050 and emi["emi"] == 1000 and emi["surplus"] == 9000
    assert (
        split["cost"] == 12400 and split["upfront"] == 2400 and split["interest"] == 0
    )
    assert split["schedule"][-1]["balance"] == 0
    assert sum(r["principal"] for r in split["schedule"]) == 10000
    assert emi["verdict"] == "Affordable"
    costly = run(price="100000", term=12, rate="12", method="emi", fee="500")[
        "options"
    ][1]
    assert (
        costly["emi"] == D("8884.88")
        and costly["interest"] == D("6618.53")
        and costly["cost"] == D("107118.53")
    )
    assert (
        run(price="900000", method="emi", term=6, rate="12")["options"][1]["verdict"]
        == "Currently unaffordable"
    )


def test_protection():
    s = sample()
    key = uuid4()
    s.update(
        allocated=D(10000),
        cards=D(5000),
        goals=[
            {
                "name": "Study",
                "id": key,
                "gap": D(0),
                "monthly": D(0),
                "allocated": D(10000),
            }
        ],
    )
    assert run(s, price="15000")["options"][0]["gap"] == 10000
    linked = run(s, price="15000", goal=key)
    assert linked["options"][0]["gap"] == 0 and linked["context"]["cash_limit"] == 15000
    assert run(s, price="1000", goal=key)["context"]["cash_limit"] == 15000
    s["values"]["months"] = 3
    emi = run(s, price="12000", method="emi", term=12, rate="0")["options"][1]
    assert emi["extra"] == 3000 and emi["minimum"] == 2000
    with pytest.raises(LookupError):
        run(s, goal=uuid4())


def test_dated_obligations():
    s = sample()
    s.update(tracked=D(5000), dated=[(date(2026, 2, 2), D(5000))])
    s["values"]["debt"] = D(5000)
    o = run(s, price="18000")["options"][0]
    assert o["gap"] == 3000 and o["surplus"] == 5000
    assert o["path"][-1]["balance"] == 60000 - 18000 + 24 * 10000 - 5000
    with pytest.raises(ValueError):
        run(s, overrides={"debt": "0"})


@pytest.mark.parametrize(
    "changes",
    [
        {"price": "0"},
        {"price": "0.011"},
        {"rate": "-1", "term": 12},
        {"term": 0, "rate": "0"},
        {"method": "emi"},
        {"method": "split", "down": "70000", "term": 6, "rate": "0"},
        {"planned": "2025-01-01"},
        {"planned": "2030-12-31"},
        {"method": "cash", "fee": "200"},
    ],
)
def test_invalid(changes):
    with pytest.raises(ValueError):
        run(**changes)


@pytest.mark.anyio
async def test_isolation(isolated_db):
    def records():
        with isolated_db.connect() as conn:
            return {
                t.name: conn.execute(t.select().order_by(*t.primary_key.columns)).all()
                for t in metadata.sorted_tables
                if t.name != "sw_purchase_scenarios"
            }

    async with (
        test_phase4.http(isolated_db, "buyer") as a,
        test_phase4.http(isolated_db, "other") as b,
    ):
        for c in [a, b]:
            (await c.post("me/sync")).raise_for_status()
        bank, card, goal, loan = map(str, [uuid4() for _ in range(4)])
        for key, kind, opening in [(bank, "bank", "60000"), (card, "credit", "1000")]:
            (
                await a.put(
                    f"accounts/{key}?revision=0",
                    json={
                        "name": kind,
                        "kind": kind,
                        "opening": opening,
                        "as_of": "2025-01-01",
                    },
                )
            ).raise_for_status()
        (
            await a.put(
                f"planning/goals/{goal}?revision=0",
                json={
                    "name": "Laptop",
                    "target": "20000",
                    "deadline": "2028-01-01",
                    "priority": "high",
                    "monthly": "1000",
                },
            )
        ).raise_for_status()
        (
            await a.put(
                f"planning/goals/{goal}/allocations/{uuid4()}?revision=1",
                json={"amount": "5000", "action": "contribute"},
            )
        ).raise_for_status()
        (
            await a.put(
                "planning/reserve?revision=0",
                json={"months": 3, "designated": "10000", "essential": "5000"},
            )
        ).raise_for_status()
        current = (await a.get("purchases")).raise_for_status().json()["today"]
        (
            await a.put(
                f"planning/loans/{loan}?revision=0",
                json={
                    "name": "Loan",
                    "opening": "12000",
                    "principal": "12000",
                    "rate": "0",
                    "tenure": 12,
                    "remaining": 12,
                    "start": current,
                },
            )
        ).raise_for_status()
        before = records()
        body = base | {"planned": current, "goal": goal, "account": bank}
        assert (await a.post("purchases/evaluate", json=body)).json()[
            "verdict"
        ] == "Insufficient financial information"
        body.update(
            price="20000", overrides={"income": "30000", "discretionary": "1000"}
        )
        start = perf_counter()
        res = (await a.post("purchases/evaluate", json=body)).raise_for_status().json()
        print(f"BENCH purchase {(perf_counter() - start):.3f}s")
        assert res["context"]["disposable"] == "23000.00"
        assert res["options"][0]["post"] == "38000.00"
        assert (await b.post("purchases/evaluate", json=body)).status_code == 404
        assert (await a.get("purchases")).json()["saved"] == []
        path = f"purchases/saved/{uuid4()}"
        (await a.put(path, json=body)).raise_for_status()
        assert (await a.put(path, json=body)).status_code == 409
        assert (await b.get("purchases")).json()["saved"] == []
        assert (await b.delete(path)).status_code == 404
        saved = (await a.get("purchases")).json()["saved"][0]
        assert saved["inputs"]["goal"] == goal
        assert (await a.post("purchases/evaluate", json=saved["inputs"])).json() == res
        (await a.delete(path)).raise_for_status()
        assert (await a.get("purchases")).json()["saved"] == []
        assert records() == before


def test_closed_month_baseline_and_fallback():
    cats = {
        k: SimpleNamespace(classification=k) for k in ["essential", "discretionary"]
    }
    profile = {"income": None, "essential": D(400), "discretionary": None}
    rows = []

    def entry(month, kind, amount, category=None, interest=None):
        rows.append(
            SimpleNamespace(
                date=date(2025, month, 1),
                kind=kind,
                amount=D(amount),
                category=category,
                interest=interest,
            )
        )

    for month in [10, 11, 12]:
        entry(month, "income", 1000 if month != 11 else 50000)
        entry(month, "expense", 100, "essential")
        entry(month, "refund", 10, "essential")
        entry(month, "expense", 50, "discretionary")
        entry(month, "expense", 500, "essential", D(1))
        entry(month, "transfer", 2000)
    rows.append(SimpleNamespace(date=day))
    values, sources, warnings, start = baseline(rows, cats, day, profile)
    assert start == date(2025, 10, 1)
    assert values == {"income": 1000, "essential": 90, "discretionary": 50}
    assert warnings and sources["income"] == "Three-month ledger median"
    entry(11, "expense", 1)
    values, sources, _, _ = baseline(rows, cats, day, profile)
    assert values["essential"] == 400 and values["discretionary"] is None
    assert sources["essential"] == "Profile estimate"


def test_custom_alerts_and_goal_pressure():
    s = sample()
    s["goals"] = [
        {
            "id": uuid4(),
            "gap": D(50000),
            "monthly": D(9500),
            "allocated": D(0),
            "status": "On track",
            "name": "Tuition",
        }
    ]
    option = run(s, price="12000", method="emi", term=12, rate="0", dti_limit="2")[
        "options"
    ][1]
    assert option["delays"] == ["Tuition"]
    assert option["after_goals"] == -500
    assert option["dti"] == 2
    assert option["verdict"] == "Affordable with caution"
    assert any("share of income" in risk for risk in option["risks"])


def test_manual_car_projection():
    s = sample()
    start = date(2026, 12, 31)
    s["actual"] = {"income": D(50000), "expenses": D(17500), "surplus": D(32500)}
    s.update(
        today=start,
        tracked=D(5000),
        dated=[(shift(start, i), D(5000)) for i in range(1, 37)],
        releases=[(shift(start, 36), D(5000))],
        goals=[
            {
                "id": uuid4(),
                "gap": D(564000),
                "monthly": D(15000),
                "allocated": D(0),
                "status": "On track",
                "name": "Study",
            }
        ],
    )
    s["values"].update(
        liquid=D(975500),
        essential=D(15000),
        discretionary=D(4000),
        debt=D(5000),
        reserve=D(400000),
        months=6,
    )
    inputs = {
        "planned": str(start),
        "price": "1000000",
        "method": "split",
        "rate": "10",
        "term": 36,
        "fee": "5000",
        "down": "100000",
    }
    r = run(s, **inputs)
    o = r["options"][2]
    assert o["emi"] == D("29040.47")
    assert o["gap"] == D("335159.27")
    assert r["context"]["capacity"] == 11000
    assert r["context"]["bridge"] == {
        "income": 0,
        "expenses": -1500,
        "difference": -6500,
    }
    assert r["context"]["disposable"] == 26000
    assert o["wait"] == 13 and o["earliest"] == date(2028, 1, 31)
    rows = r["context"]["projection"]
    assert rows[3]["allocations"] == 15000 and rows[4]["net"] == 11000
    assert rows[12]["gap"] == D("24795.04") and rows[13]["gap"] == 0
    assert o["sustainable"] is None
    inputs["planned"] = str(o["later"])
    later = run(s, **inputs)["options"][2]
    assert later["minimum"] == D("4245.43")
    assert later["gap"] == 0 and later["deficit"] == D("3040.47")
    assert later["dti"] == D("68.08") and later["verdict"] == "Affordable with caution"
    assert later["drawdown"] == D("3040.47") * 23 and later["runway"] == 144
    assert later["sustainability"] == "Temporary deficit"
    inputs["horizon"] = 40
    assert run(s, **inputs)["context"]["projection"][38]["allocations"] == 9000
    future = run(s, **inputs)["options"][2]
    assert future["sustainable"] == shift(start, 38)
    inputs["planned"] = str(future["sustainable"])
    after = run(s, **inputs)["options"][2]
    assert after["debt"] == 0 and after["surplus"] == D("1959.53")
    assert after["gap"] == 0 and after["drawdown"] == 0


def test_linked_split_and_rankings():
    s = sample()
    key = uuid4()
    s.update(
        allocated=D(33000),
        goals=[
            {
                "id": k,
                "allocated": D(a),
                "gap": D(5000),
                "monthly": D(1000),
                "name": "Goal",
                "status": "On track",
            }
            for k, a in [(key, 23000), (uuid4(), 10000)]
        ],
    )
    s["values"].update(liquid=D(255600), reserve=D(60000), essential=D(20000))
    s["designated"] = D(60000)
    r = run(
        s,
        price="100000",
        method="split",
        down="20000",
        term=12,
        rate="0",
        fee="500",
        goal=key,
    )
    c = r["context"]
    assert c["coverage"] == 3 and c["potential"] == D("11.13")
    cash, emi, split = r["options"]
    assert split["linked_upfront"] == 20500 and split["linked_future"] == 2500
    assert split["linked_left"] == 0 and split["funding"] == 77500
    assert split["released_goal"] == 1000
    assert split["unprotected"] == 255600 - 20500 - 2500 - 10000 - 60000
    assert "Lowest total cost" in cash["highlights"]
    assert "Most liquidity" in emi["highlights"]
    assert "Lowest monthly payment" in cash["highlights"]
    tied = run(s, price="100000", method="emi", term=12, rate="0")
    assert all("Lowest total cost · tied" in o["highlights"] for o in tied["options"])


def test_persistent_and_insufficient():
    s = sample()
    s["values"].update(income=D(39000), liquid=D(200000))
    o = run(s)["options"][0]
    assert o["sustainability"] == "Persistent deficit" and o["drawdown"] == 24000
    assert o["immediate"] and not o["sustainable"]
    s["values"]["liquid"] = D(111000)
    o = run(s)["options"][0]
    assert o["immediate"] and o["gap"] == 23000 and o["runway"] == 1
    assert o["verdict"] == "Currently unaffordable"


def test_selected_account_and_dynamic_reserve():
    s = sample()
    key = uuid4()
    s.update(
        accounts=[{"id": key, "balance": D(9000)}],
        fixed=False,
        tracked=D(5000),
        releases=[(shift(day, 1), D(5000))],
        dated=[(shift(day, 1), D(5000))],
    )
    s["values"].update(months=2, reserve=None, debt=D(5000))
    r = run(s, price="10000", account=key)
    assert r["context"]["projection"][1]["reserve"] == 50000
    assert r["options"][0]["earliest"] is None
