"""Choose from quoted services with capacity for this order (unreleased)."""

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
    max_cents: int = Field(ge=0)


class Service(BaseModel):
    name: str
    total_cents: int


class Quote(BaseModel):
    units: int
    services: list[Service]


class Capacity(BaseModel):
    available: list[str]


class Estimate(BaseModel):
    service: str
    total_cents: int


def quote(units: int, rate: Literal["standard", "discount"]) -> Quote:
    subtotal = units * (100 if rate == "discount" else 120)
    return Quote(
        units=units,
        services=[
            Service(name="pickup", total_cents=subtotal),
            Service(name="van", total_cents=subtotal + 100),
            Service(name="express", total_cents=subtotal + 400),
        ],
    )


rates = Operation(quote, bind={"units": FromRequest("units"), "rate": AgentChoice()})


def check_capacity(units: int, depot: Literal["nearby", "regional"]) -> Capacity:
    limits = {"pickup": 20, "van": 4 if depot == "nearby" else 12, "express": 3}
    return Capacity(
        available=[name for name, limit in limits.items() if units <= limit]
    )


capacity = Operation(
    check_capacity,
    bind={
        "units": FromResult(rates, "units", invocation="final"),
        "depot": AgentChoice(),
    },
)


def eligible_services(
    services: list[Service], available: list[str], max_cents: int
) -> list[Service]:
    return [s for s in services if s.name in available and s.total_cents <= max_cents]


eligible = Operation(
    eligible_services,
    bind={
        "services": FromResult(rates, "services", invocation="final"),
        "available": FromResult(capacity, "available", invocation="final"),
        "max_cents": FromRequest("max_cents"),
    },
)


def estimate(service: Service) -> Estimate:
    return Estimate(service=service.name, total_cents=service.total_cents)


result = Operation(estimate, bind={"service": AgentChoice(from_result=eligible)})
summon = Summon("available-delivery")


@summon("/available-delivery")
def available_delivery(
    request: Order,
    quotes=Required(rates, calls=Between(1, 2)),
    checks=Required(capacity, calls=Between(1, 2)),
    policy=Required(eligible, calls=Exactly(1)),
    response=Required(result, calls=Exactly(1)),
) -> Estimate:
    """Try standard then discount. Check nearby then regional. Prefer van if eligible."""
    ...


if __name__ == "__main__":
    summon.serve(host="127.0.0.1", port=8000)
