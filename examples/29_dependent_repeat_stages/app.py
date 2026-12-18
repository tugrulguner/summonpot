"""Summonpot 0.19.0 and later: check delivery against the final inventory result."""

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
    local_units: int = Field(ge=0)
    regional_units: int = Field(ge=0)


class Availability(BaseModel):
    available: int


class Delivery(BaseModel):
    service: str
    shippable: int


class Quote(BaseModel):
    service: str
    units: int
    shipping_cents: int


def inventory(
    local: int, regional: int, source: Literal["local", "regional"]
) -> Availability:
    return Availability(available=local if source == "local" else regional)


def delivery(
    available: int, requested: int, service: Literal["bike", "van"]
) -> Delivery:
    capacity = 4 if service == "bike" else 20
    return Delivery(service=service, shippable=min(requested, available, capacity))


def quote(service: str, shippable: int) -> Quote:
    fee = 350 if service == "bike" else 800
    return Quote(
        service=service, units=shippable, shipping_cents=fee if shippable else 0
    )


stock = Operation(
    inventory,
    bind={
        "local": FromRequest("local_units"),
        "regional": FromRequest("regional_units"),
        "source": AgentChoice(),
    },
)
shipping = Operation(
    delivery,
    bind={
        "available": FromResult(stock, "available", invocation="final"),
        "requested": FromRequest("units"),
        "service": AgentChoice(),
    },
)
result = Operation(
    quote,
    bind={
        "service": FromResult(shipping, "service", invocation="final"),
        "shippable": FromResult(shipping, "shippable", invocation="final"),
    },
)
summon = Summon("shipping")


@summon("/shipping-quote")
def shipping_quote(
    request: Order,
    availability=Required(stock, calls=Between(1, 2)),
    options=Required(shipping, calls=Between(1, 2)),
    response=Required(result, calls=Exactly(1)),
) -> Quote:
    """Check local stock, then regional if needed. Try a bike, then a van if needed."""
    ...


if __name__ == "__main__":
    summon.serve(host="127.0.0.1", port=8000)
