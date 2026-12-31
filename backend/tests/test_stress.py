from copy import deepcopy
from datetime import date
from decimal import Decimal as D
from time import perf_counter
from uuid import uuid4

import pytest
import test_phase4
from app.infrastructure.database import metadata
from app.stress.schemas import Scenario
from app.stress.service import evaluate
from test_purchases import sample

isolated_db = test_phase4.isolated
job = {
    "name": "Salary",
    "kind": "job",
    "percent": "100",
    "start": "2026-01-31",
    "months": 6,
}


def state():
    s = sample()
    s["values"].update(
        liquid=D(120000),
        income=D(50000),
        essential=D(15000),
        discretionary=D(5000),
        debt=D(5000),
        reserve=D(60000),
    )
    s["designated"] = D(60000)
    return s


def run(events=None, s=None, **kw):
    return evaluate(Scenario(name="Stress", events=events or [job], **kw), s or state())


def test_reference():
    s = state()
    before = deepcopy(s)
    r = run(s=s, adjustment={"cut": 100})
    assert s == before
    a, b = r["stress"], r["adjusted"]
    assert a["accessible"] == 120000 and a["unallocated"] == 60000
    assert a["runway"] == D("4.8") and a["free_runway"] == D("2.4")
    assert a["peak"] == 30000 and a["used"] == 60000
    assert a["rows"][4]["unpaid"] == 5000 and a["first_gap"] == a["rows"][4]["date"]
    assert a["depleted"] == a["first_gap"] and a["debt_gap"] == a["rows"][5]["date"]
    assert sum(x["obligations"] for x in a["rows"][:6]) == 150000
    assert all(x["income"] == 0 and x["burn"] == 25000 for x in a["rows"][:6])
    assert a["milestones"]["positive"] == a["rows"][6]["date"]
    assert a["milestones"]["paid"] == a["rows"][7]["date"]
    assert a["milestones"]["full"] == a["rows"][11]["date"]
    assert (
        b["peak"] == 0
        and b["rows"][5]["closing"] == 0
        and b["depleted"] == b["rows"][5]["date"]
    )
    assert b["first_gap"] is None and r["changes"]["peak"] == 30000
    assert run(horizon=6, adjustment={"cut": 100})["adjusted"]["runway"] == 6


def test_combined_and_dates():
    medical = {
        "kind": "medical",
        "name": "Care",
        "start": "2026-01-31",
        "months": 2,
        "once": "130000",
        "recurring": "1000",
        "refund": "80000",
        "received": "2026-03-31",
    }
    r = run([medical, job], alternative=[medical | {"received": "2026-01-31"}, job])
    a = r["stress"]
    assert a["rows"][0]["peak"] == 36000 and a["runway"] == 0
    assert a["rows"][2]["refund"] == 80000
    assert a["shock_cost"] == 52000 and a["first_gap"] == date(2026, 1, 31)
    assert a["rows"][1]["begin"] == date(2026, 2, 28)
    assert r["adjusted"]["peak"] < a["peak"] or r["adjusted"]["runway"] > 0
    assert all(x["closing"] >= 0 for x in a["rows"])


def test_overlap_and_permanent():
    rent = {
        "name": "Home",
        "kind": "rent",
        "start": "2026-02-28",
        "months": None,
        "current": "10000",
        "percent": "25",
    }
    pay = {
        "name": "Pay",
        "kind": "salary",
        "start": "2026-01-31",
        "months": 2,
        "fixed": "12000",
    }
    a = run([rent, pay])["stress"]
    assert a["rows"][1]["recurring"] == 10500 and a["rows"][2]["recurring"] == 22500
    assert a["ongoing"] and a["milestones"]["full"] is None
    a = run(
        [
            job
            | {
                "percent": "50",
                "source": "30000",
                "replacement": "3000",
                "resumed": "48000",
                "severance": "500",
            }
        ]
    )["stress"]
    assert a["rows"][0]["income"] == 38000 and a["rows"][0]["bonus"] == 500
    assert a["rows"][6]["income"] == 48000 and a["milestones"]["income"] is None


