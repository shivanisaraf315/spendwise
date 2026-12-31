from datetime import date
from decimal import Decimal
from typing import Literal
from uuid import UUID

from app.ledger.service import Name
from app.planning.schemas import Input, Money
from pydantic import Field, field_validator, model_validator


class Assumptions(Input):
    income: Money | None = None
    essential: Money | None = None
    discretionary: Money | None = None
    debt: Money | None = None
    reserve: Money | None = None
    months: int | None = Field(default=None, ge=0, le=120)
    liquid: Money | None = None


class Purchase(Input):
    name: Name
    category: Name
    priority: Literal["essential", "planned", "optional"]
    price: Money = Field(gt=0)
    planned: date
    account: UUID | None = None
    goal: UUID | None = None
    method: Literal["cash", "emi", "split"]
    rate: Decimal | None = Field(default=None, ge=0, le=1000, decimal_places=4)
    term: int | None = Field(default=None, ge=1, le=600)
    down: Money = Decimal("0.00")
    fee: Money = Decimal("0.00")
    charges: Money = Decimal("0.00")
    horizon: int = Field(default=24, ge=1, le=120)
    buffer: Money = Decimal("0.00")
    dti_limit: Decimal | None = Field(default=None, gt=0, le=100, decimal_places=2)
    overrides: Assumptions = Field(default_factory=Assumptions)

    @field_validator("planned", mode="before")
    @classmethod
    def calendar_date(cls, v):
        if not isinstance(v, str) or len(v) != 10:
            raise ValueError
        return date.fromisoformat(v)

    @model_validator(mode="after")
    def validate_terms(self):
        if (self.rate is None) != (self.term is None):
            raise ValueError
        if self.term is None and (self.method != "cash" or self.fee or self.down):
            raise ValueError
        if (
            self.down >= self.price
            or (self.method == "split" and not self.down)
            or (self.method == "emi" and self.down)
        ):
            raise ValueError
        return self
