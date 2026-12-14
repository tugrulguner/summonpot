"""Two independent repeat stages, identical output types, one resolved join."""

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


class Request(BaseModel):
    units: int


class Snapshot(BaseModel):
    value: int


class Quote(BaseModel):
    stock: int
    price: int


def build(events, *, reverse=False, budget=4, mode="ok"):
    deadlines = []

    async def inventory(units: int, check: Literal["local", "remote"]) -> Snapshot:
        events.append(check)
        deadlines.append(_runtime_deadline.get())
        if check == "remote" and mode == "first_failure":
            raise ValueError("private")
        if check == "remote" and mode == "first_timeout":
            _runtime_deadline.set(0.0)
        return Snapshot(value=units + 10 if check == "local" else units + 20)

    async def pricing(
        units: int, check: Literal["base", "discount", "premium"]
    ) -> Snapshot:
        events.append(check)
        deadlines.append(_runtime_deadline.get())
        if mode == "fail" and check == "discount":
            raise ValueError("private")
        if mode == "expire" and check == "discount":
            _runtime_deadline.set(0.0)
        return Snapshot(
            value=units * {"base": 100, "discount": 90, "premium": 120}[check]
        )

    def combine(stock: int, price: int) -> Quote:
        events.append("join")
        assert len(set(deadlines)) == 1 and deadlines[0] is not None
        return Quote(stock=stock, price=price)

    def select(messages, info):
        assert not info.function_tools
        p = json.loads(messages[-1].parts[-1].content)
        n = p["starts"]
        stage = p["operation"]
        assert p["validated_successes"] == n
        prior = {
            "inventory": [None, {"value": 13}],
            "pricing": [None, {"value": 300}, {"value": 270}],
        }
        assert p["previous_result"] == prior[stage][n]
        assert (p["minimum_successes"], p["maximum_starts"]) == (
            {"inventory": (1, 2), "pricing": (2, 3)}[stage]
        )
        actions = {
            "inventory": ["local", None if reverse else "remote"],
            "pricing": ["base", "discount", "premium" if reverse else None],
        }
        action = actions[stage][n]
        if mode == "too_early" and stage == "pricing" and n == 1:
            action = None
        events.append(f"{stage}:{n}")
        args = (
            {"decision": "finish"}
            if action is None
            else {"decision": "invoke", "argument_0": action}
        )
        return ModelResponse(parts=[ToolCallPart(info.output_tools[0].name, args)])

    app = Summon(
        "dual",
        runtime=Runtime(
            model=FunctionModel(select),
            timeout=10.0,
            retries=0,
            usage_limits=UsageLimits(request_limit=budget),
        ),
    )
    stock = Operation(
        inventory, bind={"units": FromRequest("units"), "check": AgentChoice()}
    )
    price = Operation(
        pricing,
        bind={
            "units": FromResult(stock, "value", invocation="final")
            if mode == "chained"
            else FromRequest("units"),
            "check": AgentChoice(),
        },
        after=(stock,) if mode == "edge" else (),
    )
    join = Operation(
        combine,
        after=(price,) if mode == "unread" else (),
        bind={
            "stock": FromResult(stock, "value", invocation="final"),
            "price": FromResult(
                stock if mode == "unread" else price,
                "value",
                invocation=None if mode == "bare" else "final",
            ),
        },
    )
    a = Required(stock, calls=Between(1, 2))
    b = Required(price, calls=Between(2, 3))

    @app("/quote")
    def endpoint(
        request: Request,
        terminal=Required(join, calls=Exactly(1)),
        first=b if reverse else a,
        second=a if reverse else b,
    ) -> Quote:
        """Join independently validated inventory and pricing checks."""
        ...

    return app


def post(events, **kw):
    with TestClient(build_app(build(events, **kw))) as client:
        return client.post("/quote", json={"units": 3})


@pytest.mark.parametrize("reverse", [False, True])
def test_final_identity_and_order(reverse):
    events = []
    response = post(events, reverse=reverse, budget=5)
    assert response.status_code == 200, (response.text, events)
    if reverse:
        assert response.json() == {"stock": 13, "price": 360}
        assert events == [
            "pricing:0",
            "base",
            "pricing:1",
            "discount",
            "pricing:2",
            "premium",
            "inventory:0",
            "local",
            "inventory:1",
            "join",
        ]
    else:
        assert response.json() == {"stock": 23, "price": 270}
        assert events == [
            "inventory:0",
            "local",
            "inventory:1",
            "remote",
            "pricing:0",
            "base",
            "pricing:1",
            "discount",
            "pricing:2",
            "join",
        ]


@pytest.mark.parametrize(
    "mode,status", [("ok", 429), ("fail", 500), ("expire", 504), ("too_early", 502)]
)
def test_refusal(mode, status):
    events = []
    response = post(events, mode=mode, budget=4 if mode == "ok" else 5)
    assert response.status_code == status, (response.text, events)
    assert "private" not in response.text
    assert events == [
        "inventory:0",
        "local",
        "inventory:1",
        "remote",
        "pricing:0",
        "base",
        "pricing:1",
    ] + ([] if mode == "too_early" else ["discount"])


@pytest.mark.parametrize(
    "mode,status", [("first_failure", 500), ("first_timeout", 504)]
)
def test_first_failure_blocks_every_later_start(mode, status):
    events = []
    response = post(events, mode=mode, budget=5)
    assert response.status_code == status
    assert events == ["inventory:0", "local", "inventory:1", "remote"]


@pytest.mark.parametrize("mode", ["edge", "bare", "unread", "chained"])
def test_refuse_unsupported(mode):
    events = []
    with pytest.raises(TypeError):
        build(events, mode=mode)
    assert not events


def test_dual_stages_require_standard_compilation():
    events = []
    app = build(events)
    with pytest.raises(TypeError, match="standard endpoint compilation"):
        _compile_endpoint(app.endpoints[0], allow_direct=False)
    assert not events