def test_emi_and_family():
    emi = {
        "name": "New",
        "kind": "emi",
        "start": "2026-01-31",
        "months": 12,
        "principal": "100000",
        "rate": "12",
    }
    family = {
        "name": "Help",
        "kind": "family",
        "start": "2026-02-28",
        "months": 1,
        "once": "5000",
        "recurring": "500",
    }
    s = state()
    s.update(tracked=D(5000), dated=[(date(2026, 2, 1), D(5000))], cards=D(1200))
    rows = run([emi, family], s)["stress"]["rows"]
    assert rows[0]["existing"] == 5000 and rows[1]["existing"] == 0
    assert rows[0]["cards"] == 1200 and not rows[1]["cards"]
    assert rows[0]["additional"] == D("8884.88") and rows[0]["interest"] == 1000
    assert sum(r["additional"] for r in rows) == D("106618.53")
    assert rows[1]["once"] == 5000 and rows[1]["extra"] == 500


def test_protected_goals():
    s = state()
    key = uuid4()
    s.update(
        allocated=D(30000),
        goals=[
            {
                "id": key,
                "monthly": D(5000),
                "allocated": D(30000),
                "gap": D(15000),
                "name": "Study",
            }
        ],
    )
    r = run(s=s, adjustment={"pause": [key], "release": [key]})
    assert r["stress"]["peak"] == 65000
    assert r["stress"]["rows"][5]["closing"] == 35000
    assert r["adjusted"]["peak"] == 30000
    assert r["adjusted"]["protected_runway"] == D("3.6")
    assert r["adjusted"]["goals"][0]["paused"]
    assert r["normal"]["rows"][3]["contribution"] == 0
    assert r["normal"]["rows"][0]["closing"] == 145000
    with pytest.raises(LookupError):
        run(s=s, adjustment={"pause": [uuid4()]})


def test_missing_and_zero():
    s = state()
    s["values"]["essential"] = None
    assert run(s=s)["status"] == "Insufficient information"
    s["values"].update(essential=D(15000), liquid=D(0), income=D(0))
    a = run(s=s)["stress"]
    assert a["runway"] == 0 and a["peak"] == 300000 and not a["milestones"]["full"]
    assert a["status"] == "Critical funding shortfall"


def test_custom():
    x = {
        "kind": "custom",
        "name": "Other",
        "income": "-5000",
        "debt": "1000",
        "recurring": "-500",
        "start": job["start"],
        "months": 2,
    }
    r = run([x])
    assert r["stress"]["rows"][0]["net"] == 19500
    assert not any(r["changes"].values())


@pytest.mark.parametrize(
    "events",
    [
        [job, job],
        [job | {"percent": "101"}],
        [job | {"months": 0}],
        [job | {"start": "2020-01-01"}],
        [job | {"debt": "200"}],
        [job | {"kind": "medical", "once": "100", "refund": "300"}],
        [
            job,
            {
                "name": "Cut",
                "kind": "salary",
                "fixed": "100",
                "months": 1,
                "start": job["start"],
            },
        ],
    ],
)
def test_invalid(events):
    with pytest.raises(ValueError):
        run(events)


