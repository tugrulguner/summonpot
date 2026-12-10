"""Requires Summonpot 0.17.0 or later: quote an order and attach its final inspection."""

from typing import Literal

from pydantic import BaseModel, Field

from summonpot import (
    AgentChoice,
    Between,
    Exactly,
    FromRequest,
    FromResult,
    Operation,
    Required,
    Summon,
)


class Order(BaseModel):
    units: int = Field(gt=0)
    unit_price_cents: int = Field(ge=0)
    available_units: int = Field(ge=0)
    maximum_unit_price_cents: int = Field(ge=0)


class Quote(BaseModel):
    subtotal_cents: int


class Inspection(BaseModel):
    check: Literal["stock", "prices"]
    passed: bool


class Report(BaseModel):
    subtotal_cents: int
    last_check: str
    last_check_passed: bool


def price_order(units: int, unit_price_cents: int) -> Quote:
    return Quote(subtotal_cents=units * unit_price_cents)


def inspect_order(
    units: int,
    unit_price_cents: int,
    available_units: int,
    maximum_unit_price_cents: int,
    check: Literal["stock", "prices"],
) -> Inspection:
    if check == "stock":
        passed = units <= available_units
    else:
        passed = unit_price_cents <= maximum_unit_price_cents
    return Inspection(check=check, passed=passed)


def combine(subtotal_cents: int, last_check: str, last_check_passed: bool) -> Report:
    return Report(
        subtotal_cents=subtotal_cents,
        last_check=last_check,
        last_check_passed=last_check_passed,
    )


quote = Operation(
    price_order,
    bind={
        "units": FromRequest("units"),
        "unit_price_cents": FromRequest("unit_price_cents"),
    },
)
inspection = Operation(
    inspect_order,
    bind={
        "units": FromRequest("units"),
        "unit_price_cents": FromRequest("unit_price_cents"),
        "available_units": FromRequest("available_units"),
        "maximum_unit_price_cents": FromRequest("maximum_unit_price_cents"),
        "check": AgentChoice(),
    },
)
report = Operation(
    combine,
    bind={
        "subtotal_cents": FromResult(quote, "subtotal_cents"),
        "last_check": FromResult(inspection, "check", invocation="final"),
        "last_check_passed": FromResult(inspection, "passed", invocation="final"),
    },
)

summon = Summon("quote-inspection")


@summon("/quote-inspection")
def quote_inspection(
    request: Order,
    priced=Required(quote, calls=Exactly(1)),
    inspected=Required(inspection, calls=Between(1, 2)),
    result=Required(report, calls=Exactly(1)),
) -> Report:
    """Inspect stock and then prices when possible; report the final observation with the subtotal."""
    ...


if __name__ == "__main__":
    summon.serve(host="127.0.0.1", port=8000)
