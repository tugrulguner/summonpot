import json
from typing import Literal

import pytest
from fastapi.testclient import TestClient
from pydantic import BaseModel
from pydantic_ai.messages import ModelResponse, ToolCallPart
from pydantic_ai.models.function import FunctionModel
from pydantic_ai.usage import UsageLimits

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
from summonpot._execution import _compile_endpoint
from summonpot.runtime import Runtime, _runtime_deadline
from summonpot.server import build_app


class Order(BaseModel):
    units: int
    name: str = "local"


class Option(BaseModel):
    name: str


class Selected(BaseModel):
    name: str


class Quote(BaseModel):
    options: list[Option]
    note: str = "private-quote"


class Stock(BaseModel):
    total: int


class Receipt(BaseModel):
    price: int


def checkout(events, n=2, m=2, budget=6, mode=""):
    def suppliers(units: int) -> list[Option]:
        events.append("suppliers")
        return [Option(name=f"supplier{i}") for i in range(n)]

    def choose(supplier: Option) -> Selected:
        events.append(supplier.name)
        return Selected(name=supplier.name)

    async def negotiate(name: str, step: Literal["initial", "confirm"]) -> Quote:
        events.append("quote-" + step)
        assert name == f"supplier{n - 1}"
        if step == "confirm":
            if mode == "fail":
                raise ValueError("private-quote")
            if mode == "expire":
                _runtime_deadline.set(0.0)
        return Quote(
            options=[Option(name="stale")]
            if step == "initial"
            else [Option(name=f"ship{i}") for i in range(m)]
        )

    def ship(service: Option, extra: Option | None = None) -> Selected:
        events.append(service.name)
        return Selected(name=service.name)

    def verify(name: str, step: Literal["initial", "confirm"]) -> Stock:
        events.append("stock-" + step)
        assert name == f"ship{m - 1}"
        return Stock(total=19 if step == "confirm" else 7)

    def price(total: int) -> Receipt:
        events.append("price")
        return Receipt(price=total)

    def model(messages, info):
        prompt = messages[-1].parts[-1].content
        assert not info.function_tools
        if "previous_result" in prompt:
            starts = json.loads(prompt)["starts"]
            events.append("repeat")
            args = {"decision": "invoke", "argument_0": ("initial", "confirm")[starts]}
        else:
            assert "private-quote" not in prompt and "stale" not in prompt
            domain = json.loads(prompt.splitlines()[-1])["decision_slot_0"]
            arg = domain["argument"]
            events.append(arg)
            prefix, count = ("supplier", n) if arg == "supplier" else ("ship", m)
            assert [e["value"]["name"] for e in domain["candidates"]] == [
                prefix + str(i) for i in range(count)
            ]
            args = {"decision_slot_0": domain["candidates"][-1]["token"]}
        return ModelResponse(parts=[ToolCallPart(info.output_tools[0].name, args)])

    a = Operation(suppliers, bind={"units": FromRequest("units")})
    b = Operation(choose, bind={"supplier": AgentChoice(from_result=a)})
    c = Operation(
        negotiate, bind={"name": FromResult(b, "name"), "step": AgentChoice()}
    )
    service = AgentChoice(from_result=c, final_field="options")
    choices = {"service": service}
    if mode == "duplicate":
        choices["extra"] = service
    d = Operation(ship, bind=choices)
    if mode == "branch":
        c = Operation(
            negotiate, bind={"name": FromRequest("name"), "step": AgentChoice()}
        )
        d = Operation(
            ship, bind={"service": AgentChoice(from_result=c, final_field="options")}
        )
    e = Operation(verify, bind={"name": FromResult(d, "name"), "step": AgentChoice()})
    f = Operation(
        price,
        bind={"total": FromResult(e, "total", invocation="final")},
        after=(b,) if mode == "branch" else (),
    )
    app = Summon(
        "checkout",
        runtime=Runtime(
            model=FunctionModel(model),
            retries=0,
            usage_limits=UsageLimits(request_limit=budget),
        ),
    )

    @app("/order")
    def endpoint(
        request: Order,
        final=Required(f, calls=Exactly(1)),
        stock=Required(e, calls=Between(1, 2)),
        shipping=Required(d, calls=Exactly(1)),
        quote=Required(c, calls=Between(1, 2)),
        supplier=Required(b, calls=Exactly(1)),
        catalog=Required(a, calls=Exactly(1)),
    ) -> Receipt:
        """Select a supplier, negotiate, select shipping and confirm availability."""
        ...

    return app


