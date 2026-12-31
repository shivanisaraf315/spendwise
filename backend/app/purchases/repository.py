from statistics import median

import sqlalchemy as sa
from app.identity.tables import profiles
from app.ledger.service import calculate
from app.ledger.tables import categories
from app.planning.repository import funds, today
from app.planning.service import ZERO, cash, goal_summary, loan_summary, shift
from app.planning.tables import allocations, goals, loans, payments, reserves
from fastapi import HTTPException

from .tables import scenarios as purchase_table


def baseline(entries, cats, day, profile):
    # Exclude the open month. Transfers and linked payments never enter recurring spending.
    months = [shift(day.replace(day=1), i) for i in range(-3, 0)]
    groups = {m: [] for m in months}
    for t in entries:
        month = t.date.replace(day=1)
        if month in groups and t.kind != "transfer" and t.interest is None:
            groups[month].append(t)
    values = {}
    sources = {}
    warnings = []
    for key in ("income", "essential", "discretionary"):
        series = []
        for rows in groups.values():
            subset = [
                t
                for t in rows
                if (t.kind == "income" and key == "income")
                or (
                    t.kind != "income"
                    and t.category
                    and cats[t.category].classification == key
                )
            ]
            if subset:
                series.append(
                    max(
                        ZERO,
                        sum(
                            (
                                -t.amount if t.kind == "refund" else t.amount
                                for t in subset
                            ),
                            ZERO,
                        ),
                    )
                )
        unclassified = key != "income" and any(
            t.kind != "income"
            and (not t.category or not cats[t.category].classification)
            for rows in groups.values()
            for t in rows
        )
        if len(series) == 3 and not unclassified:
            values[key] = cash(median(series))
            sources[key] = "Three-month ledger median"
            if len(set(series)) > 1:
                warnings.append(
                    key.capitalize()
                    + " varied by month. Check the median against one-time entries."
                )
        else:
            values[key] = profile[key]
            sources[key] = "Profile estimate" if profile[key] is not None else "Missing"
            if unclassified and key == "essential":
                warnings.append(
                    "Unclassified purchases prevent a reliable spending split. Review both expense estimates."
                )
    return values, sources, warnings, months[0]


def snapshot(repo):
    day = today(repo)
    bank, entries, liquid, allocated = funds(repo)
    balances, actual = calculate(bank, entries, day.replace(day=1), day)
    profile = (
        repo.conn.execute(profiles.select().where(profiles.c.uid == repo.uid))
        .mappings()
        .one()
    )
    values, sources, warnings, start = baseline(
        entries, repo.rows(categories), day, profile
    )
    accounts = [
        {"id": a.id, "name": a.name, "balance": balances[a.id]}
        for a in bank.values()
        if a.kind != "credit" and not a.archived
    ]
    cards = sum(
        (max(ZERO, balances[a.id]) for a in bank.values() if a.kind == "credit"), ZERO
    )
    values["liquid"] = liquid if accounts else profile.savings
    sources["liquid"] = (
        "Active accounts"
        if accounts
        else "Profile estimate"
        if profile.savings is not None
        else "Missing"
    )
    records = list(repo.rows(allocations).values())
    plans = []
    for g in repo.rows(goals).values():
        if g.archived:
            continue
        assigned = sum((a.amount for a in records if a.goal == g.id), ZERO)
        plans.append(
            {
                "id": g.id,
                "name": g.name,
                "monthly": g.monthly,
                "deadline": g.deadline,
                **goal_summary(g, assigned, day),
            }
        )
    settings = (
        repo.conn.execute(reserves.select().where(reserves.c.uid == repo.uid))
        .mappings()
        .first()
    )
    paid = list(repo.rows(payments).values())
    contracts = repo.rows(loans)
    dated = []
    releases = []
    recurring = ZERO
    for loan in contracts.values():
        if loan.archived:
            continue
        state = loan_summary(
            loan,
            sorted((p for p in paid if p.loan == loan.id), key=lambda p: p.sequence),
        )
        if not state["due"]:
            continue
        payment = state["due_amount"] if state["count"] == 1 else state["emi"]
        recurring += payment
        if state["schedule"]:
            dated.extend((row["date"], row["amount"]) for row in state["schedule"])
        else:
            warnings.append(
                "An unknown-rate loan uses its contractual payment and reported remaining term."
            )
            dated.extend(
                (
                    shift(loan.start, loan.tenure - state["count"] + i),
                    state["emi"] if i else state["due_amount"],
                )
                for i in range(max(1, state["count"]))
            )
        releases.append((dated[-1][0], payment))
    if contracts:
        values["debt"] = recurring
        sources["debt"] = "Tracked loans"
    else:
        values["debt"] = profile.debt
        sources["debt"] = "Profile estimate" if profile.debt is not None else "Missing"
    if settings:
        for key in ("essential", "debt"):
            if settings[key] is not None:
                values[key] = (
                    max(settings[key], recurring) if key == "debt" else settings[key]
                )
                sources[key] = (
                    "Reserve estimate"
                    if key != "debt" or settings[key] >= recurring
                    else "Tracked loans"
                )
    values["months"] = settings.months if settings else 0
    values["reserve"] = settings.target if settings else profile.reserve
    sources["months"] = "Emergency plan" if settings else "Fixed target only"
    sources["reserve"] = (
        "Emergency plan"
        if settings
        else "Profile estimate"
        if profile.reserve is not None
        else "Missing"
    )
    return {
        "today": day,
        "start": start,
        "profile_date": profile.as_of,
        "values": values,
        "sources": sources,
        "warnings": warnings,
        "accounts": accounts,
        "cards": cards,
        "goals": plans,
        "allocated": allocated,
        "designated": settings.designated if settings else ZERO,
        "fixed": bool(settings and settings.target),
        "tracked": recurring,
        "dated": dated,
        "releases": releases,
        "actual": actual,
    }


def saved(repo, scenarios=purchase_table):
    return [
        dict(r)
        for r in repo.conn.execute(
            sa.select(
                scenarios.c.id,
                scenarios.c.inputs,
                scenarios.c.assumptions,
                scenarios.c.created_at,
            )
            .where(scenarios.c.uid == repo.uid)
            .order_by(scenarios.c.created_at.desc())
        ).mappings()
    ]


def save(repo, key, body, assumptions, scenarios=purchase_table):
    repo.conn.execute(
        scenarios.insert().values(
            uid=repo.uid,
            id=key,
            inputs=body.model_dump(
                mode="json", exclude_unset=scenarios is not purchase_table
            ),
            assumptions=assumptions,
        )
    )


def remove(repo, key, scenarios=purchase_table):
    if not repo.conn.execute(
        scenarios.delete().where(scenarios.c.uid == repo.uid, scenarios.c.id == key)
    ).rowcount:
        raise HTTPException(404)
