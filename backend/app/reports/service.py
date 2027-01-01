"""One typed report, three presentations. Rows never contain internal keys."""

from collections import defaultdict
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal, localcontext
from typing import Literal
from uuid import UUID

from app.analytics.service import month, position, ratio
from app.budgets.repository import owned
from app.budgets.schemas import Preferences
from app.budgets.service import economic, report
from app.budgets.tables import budgets, limits, prefs
from app.forecast.service import forecast
from app.ledger.service import calculate, movements
from app.planning.service import ZERO, shift
from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field

DAY = timedelta(days=1)
Section = Literal[
    "summary",
    "activity",
    "statement",
    "budget",
    "goals",
    "loans",
    "position",
    "forecast",
]
TITLES = {
    "summary": "Financial Summary",
    "activity": "Income and Expenses",
    "statement": "Transactions",
    "budget": "Budget Performance",
    "goals": "Savings and Goals",
    "loans": "Loans and EMI",
    "position": "Financial Position",
    "forecast": "Forecast and Financial Risk",
}
LEDGER = {"summary", "activity", "statement"}


class Options(BaseModel):
    model_config = ConfigDict(extra="forbid")
    sections: list[Section] = Field(min_length=1, max_length=8)
    period: Literal[
        "month",
        "last",
        "three",
        "six",
        "twelve",
        "year",
        "previous",
        "fy",
        "prevfy",
        "custom",
    ] = "month"
    start: date | None = None
    end: date | None = None
    compare_start: date | None = None
    compare_end: date | None = None
    accounts: list[UUID] = Field(default_factory=list, max_length=30)
    categories: list[UUID] = Field(default_factory=list, max_length=30)
    kind: Literal["all", "income", "expense", "refund", "transfer", "spending"] = "all"
    status: Literal["all", "active", "complete"] = "all"
    horizon: Literal[1, 3, 6] = 3
    page: int = Field(1, ge=1, le=1000)
    version: str | None = Field(None, pattern="^[0-9a-f]{64}$")


def check(ok):
    if not ok:
        raise HTTPException(422)


def dates(o, today):
    p = o.period
    first = month(today)
    end = today
    if p == "custom":
        first, end = o.start, o.end
    elif p == "last":
        first, end = month(today, -1), first - DAY
    elif p in ("three", "six", "twelve"):
        first = month(today, 1 - {"three": 3, "six": 6, "twelve": 12}[p])
    elif p in ("year", "previous", "fy", "prevfy"):
        fy = p.endswith("fy")
        first = date(today.year - int(fy and today.month < 4), 4 if fy else 1, 1)
        if p in ("previous", "prevfy"):
            first, end = month(first, -12), first - DAY
    check(
        first
        and end
        and date(1901, 1, 1) <= first <= end <= today
        and (end - first).days < 1827
    )
    a, b, _ = comparison(o, first, end, today)
    return first, end, a, b


def comparison_method(o, first, end):
    if o.compare_start:
        return "Selected comparison dates"
    return comparison(o, first, end, end)[2]


def comparison(o, first, end, today):
    if o.compare_start or o.compare_end:
        a, b = o.compare_start, o.compare_end
        check(a and b and date(1900, 1, 1) <= a <= b <= today and (b - a).days < 1827)
        return a, b, "Selected comparison dates"
    n = (end.year - first.year) * 12 + end.month - first.month + 1
    annual = o.period in ("year", "previous", "fy", "prevfy")
    if (not annual or n == 12) and first.day == 1 and end == month(end, 1) - DAY:
        label = {1: "month", 3: "quarter", 12: "year"}.get(n)
        if n == 12 and first.month == 4:
            label = "Indian financial year"
        if label and (
            n == 1
            or n == 3
            and first.month in (1, 4, 7, 10)
            or n == 12
            and first.month in (1, 4)
        ):
            return month(first, -n), first - DAY, "Previous complete " + label
    if o.period == "custom":
        return first - (end - first) - DAY, first - DAY, "Previous equal number of days"
    span = 12 if annual else n
    complete = end == month(end, 1) - DAY and n == span
    return (
        month(first, -span),
        first - DAY if complete else shift(end, -span),
        (
            "Previous full months"
            if complete
            else "Same elapsed calendar span, capped at month end"
        ),
    )


