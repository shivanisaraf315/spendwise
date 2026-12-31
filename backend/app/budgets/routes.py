from datetime import date
from typing import Literal
from uuid import UUID, uuid4

from app.identity.authentication import Owner
from app.ledger.repository import repository
from app.ledger.service import Entry
from app.ledger.tables import accounts, categories, transactions
from app.planning.repository import change, check, get, today
from app.planning.routes import encode
from fastapi import APIRouter, Query, Request
from sqlalchemy.dialects.postgresql import insert

from .repository import owned, workspace
from .schemas import Action, Bill, Budget, Preferences
from .service import next_due
from .tables import alerts, bills, budgets, events, limits, prefs

router = APIRouter(prefix="/api/v1/budgets", tags=["Budgets"])


def period(month):
    check(month.day == 1 and 1900 <= month.year <= 9900, 422)


@router.get("")
def overview(
    request: Request, owner: Owner, month: date | None = None, compact: bool = False
):
    if month:
        period(month)
    with repository(request, owner) as repo:
        return encode(workspace(repo, month, compact))


def validate_categories(repo, keys):
    cats = repo.rows(categories)
    check(
        all(
            k in cats and cats[k].kind == "expense" and not cats[k].archived
            for k in keys
        ),
        422,
    )


@router.put("/months/{key}")
def save(
    request: Request, owner: Owner, key: UUID, body: Budget, revision: int = Query(ge=0)
):
    period(body.month)
    keys = {r.category for r in body.limits}
    check(len(keys) == len(body.limits), 422)
    with repository(request, owner) as repo:
        validate_categories(repo, keys)
        if revision:
            check(get(repo, budgets, key, revision).month == body.month)
        change(repo, budgets, key, revision, month=body.month, amount=body.amount)
        repo.conn.execute(
            limits.delete().where(limits.c.uid == repo.uid, limits.c.budget == key)
        )
        if keys:
            repo.conn.execute(
                limits.insert(),
                [dict(uid=repo.uid, budget=key, **r.model_dump()) for r in body.limits],
            )


@router.delete("/{group}/{key}")
def archive(
    request: Request,
    owner: Owner,
    group: Literal["months", "bills"],
    key: UUID,
    revision: int = Query(gt=0),
):
    with repository(request, owner) as repo:
        change(
            repo, budgets if group == "months" else bills, key, revision, archived=True
        )


@router.put("/bills/{key}")
def bill(
    request: Request, owner: Owner, key: UUID, body: Bill, revision: int = Query(ge=0)
):
    check(
        1900 <= body.start.year
        and body.start <= body.anchor
        and body.anchor.year <= 9900
        and (not body.until or body.anchor <= body.until),
        422,
    )
    with repository(request, owner) as repo:
        validate_categories(repo, [body.category])
        bank = repo.rows(accounts)
        check(body.account in bank and not bank[body.account].archived, 422)
        change(repo, bills, key, revision, **body.model_dump())


@router.post("/bills/{key}")
def handle(
    request: Request, owner: Owner, key: UUID, body: Action, revision: int = Query(gt=0)
):
    with repository(request, owner) as repo:
        b = get(repo, bills, key, revision)
        rows = owned(repo, events)
        check(
            not b.paused
            and body.due == next_due(b, {r.due for r in rows if r.bill == key})
        )
        entry = body.entry
        check((body.action == "link") == bool(entry), 422)
        if entry:
            t = next((t for t in repo.entries() if t.id == entry), None)
            check(
                t
                and t.kind == "expense"
                and t.account == b.account
                and t.category == b.category
                and t.interest is None
                and t.date >= b.start,
                422,
            )
        if body.action == "record":
            check(body.confirmed and today(repo) >= b.start, 422)
            entry = uuid4()
            data = Entry(
                kind="expense",
                account=b.account,
                category=b.category,
                date=today(repo).isoformat(),
                amount=str(b.amount),
                description=b.name,
            )
            repo.save(transactions, entry, 0, data.model_dump())
        repo.conn.execute(
            events.insert().values(uid=repo.uid, bill=key, due=body.due, entry=entry)
        )
        change(repo, bills, key, revision, paused=False)


@router.put("/preferences")
def preferences(request: Request, owner: Owner, body: Preferences):
    check(body.early < body.near, 422)
    with repository(request, owner) as repo:
        data = body.model_dump()
        repo.conn.execute(
            insert(prefs)
            .values(uid=repo.uid, **data)
            .on_conflict_do_update(index_elements=["uid"], set_=data)
        )


@router.post("/notifications/{action}")
def notification(
    request: Request,
    owner: Owner,
    action: Literal["read", "dismiss", "all", "ignore"],
    key: UUID | None = None,
):
    with repository(request, owner) as repo:
        stmt = alerts.update().where(alerts.c.uid == repo.uid)
        if action == "ignore":
            check(any(t.id == key for t in repo.entries()), 404)
            repo.conn.execute(
                insert(alerts)
                .values(
                    uid=repo.uid,
                    id=uuid4(),
                    event=f"ignore:{key}",
                    message="",
                    path="",
                    seen=True,
                    dismissed=True,
                    archived=True,
                )
                .on_conflict_do_nothing()
            )
            return
        if action != "all":
            stmt = stmt.where(alerts.c.id == key)
        count = repo.conn.execute(
            stmt.values(
                **({"dismissed": True} if action == "dismiss" else {"seen": True})
            )
        ).rowcount
        check(count or action == "all", 404)
