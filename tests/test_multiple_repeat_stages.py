"""Join two closed stages before a third, with the terminal declared first."""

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


class Customer(BaseModel, frozen=True, extra="forbid"):
    account: str


class Value(BaseModel):
    amount: int


class Quote(BaseModel):
    units: int
    cents: int


def build(events, mode="ok", barrier=None):
    def authenticate(request) -> Customer:
        return Customer(account="private-a")

    def inventory(units: int, source: Literal["local", "regional"]) -> Value:
        events.append((source, units))
        return Value(amount=units if source == "regional" else 1)

    def price(units: int, rate: Literal["base", "bulk"]) -> Value:
        events.append((rate, units))
        return Value(amount=80 if rate == "bulk" and units >= 10 else 100)

    async def subtotal(units: int, cents: int) -> Value:
        events.append(("subtotal", units, cents))
        if barrier is not None:
            await asyncio.wait_for(barrier.wait(), timeout=5)
        if mode == "expired":
            _runtime_deadline.set(0.0)
        return Value(amount=units * cents)

    def payment(
        amount: int, account: str, method: Literal["card", "cash", "bank"]
    ) -> Value:
        events.append((method, account, amount))
        if method == "cash":
            if mode == "failed":
                raise ValueError("private")
            if mode == "invalid":
                return Value.model_construct(amount="private")
        return Value(amount=amount + {"card": 20, "cash": 0, "bank": 5}[method])

    def quote(units: int, cents: int) -> Quote:
        events.append(("quote", units, cents))
        return Quote(units=units, cents=cents)

    def select(messages, info):
        body = next(
            p.content
            for msg in messages
            for p in msg.parts
            if isinstance(p, UserPromptPart) and isinstance(p.content, str)
        )
        assert "private" not in body and not info.function_tools
        prompt = json.loads(body)
        name, n = prompt["operation"], prompt["starts"]
        assert n == prompt["validated_successes"]
        if n == 0:
            assert prompt["previous_result"] is None
        elif name == "payment" and barrier is None:
            assert prompt["previous_result"] == {"amount": 820 if n == 1 else 800}
        if mode == "retry" and name == "payment" and "retry" not in events:
            events.append("retry")
            args = {"decision": "finish"}
        elif mode == "finish" and name == "payment" and n == 2:
            args = {"decision": "finish"}
        else:
            choice = {
                "inventory": ["local", "regional"],
                "price": ["base", "bulk"],
                "payment": ["card", "cash", "bank"],
            }[name][n]
            args = {"decision": "invoke", "argument_0": choice}
        return ModelResponse(parts=[ToolCallPart(info.output_tools[0].name, args)])

    limit = {"budget": 5, "retry": 7, "finish": 7, "long": 7}.get(mode, 6)
    app = Summon(
        "checkout",
        context=authenticate,
        runtime=Runtime(
            model=FunctionModel(select),
            usage_limits=UsageLimits(request_limit=limit),
            timeout=10,
            retries=int(mode == "retry"),
        ),
    )
    stock = Operation(
        inventory, bind={"units": FromRequest("units"), "source": AgentChoice()}
    )
    pricing = Operation(
        price, bind={"units": FromRequest("units"), "rate": AgentChoice()}
    )
    available = FromResult(stock, "amount", invocation="final")
    total = Operation(
        subtotal,
        bind={
            "units": available,
            "cents": FromResult(pricing, "amount", invocation="final"),
        },
    )
    pay = Operation(
        payment,
        bind={
            "amount": FromResult(total, "amount"),
            "account": FromContext("account"),
            "method": AgentChoice(),
        },
        after=(stock,) if mode == "ordering" else (),
    )
    end = Operation(
        quote,
        bind={
            "units": available,
            "cents": FromResult(
                pay, "amount", invocation=None if mode == "bare" else "final"
            ),
        },
    )

    @app("/quote")
    def checkout(
        request: Order,
        result=Required(end, calls=Exactly(1)),
        options=Required(
            pay, calls=Between(2, 3) if mode in ("long", "finish") else Between(1, 2)
        ),
        calculate=Required(total, calls=Exactly(1)),
        rates=Required(pricing, calls=Between(1, 2)),
        counts=Required(stock, calls=Between(1, 2)),
    ) -> Quote:
        """Quote the final payment option for the selected inventory and price."""
        ...

    return app


@pytest.mark.parametrize("mode", ["ok", "long", "finish", "retry"])
def test_mixed_stages_close_in_dependency_then_declaration_order(mode):
    events = []
    with TestClient(build_app(build(events, mode))) as client:
        response = client.post("/quote", json={"units": 10})
    cents = 805 if mode == "long" else 800
    assert response.status_code == 200, response.text
    assert response.json() == {"units": 10, "cents": cents}
    assert events == [
        ("base", 10),
        ("bulk", 10),
        ("local", 10),
        ("regional", 10),
        ("subtotal", 10, 80),
        *(["retry"] if mode == "retry" else []),
        ("card", "private-a", 800),
        ("cash", "private-a", 800),
        *([("bank", "private-a", 800)] if mode == "long" else []),
        ("quote", 10, cents),
    ]


@pytest.mark.parametrize(
    "mode,status,last",
    [
        ("failed", 500, "cash"),
        ("invalid", 502, "cash"),
        ("budget", 429, "card"),
        ("expired", 504, "subtotal"),
    ],
)
def test_no_terminal_or_fallback_after_late_failure(mode, status, last):
    events = []
    with TestClient(build_app(build(events, mode))) as client:
        response = client.post("/quote", json={"units": 10})
    assert response.status_code == status and "private" not in response.text
    assert [e[0] for e in events] == [
        "base",
        "bulk",
        "local",
        "regional",
        "subtotal",
        "card",
        "cash",
    ][: {"subtotal": 5, "card": 6, "cash": 7}[last]]


def test_overlapping_calls_isolate_closures_principals_and_budgets():
    async def exercise():
        events = []
        app = build(events, barrier=asyncio.Barrier(2))

        async def call(units, account):
            return await app._runtime.call(
                app.endpoints[0], {"units": units}, context=Customer(account=account)
            )

        first, second = await asyncio.gather(
            call(10, "private-a"), call(3, "private-b")
        )
        assert first == Quote(units=10, cents=800)
        assert second == Quote(units=3, cents=300)
        assert sorted(e for e in events if e[0] in ("card", "cash")) == [
            (method, account, amount)
            for method in ("card", "cash")
            for account, amount in [("private-a", 800), ("private-b", 300)]
        ]

    asyncio.run(exercise())


@pytest.mark.parametrize("mode", ["ordering", "bare"])
def test_third_stage_requires_data_dependencies_and_final_read(mode):
    events = []
    with pytest.raises(TypeError, match="closed repeated producer"):
        build(events, mode)
    assert events == []


def test_helpers_require_standard_compilation():
    events = []
    app = build(events)
    with pytest.raises(TypeError, match="standard endpoint compilation"):
        _compile_endpoint(app.endpoints[0], allow_direct=False, context=app._context)
    assert not events