def rate_changes(now, prior):
    with localcontext() as ctx:
        ctx.prec = 60

        def rate(values):
            income = values["Income INR"]
            return values["Economic surplus INR"] * 100 / income if income > 0 else None

        new, old = rate(now), rate(prior)
        if new is None or old is None:
            return None, None
        change = new - old

        def rounded(v):
            return v.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

        return rounded(change), (rounded(change * 100 / abs(old)) if old else None)


def stamp(d):
    return d.strftime("%d/%m/%Y")


def table(title, columns, rows, note="", chart=False):
    return {
        "title": title,
        "columns": columns.split("|"),
        "rows": list(rows),
        "note": note,
        "chart": chart,
    }


def totals(bank, rows, scope):
    m = calculate(bank, rows, account=scope)[1]
    return {
        "Income INR": m["income"],
        "Gross expenses INR": m["expenses"] + m["refunds"],
        "Refunds INR": m["refunds"],
        "Net expenses INR": m["expenses"],
        "Economic surplus INR": m["surplus"],
        "Net cash flow INR": m["cash_flow"],
        "Savings rate %": ratio(m["surplus"], m["income"]),
    }


def ledger(o, bank, cats, entries, bounds):
    start, end, a, b = bounds
    scope = frozenset(o.accounts)
    selected = {k: x for k, x in bank.items() if not scope or k in scope}

    def name(t):
        return cats[t.category].name if t.category else "Uncategorized"

    def match(t):
        return (
            (not scope or t.account in scope or t.destination in scope)
            and (not o.categories or t.category in o.categories)
            and (
                o.kind in ("all", t.kind)
                or o.kind == "spending"
                and t.kind in ("expense", "refund")
            )
        )

    current = [t for t in entries if start <= t.date <= end and match(t)]
    cards = totals(bank, current, scope)
    blocks = []
    if "summary" in o.sections:
        prior = [t for t in entries if a <= t.date <= b and match(t)]
        was = totals(bank, prior, scope)
        compare = []
        for label, v in cards.items():
            old = was[label] if prior else None
            diff = v - old if current and v is not None and old is not None else None
            relative = ratio(diff, abs(old)) if diff is not None else None
            if label == "Savings rate %":
                diff, relative = rate_changes(cards, was)
            compare.append(
                [
                    label,
                    v,
                    old,
                    diff,
                    relative,
                ]
            )
        blocks.append(
            table(
                "Period comparison",
                "Measure|Selected|Comparison|Change INR / pp|Relative %",
                compare,
                f"{comparison_method(o, start, end)}: {stamp(a)} - {stamp(b)}. "
                + ("Unequal period lengths. " if end - start != b - a else "")
                + "Changes use the absolute prior value. Missing activity or a zero denominator prevents a percentage. Savings rate differences use percentage points (pp) before rounding.",
            )
        )
        if current:
            by_category = defaultdict(lambda: ZERO)
            for t in current:
                if t.kind in ("expense", "refund"):
                    by_category[name(t)] += economic(t)
            ranked = sorted(
                ((k, v) for k, v in by_category.items() if v > 0),
                key=lambda pair: -pair[1],
            )
            highlights = [["Matching records", len(current)]]
            if ranked:
                highlights.append(["Largest net spending category", ranked[0][0]])
            for label, _, _, delta, _ in (compare[0], compare[3], compare[-1]):
                if delta is not None:
                    highlights.append(
                        [
                            label.split(" INR")[0].replace(" %", "")
                            + (
                                " increase"
                                if delta > 0
                                else " decrease"
                                if delta < 0
                                else " unchanged"
                            )
                            + (" pp" if label.endswith("%") else " INR"),
                            abs(delta),
                        ]
                    )
            highlights.append(
                [
                    "Surplus" if cards["Economic surplus INR"] >= 0 else "Deficit",
                    "After interest, before principal",
                ]
            )
            blocks.append(table("Financial highlights", "Measure|Result", highlights))
            if ranked and "activity" not in o.sections:
                blocks.append(
                    table(
                        "Leading spending categories",
                        "Category|Net INR|Share %",
                        [
                            [k, v, ratio(v, cards["Net expenses INR"])]
                            for k, v in ranked[:5]
                        ],
                        "Top positive amounts after refunds. Shares use total net spending.",
                        True,
                    )
                )
            blocks.append(reconciliation(bank, current, scope, cards))
    if "summary" in o.sections or "statement" in o.sections:
        opening = calculate(bank, entries, end=start - DAY)[0]
        running = opening.copy()
        lines = []
        matches = {t.id for t in current}
        refs = {t.id: i for i, t in enumerate(current, 1)}
        for t in entries:
            if not start <= t.date <= end:
                continue
            for k, v in movements(t):
                if k and t.date > bank[k].as_of:
                    running[k] += -v if bank[k].kind == "credit" else v
            if t.id not in matches or "statement" not in o.sections:
                continue
            key = t.account if t.account in selected else t.destination
            other = t.destination if key == t.account else t.account
            link = (
                ("To " if key == t.account else "From ") + bank[other].name
                if other
                else ""
            )
            if t.original:
                link = (
                    f"Refund of row {refs[t.original]}"
                    if t.original in refs
                    else "Refund of purchase outside selection"
                )
            lines.append(
                [
                    refs[t.id],
                    t.date,
                    bank[key].name,
                    t.kind,
                    name(t) if not t.destination else "Internal",
                    t.description,
                    t.amount,
                    link,
                    t.principal,
                    t.interest,
                    running[key] if bank[key].as_of <= t.date else None,
                ]
            )
        if "summary" in o.sections:
            blocks.append(
                table(
                    "Historical balances",
                    "Account|Type|Opening INR|Closing INR|Anchor",
                    [
                        [
                            x.name,
                            x.kind,
                            opening[k] if x.as_of < start else None,
                            running[k] if x.as_of <= end else None,
                            x.as_of,
                        ]
                        for k, x in selected.items()
                    ],
                    "Whole selected accounts, independent of category and type. Opening is the prior close. Balances before the account anchor are unavailable. Positive credit balances are owed.",
                )
            )
            liquid = [k for k, v in selected.items() if v.kind != "credit"]
            if liquid:
                known = all(bank[k].as_of < start for k in liquid)
                initial = sum((opening[k] for k in liquid), ZERO) if known else None
                final = (
                    sum((running[k] for k in liquid), ZERO)
                    if all(bank[k].as_of <= end for k in liquid)
                    else None
                )
                blocks.append(
                    table(
                        "Whole-account liquidity",
                        "Opening INR|Closing INR|Movement INR|Outside filters INR",
                        [
                            [
                                initial,
                                final,
                                final - initial if known else None,
                                final - initial - cards["Net cash flow INR"]
                                if known
                                else None,
                            ]
                        ],
                        "All postings on selected liquid accounts. Outside filters is total movement less matching cash flow. An anchor within or after the period prevents reconciliation.",
                    )
                )
            pos = position(selected, {k: running[k] for k in selected}, end, None)
            blocks.append(
                table(
                    "Dashboard position at close",
                    "Liquid assets INR|Card debt INR|Net position INR",
                    [[pos["assets"], pos["debt"], pos["net"]]],
                    "Net position subtracts signed credit balances. Historical loan balances are not inferred. See Financial Position for current supported net worth.",
                )
            )
        if "statement" in o.sections:
            blocks.append(
                table(
                    "Transaction statement",
                    "Row|Date|Account|Type|Category|Description|Amount INR|Link|Principal INR|Interest INR|Balance INR",
                    lines,
                    "Posted amounts are positive. Type and link show direction. Balance includes all movements through that row, including filtered-out activity. Same-day order uses creation time.",
                )
            )
    if "activity" in o.sections:
        sources = defaultdict(lambda: ZERO)
        costs = defaultdict(lambda: ZERO)
        classified = defaultdict(lambda: ZERO)
        months = defaultdict(list)
        for t in current:
            months[month(t.date)].append(t)
            if t.kind == "income":
                sources[name(t)] += t.amount
            elif t.kind != "transfer":
                costs[name(t)] += economic(t)
                label = cats[t.category].classification if t.category else None
                classified[label or "unclassified"] += economic(t)
        blocks.extend(
            [
                table(
                    "Income sources",
                    "Category|Income INR",
                    sorted(sources.items()),
                    "Income grouped by recorded category.",
                    True,
                ),
                table(
                    "Spending by category",
                    "Category|Net INR|Share %",
                    [
                        [k, v, ratio(v, cards["Net expenses INR"])]
                        for k, v in sorted(costs.items(), key=lambda x: -x[1])
                    ],
                    "Posted refunds reduce spending. Loan principal is excluded.",
                    True,
                ),
                table(
                    "Spending classification",
                    "Classification|Net INR",
                    sorted(classified.items()),
                ),
                table(
                    "Monthly trends",
                    "Month|Net expenses INR|Income INR|Refunds INR",
                    [
                        [k, v["Net expenses INR"], v["Income INR"], v["Refunds INR"]]
                        for k, group in sorted(months.items())
                        for v in [totals(bank, group, scope)]
                    ],
                    "Only months with matching activity are shown.",
                    True,
                ),
                table(
                    "Largest postings",
                    "Date|Type|Category|Description|Amount INR",
                    [
                        [t.date, t.kind, name(t), t.description, t.amount]
                        for t in sorted(
                            (t for t in current if t.kind != "transfer"),
                            key=lambda x: -x.amount,
                        )[:10]
                    ],
                    "Up to ten by posted amount, including principal.",
                ),
            ]
        )
    return cards, blocks, len(current)


