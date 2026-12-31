from datetime import date
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from app.ledger.service import Name
from app.planning.schemas import Input, Money
from app.planning.service import ZERO
from app.purchases.schemas import Assumptions
from pydantic import Field, field_validator, model_validator

Percent = Annotated[Decimal, Field(ge=0, le=100, decimal_places=2)]
Signed = Annotated[Decimal, Field(max_digits=16, decimal_places=2)]
Duration = Annotated[int, Field(ge=1, le=120)]


class Event(Input):
    kind: Literal["job", "salary", "medical", "rent", "family", "emi", "custom"]
    name: Name
    start: date
    months: Duration | None
    source: Money | None = None
    percent: Percent | None = None
    fixed: Money | None = None
    severance: Money = ZERO
    replacement: Money = ZERO
    resumed: Money | None = None
    once: Money = ZERO
    recurring: Signed = ZERO
    refund: Money = ZERO
    received: date | None = None
    current: Money | None = None
    principal: Money | None = None
    rate: Decimal | None = Field(default=None, ge=0, le=1000, decimal_places=4)
    income: Signed = ZERO
    debt: Signed = ZERO

    @field_validator("start", "received", mode="before")
    @classmethod
    def iso(cls, v):
        if v is None:
            return v
        if not isinstance(v, str) or len(v) != 10:
            raise ValueError
        return date.fromisoformat(v)

    @model_validator(mode="after")
    def valid(self):
        allowed = {
            "job": "source percent replacement resumed severance",
            "salary": "percent fixed",
            "medical": "once recurring refund received",
            "family": "once recurring",
            "rent": "current percent fixed",
            "emi": "principal rate debt",
            "custom": "once recurring income debt",
        }
        if any(
            getattr(self, k) is not None
            for k in self.model_fields_set
            - {"kind", "name", "start", "months"}
            - set(allowed[self.kind].split())
        ):
            raise ValueError
        if self.months is None and self.kind not in ("salary", "rent", "custom"):
            raise ValueError
        if self.kind in ("salary", "rent") and (
            bool(self.percent) == bool(self.fixed)
            or self.percent is not None
            and self.fixed is not None
        ):
            raise ValueError
        if self.kind == "rent" and (
            self.current is None or self.percent and not self.current
        ):
            raise ValueError
        if self.kind == "job" and (not self.percent or self.source == 0):
            raise ValueError
        if self.kind == "emi" and (
            bool(self.principal) == bool(self.debt)
            or self.debt < 0
            or bool(self.principal) != (self.rate is not None)
        ):
            raise ValueError
        if self.kind in ("family", "medical") and (
            self.recurring < 0 or not (self.once or self.recurring)
        ):
            raise ValueError
        if self.kind == "custom" and not any(
            (self.once, self.recurring, self.income, self.debt)
        ):
            raise ValueError
        if (
            bool(self.refund) != bool(self.received)
            or self.received
            and (
                self.received < self.start
                or self.refund > self.once + self.recurring * self.months
            )
        ):
            raise ValueError
        return self


class Adjustment(Input):
    cut: Percent = ZERO
    saving: Money = ZERO
    freelance: Money = ZERO
    bonus: Money = ZERO
    months: Duration | None = None
    pause: set[UUID] = Field(default_factory=set, max_length=100)
    release: set[UUID] = Field(default_factory=set, max_length=100)


class Scenario(Input):
    name: Name
    horizon: Duration = 12
    events: list[Event] = Field(min_length=1, max_length=12)
    alternative: list[Event] | None = Field(default=None, min_length=1, max_length=12)
    overrides: Assumptions = Field(default_factory=Assumptions)
    designated: Money | None = None
    buffer: Money = ZERO
    adjustment: Adjustment = Field(default_factory=Adjustment)
