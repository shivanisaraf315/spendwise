from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, ConfigDict, Field, field_validator

Amount = Annotated[Decimal, Field(ge=0, max_digits=16, decimal_places=2)]


class Profile(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    display_name: str = Field(max_length=100, default="")
    timezone: str = Field(default="Asia/Kolkata", max_length=64)
    theme: Literal["light", "dark"] = "light"
    currency: Literal["INR"] = "INR"
    as_of: date | None = None
    income: Amount | None = None
    savings: Amount | None = None
    essential: Amount | None = None
    discretionary: Amount | None = None
    debt: Amount | None = None
    reserve: Amount | None = None
    completed: bool = Field(default=False, strict=True)
    revision: int = Field(default=0, ge=0, strict=True)

    @field_validator("timezone")
    @classmethod
    def valid_zone(cls, value):
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError) as exc:
            raise ValueError("Invalid timezone") from exc
        return value

    @field_validator("display_name")
    @classmethod
    def printable(cls, value):
        if value and not value.isprintable():
            raise ValueError("Invalid name")
        return value

    @field_validator("income", "savings", "essential", "discretionary", "debt", "reserve",
                     mode="before")
    @classmethod
    def numeric(cls, value):
        if isinstance(value, (bool, float)):
            raise ValueError("Send decimal amounts as strings")  # noqa: TRY004 - Pydantic maps ValueError to 422
        return value

    def validate_date(self):
        if self.as_of is None or self.as_of > datetime.now(ZoneInfo(self.timezone)).date():
            raise ValueError("A current or past estimate date is required")