@pytest.mark.anyio
async def test_stress_ownership(isolated_db):
    def records():
        with isolated_db.connect() as conn:
            return {
                t.name: conn.execute(t.select().order_by(*t.primary_key.columns)).all()
                for t in metadata.sorted_tables
                if t.name != "sw_stress_scenarios"
            }

    async with (
        test_phase4.http(isolated_db, "stress_a") as a,
        test_phase4.http(isolated_db, "stress_b") as b,
    ):
        for client in (a, b):
            (await client.post("me/sync")).raise_for_status()
        bank = str(uuid4())
        (
            await a.put(
                f"accounts/{bank}?revision=0",
                json={
                    "name": "Synthetic",
                    "kind": "bank",
                    "opening": "120000",
                    "as_of": "2025-01-01",
                },
            )
        ).raise_for_status()
        today = (await a.get("stress")).raise_for_status().json()["today"]
        body = {
            "name": "Reference",
            "events": [job | {"start": today}],
            "designated": "60000",
            "overrides": {
                "income": "50000",
                "essential": "15000",
                "discretionary": "5000",
                "debt": "5000",
                "reserve": "60000",
            },
        }
        (
            await a.put(
                f"purchases/saved/{uuid4()}",
                json={
                    "name": "Bike",
                    "category": "Travel",
                    "method": "cash",
                    "price": "1000",
                    "priority": "planned",
                    "planned": today,
                    "overrides": body["overrides"],
                },
            )
        ).raise_for_status()
        before = records()
        start = perf_counter()
        result = (await a.post("stress/evaluate", json=body)).raise_for_status().json()
        print(f"BENCH stress {perf_counter() - start:.3f}s")
        assert result["stress"]["runway"] == "4.80"
        url = f"stress/saved/{uuid4()}"
        (await a.put(url, json=body)).raise_for_status()
        assert (await a.put(url, json=body)).status_code == 409
        assert (await b.get("stress")).json()["saved"] == []
        assert (await b.delete(url)).status_code == 404
        saved = (await a.get("stress")).json()["saved"][0]
        assert (await a.post("stress/evaluate", json=saved["inputs"])).json() == result
        (await a.delete(url)).raise_for_status()
        assert not (await a.get("stress")).json()["saved"]
        assert before == records()


def test_goal_anniversaries_and_pause():
    s = state()
    key = uuid4()
    s["goals"] = [
        {
            "id": key,
            "allocated": D(0),
            "gap": D(1000),
            "monthly": D(1000),
            "name": "Study",
        }
    ]
    p = run([job | {"months": 1, "percent": "10"}], s, adjustment={"pause": [key]})
    goal = p["adjusted"]["goals"][0]
    assert goal["expected"] == date(2026, 2, 28)
    assert goal["projected"] == date(2026, 3, 31)
    assert p["adjusted"]["rows"][0]["contribution"] == 0
    assert p["adjusted"]["rows"][1]["contribution"] == 1000
    assert (
        run(s=s, horizon=1, adjustment={"pause": [key]})["adjusted"]["goals"][0][
            "projected"
        ]
        is None
    )
    s["today"] = date(2028, 1, 31)
    leap = run(
        [job | {"start": "2028-01-31", "months": 1}], s, adjustment={"pause": [key]}
    )
    assert leap["adjusted"]["goals"][0]["expected"] == date(2028, 2, 29)


def test_no_artificial_milestones_and_reserve_draws():
    result = run(adjustment={"cut": "100"})
    normal = result["normal"]
    assert normal["no_recovery"] and not any(normal["milestones"].values())
    assert not any("Full recovery" in r["markers"] for r in normal["rows"])
    assert not result["stress"]["no_recovery"]
    adjusted = result["adjusted"]
    assert adjusted["milestones"]["paid"] is None
    assert adjusted["milestones"]["full"] and not adjusted["first_gap"]
    for plan in (result["stress"], adjusted):
        assert plan["used"] == sum(row["reserve_used"] for row in plan["rows"]) == 60000
        for row in plan["rows"]:
            assert (
                row["opening_reserve"] - row["reserve_used"] + row["refill"]
                == row["reserve"]
            )
    s = state()
    s["values"]["income"] = D(0)
    assert not run(s=s)["normal"]["no_recovery"]


def test_gross_reserve_usage_across_refills():
    s = state()
    s["values"]["liquid"] = D(60000)
    first = {
        "name": "Care",
        "kind": "medical",
        "start": "2026-01-31",
        "months": 1,
        "once": "20000",
    }
    plan = run([first, first | {"start": "2026-02-28"}], s)["stress"]
    # The first cycle leaves 5,000 unrestricted after replenishing the reserve.
    assert [r["reserve_used"] for r in plan["rows"][:2]] == [20000, 15000]
    assert plan["used"] == 35000
    assert plan["rows"][1]["reserve"] == 60000
    assert plan["first_gap"] is None
