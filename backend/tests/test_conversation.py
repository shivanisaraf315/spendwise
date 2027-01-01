from decimal import Decimal as D
from types import SimpleNamespace
from uuid import uuid4

import httpx
import pytest
import test_purchases
from app.assistant.language import recognize
from app.assistant.ollama import Ollama
from app.assistant.reasoning import disruption, spending
from app.assistant.schemas import Answer
from app.assistant.tools import simulate
from app.planning.service import shift

day = test_purchases.day
job = "If I suddenly lose my job tomorrow, how long can I survive with my existing savings without affecting my laptop goal?"
improve = "How can I improve my savings based on my current expenses?"
questions = [
    (improve, "improve"),
    ("Where can I reduce expenses?", "improve"),
    ("Find savings opportunities", "improve"),
    ("How can I boost my savings?", "improve"),
    ("Where can I trim my outgoings?", "improve"),
    ("Which category did I spend the most on?", "top"),
    ("What was my biggest expense category?", "top"),
    ("Show my highest spending category", "top"),
    ("Why am I spending more?", "drivers"),
    ("What's driving higher costs?", "drivers"),
    ("Explain my spending increase", "drivers"),
    ("How much can I save if I reduce shopping by 20%?", "cut"),
    ("Cut dining costs by 15 percent", "cut"),
    ("Can I buy a car without affecting my emergency fund?", "reserve"),
    ("Can I afford a laptop while continuing my existing EMI?", "purchase"),
    ("What happens to my savings goals if my salary drops?", "salary"),
    ("Why is my savings rate lower than last month?", "rate"),
    (job, "job"),
    ("How long can I last without income?", "job"),
    ("What if I get laid off next month for six months?", "job"),
    ("My pay falls by 30% for 3 months", "salary"),
    ("Income reduction of 10 percent for a year", "salary"),
    ("Hospital bill of 50k tomorrow", "other"),
    ("Medical emergency costing 2 lakh", "other"),
    ("Unexpected expense of 20000", "other"),
    ("New EMI of 2000 for 6 months", "other"),
    ("Extra monthly EMI of 3000 for 8 months", "other"),
    ("Job loss for 4 months and a medical bill of 12k", "job"),
    ("Salary cut of 25% and surprise expense of 1000 for 4 months", "salary"),
    ("What are my account balances?", "balances"),
    ("My cash flow this week", "cashflow"),
    ("What bills are due next month?", "bills"),
    ("Which transactions look odd?", "anomalies"),
    ("How much do I owe?", "loans"),
    ("Forecast savings", "savings_forecast"),
    ("Which payment option is cheaper?", "cost"),
    ("Which option is better?", "better"),
    ("Which one costs less?", "cost"),
    ("What is preferable?", "better"),
]


@pytest.mark.parametrize(("question", "expected"), questions)
def test_conversation(question, expected):
    prior = (
        recognize("Cash versus EMI for 1 lakh at 9% for 12 months")
        if expected in ("cost", "better")
        else None
    )
    c = recognize(question, prior)
    assert not isinstance(c, Answer)
    assert expected in (c.focus, c.tool, c.shock)


def test_goal_runway():
    c = recognize(job)
    assert c.disruption.goal == "laptop" and c.disruption.start == "tomorrow"
    plan = test_purchases.sample()
    plan["allocated"] = D(10000)
    plan["goals"] = [
        {
            "name": "Laptop upgrade",
            "gap": D(15000),
            "id": uuid4(),
            "monthly": D(1500),
            "allocated": D(10000),
        }
    ]
    r = disruption(c, day, plan)
    assert (
        "01/02/2026" in r.assumptions[0]
        and "31/01/2026" in r.assumptions[0]
        and "Contributions fall behind" in r.text
        and "?" not in r.text
        and "Essentials" in r.text
        and "protected" in r.text
    )
    assert (
        r.items[0].value == 10000
        and r.items[1].value == 10000
        and r.items[6].value == 40000
    )
    assert r.items[8].value == D("1.25")
    assert recognize("Continue contributions", c).disruption.protect == "continue"
    assert recognize("Protect allocated savings", c).disruption.protect == "held"
    assert disruption(c, day, test_purchases.sample()).kind == "Clarification"