def budget_tables(repo, cats, entries, start, end, today):
    settings = Preferences(
        **{k: v for row in owned(repo, prefs) for k, v in row.items() if k != "uid"}
    )
    defined = {b.month: b for b in owned(repo, budgets) if not b.archived}
    caps = defaultdict(dict)
    for v in owned(repo, limits):
        caps[v.budget][v.category] = v.amount
    names = {k: v.name for k, v in cats.items()}
    sums = []
    details = []
    d = month(start)
    while d <= end:
        plan = defined.get(d)
        r = report(
            d,
            today,
            plan.amount if plan else None,
            caps[plan.id] if plan else {},
            names,
            entries,
            settings,
            set(),
            ZERO,
        )
        if plan or r["rows"]:
            sums.append(
                [
                    d,
                    r["amount"],
                    r["spent"],
                    r["remaining"],
                    r["percent"],
                    r["over"],
                    r["unbudgeted"],
                    r["previous"],
                    r["status"],
                ]
            )
            details.extend(
                [
                    d,
                    x["name"],
                    x["amount"],
                    x["spent"],
                    x["remaining"],
                    x["percent"],
                    x["over"],
                    x["status"],
                ]
                for x in r["rows"]
            )
        d = month(d, 1)
    return [
        table(
            "Budget performance",
            "Month|Budget INR|Spent INR|Remaining INR|Used %|Over INR|Unbudgeted INR|Prior spend INR|Status",
            sums,
            "All accounts. Whole calendar months intersecting the selection, through today for the open month. Prior spend uses the budget comparison window.",
        ),
        table(
            "Category limits",
            "Month|Category|Limit INR|Spent INR|Remaining INR|Used %|Over INR|Status",
            details,
        ),
    ]


