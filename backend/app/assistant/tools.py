"""Read-only adapters. Financial arithmetic stays with the domain services."""

import re
from datetime import timedelta

import sqlalchemy as sa
from app.analytics.repository import aggregates
from app.analytics.service import metrics, month, report
from app.budgets.repository import workspace
from app.forecast.repository import snapshot
from app.forecast.service import forecast, schedule
from app.ledger.tables import accounts, categories, transactions
from app.planning.repository import overview
from app.planning.schemas import Loan
from app.planning.service import loan_summary, shift
from app.purchases import repository as purchases
from app.purchases.schemas import Purchase
from app.purchases.service import evaluate as purchase

from .language import clarify, periods
from .reasoning import change_text, comparison, disruption, money, spending
from .schemas import Answer, Item, stamp


def item(label, value, detail="", unit="INR"):
    return Item(label=label, value=value, unit=unit, detail=detail)


def answer(source, path, text, items, kind="Calculated", follow=None):
    return Answer(
        kind=kind,
        source=source,
        path=path,
        text=text
        + (
            " Showing the first 36 results. Open the source for details."
            if len(items) > 36
            else ""
        ),
        items=items[:36],
        follow=follow or [],
    )


def matching(q, rows):
    def normalize(v):
        return re.sub(r"ies\b", "y", v.casefold())

    return [
        r
        for r in rows
        if re.search(
            r"(?<!\w)" + re.escape(normalize(r.name)) + r"(?!\w)", normalize(q)
        )
    ]


