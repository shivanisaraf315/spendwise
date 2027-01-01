import re
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

Money = Annotated[Decimal, Field(max_digits=16, decimal_places=2)]
Name = Annotated[str, Field(min_length=1, max_length=80, pattern=r"^[^\x00-\x1f]+$")]


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    @field_validator("amount", "opening", mode="before", check_fields=False)
    @classmethod
    def precision(cls, value):
        if not isinstance(value, str) or not re.fullmatch(
            r"-?[0-9]{1,14}(?:\.[0-9]{1,2})?", value
        ):
            raise ValueError("Use a decimal string")
        return value

    @field_validator("date", "as_of", mode="before", check_fields=False)
    @classmethod
    def posted(cls, value):
        if not isinstance(value, str) or not re.fullmatch(
            r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value
        ):
            raise ValueError("Use a calendar date")
        value = date.fromisoformat(value)
        # Reject impossible dates before dispatch. The repository checks the owner's local day.
        if value > datetime.now(timezone(timedelta(hours=14))).date():
            raise ValueError("Future date")
        return value


class Account(Record):
    name: Name
    kind: Literal["bank", "cash", "wallet", "credit"]
    opening: Money
    as_of: date
    currency: Literal["INR"] = "INR"


class Category(Record):
    name: Name
    kind: Literal["income", "expense"]
    classification: Literal["essential", "discretionary"] | None = None

    @model_validator(mode="after")
    def expense_only(self):
        if self.classification and self.kind != "expense":
            raise ValueError("Classify expenses only")
        return self


class Entry(Record):
    kind: Literal["income", "expense", "transfer", "refund"]
    date: date
    amount: Money = Field(gt=0)
    account: UUID
    destination: UUID | None = None
    category: UUID | None = None
    original: UUID | None = None
    description: str = Field(default="", max_length=300, pattern=r"^[^\x00-\x1f]*$")
    external_id: str | None = Field(
        default=None, max_length=100, pattern=r"^[^\x00-\x1f]*$"
    )

    @model_validator(mode="after")
    def links(self):
        if (
            (self.kind == "transfer") != (self.destination is not None)
            or self.account == self.destination
            or (self.kind == "refund") != (self.original is not None)
            or self.kind == "transfer"
            and self.category
        ):
            raise ValueError("Invalid links")
        return self


def net_expenses(expenses, refunds):
    return expenses - refunds


def movements(t):
    change = t.amount if t.kind in ("income", "refund") else -t.amount
    return ((t.account, change), (t.destination, -change))


def calculate(accounts, entries, start=None, end=None, *, account=None, category=None):
    totals = dict.fromkeys(
        ["income", "expenses", "refunds", "cash_flow"], Decimal("0.00")
    )
    balances = {key: a.opening for key, a in accounts.items()}
    for t in entries:
        if end and t.date > end:
            continue
        period = (not start or start <= t.date) and (
            not category or t.category == category
        )
        if period and t.kind != "transfer":
            key = {"refund": "refunds", "income": "income", "expense": "expenses"}[
                t.kind
            ]
            totals[key] += t.amount - (getattr(t, "principal", None) or 0)
        for key, delta in movements(t):
            if key is None:
                continue
            a = accounts[key]
            if t.date > a.as_of:
                balances[key] += -delta if a.kind == "credit" else delta
            if (
                period
                and a.kind != "credit"
                and (
                    not account
                    or (
                        key in account
                        if isinstance(account, frozenset)
                        else key == account
                    )
                )
            ):
                totals["cash_flow"] += delta
    totals["expenses"] = net_expenses(totals["expenses"], totals["refunds"])
    totals["surplus"] = totals["income"] - totals["expenses"]
    return balances, totals
