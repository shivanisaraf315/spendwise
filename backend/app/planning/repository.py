from datetime import datetime
from zoneinfo import ZoneInfo

import sqlalchemy as sa
from app.identity.tables import profiles
from app.ledger.routes import public
from app.ledger.service import calculate
from app.ledger.tables import accounts, categories, transactions
from fastapi import HTTPException

from .service import ZERO, goal_summary, loan_summary, reserve_summary, shift
from .tables import allocations, goals, loans, payments, reserves


def check(condition, status=409):
    if not condition:
        raise HTTPException(status)


def get(repo, table, key, version):
    row = repo.rows(table).get(key)
    check(row, 404)
    check(not row.archived and row.revision == version)
    return row


def change(repo, table, key, version, **data):
    if not version:
        repo.conn.execute(table.insert().values(uid=repo.uid, id=key, **data))
    else:
        get(repo, table, key, version)
        repo.conn.execute(
            table.update()
            .where(
                table.c.uid == repo.uid, table.c.id == key, table.c.revision == version
            )
            .values(revision=version + 1, updated_at=sa.func.now(), **data)
        )


def history(repo, table, field, key):
    return sorted(
        [p for p in repo.rows(table).values() if p[field] == key],
        key=lambda p: p.sequence if table is payments else p.created_at,
    )


def allocation_total(repo, key):
    return sum((p.amount for p in history(repo, allocations, "goal", key)), ZERO)


def active_allocations(repo):
    active = {g.id for g in repo.rows(goals).values() if not g.archived}
    return sum(
        (a.amount for a in repo.rows(allocations).values() if a.goal in active), ZERO
    )


def funds(repo):
    bank = repo.rows(accounts)
    entries = repo.entries()
    balances, _ = calculate(bank, entries)
    liquid = sum(
        (
            v
            for k, v in balances.items()
            if bank[k].kind != "credit" and not bank[k].archived
        ),
        ZERO,
    )
    allocated = active_allocations(repo)
    return bank, entries, liquid, allocated


def reserve(repo):
    return (
        repo.conn.execute(reserves.select().where(reserves.c.uid == repo.uid))
        .mappings()
        .first()
    )


def move(repo, key, version, event, body):
    goal = get(repo, goals, key, version)
    amount = body.amount if body.action == "contribute" else -body.amount
    check(0 <= allocation_total(repo, key) + amount <= goal.target)
    if amount > 0:
        _, _, liquid, allocated = funds(repo)
        choice = reserve(repo)
        check(amount <= liquid - allocated - (choice.designated if choice else 0))
    change(repo, allocations, event, 0, goal=key, amount=amount)
    change(repo, goals, key, version)


def configure(repo, body, version):
    current = reserve(repo)
    check(version == (current.revision if current else 0))
    _, _, liquid, allocated = funds(repo)
    check(
        body.designated
        <= max(ZERO, liquid - allocated, current.designated if current else ZERO)
    )
    stmt = (
        reserves.update().where(reserves.c.uid == repo.uid)
        if current
        else reserves.insert().values(uid=repo.uid)
    )
    repo.conn.execute(stmt.values(**body.model_dump(), revision=version + 1))


def today(repo):
    return datetime.now(ZoneInfo(repo.timezone)).date()


def repay(repo, key, version, event, body):
    loan = get(repo, loans, key, version)
    paid = history(repo, payments, "loan", key)
    state = loan_summary(loan, paid)
    bank = repo.rows(accounts).get(body.account)
    check(bank, 404)
    check(not bank.archived and bank.kind != "credit" and body.date <= today(repo), 422)
    entries = {t.id: t for t in repo.entries()}
    check(
        state["outstanding"] > 0
        and (not paid or entries[paid[-1].entry].date <= body.date)
    )
    if body.prepay:
        check(
            not state["partial"] and body.date < state["due"] and not body.interest, 422
        )
        interest = ZERO
    else:
        check(body.date >= state["due"] and body.amount <= state["due_amount"], 422)
        if loan.rate is None:
            check(body.interest is not None and body.interest <= body.amount, 422)
            interest = body.interest
            if state["count"] == 1 and body.amount == state["due_amount"]:
                check(body.amount - interest == state["outstanding"], 422)
        else:
            check(body.interest is None, 422)
            interest = min(state["due_interest"], body.amount)
    principal = body.amount - interest
    check(principal <= state["outstanding"], 422)
    if body.entry:
        from app.budgets.tables import events

        check(
            not repo.conn.scalar(
                sa.select(events.c.bill).where(
                    events.c.uid == repo.uid, events.c.entry == body.entry
                )
            )
        )
        entry = entries.get(body.entry)
        check(entry, 404)
        check(
            entry.account == body.account
            and entry.kind == "expense"
            and entry.amount == body.amount
            and entry.date == body.date
            and entry.interest is None
            and not any(t.original == entry.id for t in entries.values())
        )
    else:
        check(
            event not in entries
            and not any(
                t.kind == "expense"
                and t.interest is None
                and t.account == bank.id
                and t.amount == body.amount
                and t.date == body.date
                for t in entries.values()
            )
        )
        repo.save(
            transactions,
            event,
            0,
            {
                "kind": "expense",
                "date": body.date,
                "amount": body.amount,
                "account": bank.id,
                "destination": None,
                "category": None,
                "original": None,
                "description": "Loan payment · " + loan.name,
                "external_id": None,
            },
        )
    change(
        repo,
        payments,
        event,
        0,
        loan=key,
        entry=body.entry or event,
        principal=principal,
        interest=interest,
        sequence=len(paid) + 1,
        prepay=body.prepay,
    )
    change(repo, loans, key, version)