def ledger(repo, c, day):
    bank = repo.rows(accounts)
    cats = repo.rows(categories)
    dates = periods(c, day)
    found = matching(c.query, [r for r in cats.values() if r.kind == "expense"])
    selected = matching(c.query, bank.values())
    if c.focus in ("improve", "drivers", "top"):
        found = []
        selected = []
    if len(found) > 1 or len(selected) > 1:
        return clarify(
            "Which single account or expense category should I use?", "/transactions"
        )
    cat = found[0].id if found else None
    account = selected[0].id if selected else None
    if (
        (
            c.tool == "category"
            or (
                c.tool in ("expenses", "compare")
                and re.search(
                    r"\b(?:grocer\w*|food|rent|shopping|transport|utilities|dining)\b|\b(?:on|at) (?!20\d\d)",
                    c.query,
                )
            )
        )
        and c.focus not in ("improve", "top", "drivers")
        and not cat
        and not re.search(r"categor|breakdown", c.query)
    ):
        return clarify(
            "Which existing expense category do you mean? Check category names in Transactions.",
            "/transactions",
        )
    if (
        c.tool in ("expenses", "income", "balances")
        and not account
        and re.search(r"\b(?:from|in|for) (?:my )?\w+ account\b", c.query)
    ):
        return clarify("Which existing account do you mean?", "/accounts")
    if any(b > day for _, b in dates):
        return clarify(
            "Recorded figures only cover dates through today. Would you like a forecast instead?",
            "/analytics/forecast",
        )
    if (
        len(dates) == 1
        and c.tool == "rate"
        and re.search("why|decreas|drop|fell|lower|change", c.query)
    ):
        a, b = dates[0]
        dates = [
            (shift(a, -1), shift(b, -1) if b == day else a - timedelta(days=1)),
            (a, b),
        ]
    if c.focus in ("drivers", "improve"):
        a, b = dates[0]
        if month(a) != month(b):
            return clarify("Choose a single month to compare with the previous month.")
        dates = [(shift(a, -1), shift(b, -1)), (a, b)]
    results = []
    for start, end in dates:
        groups, recent = aggregates(
            repo, start, end, start, account, cat, include_recent=False
        )
        results.append(
            report(
                bank,
                cats,
                groups,
                recent,
                "custom",
                (start, end, start),
                account,
                cat,
                [],
            )
        )
    r = results[-1]
    if c.focus in ("drivers", "improve", "top", "cut"):
        return spending(repo, c, r, results[0] if len(results) > 1 else None, cats)
    m = r["summary"]
    scope = " · ".join([x.name for x in [*found, *selected]])
    label = stamp(r["start"]) + " – " + stamp(r["end"])
    if c.tool == "balances":
        items = [
            item(
                x["name"],
                x["balance"],
                "Credit outstanding" if x["kind"] == "credit" else x["kind"],
            )
            for x in r["accounts"]
            if not x["archived"] and (not account or x["id"] == account)
        ]
        if "available" in c.query and not account and r["end"] == day and items:
            plan = overview(repo)
            items = [
                item("Available after savings and reserve", plan["available"]),
                item("Liquid funds", plan["liquid"]),
                *items,
            ]
        return answer(
            "Account ledger",
            "/accounts",
            ("Balances at " + stamp(r["end"]) + ". Positive card amounts are owed.")
            if items
            else "No active accounts found.",
            items,
        )
    if len(results) == 2:
        rows = []
        for x in results:
            period = stamp(x["start"]) + " – " + stamp(x["end"])
            for key, title in [
                ("income", "Income"),
                ("expenses", "Net spending"),
                ("rate", "Savings rate"),
            ]:
                rows.append(
                    item(
                        title + " · " + period,
                        x["summary"][key] if x["count"] else None,
                        "",
                        "%" if key == "rate" else "INR",
                    )
                )
        earlier, later = sorted(results, key=lambda result: result["start"])
        text = "I need activity in both periods to compare spending."
        if earlier["count"] and later["count"]:
            delta = later["summary"]["expenses"] - earlier["summary"]["expenses"]
            text = (
                change_text(delta)
                + f" from {stamp(earlier['start'])} to {stamp(later['start'])} (period start dates)."
            )
        if c.tool == "rate":
            a, b = earlier["summary"], later["summary"]
            if a["rate"] is None or b["rate"] is None:
                text = "I need positive recorded income in both periods to explain a change."
            elif b["rate"] >= a["rate"]:
                text = (
                    "The recorded savings rate did not decrease across these periods."
                )
            else:
                factors = [
                    name
                    for name, test in [
                        ("lower income", b["income"] < a["income"]),
                        ("higher net expenses", b["expenses"] > a["expenses"]),
                    ]
                    if test
                ]
                text = "Net spending took a larger share of income. " + (
                    "The figures show " + " and ".join(factors) + "." if factors else ""
                )
        return answer("Analytics " + scope, "/analytics", text, rows)
    if not r["count"]:
        return answer(
            "Ledger " + scope,
            "/transactions",
            "No matching recorded activity for " + label + ".",
            [],
        )
    if c.tool == "category" or (cat and c.tool == "expenses"):
        return answer(
            "Category spending",
            "/transactions",
            "Net spending after refunds · " + label,
            [item(x["name"], x["amount"]) for x in r["spending"]],
        )
    fields = {
        "income": "Income",
        "expenses": "Net spending",
        "refunds": "Refunds",
        "surplus": "Economic surplus",
        "cash_flow": "Net cash flow",
        "rate": "Savings rate",
        "net": "Net position",
    }
    keys = {
        "income": ["income"],
        "expenses": ["expenses", "refunds"],
        "rate": ["rate", "surplus", "income", "expenses"],
        "cashflow": ["cash_flow"],
    }.get(c.tool, list(fields))
    text = {
        "income": f"You received {money(m['income'])} in income.",
        "expenses": f"Your net spending was {money(m['expenses'])}.",
        "cashflow": f"Your net cash flow was {money(m['cash_flow'])}.",
        "rate": f"Your savings rate was {m['rate']}%."
        if m["rate"] is not None
        else "I need positive income to calculate your savings rate.",
    }.get(c.tool, f"Your economic surplus was {money(m['surplus'])}.")
    response = answer(
        "Ledger " + scope,
        "/analytics",
        text,
        [item(fields[k], m[k], unit="%" if k == "rate" else "INR") for k in keys],
        follow=["Compare this month and last month", "Show spending by category"],
    )
    response.assumptions = [
        label,
        "Internal transfers are excluded from income. Expenses include posted refunds and exclude loan principal. Cash flow includes principal paid from liquid accounts.",
    ]
    return response


