import asyncio
from datetime import date
from decimal import Decimal as D
from types import SimpleNamespace
from uuid import uuid4

import pytest
import test_phase4
from app.planning.schemas import Goal, Loan, Reserve
from app.planning.service import emi, goal_summary, loan_summary, reserve_summary

isolated_db = test_phase4.isolated
http = test_phase4.http

BASE = {
    "name": "Synthetic study",
    "principal": "12000",
    "opening": "12000",
    "tenure": 12,
    "remaining": 12,
    "start": "2025-01-31",
    "rate": "12",
}


@pytest.mark.parametrize(
    ("principal", "rate", "months", "expected"),
    [
        ("12000", "0", 12, "1000"),
        ("100000", "12", 12, "8884.88"),
        ("10000", "120", 1, "11000"),
        ("100", "0", 3, "33.33"),
    ],
)
def test_emi(principal, rate, months, expected):
    assert emi(D(principal), D(rate), months) == D(expected)
    result = loan_summary(
        Loan(
            **dict(
                BASE,
                principal=principal,
                opening=principal,
                tenure=months,
                remaining=months,
                rate=rate,
            )
        ),
        [],
    )
    rows = result["schedule"]
    assert rows[-1]["balance"] == 0
    assert sum(r["principal"] for r in rows) == D(principal)
    assert result["total"] == sum(r["amount"] for r in rows)


@pytest.mark.parametrize(
    "edit",
    [
        {"rate": "-1"},
        {"remaining": 0},
        {"principal": "1"},
        {"rate": None},
        {"opening": "1.333"},
    ],
)
def test_invalid(edit):
    with pytest.raises(ValueError):
        Loan(**(BASE | edit))


def test_partial():
    loan = Loan(**BASE)
    first = loan_summary(loan, [])
    assert first["schedule"][1]["date"] == date(2025, 2, 28)
    partial = loan_summary(
        loan, [SimpleNamespace(prepay=False, principal=D(0), interest=D(20))]
    )
    assert partial["due_interest"] == 100 and partial["total"] == first["total"]
    assert partial["due_amount"] == first["emi"] - 20
    early = loan_summary(
        loan, [SimpleNamespace(prepay=True, principal=D(6000), interest=D(0))]
    )
    assert early["interest"] < first["interest"] and early["count"] < 12
    assert not loan_summary(Loan(**(BASE | {"rate": None, "payment": "500"})), [])[
        "schedule"
    ]


def test_reserve():
    settings = Reserve(months=4, designated="6000", monthly="500")
    state = reserve_summary(settings, D(8000), D(1500), D(500))
    assert state["coverage"] == 3 and state["eta"] == 4 and state["gap"] == 2000
    for cost in [None, D(0)]:
        assert reserve_summary(settings, D(6000), cost, D(0))["coverage"] is None
    assert reserve_summary(settings, D(3000), D(2000), D(0))["funded"] == 3000


def test_goals():
    day = date(2026, 3, 3)
    g = Goal(
        name="Test", target="100", deadline="2026-06-03", priority="high", monthly="34"
    )
    assert goal_summary(g, D(0), day)["required"] == D("33.34")
    assert goal_summary(g, D(0), day)["status"] == "On track"
    assert goal_summary(g, D(100), day)["status"] == "Completed"
    g.monthly = D(0)
    assert goal_summary(g, D(0), date(2026, 7, 1))["eta"] is None
    assert goal_summary(g, D(0), date(2026, 7, 1))["status"] == "Behind schedule"