def overview(repo):
    day = today(repo)
    bank, entries, liquid, allocated = funds(repo)
    _, period = calculate(bank, entries, day.replace(day=1), day)
    profile = (
        repo.conn.execute(profiles.select().where(profiles.c.uid == repo.uid))
        .mappings()
        .one()
    )
    cats = repo.rows(categories)
    previous = shift(day.replace(day=1), -1)
    essential_rows = [
        t
        for t in entries
        if previous <= t.date < day.replace(day=1)
        and t.interest is None
        and t.category
        and cats[t.category].classification == "essential"
    ]
    actual = (
        max(ZERO, calculate(bank, essential_rows)[1]["expenses"])
        if essential_rows
        else None
    )
    settings = reserve(repo)
    goal_list = []
    moves = list(repo.rows(allocations).values())
    for goal in repo.rows(goals).values():
        rows = sorted(
            [m for m in moves if m.goal == goal.id],
            key=lambda m: m.created_at,
            reverse=True,
        )
        funded = sum((m.amount for m in rows), ZERO)
        goal_list.append(
            dict(
                **public(goal),
                **goal_summary(goal, funded, day),
                history=[
                    {
                        "amount": m.amount,
                        "date": m.created_at.astimezone(ZoneInfo(repo.timezone)).date(),
                    }
                    for m in rows
                ],
            )
        )
    loan_list = []
    records = {t.id: t for t in entries}
    paid = list(repo.rows(payments).values())
    for loan in repo.rows(loans).values():
        rows = sorted([m for m in paid if m.loan == loan.id], key=lambda m: m.sequence)
        loan_list.append(
            dict(
                **public(loan),
                **loan_summary(loan, rows),
                history=[
                    dict(
                        **public(m),
                        date=records[m.entry].date,
                        amount=records[m.entry].amount,
                    )
                    for m in rows
                ],
            )
        )
    active = [l for l in loan_list if not l["archived"] and l["outstanding"]]
    balance = sum((l["outstanding"] for l in active), ZERO)
    commitment = sum(
        (l["due_amount"] if l["count"] == 1 else l["emi"] for l in active),
        ZERO,
    )
    essential = actual if actual is not None else profile.essential
    debt = commitment if loan_list else profile.debt
    data = None
    if settings:
        data = dict(
            **{k: v for k, v in settings.items() if k != "uid"},
            **reserve_summary(
                settings,
                liquid - allocated,
                settings.essential if settings.essential is not None else essential,
                settings.debt if settings.debt is not None else debt,
            ),
        )
    designated = settings.designated if settings else ZERO
    refunded = {t.original for t in entries if t.original}
    return {
        "today": day,
        "liquid": liquid,
        "allocated": allocated,
        "available": liquid - allocated - designated,
        "surplus": period["surplus"],
        "goals": goal_list,
        "loans": loan_list,
        "outstanding": balance,
        "commitment": commitment,
        "reserve": data,
        "essential": essential,
        "debt": debt,
        "actual": actual,
        "profile_target": profile.reserve,
        "profile_date": profile.as_of,
        "accounts": [
            {"id": a.id, "name": a.name, "as_of": a.as_of}
            for a in bank.values()
            if not a.archived and a.kind != "credit"
        ],
        "debits": [
            {
                "id": t.id,
                "amount": t.amount,
                "date": t.date,
                "description": t.description,
                "account": t.account,
            }
            for t in entries
            if t.kind == "expense"
            and t.id not in refunded
            and t.interest is None
            and bank[t.account].kind != "credit"
            and not bank[t.account].archived
        ],
    }


def summary(repo):
    rows = list(repo.rows(payments).values())
    debt = ZERO
    dues = []
    for loan in repo.rows(loans).values():
        if not loan.archived:
            state = loan_summary(
                loan,
                sorted(
                    [p for p in rows if p.loan == loan.id], key=lambda p: p.sequence
                ),
            )
            debt += state["outstanding"]
            if state["due"]:
                dues.append(state["due"])
    active = [g for g in repo.rows(goals).values() if not g.archived]
    return {
        "allocated": active_allocations(repo),
        "goals": len(active),
        "outstanding": debt,
        "next": min(dues, default=None),
    }
