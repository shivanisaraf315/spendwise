from decimal import Decimal
from typing import Literal
from uuid import UUID

from app.identity.authentication import Owner
from app.ledger.repository import repository
from fastapi import APIRouter, Query, Request
from fastapi.encoders import jsonable_encoder

from . import repository as store
from .schemas import Allocation, Goal, Loan, Payment, Reserve
from .service import loan_summary
from .tables import goals, loans

router = APIRouter(prefix="/api/v1/planning", tags=["Planning"])


def encode(data):
    return jsonable_encoder(data, custom_encoder={Decimal: lambda x: format(x, "f")})


@router.get("")
def overview(request: Request, owner: Owner):
    with repository(request, owner) as repo:
        return encode(store.overview(repo))


@router.post("/calculator")
def calculator(body: Loan, owner: Owner):
    store.check(body.rate is not None, 422)
    return encode(loan_summary(body, []))


@router.put("/goals/{key}")
def goal(
    key: UUID, body: Goal, request: Request, owner: Owner, revision: int = Query(ge=0)
):
    with repository(request, owner) as repo:
        store.check(body.target >= store.allocation_total(repo, key))
        store.change(repo, goals, key, revision, **body.model_dump())


@router.put("/goals/{key}/allocations/{event}")
def allocate(
    key: UUID,
    event: UUID,
    body: Allocation,
    request: Request,
    owner: Owner,
    revision: int = Query(gt=0),
):
    with repository(request, owner) as repo:
        store.move(repo, key, revision, event, body)


@router.put("/reserve")
def reserve(body: Reserve, request: Request, owner: Owner, revision: int = Query(ge=0)):
    with repository(request, owner) as repo:
        store.configure(repo, body, revision)


@router.put("/loans/{key}")
def loan(
    key: UUID, body: Loan, request: Request, owner: Owner, revision: int = Query(ge=0)
):
    with repository(request, owner) as repo:
        if revision:
            old = store.get(repo, loans, key, revision)
            if store.history(repo, store.payments, "loan", key):
                store.check(
                    all(
                        old[k] == v for k, v in body.model_dump().items() if k != "name"
                    )
                )
        store.change(repo, loans, key, revision, **body.model_dump())


@router.put("/loans/{key}/payments/{event}")
def pay(
    key: UUID,
    event: UUID,
    body: Payment,
    request: Request,
    owner: Owner,
    revision: int = Query(gt=0),
):
    with repository(request, owner) as repo:
        store.repay(repo, key, revision, event, body)


@router.delete("/{resource}/{key}")
def archive(
    resource: Literal["loans", "goals"],
    key: UUID,
    request: Request,
    owner: Owner,
    revision: int = Query(gt=0),
):
    with repository(request, owner) as repo:
        if resource == "loans":
            old = store.get(repo, loans, key, revision)
            paid = store.history(repo, store.payments, "loan", key)
            store.check(not paid or not loan_summary(old, paid)["outstanding"])
        store.change(
            repo, goals if resource == "goals" else loans, key, revision, archived=True
        )


@router.get("/summary")
def summary(request: Request, owner: Owner):
    with repository(request, owner) as repo:
        return encode(store.summary(repo))
