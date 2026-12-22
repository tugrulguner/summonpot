"""Apply a stock buffer once before checking delivery (Summonpot 0.20.0 or later)."""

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
    local_pairs: int = Field(ge=0)
    regional_pairs: int = Field(ge=0)


class StockLevels(BaseModel):
    local: int
    regional: int


class Availability(BaseModel):
    available: int


class Allocation(BaseModel):
    eligible: int


class Delivery(BaseModel):
    service: str
    shippable: int


class Quote(BaseModel):
    service: str
    units: int
    shipping_cents: int


def unpack(local_pairs: int, regional_pairs: int) -> StockLevels:
    return StockLevels(local=2 * local_pairs, regional=2 * regional_pairs)


def inventory(
    local: int, regional: int, source: Literal["local", "regional"]
) -> Availability:
    return Availability(available=local if source == "local" else regional)


def allocate(available: int, requested: int) -> Allocation:
    # Keep two units at the selected location as safety stock.
    return Allocation(eligible=min(requested, max(0, available - 2)))


def delivery(eligible: int, service: Literal["bike", "van"]) -> Delivery:
    capacity = 4 if service == "bike" else 20
    return Delivery(service=service, shippable=min(eligible, capacity))


def quote(service: str, shippable: int) -> Quote:
    fee = 350 if service == "bike" else 800
    return Quote(
        service=service, units=shippable, shipping_cents=fee if shippable else 0
    )


levels = Operation(
    unpack,
    bind={
        "local_pairs": FromRequest("local_pairs"),
        "regional_pairs": FromRequest("regional_pairs"),
    },
)
stock = Operation(
    inventory,
    bind={
        "local": FromResult(levels, "local"),
        "regional": FromResult(levels, "regional"),
        "source": AgentChoice(),
    },
)
policy = Operation(
    allocate,
    bind={
        "available": FromResult(stock, "available", invocation="final"),
        "requested": FromRequest("units"),
    },
)
shipping = Operation(
    delivery,
    bind={
        "eligible": FromResult(policy, "eligible"),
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


@summon("/eligible-shipping-quote")
def shipping_quote(
    request: Order,
    counts=Required(levels, calls=Exactly(1)),
    availability=Required(stock, calls=Between(1, 2)),
    allocation=Required(policy, calls=Exactly(1)),
    options=Required(shipping, calls=Between(1, 2)),
    response=Required(result, calls=Exactly(1)),
) -> Quote:
    """Check local stock, then regional if needed. Try a bike, then a van if needed."""
    ...


if __name__ == "__main__":
    summon.serve(host="127.0.0.1", port=8000)
