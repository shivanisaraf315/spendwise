from datetime import date
from decimal import Decimal
from typing import Literal
from uuid import UUID

from app.identity.authentication import Owner
from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.encoders import jsonable_encoder

from .repository import repository
from .service import Account, Category, Entry, calculate
from .tables import accounts, categories, transactions

router = APIRouter(prefix="/api/v1", tags=["Ledger"])


@router.put("/accounts/{key}")
def account(
    request: Request,
    owner: Owner,
    key: UUID,
    body: Account,
    revision: int = Query(ge=0),
):
    with repository(request, owner) as repo:
        return repo.save(accounts, key, revision, body.model_dump())


@router.put("/categories/{key}")
def category(
    request: Request,
    owner: Owner,
    key: UUID,
    body: Category,
    revision: int = Query(ge=0),
):
    with repository(request, owner) as repo:
        return repo.save(categories, key, revision, body.model_dump())


@router.put("/transactions/{key}")
def entry(
    request: Request, owner: Owner, key: UUID, body: Entry, revision: int = Query(ge=0)
):
    with repository(request, owner) as repo:
        return repo.save(transactions, key, revision, body.model_dump())


@router.delete("/{resource}/{key:uuid}")
def remove(
    request: Request,
    owner: Owner,
    resource: Literal["accounts", "categories", "transactions"],
    key: UUID,
    revision: int = Query(gt=0),
):
    with repository(request, owner) as repo:
        return repo.save(
            {
                "accounts": accounts,
                "categories": categories,
                "transactions": transactions,
            }[resource],
            key,
            revision,
        )


def public(row):
    return {
        k: v for k, v in row.items() if k not in ("uid", "created_at", "updated_at")
    }


@router.get("/ledger")
def ledger(
    request: Request,
    owner: Owner,
    page: int = Query(1, ge=1),
    q: str = Query("", max_length=100),
    account: UUID | None = None,
    category: UUID | None = None,
    uncategorized: bool = False,
    kind: Literal["income", "expense", "refund", "transfer", "spending"] | None = None,
    start: date | None = None,
    end: date | None = None,
    sort: Literal["newest", "oldest", "highest", "lowest"] = "newest",
):
    if start and end and start > end:
        raise HTTPException(422)
    with repository(request, owner) as repo:
        repo.defaults()
        bank = repo.rows(accounts)
        cats = repo.rows(categories)
        entries = repo.entries()
    refunded = {}
    for t in entries:
        if t.original:
            refunded[t.original] = refunded.get(t.original, 0) + t.amount
    matches = [
        t
        for t in entries
        if (not account or account in (t.account, t.destination))
        and (not category or category == t.category)
        and (
            not uncategorized
            or (t.category is None and t.kind in ("expense", "refund"))
        )
        and (
            not kind
            or kind == t.kind
            or (kind == "spending" and t.kind in ("expense", "refund"))
        )
        and (not start or t.date >= start)
        and (not end or t.date <= end)
        and q.casefold()
        in " ".join(
            [
                t.description,
                t.external_id or "",
                bank[t.account].name,
                bank[t.destination].name if t.destination else "",
                cats[t.category].name if t.category else "",
                t.kind,
            ]
        ).casefold()
    ]
    # Totals cover every match. Only the selected account's transfer leg affects its cash flow.
    balances, summary = calculate(bank, matches, account=account)
    if len(matches) != len(entries):
        # Closing balances still include all activity through the requested end date.
        balances, _ = calculate(bank, entries, end=end)
    matches.sort(
        key=lambda t: (t.amount if sort in ("highest", "lowest") else t.date, t.id),
        reverse=sort in ("highest", "newest"),
    )
    return jsonable_encoder(
        {
            "accounts": [
                dict(public(a), balance=balances[a.id]) for a in bank.values()
            ],
            "categories": [public(c) for c in cats.values()],
            "summary": summary,
            "count": len(matches),
            "transactions": [
                dict(
                    public(t),
                    remaining=t.amount - refunded.get(t.id, 0)
                    if t.kind == "expense"
                    else None,
                )
                for t in matches[(page - 1) * 10 : page * 10]
            ],
        },
        custom_encoder={Decimal: str},
    )