@pytest.mark.parametrize(
    "n,m,budget,mode,status",
    [
        (2, 2, 6, "", 200),
        (1, 1, 4, "", 200),
        (1, 2, 5, "", 200),
        (2, 1, 5, "", 200),
        (2, 2, 3, "", 429),
        (2, 2, 5, "", 429),
        (2, 0, 6, "", 409),
        (0, 2, 6, "", 409),
        (2, 128, 6, "", 200),
        (2, 129, 6, "", 409),
        (2, 2, 6, "fail", 500),
        (2, 2, 6, "expire", 504),
    ],
)
def test_checkout(n, m, budget, mode, status):
    events = []
    app = checkout(events, n, m, budget, mode)
    with pytest.raises(TypeError):
        _compile_endpoint(app.endpoints[0], allow_direct=False)
    with TestClient(build_app(app)) as client:
        res = client.post("/order", json={"units": 3})
    assert res.status_code == status, (res.text, events)
    assert "private-quote" not in res.text
    expected = ["suppliers"]
    if n:
        if n > 1:
            expected.append("supplier")
        expected += [
            f"supplier{n - 1}",
            "repeat",
            "quote-initial",
            "repeat",
            "quote-confirm",
        ]
        if status == 200 or budget == 5:
            if m > 1:
                expected.append("service")
            expected += [f"ship{m - 1}", "repeat", "stock-initial"]
            if status == 200:
                expected += ["repeat", "stock-confirm", "price"]
                assert res.json() == {"price": 19}
    assert events == expected


@pytest.mark.parametrize("mode", ["duplicate", "branch"])
def test_rejects_duplicate_selection_or_unordered_choices(mode):
    events = []
    with pytest.raises(TypeError, match="Direct final-field choices"):
        checkout(events, mode=mode)
    assert not events


def test_each_closed_stage_supplies_its_own_selection():
    events = []

    def offers(units: int, step: Literal["check"]) -> Quote:
        return Quote(options=[Option(name=str(units))])

    def select(item: Option) -> Selected:
        events.append(item.name)
        return Selected(name=item.name)

    def windows(name: str, step: Literal["check"]) -> Quote:
        return Quote(options=[Option(name=name + "0")])

    def finish(item: Option) -> Receipt:
        events.append(item.name)
        return Receipt(price=int(item.name))

    def invoke(messages, info):
        assert not info.function_tools
        assert (
            "decision_slot_0"
            not in info.output_tools[0].parameters_json_schema["properties"]
        )
        args = {"decision": "invoke", "argument_0": "check"}
        return ModelResponse(parts=[ToolCallPart(info.output_tools[0].name, args)])

    first = Operation(
        offers, bind={"units": FromRequest("units"), "step": AgentChoice()}
    )
    chosen = Operation(
        select, bind={"item": AgentChoice(from_result=first, final_field="options")}
    )
    second = Operation(
        windows, bind={"name": FromResult(chosen, "name"), "step": AgentChoice()}
    )
    terminal = Operation(
        finish, bind={"item": AgentChoice(from_result=second, final_field="options")}
    )
    app = Summon("two-lists", runtime=Runtime(model=FunctionModel(invoke), retries=0))

    @app("/lists")
    def lists(
        request: Order,
        a=Required(first, calls=Between(1, 2)),
        b=Required(chosen, calls=Exactly(1)),
        c=Required(second, calls=Between(1, 2)),
        d=Required(terminal, calls=Exactly(1)),
    ) -> Receipt:
        """Check both stages and select each final option."""
        ...

    with TestClient(build_app(app)) as client:
        response = client.post("/lists", json={"units": 3})
    assert response.status_code == 200, response.text
    assert response.json() == {"price": 30}
    assert events == ["3", "30"]
