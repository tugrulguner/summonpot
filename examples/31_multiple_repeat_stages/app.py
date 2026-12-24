"""Quote inventory, delivery and payment options (Summonpot 0.21.0 or later)."""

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
    local: int = Field(ge=0)
    regional: int = Field(ge=0)
    unit_cents: int = Field(gt=0)


class Availability(BaseModel):
    available: int


class Delivery(BaseModel):
    units: int
    service: str


class Subtotal(BaseModel):
    cents: int


class Offer(BaseModel):
    method: str
    cents: int


class Quote(BaseModel):
    units: int
    service: str
    method: str
    total_cents: int


def inventory(
    local: int, regional: int, source: Literal["local", "regional"]
) -> Availability:
    return Availability(available=local if source == "local" else regional)


def delivery(
    requested: int, available: int, service: Literal["bike", "van"]
) -> Delivery:
    capacity = 4 if service == "bike" else 20
    return Delivery(units=min(requested, available, capacity), service=service)


def subtotal(units: int, unit_cents: int) -> Subtotal:
    return Subtotal(cents=units * unit_cents)


def payment(cents: int, method: Literal["card", "transfer"]) -> Offer:
    fee = 20 if cents and method == "card" else 0
    return Offer(method=method, cents=cents + fee)


def quote(units: int, service: str, method: str, cents: int) -> Quote:
    return Quote(units=units, service=service, method=method, total_cents=cents)


stock = Operation(
    inventory,
    bind={
        "local": FromRequest("local"),
        "regional": FromRequest("regional"),
        "source": AgentChoice(),
    },
)
shipping = Operation(
    delivery,
    bind={
        "requested": FromRequest("units"),
        "available": FromResult(stock, "available", invocation="final"),
        "service": AgentChoice(),
    },
)
shippable = FromResult(shipping, "units", invocation="final")
amount = Operation(
    subtotal, bind={"units": shippable, "unit_cents": FromRequest("unit_cents")}
)
options = Operation(
    payment, bind={"cents": FromResult(amount, "cents"), "method": AgentChoice()}
)
result = Operation(
    quote,
    bind={
        "units": shippable,
        "service": FromResult(shipping, "service", invocation="final"),
        "method": FromResult(options, "method", invocation="final"),
        "cents": FromResult(options, "cents", invocation="final"),
    },
)
summon = Summon("checkout")


@summon("/checkout-quote")
def checkout(
    request: Order,
    locations=Required(stock, calls=Between(1, 2)),
    services=Required(shipping, calls=Between(1, 2)),
    calculate=Required(amount, calls=Exactly(1)),
    methods=Required(options, calls=Between(1, 2)),
    response=Required(result, calls=Exactly(1)),
) -> Quote:
    """Try local then regional stock, bike then van delivery, and card then transfer."""
    ...


if __name__ == "__main__":
    summon.serve(host="127.0.0.1", port=8000)
