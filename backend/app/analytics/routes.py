from datetime import date, datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID
from zoneinfo import ZoneInfo

from app.identity.authentication import Owner
from app.ledger.repository import repository
from app.ledger.tables import accounts, categories
from fastapi import APIRouter, HTTPException, Request
from fastapi.encoders import jsonable_encoder

from .repository import aggregates, daily_activity
from .service import dates, month, report

router = APIRouter(prefix="/api/v1", tags=["Analytics"])


@router.get("/analytics")
def analytics(
    request: Request,
    owner: Owner,
    period: Literal["month", "last", "three", "six", "year", "all", "custom"] = "month",
    start: date | None = None,
    end: date | None = None,
    account: UUID | None = None,
    category: UUID | None = None,
):
    with repository(request, owner) as repo:
        now = datetime.now(ZoneInfo(repo.timezone))
        try:
            bounds = dates(period, now.date(), start, end)
        except ValueError as exc:
            raise HTTPException(422) from exc
        bank = repo.rows(accounts)
        cats = repo.rows(categories)
        if (account and account not in bank) or (category and category not in cats):
            raise HTTPException(404)
        rows, recent = aggregates(repo, *bounds, account, category)
        daily = daily_activity(
            repo, min(bounds[0], month(bounds[1], -1)), bounds[1], account, category
        )
    result = report(bank, cats, rows, recent, period, bounds, account, category, daily)
    return jsonable_encoder(
        dict(**result, today=now.date(), hour=now.hour), custom_encoder={Decimal: str}
    )
