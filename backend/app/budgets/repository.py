from collections import defaultdict
from uuid import uuid4

from app.ledger.routes import public
from app.ledger.tables import accounts, categories
from app.planning import repository as planning
from app.planning.service import ZERO, shift
from sqlalchemy import func, select

from .schemas import Preferences
from .service import economic, next_due, occurrence, report, risks
from .tables import alerts, bills, budgets, events, limits, prefs


def owned(repo, table):
    return (
        repo.conn.execute(table.select().where(table.c.uid == repo.uid))
        .mappings()
        .all()
    )


def update(repo, table, key, **values):
    repo.conn.execute(
        table.update()
        .where(table.c.uid == repo.uid, table.c.id == key)
        .values(**values)
    )


def reconcile(repo, active, stored):
    existing = {a.event: a for a in stored if not a.event.startswith("ignore:")}
    changed = False
    for event, a in existing.items():
        if event not in active and not a.archived:
            changed = True
            update(repo, alerts, a.id, archived=True)
    for event, (message, path) in active.items():
        a = existing.get(event)
        values = {"message": message, "path": path}
        if not a or a.archived:
            changed = True
            values.update(seen=False, dismissed=False, archived=False)
            if not a:
                repo.conn.execute(
                    alerts.insert().values(
                        uid=repo.uid, id=uuid4(), event=event, **values
                    )
                )
            else:
                update(repo, alerts, a.id, created_at=func.now(), **values)
        elif a.message != message:
            changed = True
            update(repo, alerts, a.id, **values)
    return [
        dict(public(a), timestamp=a.created_at)
        for a in sorted(
            owned(repo, alerts) if changed else stored,
            key=lambda a: a.created_at,
            reverse=True,
        )
        if not a.dismissed and not a.archived
    ]


def suggestions(stored, entries, definitions, linked):
    groups = defaultdict(list)
    ignored = {a.event for a in stored}
    known = {(b.account, b.category, b.name.casefold()) for b in definitions}
    for t in entries:
        key = (t.account, t.category, t.description.casefold())
        if (
            t.kind == "expense"
            and t.interest is None
            and t.category
            and 0 < len(t.description) <= 80
            and t.id not in linked
            and key not in known
        ):
            groups[key].append(t)
    for rows in groups.values():
        if len(rows) < 3:
            continue
        a, b, c = sorted(rows, key=lambda t: t.date)[-3:]
        if f"ignore:{c.id}" in ignored:
            continue
        for freq in ("weekly", "monthly", "quarterly", "yearly"):
            if (
                occurrence(a.date, freq, 1) == b.date
                and occurrence(a.date, freq, 2) == c.date
            ):
                yield {
                    "id": c.id,
                    "account": c.account,
                    "category": c.category,
                    "name": c.description,
                    "frequency": freq,
                    "start": a.date,
                    "anchor": occurrence(a.date, freq, 3),
                    "amount": c.amount,
                }
                break


def workspace(repo, month, compact=False, *, read_only=False):
    if not compact and not read_only:
        repo.defaults()
    has_plans = repo.conn.scalar(
        select(
            planning.goals.select().where(planning.goals.c.uid == repo.uid).exists()
            | planning.loans.select().where(planning.loans.c.uid == repo.uid).exists()
            | planning.reserves.select()
            .where(planning.reserves.c.uid == repo.uid)
            .exists()
        )
    )
    plans = (
        planning.overview(repo)
        if has_plans
        else {"today": planning.today(repo), "loans": [], "goals": [], "reserve": None}
    )
    today = plans["today"]
    current = today.replace(day=1)
    month = month or current
    settings = Preferences(
        **{k: v for row in owned(repo, prefs) for k, v in row.items() if k != "uid"}
    )
    entries = repo.entries()
    cats = repo.rows(categories)
    names = {k: v.name for k, v in cats.items()}
    bank = repo.rows(accounts) if not compact else {}
    defined = {b.month: b for b in owned(repo, budgets) if not b.archived}
    allocations = defaultdict(dict)
    for row in owned(repo, limits) if defined else []:
        allocations[row.budget][row.category] = row.amount
    records = {t.id: t for t in entries}
    linked = set()
    history = defaultdict(dict)
    definitions = owned(repo, bills)
    for row in owned(repo, events) if definitions else []:
        if row.entry and row.entry not in records:
            continue
        history[row.bill][row.due] = row.entry
        if row.entry:
            linked.add(row.entry)
    schedules = []
    for b in definitions:
        handled = history[b.id]
        due = next_due(b, handled)
        schedules.append(
            dict(
                public(b),
                due=due,
                history=[
                    {"due": d, "entry": k, "amount": records[k].amount if k else None}
                    for d, k in sorted(handled.items(), reverse=True)
                ],
            )
        )

    def compute(start):
        budget = defined.get(start)
        stop = shift(start, 1)
        planned = ZERO
        for b in definitions:
            if b.paused or b.archived or b.anchor >= stop:
                continue
            n = max(
                0,
                (start - b.anchor).days // 7
                if b.frequency == "weekly"
                else ((start.year - b.anchor.year) * 12 + start.month - b.anchor.month)
                // {"monthly": 1, "quarterly": 3, "yearly": 12}[b.frequency],
            )
            while (d := occurrence(b.anchor, b.frequency, n)) < stop:
                if (
                    d >= start
                    and (not b.until or d <= b.until)
                    and d not in history[b.id]
                ):
                    planned += b.amount
                n += 1
        return dict(
            id=budget.id if budget else None,
            revision=budget.revision if budget else 0,
            **report(
                start,
                today,
                budget.amount if budget else None,
                allocations[budget.id] if budget else {},
                names,
                entries,
                settings,
                linked,
                planned,
            ),
        )

    live = compute(current)
    stored = [] if read_only else owned(repo, alerts)
    notices = [] if read_only else reconcile(repo, risks(live, settings, plans, schedules), stored)
    result = {
        "today": today,
        "report": live if current == month else compute(month),
        "alerts": notices,
        "preferences": settings,
        "bills": sorted(
            [b for b in schedules if not b["archived"]], key=lambda b: b["due"] or today
        ),
    }
    if compact:
        return result
    spending = defaultdict(lambda: ZERO)
    for t in entries:
        spending[t.date.replace(day=1)] += economic(t)
    result.update(
        history=[
            {
                "month": m,
                "amount": b.amount,
                "spent": spending[m],
                "limits": allocations[b.id],
            }
            for m, b in sorted(defined.items(), reverse=True)
        ],
        accounts=[
            {"id": a.id, "name": a.name} for a in bank.values() if not a.archived
        ],
        categories=[
            {"id": c.id, "name": c.name}
            for c in cats.values()
            if c.kind == "expense" and not c.archived
        ],
        eligible=[
            {
                "id": t.id,
                "description": t.description,
                "date": t.date,
                "account": t.account,
                "amount": t.amount,
                "category": t.category,
            }
            for t in entries
            if t.kind == "expense" and t.interest is None and t.id not in linked
        ],
        suggestions=list(suggestions(stored, entries, definitions, linked)),
    )
    return result
