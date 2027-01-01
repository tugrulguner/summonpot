"""Enforce a delivery price cap in Python before service selection (Summonpot 0.23.0 or later)."""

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


class Supplier(BaseModel):
    name: str
    unit_cents: int


class SupplierPrice(BaseModel):
    cents: int


class Service(BaseModel):
    name: str
    cents: int


class Quote(BaseModel):
    services: list[Service]


class Booking(BaseModel):
    service: str
    total_cents: int


class Window(BaseModel):
    day: str


class Estimate(BaseModel):
    service: str
    day: str
    total_cents: int


def suppliers(units: int) -> list[Supplier]:
    offers = [Supplier(name="local", unit_cents=120)]
    if units >= 5:
        offers.append(Supplier(name="bulk", unit_cents=100))
    return offers


def select_supplier(supplier: Supplier, units: int) -> SupplierPrice:
    return SupplierPrice(cents=supplier.unit_cents * units)


def quote(cents: int, rate: Literal["standard", "discount"]) -> Quote:
    fee = 100 if rate == "discount" and cents >= 500 else 200
    return Quote(
        services=[
            Service(name="pickup", cents=cents),
            Service(name="van", cents=cents + fee),
            Service(name="express", cents=cents + 400),
        ]
    )


def eligible_services(services: list[Service], max_cents: int) -> list[Service]:
    return [service for service in services if service.cents <= max_cents]


def select_service(service: Service) -> Booking:
    return Booking(service=service.name, total_cents=service.cents)


def availability(service: str, slot: Literal["early", "late"]) -> Window:
    if slot == "late":
        return Window(day="Friday")
    return Window(day="Tuesday" if service == "pickup" else "Wednesday")


def estimate(service: str, cents: int, day: str) -> Estimate:
    return Estimate(service=service, day=day, total_cents=cents)


catalog = Operation(suppliers, bind={"units": FromRequest("units")})
price = Operation(
    select_supplier,
    bind={"supplier": AgentChoice(from_result=catalog), "units": FromRequest("units")},
)
rates = Operation(
    quote, bind={"cents": FromResult(price, "cents"), "rate": AgentChoice()}
)
eligible = Operation(
    eligible_services,
    bind={
        "services": FromResult(rates, "services", invocation="final"),
        "max_cents": FromRequest("max_cents"),
    },
)
booking = Operation(
    select_service,
    bind={"service": AgentChoice(from_result=eligible)},
)
windows = Operation(
    availability,
    bind={"service": FromResult(booking, "service"), "slot": AgentChoice()},
)
result = Operation(
    estimate,
    bind={
        "service": FromResult(booking, "service"),
        "cents": FromResult(booking, "total_cents"),
        "day": FromResult(windows, "day", invocation="final"),
    },
)
summon = Summon("capped-delivery-estimate")


@summon("/capped-delivery-estimate")
def delivery_estimate(
    request: Order,
    offers=Required(catalog, calls=Exactly(1)),
    supplier=Required(price, calls=Exactly(1)),
    quotes=Required(rates, calls=Between(1, 2)),
    policy=Required(eligible, calls=Exactly(1)),
    delivery=Required(booking, calls=Exactly(1)),
    slots=Required(windows, calls=Between(1, 2)),
    response=Required(result, calls=Exactly(1)),
) -> Estimate:
    """Prefer bulk when available. Try standard then discount, prefer van if eligible, and check late then early delivery."""
    ...


if __name__ == "__main__":
    summon.serve(host="127.0.0.1", port=8000)