def plans(o, p, bank, entries):
    tables = []

    def keep(done):
        return o.status == "all" or done == (o.status == "complete")

    if "goals" in o.sections:
        goals = [g for g in p["goals"] if not g["archived"] and keep(not g["gap"])]
        tables.append(
            table(
                "Savings goals",
                "Goal|Target INR|Allocated INR|Remaining INR|Monthly INR|Progress %|Deadline|At planned rate",
                [
                    [
                        g[k]
                        for k in (
                            "name",
                            "target",
                            "allocated",
                            "gap",
                            "monthly",
                            "progress",
                            "deadline",
                            "eta",
                        )
                    ]
                    for g in goals
                ],
                "Current earmarks, not expenses. Deadline and estimated completion are distinct.",
            )
        )
        r = p["reserve"]
        tables.append(
            table(
                "Emergency reserve",
                "Funded INR|Required INR|Coverage months|Shortfall INR",
                [[r[k] for k in ("funded", "required", "coverage", "gap")]]
                if r
                else [],
                "Current reserve is part of liquid savings.",
            )
        )
    if "loans" in o.sections:
        loans = [
            l for l in p["loans"] if not l["archived"] and keep(not l["outstanding"])
        ]
        tables.extend(
            [
                table(
                    "Loan balances",
                    "Loan|Principal INR|Outstanding INR|Annual %|EMI INR|Repaid INR|Interest paid INR|Remaining",
                    [
                        [
                            l["name"],
                            l["principal"],
                            l["outstanding"],
                            l["rate"],
                            l["emi"],
                            l["principal"] - l["outstanding"],
                            l["paid_interest"],
                            l["count"],
                        ]
                        for l in loans
                    ],
                    "Current principal repaid includes reductions before tracking. Interest paid covers recorded payments.",
                ),
                table(
                    "Next repayments",
                    "Loan|Due|Payment INR",
                    [[l["name"], l["due"], l["due_amount"]] for l in loans if l["due"]],
                ),
                table(
                    "Amortization",
                    "Loan|Date|Payment INR|Principal INR|Interest INR|Balance INR",
                    [
                        [
                            l["name"],
                            *[
                                r[k]
                                for k in (
                                    "date",
                                    "amount",
                                    "principal",
                                    "interest",
                                    "balance",
                                )
                            ],
                        ]
                        for l in loans
                        for r in l["schedule"]
                    ],
                    "Projected remaining instalments for known rates only.",
                ),
            ]
        )
    if "position" in o.sections:
        active = {
            k: v for k, v in bank.items() if not v.archived and v.as_of <= p["today"]
        }
        balances = calculate(bank, entries, end=p["today"])[0]
        cards = [balances[k] for k, v in active.items() if v.kind == "credit"]
        debt = sum((max(ZERO, v) for v in cards), ZERO)
        assets = p["liquid"] + sum((max(ZERO, -v) for v in cards), ZERO)
        liabilities = debt + p["outstanding"]
        tables.extend(
            [
                table(
                    "Eligible accounts",
                    "Account|Type|Balance INR",
                    [[v.name, v.kind, balances[k]] for k, v in active.items()],
                    "Current active accounts only. Credit balances above zero are owed.",
                ),
                table(
                    "Current financial position",
                    "Measure|Amount INR",
                    [
                        ["Liquid savings", p["liquid"]],
                        ["Credit card liabilities", debt],
                        ["Loan liabilities", p["outstanding"]],
                        ["Supported assets", assets],
                        ["Supported liabilities", liabilities],
                        ["Supported net worth", assets - liabilities],
                    ],
                    "Liquid savings plus card credits less card and loan liabilities. Dashboard net position excludes loans. Goals and reserves are already in liquid balances. Other assets are outside scope.",
                ),
            ]
        )
    if "forecast" in o.sections:
        f = forecast(p, o.horizon)
        models = []
        for k in ("income", "expense"):
            m = f[k]
            scores = m["scores"].get(m["method"], {})
            models.append(
                [
                    k,
                    m["method"],
                    m["months"],
                    m["folds"],
                    scores.get("mae"),
                    scores.get("rmse"),
                    scores.get("wape"),
                ]
            )
        tables.extend(
            [
                table(
                    "Projected cash flow",
                    "Month|Expenses INR|Income INR|Capacity INR|Closing INR|Reserve INR|Coverage months|Budget INR",
                    [
                        [
                            x[k]
                            for k in (
                                "month",
                                "expenses",
                                "income",
                                "capacity",
                                "closing",
                                "reserve",
                                "coverage",
                                "budget",
                            )
                        ]
                        for x in f["months"]
                    ],
                    "Forecast only. Capacity is positive cash flow after scheduled outflows. Missing history is not zero.",
                    True,
                ),
                table(
                    "Projected risks",
                    "Month|Warning|Gap INR",
                    [[x["month"], x["label"], x["gap"]] for x in f["alerts"]],
                    "Warnings can overlap. Missing projections or disabled alerts can hide risks.",
                ),
                table(
                    "Projected goals",
                    "Goal|Target date|At planned rate|Forecast completion",
                    [
                        [g[k] for k in ("name", "deadline", "planned", "eta")]
                        for g in f["goals"]
                    ],
                ),
                table(
                    "Forecast validation",
                    "Series|Method|Months|Checks|MAE INR|RMSE INR|WAPE %",
                    models,
                    "Uses consecutive closed months. Three allow an exploratory median. From four, compare models on held-out months. Absolute, root mean squared and weighted percentage errors describe history, not guaranteed accuracy.",
                ),
            ]
        )
    return tables