def search(repo, c, day):
    start, end = periods(c, day)[0]
    t = transactions.c
    query = sa.select(t.date, t.kind, t.amount, t.category).where(
        t.uid == repo.uid, ~t.archived, t.date.between(start, end)
    )
    term = re.sub(
        r"^(?:please )?(?:show|list|find|search|look up)?\s*(?:me )?(?:my )?(?:recent |latest )?(?:transactions?|purchases?|history)?\s*(?:for |matching |containing |at )?",
        "",
        c.query,
    )
    term = re.sub(r"\s+", " ", term.replace(c.period, "")).strip(" '\"")
    if term:
        query = query.where(t.description.icontains(term, autoescape=True))
    cats = repo.rows(categories)
    rows = repo.conn.execute(query.order_by(t.date.desc(), t.id.desc()).limit(10))
    items = [
        item(
            stamp(x.date) + " · " + x.kind,
            x.amount,
            cats[x.category].name if x.category else "Uncategorized",
        )
        for x in rows
    ]
    return answer(
        "Transaction search",
        "/transactions",
        (
            "Up to ten recent matches, showing posted amounts. "
            if items
            else "No matches. "
        )
        + stamp(start)
        + " – "
        + stamp(end),
        items,
        "Recorded",
    )


def limits(repo, c, day):
    start, end = periods(c, day)[0]
    if month(start) != month(end):
        return clarify("Which single month should I check?", "/budgets")
    r = workspace(repo, month(start), compact=True, read_only=True)["report"]
    if not r["amount"]:
        return answer(
            "Budget engine",
            "/budgets",
            "No active budget for " + start.strftime("%B %Y") + ".",
            [],
        )
    rows = [{"name": "Monthly", **r}, *r["rows"]]
    items = [
        item(
            x["name"],
            x["over"] if c.tool == "overspending" else x["spent"],
            f"{x['status']} · {x['percent']}% used",
        )
        for x in rows
        if x["amount"] and (c.tool == "budget" or x["over"])
    ]
    if c.tool == "budget":
        items = [item("Limit", r["amount"]), item("Remaining", r["remaining"]), *items]
    return answer(
        "Budget engine",
        "/budgets",
        start.strftime("%B %Y")
        + " · "
        + (
            "Budget and net spending by category."
            if c.tool == "budget"
            else "Amounts over limit."
            if items
            else "No limits exceeded."
        ),
        items,
        follow=["Which categories are overspent?", "What bills are due next month?"],
    )


def planning(repo, c, day):
    p = overview(repo)
    if c.tool == "reserve":
        r = p["reserve"]
        return answer(
            "Emergency reserve",
            "/savings",
            "Coverage uses essential costs and debt."
            if r
            else "Set up an emergency reserve to calculate coverage.",
            [
                item("Funded", r["funded"]),
                item("Required", r["required"]),
                item("Coverage", r["coverage"], unit="months"),
            ]
            if r
            else [],
        )
    if c.tool == "goals":
        goals = [g for g in p["goals"] if not g["archived"]]
        return answer(
            "Savings plan",
            "/savings",
            "Remaining targets and estimated completion dates at your planned contribution rate. Without a contribution plan, a date may be unavailable."
            if goals
            else "No active savings goals.",
            [
                item(
                    g["name"],
                    g["gap"],
                    g["status"]
                    + " / Target "
                    + stamp(g["deadline"])
                    + " / At planned rate "
                    + stamp(g["eta"]),
                )
                for g in goals
            ],
        )
    loans = [l for l in p["loans"] if not l["archived"] and l["outstanding"]]
    if c.tool == "repayment":
        return answer(
            "Loan schedule",
            "/loans",
            "Remaining principal and projected final instalments."
            if loans
            else "No active loan balances.",
            [
                item(
                    l["name"],
                    l["outstanding"],
                    "Final payment " + stamp(l["schedule"][-1]["date"])
                    if l["schedule"]
                    else "Interest split unavailable",
                )
                for l in loans
            ],
        )
    items = [item("Loan principal outstanding", p["outstanding"])]
    items.extend(
        item(l["name"], l["due_amount"], "Next due " + stamp(l["due"])) for l in loans
    )
    bank = repo.rows(accounts)
    groups, _ = aggregates(repo, day, day, day, None, None, include_recent=False)
    debt = metrics(bank, groups, day, day, None, None)[1]["debt"]
    if debt is not None:
        items.append(item("Credit cards outstanding", debt))
    return answer(
        "Loans and account ledger",
        "/loans",
        "Loan principal and card balances are separate. Upcoming instalments are shown for reference.",
        items,
    )


def scheduled(repo, c, day):
    start, end = periods(c, day)[0] if c.period else (day, shift(day, 1))
    items = [
        item(x["name"], x["amount"], x["kind"] + " · " + stamp(x["date"]))
        for x in schedule(snapshot(repo), end + timedelta(days=1))
        if x["date"] >= start and (c.tool == "obligations" or x["kind"] == "Bill")
    ]
    return answer(
        "Bill and EMI schedules",
        "/budgets",
        ("Unpaid scheduled amounts · " if items else "No pending payments found · ")
        + stamp(start)
        + " – "
        + stamp(end),
        items,
        "Recorded",
    )


