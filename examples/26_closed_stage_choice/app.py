"""Requires Summonpot 0.17.0 or later: quote an order and choose an eligible delivery service."""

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


class Delivery(BaseModel):
    service: str
    fee_cents: int


class Report(BaseModel):
    subtotal_cents: int
    service: str
    total_cents: int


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


def eligible_delivery(passed: bool) -> list[Delivery]:
    pickup = Delivery(service="pickup", fee_cents=0)
    if not passed:
        return [pickup]
    return [pickup, Delivery(service="courier", fee_cents=450)]


def combine(subtotal_cents: int, delivery: Delivery) -> Report:
    return Report(
        subtotal_cents=subtotal_cents,
        service=delivery.service,
        total_cents=subtotal_cents + delivery.fee_cents,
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
offers = Operation(
    eligible_delivery,
    bind={
        "passed": FromResult(inspection, "passed", invocation="final"),
    },
)
report = Operation(
    combine,
    bind={
        "subtotal_cents": FromResult(quote, "subtotal_cents"),
        "delivery": AgentChoice(from_result=offers),
    },
)

summon = Summon("delivery-quote")


@summon("/delivery-quote")
def delivery_quote(
    request: Order,
    priced=Required(quote, calls=Exactly(1)),
    inspected=Required(inspection, calls=Between(1, 2)),
    projected=Required(offers, calls=Exactly(1)),
    result=Required(report, calls=Exactly(1)),
) -> Report:
    """Inspect stock and then prices when possible; select an eligible service from the closing observation."""
    ...


if __name__ == "__main__":
    summon.serve(host="127.0.0.1", port=8000)
