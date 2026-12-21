"""Resolved helpers around two repeated stages, declared consumer first."""

import asyncio
import json
from typing import Literal

import pytest
from fastapi.testclient import TestClient
from pydantic import BaseModel
from pydantic_ai.messages import ModelResponse, ToolCallPart, UserPromptPart
from pydantic_ai.models.function import FunctionModel
from pydantic_ai.usage import UsageLimits

from summonpot import (
    AgentChoice,
    Between,
    Exactly,
    FromContext,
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


class Principal(BaseModel, frozen=True, extra="forbid"):
    tenant: str


class Count(BaseModel):
    units: int


class Quote(BaseModel):
    shipped: int
    cents: int


def build(events, shape="full", mode="ok"):
    deadlines = []

    def authenticate(request) -> Principal:
        events.append("auth")
        return Principal(tenant="tenant-only")

    def record(event):
        events.append(event)
        deadlines.append(_runtime_deadline.get())
        assert deadlines[0] is not None and len(set(deadlines)) == 1

    def customer(units: int, tenant: str) -> Count:
        record("customer")
        assert tenant == "tenant-only"
        if mode == "deny":
            raise ValueError("private")
        return Count(units=min(units, 9))

    def inventory(units: int, source: Literal["local", "regional"]) -> Count:
        record((source, units))
        if mode == "stock" and source == "regional":
            raise ValueError("private")
        return Count(units=min(units, 3 if source == "local" else 8))

    async def eligible(units: int) -> Count:
        record(("eligible", units))
        if mode == "malformed":
            return Count.model_construct(units="private")
        if mode == "reject":
            raise ValueError("private")
        if mode == "expire":
            _runtime_deadline.set(0.0)
        return Count(units=max(units - 2, 0))

    def delivery(units: int, service: Literal["bike", "van"]) -> Count:
        record((service, units))
        if mode == "delivery" and service == "van":
            raise ValueError("private")
        return Count(units=min(units, 4 if service == "bike" else 20))

    def quote(units: int, stock_count: int = 0) -> Quote:
        record("quote")
        return Quote(shipped=units, cents=units * 100)

    def select(messages, info):
        p = json.loads(
            next(
                part.content
                for msg in messages
                for part in msg.parts
                if isinstance(part, UserPromptPart) and isinstance(part.content, str)
            )
        )
        assert "tenant-only" not in json.dumps(p) and not info.function_tools
        name, n = p["operation"], p["starts"]
        if mode == "retry" and name == "delivery" and "retry" not in events:
            events.append("retry")
            return ModelResponse(
                parts=[ToolCallPart(info.output_tools[0].name, {"decision": "finish"})]
            )
        events.append(f"{name}:{n}")
        assert p["validated_successes"] == n
        assert p["previous_result"] == (
            None
            if not n
            else {"units": 3 if name == "inventory" else (1 if mode == "early" else 4)}
        )
        action = {"inventory": ["local", "regional"], "delivery": ["bike", "van"]}[
            name
        ][n]
        args = (
            {"decision": "finish"}
            if mode == "early" and n
            else {"decision": "invoke", "argument_0": action}
        )
        return ModelResponse(parts=[ToolCallPart(info.output_tools[0].name, args)])

    app = Summon(
        "delivery",
        context=authenticate,
        runtime=Runtime(
            model=FunctionModel(select),
            retries=1 if mode == "retry" else 0,
            timeout=10,
            usage_limits=UsageLimits(
                request_limit={"budget": 3, "retry": 5}.get(mode, 4)
            ),
        ),
    )
    request_units = FromRequest("units")
    customer_op = Operation(
        customer, bind={"units": request_units, "tenant": FromContext("tenant")}
    )
    stock = Operation(
        inventory,
        bind={
            "units": FromResult(customer_op, "units")
            if shape == "full"
            else request_units,
            "source": AgentChoice(),
        },
    )
    final = FromResult(stock, "units", invocation=None if mode == "bare" else "final")
    rule = Operation(
        eligible,
        bind={"units": request_units if mode == "indirect" else final},
        after=(stock,) if mode == "indirect" else (),
    )
    source = (
        final
        if shape == "control"
        else FromResult(
            rule, "units", invocation="final" if mode == "false_final" else None
        )
    )
    shipping = Operation(
        delivery,
        bind={
            "units": request_units if mode == "order_only" else source,
            "service": AgentChoice(),
        },
        after=(rule,) if mode in ("order_only", "redundant") else (),
    )
    result = Operation(
        quote,
        bind={
            "units": FromResult(shipping, "units", invocation="final"),
            **({"stock_count": final} if mode == "indirect" else {}),
        },
    )
    once = Exactly(1)
    repeat = Between(1, 2)
    a, b, c = (
        Required(stock, calls=repeat),
        Required(shipping, calls=repeat),
        Required(result, calls=once),
    )
    if shape == "control":

        @app("/quote")
        def basic(request: Order, end=c, ship=b, check=a) -> Quote:
            """Quote the last delivery check."""
            ...
    elif shape == "bridge":

        @app("/quote")
        def bridge(
            request: Order, end=c, ship=b, policy=Required(rule, calls=once), check=a
        ) -> Quote:
            """Quote eligible units."""
            ...
    else:

        @app("/quote")
        def full(
            request: Order,
            end=c,
            ship=b,
            policy=Required(rule, calls=once),
            check=a,
            validate=Required(customer_op, calls=once),
        ) -> Quote:
            """Validate customer, check stock, apply eligibility, check delivery and quote."""
            ...

    return app


@pytest.mark.parametrize("shape", ["control", "bridge", "full"])
@pytest.mark.parametrize("transport", ["raw", "http"])
def test_dependent_helper_order_and_values(shape, transport):
    events = []
    app = build(events, shape)
    if transport == "raw":
        data = asyncio.run(
            app._runtime.call(
                app.endpoints[0], {"units": 10}, context=Principal(tenant="tenant-only")
            )
        ).model_dump()
    else:
        with TestClient(build_app(app)) as client:
            response = client.post("/quote", json={"units": 10})
            assert response.status_code == 200, (response.text, events)
            data = response.json()
    n = 9 if shape == "full" else 10
    k = 8 if shape == "control" else 6
    assert data == {"shipped": k, "cents": 100 * k}
    assert events == (["auth"] if transport == "http" else []) + (
        ["customer"] if shape == "full" else []
    ) + ["inventory:0", ("local", n), "inventory:1", ("regional", n)] + (
        [] if shape == "control" else [("eligible", 8)]
    ) + ["delivery:0", ("bike", k), "delivery:1", ("van", k), "quote"]


@pytest.mark.parametrize(
    "mode,status,last",
    [
        ("deny", 500, "customer"),
        ("stock", 500, ("regional", 9)),
        ("malformed", 502, ("eligible", 8)),
        ("reject", 500, ("eligible", 8)),
        ("expire", 504, ("eligible", 8)),
        ("budget", 429, ("bike", 6)),
        ("delivery", 500, ("van", 6)),
        ("early", 200, "quote"),
        ("retry", 200, "quote"),
        ("redundant", 200, "quote"),
    ],
)
def test_bounds(mode, status, last):
    events = []
    with TestClient(build_app(build(events, mode=mode))) as client:
        r = client.post("/quote", json={"units": 10})
    assert r.status_code == status and events[-1] == last
    assert "private" not in r.text and "tenant-only" not in r.text
    assert len(events) == len(set(events)) and events.count("quote") == int(
        status == 200
    )
    if mode == "early":
        assert r.json() == {"shipped": 1, "cents": 100} and ("eligible", 3) in events
    if mode == "malformed":
        assert r.json() == {
            "detail": "Operation output did not satisfy its declared contract."
        }
    if mode == "retry":
        assert events == [
            "auth",
            "customer",
            "inventory:0",
            ("local", 9),
            "inventory:1",
            ("regional", 9),
            ("eligible", 8),
            "retry",
            "delivery:0",
            ("bike", 6),
            "delivery:1",
            ("van", 6),
            "quote",
        ]
    if mode in ("redundant", "retry"):
        assert r.json() == {"shipped": 6, "cents": 600}


@pytest.mark.parametrize("mode", ["order_only", "indirect", "bare", "false_final"])
def test_rejection(mode):
    events = []
    with pytest.raises(TypeError):
        build(events, mode=mode)
    assert not events


def test_helpers_require_standard_compilation():
    events = []
    app = build(events)
    with pytest.raises(TypeError, match="standard endpoint compilation"):
        _compile_endpoint(app.endpoints[0], allow_direct=False, context=app._context)
    assert not events


class Batch(BaseModel):
    size: int


class Score(BaseModel):
    value: int


class Summary(BaseModel):
    margin: int


def review(events, invalid=""):
    def quality(size: int, sample: Literal["small", "large"]) -> Score:
        events.append(sample)
        return Score(value=size if sample == "large" else 1)

    def risk(size: int, check: Literal["quick", "deep"]) -> Score:
        events.append(check)
        return Score(value=size // 2 if check == "deep" else 1)

    def weight(score: int) -> Score:
        events.append(("weight", score))
        return Score(value=3 * score)

    def summarize(quality_score: int, risk_score: int) -> Summary:
        events.append(("join", quality_score, risk_score))
        return Summary(margin=quality_score - risk_score)

    def select(messages, info):
        p = json.loads(messages[-1].parts[-1].content)
        value = {"risk": ["quick", "deep"], "quality": ["small", "large"]}[
            p["operation"]
        ][p["starts"]]
        return ModelResponse(
            parts=[
                ToolCallPart(
                    info.output_tools[0].name,
                    {"decision": "invoke", "argument_0": value},
                )
            ]
        )

    app = Summon("batch", runtime=Runtime(model=FunctionModel(select)))
    a = Operation(quality, bind={"size": FromRequest("size"), "sample": AgentChoice()})
    b = Operation(risk, bind={"size": FromRequest("size"), "check": AgentChoice()})
    w = Operation(weight, bind={"score": FromResult(a, "value", invocation="final")})
    j = Operation(
        summarize,
        bind={
            "quality_score": FromResult(w, "value")
            if invalid != "disconnected"
            else FromResult(a, "value", invocation="final"),
            "risk_score": FromResult(b, "value", invocation="final"),
        },
    )
    if invalid == "cycle":
        object.__setattr__(w, "after", (j,))

    @app("/review")
    def endpoint(
        request: Batch,
        report=Required(j, calls=Exactly(1)),
        weighted=Required(w, calls=Between(1, 2) if invalid == "third" else Exactly(1)),
        risk_check=Required(b, calls=Between(1, 2)),
        quality_check=Required(a, calls=Between(1, 2)),
    ) -> Summary:
        """Compare weighted quality to risk."""
        ...

    return app


@pytest.mark.parametrize("raw", [True, False])
def test_weighted_independent_join(raw):
    events = []
    app = review(events)
    if raw:
        data = asyncio.run(
            app._runtime.call(app.endpoints[0], {"size": 10})
        ).model_dump()
    else:
        with TestClient(build_app(app)) as client:
            r = client.post("/review", json={"size": 10})
            assert r.status_code == 200
            data = r.json()
    assert data == {"margin": 25}
    assert events == [
        "quick",
        "deep",
        "small",
        "large",
        ("weight", 10),
        ("join", 30, 5),
    ]


@pytest.mark.parametrize("mode", ["third", "cycle", "disconnected"])
def test_reject_invalid_branches(mode):
    events = []
    with pytest.raises(TypeError):
        review(events, mode)
    assert not events
