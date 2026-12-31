from uuid import UUID

from app.identity.authentication import Owner
from app.ledger.repository import repository
from app.planning.routes import encode
from fastapi import APIRouter, HTTPException, Request

from . import repository as store
from .schemas import Purchase
from .service import evaluate, prepare

router = APIRouter(prefix="/api/v1/purchases", tags=["Purchase simulator"])


@router.get("")
def workspace(request: Request, owner: Owner):
    with repository(request, owner) as repo:
        snapshot = store.snapshot(repo)
        snapshot.pop("dated")
        return encode({**snapshot, "saved": store.saved(repo)})


@router.post("/evaluate")
def simulate(body: Purchase, request: Request, owner: Owner):
    with repository(request, owner) as repo:
        snapshot = store.snapshot(repo)
    try:
        return encode(evaluate(body, snapshot))
    except LookupError as exc:
        raise HTTPException(404) from exc
    except ValueError as exc:
        raise HTTPException(422) from exc


@router.put("/saved/{key}")
def save(key: UUID, body: Purchase, request: Request, owner: Owner):
    with repository(request, owner) as repo:
        try:
            context = prepare(body, store.snapshot(repo))
        except LookupError as exc:
            raise HTTPException(404) from exc
        except ValueError as exc:
            raise HTTPException(422) from exc
        store.save(repo, key, body, encode(context))


@router.delete("/saved/{key}")
def delete(key: UUID, request: Request, owner: Owner):
    with repository(request, owner) as repo:
        store.remove(repo, key)
