from uuid import UUID

from app.identity.authentication import Owner
from app.ledger.repository import repository
from app.planning.routes import encode
from app.purchases import repository as store
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse

from .events import InvalidShock
from .schemas import Scenario
from .service import evaluate
from .tables import scenarios

router = APIRouter(prefix="/api/v1/stress", tags=["Financial stress test"])


@router.get("")
def workspace(request: Request, owner: Owner):
    with repository(request, owner) as repo:
        s = store.snapshot(repo)
        return encode(
            {
                k: s[k]
                for k in (
                    "today",
                    "values",
                    "sources",
                    "warnings",
                    "accounts",
                    "cards",
                    "tracked",
                    "allocated",
                    "goals",
                    "designated",
                )
            }
            | {"saved": store.saved(repo, scenarios)}
        )


def calculate(body, s):
    try:
        return evaluate(body, s)
    except LookupError as exc:
        raise HTTPException(404) from exc
    except InvalidShock as exc:
        return JSONResponse({"message": str(exc)}, 422)
    except ValueError as exc:
        raise HTTPException(422) from exc


@router.post("/evaluate")
def project(body: Scenario, request: Request, owner: Owner):
    with repository(request, owner) as repo:
        s = store.snapshot(repo)
    result = calculate(body, s)
    return result if isinstance(result, JSONResponse) else encode(result)


@router.put("/saved/{key}")
def save(key: UUID, body: Scenario, request: Request, owner: Owner):
    with repository(request, owner) as repo:
        result = calculate(body, store.snapshot(repo))
        if isinstance(result, JSONResponse):
            return result
        if result["context"]["missing"]:
            raise HTTPException(422)
        store.save(repo, key, body, encode(result["context"]), scenarios)


@router.delete("/saved/{key}")
def remove(key: UUID, request: Request, owner: Owner):
    with repository(request, owner) as repo:
        store.remove(repo, key, scenarios)
