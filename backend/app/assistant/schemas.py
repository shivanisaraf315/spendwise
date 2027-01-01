from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

Tool = Literal[
    "summary",
    "balances",
    "income",
    "expenses",
    "category",
    "transactions",
    "compare",
    "rate",
    "cashflow",
    "budget",
    "overspending",
    "bills",
    "obligations",
    "goals",
    "reserve",
    "loans",
    "emi",
    "repayment",
    "purchase",
    "finance",
    "stress",
    "forecast",
    "income_forecast",
    "savings_forecast",
    "anomalies",
    "risk",
]


class Strict(BaseModel):
    model_config = ConfigDict(
        extra="forbid", str_strip_whitespace=True, allow_inf_nan=False
    )


class Question(Strict):
    message: str = Field(
        min_length=1, max_length=600, pattern=r"^[^\x00-\x08\x0b\x0c\x0e-\x1f]*$"
    )
    context: str | None = Field(None, pattern=r"^[\w-]{32}$")


class Disruption(Strict):
    start: str = Field("today", max_length=20)
    cost: Decimal | None = Field(None, gt=0, max_digits=16, decimal_places=2)
    extra_emi: Decimal | None = Field(None, gt=0, max_digits=16, decimal_places=2)
    medical: bool = False
    expense: bool = False
    installment: bool = False
    open_ended: bool = False
    protect: Literal["ask", "held", "continue"] | None = None
    goal: str = Field("", max_length=100)
    cut: Decimal | None = Field(None, ge=0, le=100)
    cutting: bool = False


class Call(Strict):
    focus: Literal[
        "standard", "improve", "cut", "top", "drivers", "better", "reserve", "cost"
    ] = "standard"
    reduction: Decimal | None = Field(None, gt=0, le=100, decimal_places=2)
    fee: Decimal = Field(Decimal(0), ge=0, max_digits=16, decimal_places=2)
    disruption: Disruption | None = None
    tool: Tool
    price: Decimal | None = Field(None, gt=0, max_digits=16, decimal_places=2)
    down: Decimal = Field(Decimal(0), ge=0, max_digits=16, decimal_places=2)
    rate: Decimal | None = Field(None, ge=0, le=1000, decimal_places=4)
    term: int | None = Field(None, ge=1, le=600)
    shock: Literal["job", "salary", "other"] | None = None
    period: str = Field("", max_length=80)
    query: str = Field("", max_length=600)

    @model_validator(mode="after")
    def validate_slots(self):
        if (
            self.focus in ("improve", "top", "drivers", "cut")
            and self.tool != "category"
        ):
            raise ValueError("Expected spending question")
        if self.focus in ("better", "cost", "reserve") and self.tool not in (
            "finance",
            "purchase",
        ):
            raise ValueError("Expected purchase")
        if self.focus == "cut" and self.reduction is None:
            raise ValueError("Missing percentage")
        if self.shock == "other" and not (
            self.disruption
            and (
                self.disruption.expense
                or self.disruption.medical
                or self.disruption.installment
            )
        ):
            raise ValueError("Missing disruption")
        if (
            self.disruption
            and self.tool != "stress"
            or self.fee
            and self.tool != "finance"
            or self.reduction
            and self.focus != "cut"
        ):
            raise ValueError("Mismatched scenario inputs")
        if self.tool not in ("purchase", "finance", "emi") and (
            self.price is not None or self.down
        ):
            raise ValueError("Unexpected purchase or loan amount")
        if self.tool not in ("finance", "emi", "stress") and self.rate is not None:
            raise ValueError("Unexpected rate")
        if (self.shock is not None) != (self.tool == "stress"):
            raise ValueError("Invalid disruption")
        if self.tool in ("forecast", "income_forecast", "savings_forecast", "risk"):
            if self.term not in (1, 3, 6):
                raise ValueError("Invalid forecast horizon")
        elif self.tool not in ("finance", "emi", "stress") and self.term is not None:
            raise ValueError("Unexpected term")
        return self


class Item(Strict):
    label: str = Field(min_length=1, max_length=220)
    value: Decimal | None = None
    unit: Literal["INR", "%", "months", "count"] = "INR"
    detail: str = Field("", max_length=350)


class Answer(Strict):
    kind: Literal[
        "Recorded",
        "Calculated",
        "Forecast",
        "Simulation",
        "Guidance",
        "Clarification",
        "Education",
    ] = "Calculated"
    assumptions: list[str] = Field(default_factory=list, max_length=12)
    text: str = Field(min_length=1, max_length=1200)
    source: str = "SpendWise"
    path: Literal[
        "/dashboard",
        "/analytics",
        "/transactions",
        "/accounts",
        "/budgets",
        "/savings",
        "/loans",
        "/decision-lab",
        "/decision-lab/stress",
        "/analytics/forecast",
        "/profile",
    ] = "/dashboard"
    items: list[Item] = Field(default_factory=list, max_length=36)
    follow: list[str] = Field(default_factory=list, max_length=4)
    context: str | None = None
    tool: Tool | None = None
    provider: Literal["Local rules", "Ollama + verified tools"] = "Local rules"


def stamp(d: date | None):
    return d.strftime("%d/%m/%Y") if d else "Date unavailable"
