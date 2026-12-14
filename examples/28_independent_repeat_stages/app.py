"""Summonpot 0.18.0 and later: join two independent, bounded inspections."""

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
    unit_price_cents: int = Field(gt=0)


class Availability(BaseModel):
    available: int


class Price(BaseModel):
    cents: int


class Quote(BaseModel):
    can_fulfill: bool
    total_cents: int


def inventory(
    local: int, regional: int, source: Literal["local", "regional"]
) -> Availability:
    return Availability(available=local if source == "local" else regional)


def pricing(units: int, cents: int, rate: Literal["base", "volume"]) -> Price:
    total = units * cents
    if rate == "volume" and units >= 10:
        total = total * 9 // 10
    return Price(cents=total)


def combine(units: int, available: int, cents: int) -> Quote:
    return Quote(can_fulfill=available >= units, total_cents=cents)


stock = Operation(
    inventory,
    bind={
        "local": FromRequest("local_units"),
        "regional": FromRequest("regional_units"),
        "source": AgentChoice(),
    },
)
price = Operation(
    pricing,
    bind={
        "units": FromRequest("units"),
        "cents": FromRequest("unit_price_cents"),
        "rate": AgentChoice(),
    },
)
quote = Operation(
    combine,
    bind={
        "units": FromRequest("units"),
        "available": FromResult(stock, "available", invocation="final"),
        "cents": FromResult(price, "cents", invocation="final"),
    },
)
summon = Summon("independent-inspections")


@summon("/quote")
def quote_order(
    request: Order,
    availability=Required(stock, calls=Between(1, 2)),
    rates=Required(price, calls=Between(2, 3)),
    result=Required(quote, calls=Exactly(1)),
) -> Quote:
    """Check local stock, then regional if needed. Check base then volume pricing and finish."""
    ...


if __name__ == "__main__":
    summon.serve(host="127.0.0.1", port=8000)
