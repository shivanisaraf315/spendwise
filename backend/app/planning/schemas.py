from datetime import date
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from app.ledger.service import Name, Record
from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, model_validator


def checked(v):
    return Record.precision(v)


Money = Annotated[
    Decimal, Field(ge=0, max_digits=16, decimal_places=2), BeforeValidator(checked)
]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Goal(Input):
    name: Name
    target: Money = Field(gt=0)
    deadline: date
    priority: Literal["high", "medium", "low"]
    monthly: Money = Decimal("0.00")


class Allocation(Input):
    amount: Money = Field(gt=0)
    action: Literal["contribute", "withdraw"]


class Reserve(Input):
    designated: Money
    months: int = Field(ge=1, le=120)
    essential: Money | None = None
    debt: Money | None = None
    monthly: Money = Decimal("0.00")
    target: Money | None = Field(default=None, gt=0)


class Loan(Input):
    name: Name
    principal: Money = Field(gt=0)
    opening: Money
    rate: Decimal | None = Field(default=None, ge=0, le=1000, decimal_places=4)
    payment: Money | None = Field(default=None, gt=0)
    tenure: int = Field(ge=1, le=600)
    remaining: int = Field(ge=1, le=600)
    start: date

    @model_validator(mode="after")
    def validate_terms(self):
        if (
            self.opening > self.principal
            or self.remaining > self.tenure
            or self.start.year > 9948
            or (self.rate is None) == (self.payment is None)
        ):
            raise ValueError
        return self


class Payment(Input):
    amount: Money = Field(gt=0)
    date: date
    account: UUID
    entry: UUID | None = None
    prepay: bool = Field(default=False, strict=True)
    interest: Money | None = None