def highlights(blocks):
    """Pull headline figures from the same rows used by both exports."""
    cards = {}
    for block in blocks:
        rows = block["rows"]
        if not rows:
            continue
        title = block["title"]
        if title == "Current financial position":
            cards.update({label + " INR": amount for label, amount in rows[-3:]})
        elif title == "Budget performance":
            row = rows[-1]
            cards["Budget " + row[0].strftime("%m/%Y") + " INR"] = row[1]
            cards["Same month spent INR"] = row[2]
            cards["Same month used %"] = row[4]
        elif title == "Savings goals":
            cards["Goal targets INR"] = sum((r[1] for r in rows), ZERO)
            cards["Goal allocations INR"] = sum((r[2] for r in rows), ZERO)
        elif title == "Emergency reserve":
            cards["Reserve funded INR"] = rows[0][0]
        elif title == "Loan balances":
            cards["Outstanding INR"] = sum((r[2] for r in rows), ZERO)
            cards["Principal repaid INR"] = sum((r[5] for r in rows), ZERO)
            cards["Interest paid INR"] = sum((r[6] for r in rows), ZERO)
        elif title == "Projected cash flow":
            cards["Next month income INR"] = rows[0][2]
            cards["Next month expense INR"] = rows[0][1]
            cards["Projected end cash INR"] = rows[-1][4]
    return cards