@pytest.mark.anyio
async def test_planning_flow(isolated_db):
    async with http(isolated_db, "a") as a, http(isolated_db, "b") as b:
        for c in [a, b]:
            (await c.post("me/sync")).raise_for_status()
        bank = str(uuid4())
        (
            await a.put(
                f"accounts/{bank}?revision=0",
                json={
                    "name": "Bank",
                    "kind": "bank",
                    "opening": "1000",
                    "as_of": "2024-12-31",
                },
            )
        ).raise_for_status()
        goals = [f"planning/goals/{uuid4()}" for _ in range(2)]
        for g in goals:
            (
                await a.put(
                    g + "?revision=0",
                    json={
                        "name": "Fund",
                        "target": "600",
                        "deadline": "2027-03-01",
                        "priority": "high",
                    },
                )
            ).raise_for_status()
        add = {"amount": "600", "action": "contribute"}
        urls = [g + f"/allocations/{uuid4()}?revision=1" for g in goals]
        assert (await b.put(urls[0], json=add)).status_code == 404
        results = await asyncio.gather(*(a.put(url, json=add) for url in urls))
        assert sorted(r.status_code for r in results) == [200, 409]
        idx = next(i for i, r in enumerate(results) if r.status_code == 200)
        assert (await a.put(urls[idx], json=add)).status_code == 409
        assert (
            await a.put(
                "planning/reserve?revision=0", json={"months": 3, "designated": "500"}
            )
        ).status_code == 409
        (
            await a.put(
                goals[idx] + f"/allocations/{uuid4()}?revision=2",
                json={"action": "withdraw", "amount": "100"},
            )
        ).raise_for_status()
        (
            await a.put(
                "planning/reserve?revision=0",
                json={
                    "months": 3,
                    "designated": "500",
                    "essential": "100",
                    "debt": "0",
                },
            )
        ).raise_for_status()
        before = (await a.get("planning")).raise_for_status().json()
        assert before["available"] == "0.00" and before["reserve"]["coverage"] == "5.00"
        loan = f"planning/loans/{uuid4()}"
        (await a.put(loan + "?revision=0", json=BASE)).raise_for_status()
        tx = str(uuid4())
        debit = {"amount": "200", "account": bank, "date": "2025-01-31"}
        (
            await a.put(
                f"transactions/{tx}?revision=0", json=dict(debit, kind="expense")
            )
        ).raise_for_status()
        action = loan + f"/payments/{uuid4()}?revision=1"
        assert (await b.put(action, json=debit)).status_code == 404
        assert (await a.put(action, json=debit)).status_code == 409
        (await a.put(action, json=dict(debit, entry=tx))).raise_for_status()
        assert (await a.delete(f"transactions/{tx}?revision=1")).status_code == 409
        ledger = (await a.get("ledger")).raise_for_status().json()
        assert ledger["count"] == 1 and ledger["summary"]["expenses"] == "120.00"
        assert ledger["summary"]["cash_flow"] == "-200.00"
        report = (await a.get("analytics?period=all")).raise_for_status().json()
        assert (
            report["daily"]["2025-01-31"] == report["summary"]["expenses"] == "120.00"
        )
        assert report["spending"][0]["amount"] == "120.00"
        (
            await a.put(
                loan + f"/payments/{uuid4()}?revision=2", json=dict(debit, amount="50")
            )
        ).raise_for_status()
        filtered = (
            (
                await a.get(
                    "ledger",
                    params={"account": bank, "kind": "spending", "q": "Loan payment"},
                )
            )
            .raise_for_status()
            .json()
        )
        assert filtered["count"] == 1
        assert filtered["summary"]["expenses"] == "0.00"
        assert filtered["summary"]["cash_flow"] == "-50.00"
        state = (await a.get("planning")).raise_for_status().json()
        assert (
            state["loans"][0]["outstanding"] == "11870.00"
            and state["available"] == "-250.00"
        )
        assert not (await b.get("planning")).json()["loans"]
        (await a.delete(goals[idx] + "?revision=3")).raise_for_status()
        released = (await a.get("planning")).raise_for_status().json()
        assert released["available"] == "250.00"
        assert (await a.get("planning/summary")).json()["allocated"] == "0.00"
        assert (
            await a.put(goals[idx] + f"/allocations/{uuid4()}?revision=4", json=add)
        ).status_code == 409
        assert (await a.get("planning/summary")).json()["outstanding"] == "11870.00"
        assert (await b.get("planning/summary")).json()["outstanding"] == "0.00"