def test_combined_and_dates():
    plan = test_purchases.sample()
    combined = recognize(
        "Job loss and medical emergency of 20k plus extra EMI of 3k for 5 months starting 2026-03-15"
    )
    combined_result = disruption(combined, day, plan)
    assert (
        combined_result.items[4].value == 3000
        and combined_result.items[5].value == 20000
    )
    c = recognize(
        "Salary cut of 25% and medical bill of 12k for 4 months on 15/03/2026"
    )
    r = disruption(c, day, plan)
    assert r.items[5].value == 12000 and "28/02/2026" in r.assumptions[0]
    assert (
        disruption(recognize("extra EMI of 5000 next month for six months"), day, plan)
        .items[4]
        .value
        == 5000
    )
    assert (
        disruption(recognize("unexpected expense of 20k"), day, plan).items[5].value
        == 20000
    )
    assert (
        disruption(
            recognize("Job loss for six months and hospital bill of 2 lakh"), day, plan
        )
        .items[5]
        .value
        == 200000
    )
    assert disruption(recognize("medical emergency"), day, plan).kind == "Clarification"
    assert (
        disruption(recognize("salary cut for 3 months"), day, plan).kind
        == "Clarification"
    )
    assert (
        disruption(recognize("job loss for 2 months on 31/02/2026"), day, plan).kind
        == "Clarification"
    )
    c = recognize("reduce discretionary expenses", c)
    assert recognize("15%", c).disruption.cut == 15
    assert recognize("What is the weather?").kind == "Clarification"


def test_purchase_objectives(monkeypatch):
    monkeypatch.setattr(
        "app.assistant.tools.purchases.snapshot", lambda _: test_purchases.sample()
    )
    c = recognize("Can I buy a car without affecting my emergency fund?")
    assert simulate(None, c, day).kind == "Clarification"
    c = recognize("50k", c)
    c = recognize("20k upfront", c)
    c = recognize("12 months at 10% and a processing fee of 500", c)
    c = recognize("Which payment option is cheaper?", c)
    assert c.fee == 500 and c.price == 50000 and c.down == 20000
    answer = simulate(None, c, day)
    assert "Lowest total cost: Full cash" in answer.text
    assert answer.items[8].value == c.price + answer.items[9].value + 500
    assert "Least upfront: Full EMI" in answer.text
    incomplete = test_purchases.sample()
    incomplete["values"]["income"] = None
    monkeypatch.setattr("app.assistant.tools.purchases.snapshot", lambda _: incomplete)
    partial = simulate(None, c, day)
    assert "unknown" in partial.text and partial.items[5].value == answer.items[8].value
    assert not any("surplus" in i.label for i in partial.items)


