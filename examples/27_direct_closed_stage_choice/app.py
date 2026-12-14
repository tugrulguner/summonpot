"""Summonpot 0.18.0 and later: choose directly from a closed inspection result."""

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


class Delivery(BaseModel):
    service: str
    fee_cents: int


class Inspection(BaseModel):
    check: Literal["stock", "prices"]
    offers: list[Delivery]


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
    offers = [Delivery(service="pickup", fee_cents=0)]
    if passed:
        offers.append(Delivery(service="courier", fee_cents=450))
    return Inspection(check=check, offers=offers)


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
report = Operation(
    combine,
    bind={
        "subtotal_cents": FromResult(quote, "subtotal_cents"),
        "delivery": AgentChoice(from_result=inspection, final_field="offers"),
    },
)

summon = Summon("direct-delivery-quote")


@summon("/direct-delivery-quote")
def direct_delivery_quote(
    request: Order,
    priced=Required(quote, calls=Exactly(1)),
    inspected=Required(inspection, calls=Between(1, 2)),
    result=Required(report, calls=Exactly(1)),
) -> Report:
    """Inspect stock and then prices when possible; select an eligible service from the closing observation."""
    ...


if __name__ == "__main__":
    summon.serve(host="127.0.0.1", port=8000)