def reconciliation(bank, rows, scope, cards):
    groups = defaultdict(list)
    for t in rows:
        if t.kind == "transfer":
            label = (
                "Card repayments"
                if bank[t.destination].kind == "credit"
                else "Transfers from cards"
                if bank[t.account].kind == "credit"
                else "Account transfers"
            )
        elif t.principal is not None:
            label = "Loan payments"
        elif bank[t.account].kind == "credit":
            label = "Card " + t.kind + " postings"
        else:
            label = {
                "income": "Income received",
                "expense": "Liquid expenses",
                "refund": "Posted refunds",
            }[t.kind]
        groups[label].append(t)
    lines = []
    for label, group in groups.items():
        values = totals(bank, group, scope)
        economic_value = values["Economic surplus INR"]
        cash = values["Net cash flow INR"]
        lines.append([label, economic_value, cash - economic_value, cash])
    surplus = cards["Economic surplus INR"]
    flow = cards["Net cash flow INR"]
    lines.append(["Total", surplus, flow - surplus, flow])
    note = "Income less gross economic expenses plus refunds gives surplus. Add adjustments to reach filtered liquid cash flow. Card purchases affect surplus when posted."
    if "Loan payments" in groups:
        from app.budgets.service import inr

        principal = sum((t.principal for t in groups["Loan payments"]), ZERO)
        interest = sum((t.interest or ZERO for t in groups["Loan payments"]), ZERO)
        note += f" Principal INR {inr(principal)} reduces debt. Interest INR {inr(interest)} is included in expenses."
    return table(
        "Surplus to cash flow",
        "Matched activity|Economic INR|Adjustment INR|Liquid INR",
        lines,
        note,
    )