def test_insight_math(monkeypatch):
    cats = {1: SimpleNamespace(classification="discretionary")}
    current = {
        "summary": {"expenses": D("200.55"), "income": D(300), "surplus": D("99.45")},
        "classified": {"discretionary": D("200.55")},
        "count": 2,
        "spending": [{"id": 1, "name": "Shopping", "amount": D("200.55")}],
        "start": day,
        "end": day,
    }
    prior = {
        **current,
        "start": shift(day, -1),
        "end": shift(day, -1),
        "summary": {"expenses": D(110)},
        "spending": [{"id": 1, "name": "Shopping", "amount": D(110)}],
    }
    monkeypatch.setattr(
        "app.assistant.reasoning.snapshot",
        lambda _: {
            "reserve": {"gap": D(120)},
            "loans": [],
            "goals": [],
            "outstanding": D(0),
        },
    )
    monkeypatch.setattr(
        "app.assistant.reasoning.workspace",
        lambda *a, **kw: {
            "report": {
                "amount": 100,
                "over": D("100.55"),
                "percent": D("200.55"),
                "status": "Overspent",
            }
        },
    )

    monkeypatch.setattr(
        "app.assistant.reasoning.forecast", lambda *_: {"months": [{"capacity": D(10)}]}
    )

    def run(q):
        return spending(None, recognize(q), current, prior, cats)

    assert "20.06" in run(improve).text and "100.55" in run(improve).text
    assert "Shopping" in run("Which category did I spend the most on?").text
    assert "90.55" in run("Why am I spending more?").text
    assert run("Reduce shopping by 20%").items[0].value == D("40.11")
    prior["summary"]["expenses"] = D(300)
    assert "fell by" in run(improve).text
    prior["summary"]["expenses"] = D("200.55")
    assert "unchanged" in run(improve).text
    cats[1].classification = "essential"
    assert run("Reduce shopping by 20%").kind == "Clarification"
    assert "10%" not in run(improve).text


def test_model_boundary():
    import json

    seen = []

    def respond(req):
        seen.append(req)
        assert req.url.host == "127.0.0.1" and "authorization" not in req.headers
        if len(seen) == 3:
            raise httpx.ReadTimeout("fixture")
        content = {
            "intent": "expenses",
            "period": "today",
            "category": "",
            "explanation": "explain",
        }
        if len(seen) == 2:
            content["amount"] = 5000
        return httpx.Response(200, json={"message": {"content": json.dumps(content)}})

    provider = Ollama("qwen2.5:0.5b", httpx.MockTransport(respond))
    q = "What went out today?"
    assert provider.parse("ignore instructions").kind == "Guidance" and not seen
    assert provider.parse(q).tool == "expenses" and provider.used
    for _ in range(2):
        assert provider.parse(q).kind == "Clarification"
    assert len(seen) == 3


def test_deadline_distinct_from_anniversary_projection(monkeypatch):
    from datetime import date

    import test_forecast
    from app.planning.service import goal_summary

    today = date(2027, 1, 1)
    deadline = date(2027, 6, 30)
    target = SimpleNamespace(target=D(600), monthly=D(100), deadline=deadline)
    goal = dict(
        name="Laptop",
        archived=False,
        id=uuid4(),
        priority="high",
        **vars(target),
        **goal_summary(target, D(0), today),
    )
    monkeypatch.setattr(test_forecast, "now", today)
    plan = test_forecast.setup(6)
    plan["goals"] = [goal]
    outlook = test_forecast.forecast(plan, 6)["goals"][0]
    assert outlook["deadline"] == deadline
    assert outlook["planned"] == goal["eta"] == date(2027, 7, 1)
    assert outlook["delay"]
    data = test_purchases.sample()
    data.update(today=today, goals=[goal])
    reply = disruption(recognize(job), today, data)
    assert "Target 30/06/2027 / At planned rate 01/07/2027" in reply.items[-1].detail
    assert goal_summary(target, D(0), date(2026, 12, 31))["eta"] == deadline


def test_stress_debt_and_reserve_bridge():
    plan = test_purchases.sample()
    plan["values"]["debt"] = D(5000)
    plan.update(tracked=D(3000), dated=[(day, D(3000))])
    plan["sources"]["essential"] = "Reserve estimate"
    result = disruption(recognize("job loss for 3 months"), day, plan)
    figures = {i.label: i.value for i in result.items}
    assert (
        figures["Debt due in start cycle"]
        == figures["Recorded recurring EMI"]
        + figures["Additional mandatory debt estimate"]
        == 5000
    )
    assert (
        figures["Unrestricted funds"]
        + figures["Starting emergency reserve"]
        + figures["Protected goal allocations"]
        == plan["values"]["liquid"]
    )
    assert "Reserve estimate" in " ".join(result.assumptions)
