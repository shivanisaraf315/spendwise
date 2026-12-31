from datetime import date
from typing import Literal
from uuid import UUID

from app.ledger.service import Money, Name, Record
from pydantic import Field


class Amount(Record):
    amount: Money = Field(gt=0)


class Limit(Amount):
    category: UUID


class Budget(Amount):
    month: date
    limits: list[Limit] = Field(max_length=500)


class Bill(Amount):
    account: UUID
    category: UUID
    name: Name
    notes: str = Field(default="", max_length=300, pattern=r"^[^\x00-\x1f]*$")
    frequency: Literal["monthly", "weekly", "quarterly", "yearly"]
    start: date
    anchor: date
    until: date | None = None
    reminder: int = Field(default=3, ge=0, le=90)
    paused: bool = False


class Action(Record):
    due: date
    action: Literal["skip", "link", "record"]
    entry: UUID | None = None
    confirmed: bool = False


class Preferences(Record):
    early: int = Field(default=80, gt=0)
    near: int = Field(default=90, lt=100)
    budget: bool = True
    payments: bool = True
    planning: bool = True