def simulate(repo, c, day):
    if c.tool == "stress":
        return disruption(c, day, purchases.snapshot(repo))
    if not c.price:
        if c.tool == "emi":
            return clarify("What loan principal in INR should I use?", "/loans")
        return clarify(
            "What is the purchase price in INR? I will check your existing debt and protected funds.",
            "/decision-lab",
        )
    if c.down >= c.price:
        return clarify("What upfront amount below the purchase price should I use?")
    if c.tool in ("emi", "finance") and (c.rate is None or not c.term):
        return clarify(
            "Please give the missing "
            + (
                "annual interest rate and repayment term"
                if not c.term and c.rate is None
                else "annual interest rate"
                if c.rate is None
                else "repayment term in months or years"
            )
            + ".",
            "/loans" if c.tool == "emi" else "/decision-lab",
        )
    if c.tool == "emi":
        loan = Loan(
            name="Estimate",
            principal=str(c.price),
            opening=str(c.price),
            rate=c.rate,
            tenure=c.term,
            remaining=c.term,
            start=shift(day, 1),
        )
        result = loan_summary(loan, [])
        return answer(
            "Loan calculator",
            "/loans",
            f"Reducing balance at {c.rate}% per year over {c.term} months, excluding fees.",
            [
                item("Principal", c.price),
                item("Monthly EMI", result["emi"]),
                item("Interest", result["interest"]),
                item("Total payments", result["total"]),
            ],
            "Simulation",
        )
    method = "split" if c.down else "emi" if c.term else "cash"
    p = Purchase(
        name="Proposed purchase",
        category="Purchase",
        priority="planned",
        method=method,
        planned=day.isoformat(),
        price=str(c.price),
        down=str(c.down),
        fee=str(c.fee),
        rate=c.rate,
        term=c.term,
    )
    result = purchase(p, purchases.snapshot(repo))
    if result["context"]["missing"] and not c.term:
        return missing(result, "/decision-lab")
    return comparison(c, p, result)


def missing(result, path):
    return clarify(
        "The simulation needs these inputs: "
        + ", ".join(result["context"]["missing"])
        + ". Complete them in the simulator.",
        path,
    )


def outlook(repo, c, day):
    r = forecast(snapshot(repo), c.term or 3)
    if c.tool == "anomalies":
        items = [
            item(
                x["name"],
                x["actual"],
                x["label"]
                + " · "
                + stamp(x["date"])
                + " · median "
                + str(x["typical"]),
                "count" if x["unit"] == "count" else "INR",
            )
            for x in r["review"]
        ]
        return answer(
            "Activity review",
            "/analytics/forecast",
            "Review suggestions only. Unusual amounts use category medians. Possible duplicates share transaction details."
            if items
            else "No review flags. Individual transactions need ten prior comparable records.",
            items,
            "Calculated",
        )
    if c.tool == "risk":
        return answer(
            "Forecast risk checks",
            "/analytics/forecast",
            "Projected gaps may overlap."
            if r["alerts"]
            else "No supported warnings. Missing projections can hide risks.",
            [item(a["label"], a["gap"], stamp(a["month"])) for a in r["alerts"]],
            "Forecast",
        )
    fields = {"income_forecast": ["income"], "savings_forecast": ["capacity"]}.get(
        c.tool, ["income", "expenses", "closing"]
    )
    items = [
        item(p["month"].strftime("%b %Y") + " · " + key.title(), p[key])
        for p in r["months"]
        for key in fields
    ]
    return answer(
        "Financial outlook",
        "/analytics/forecast",
        "Estimates for future full months. Each series needs three consecutive closed months. Cash balances also need an active liquid account.",
        items,
        "Forecast",
        ["Show financial risks", "Which transactions look unusual?"],
    )


TOOLS = {
    key: fn
    for fn, keys in [
        (ledger, "summary balances income expenses category compare rate cashflow"),
        (search, "transactions"),
        (limits, "budget overspending"),
        (scheduled, "bills obligations"),
        (planning, "goals reserve loans repayment"),
        (simulate, "emi purchase finance stress"),
        (outlook, "forecast income_forecast savings_forecast anomalies risk"),
    ]
    for key in keys.split()
}
