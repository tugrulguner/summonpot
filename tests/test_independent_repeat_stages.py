"""Two bounded stages, identical output types, one resolved terminal."""

import json
from typing import Annotated, Literal

import pytest
from fastapi.testclient import TestClient
from pydantic import BaseModel, Field
from pydantic_ai.messages import ModelResponse, ToolCallPart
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


class Request(BaseModel):
    units: int


class Snapshot(BaseModel):
    value: int


class Quote(BaseModel):
    stock: int
    price: int


class Principal(BaseModel, frozen=True, extra="forbid"):
    tenant: str


def build(
    events, *, reverse=False, budget=4, mode="ok", dependent=False, second_only=False
):
    deadlines = []
    expected = (13 if reverse else 23) if dependent else 3

    def authenticate(request) -> Principal:
        events.append("auth")
        return Principal(tenant="trusted-only")

    async def inventory(units: int, check: Literal["local", "remote"]) -> Snapshot:
        events.append(check)
        deadlines.append(_runtime_deadline.get())
        if check == "remote" and mode == "first_failure":
            raise ValueError("private")
        if check == "remote" and mode == "first_timeout":
            _runtime_deadline.set(0.0)
        if mode == "constraint" and check == "remote":
            return Snapshot(value=24)
        return Snapshot(value=units + 10 if check == "local" else units + 20)

    async def pricing(
        units: Annotated[int, Field(le=23)],
        check: Literal["base", "discount", "premium"],
        tenant: str = "local",
    ) -> Snapshot:
        events.append(check)
        if dependent:
            events.append((units, tenant))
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
        assert "trusted-only" not in json.dumps(p)
        n = p["starts"]
        stage = p["operation"]
        assert p["validated_successes"] == n
        prior = {
            "inventory": [None, {"value": 13}],
            "pricing": [None, {"value": expected * 100}, {"value": expected * 90}],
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
        context=authenticate if dependent else None,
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
            "units": FromResult(
                stock,
                "value",
                invocation=None if mode == "unqualified_handoff" else "final",
            )
            if dependent or mode == "unqualified_handoff"
            else FromRequest("units"),
            **({"tenant": FromContext("tenant")} if dependent else {}),
            "check": AgentChoice(),
        },
        after=(stock,) if mode == "edge" else (),
    )
    if mode == "cycle":
        # Forge a reverse edge to test registration of a cyclic declaration.
        object.__setattr__(stock, "after", (price,))
    join = Operation(
        combine,
        after=(price,) if mode == "unread" else (),
        bind={
            "stock": FromRequest("units")
            if second_only
            else FromResult(stock, "value", invocation="final"),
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
        """Combine the validated inventory and pricing checks."""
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


@pytest.mark.parametrize("mode", ["edge", "bare", "unread", "unqualified_handoff"])
def test_refuse_unsupported(mode):
    events = []
    with pytest.raises(TypeError):
        build(events, mode=mode)
    assert not events


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("second_only", [False, True])
def test_final_handoff(reverse, second_only):
    events = []
    response = post(
        events, dependent=True, reverse=reverse, second_only=second_only, budget=5
    )
    stock = 13 if reverse else 23
    received = (stock, "trusted-only")
    assert response.status_code == 200, (response.text, events)
    assert response.json() == {
        "stock": 3 if second_only else stock,
        "price": stock * (120 if reverse else 90),
    }
    assert events == ["auth", "inventory:0", "local", "inventory:1"] + (
        [] if reverse else ["remote"]
    ) + [
        "pricing:0",
        "base",
        received,
        "pricing:1",
        "discount",
        received,
        "pricing:2",
    ] + (["premium", received] if reverse else []) + ["join"]


@pytest.mark.parametrize(
    "mode,status",
    [
        ("first_failure", 500),
        ("first_timeout", 504),
        ("fail", 500),
        ("expire", 504),
        ("budget", 429),
        ("constraint", 422),
    ],
)
def test_handoff_failure(mode, status):
    events = []
    response = post(
        events, dependent=True, mode=mode, budget=4 if mode == "budget" else 5
    )
    assert response.status_code == status, (response.text, events)
    assert "private" not in response.text
    assert "trusted-only" not in response.text
    expected: list[str | tuple[int, str]] = [
        "auth",
        "inventory:0",
        "local",
        "inventory:1",
        "remote",
    ]
    if mode == "constraint":
        assert response.json() == {
            "detail": "Request data did not satisfy a receiving operation contract."
        }
        expected.append("pricing:0")
    elif not mode.startswith("first_"):
        expected.extend(
            [
                "pricing:0",
                "base",
                (23, "trusted-only"),
                "pricing:1",
                "discount",
                (23, "trusted-only"),
            ]
        )
    assert events == expected


def test_handoff_cycle_rejected_before_authentication():
    events = []
    with pytest.raises(TypeError):
        build(events, dependent=True, mode="cycle")
    assert not events


@pytest.mark.parametrize("dependent", [False, True])
def test_dual_stages_require_standard_compilation(dependent):
    events = []
    app = build(events, dependent=dependent)
    with pytest.raises(TypeError, match="standard endpoint compilation"):
        _compile_endpoint(app.endpoints[0], allow_direct=False, context=app._context)
    assert not events
