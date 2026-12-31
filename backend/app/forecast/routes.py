from app.identity.authentication import Owner
from app.ledger.repository import repository
from app.planning.routes import encode
from fastapi import APIRouter, HTTPException, Request

from .repository import snapshot
from .service import forecast

router = APIRouter(prefix="/api/v1/forecast", tags=["Forecasts"])


@router.get("")
def outlook(request: Request, owner: Owner, horizon: int = 3):
    if horizon not in (1, 3, 6):
        raise HTTPException(422)
    with repository(request, owner) as repo:
        plan = snapshot(repo)
    return encode(forecast(plan, horizon))
