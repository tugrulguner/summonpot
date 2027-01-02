"""Application filtering between two repeated operations."""

import json
from contextlib import nullcontext
from typing import Literal

import pytest
from fastapi.testclient import TestClient
from pydantic_ai.messages import ModelResponse, ToolCallPart
from pydantic_ai.models.function import FunctionModel
from pydantic_ai.usage import UsageLimits
from test_multi_stage_choices import Option, Order, Quote, Receipt, Selected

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


def filtered(events, count=2, mode=""):
    def quote(units: int, step: Literal["standard", "discount"]) -> Quote:
        events.append(step)
        if step == "standard":
            return Quote(options=[Option(name="obsolete")])
        if mode == "fail":
            raise ValueError("private-quote")
        return Quote(
            options=[
                Option(name="forbidden"),
                *[Option(name=str(i)) for i in range(count)],
            ]
        )

    async def eligible(options: list[Option]) -> list[Option]:
        events.append("filter")
        if mode == "deadline":
            _runtime_deadline.set(0.0)
        return [o for o in options if o.name != "forbidden"]

    def choose(item: Option, extra: Option | None = None) -> Selected:
        events.append(item.name)
        return Selected(name=item.name)

    def availability(name: str, step: Literal["late", "early"]) -> Selected:
        events.append(step)
        return Selected(name=name)

    def finish(name: str) -> Receipt:
        events.append("finish")
        return Receipt(price=int(name))

    def model(messages, info):
        assert not info.function_tools
        prompt = messages[-1].parts[-1].content
        if "previous_result" in prompt:
            state = json.loads(prompt)
            actions = {
                "quote": ["standard", "discount"],
                "availability": ["late", "early"],
            }
            args = {
                "decision": "invoke",
                "argument_0": actions[state["operation"]][state["starts"]],
            }
        else:
            events.append("select")
            assert (
                "private-quote" not in prompt
                and "forbidden" not in prompt
                and "obsolete" not in prompt
            )
            options = json.loads(prompt.splitlines()[-1])["decision_slot_0"][
                "candidates"
            ]
            assert [o["value"]["name"] for o in options] == list(map(str, range(count)))
            args = {"decision_slot_0": options[-1]["token"]}
        return ModelResponse(parts=[ToolCallPart(info.output_tools[0].name, args)])

    rates = Operation(
        quote, bind={"units": FromRequest("units"), "step": AgentChoice()}
    )
    allowed = Operation(
        eligible, bind={"options": FromResult(rates, "options", invocation="final")}
    )
    bindings = {"item": AgentChoice(from_result=allowed)}
    if mode == "mixed":
        bindings["extra"] = AgentChoice(from_result=rates, final_field="options")
    if mode == "duplicate":
        bindings["extra"] = bindings["item"]
    service = Operation(choose, bind=bindings)
    windows = Operation(
        availability, bind={"name": FromResult(service, "name"), "step": AgentChoice()}
    )
    result = Operation(
        finish, bind={"name": FromResult(windows, "name", invocation="final")}
    )
    app = Summon(
        "filtered",
        runtime=Runtime(
            model=FunctionModel(model),
            retries=0,
            usage_limits=UsageLimits(request_limit=2 if mode == "budget" else 5),
        ),
    )

    @app("/filtered")
    def endpoint(
        request: Order,
        report=Required(result, calls=Exactly(1)),
        slots=Required(windows, calls=Between(1, 2)),
        chosen=Required(service, calls=Exactly(1)),
        policy=Required(allowed, calls=Exactly(1)),
        offers=Required(rates, calls=Between(1, 2)),
    ) -> Receipt:
        """Choose an eligible offer and check availability."""
        ...

    return app


@pytest.mark.parametrize(
    "count,mode,status",
    [
        (2, "", 200),
        (1, "", 200),
        (128, "", 200),
        (129, "", 409),
        (0, "", 409),
        (2, "budget", 429),
        (2, "fail", 500),
        (2, "deadline", 504),
    ],
)
def test_filtered(count, mode, status):
    events = []
    app = filtered(events, count, mode)
    with pytest.raises(TypeError):
        _compile_endpoint(app.endpoints[0], allow_direct=False)
    with TestClient(build_app(app)) as client:
        response = client.post("/filtered", json={"units": 5})
    assert response.status_code == status, (events, response.text)
    assert "private-quote" not in response.text
    expected = ["standard", "discount"]
    if mode != "fail":
        expected.append("filter")
    if status == 200:
        if count > 1:
            expected.append("select")
        expected.extend([str(count - 1), "late", "early", "finish"])
        assert response.json() == {"price": count - 1}
    assert events == expected


@pytest.mark.parametrize("mode", ["mixed", "duplicate"])
def test_cannot_select_twice_from_one_stage(mode):
    events = []
    with pytest.raises(TypeError, match="closed repeated"):
        filtered(events, mode=mode)
    assert not events


@pytest.mark.parametrize(
    "mode", ["valid", "two_sources", "ordering_only", "agent_filter"]
)
def test_policy_requires_ordered_final_sources_and_deterministic_inputs(mode):
    def first(units: int, step: Literal["a", "b"]) -> Quote:
        raise AssertionError

    def second(options: list[Option], step: Literal["a", "b"]) -> Quote:
        raise AssertionError

    def policy(
        options: list[Option],
        other: list[Option] | None = None,
        pick: Option | None = None,
    ) -> list[Option]:
        raise AssertionError

    def finish(item: Option) -> Receipt:
        raise AssertionError

    a = Operation(first, bind={"units": FromRequest("units"), "step": AgentChoice()})
    initial = FromResult(a, "options", invocation="final")
    b = Operation(second, bind={"options": initial, "step": AgentChoice()})
    inputs: dict[str, FromResult | AgentChoice] = {
        "options": FromResult(b, "options", invocation="final")
    }
    if mode == "two_sources":
        inputs["other"] = initial
    if mode == "agent_filter":
        inputs["pick"] = AgentChoice(from_result=a, final_field="options")
    allowed = Operation(
        policy, bind=inputs, after=(a,) if mode == "ordering_only" else ()
    )
    result = Operation(finish, bind={"item": AgentChoice(from_result=allowed)})
    app = Summon("policy")
    error = (
        "closed repeated"
        if mode == "agent_filter"
        else "cannot enforce the declared call bound"
    )
    with (
        nullcontext()
        if mode in ("valid", "two_sources")
        else pytest.raises(TypeError, match=error)
    ):

        @app("/policy")
        def endpoint(
            request: Order,
            one=Required(a, calls=Between(1, 2)),
            two=Required(b, calls=Between(1, 2)),
            eligible=Required(allowed, calls=Exactly(1)),
            response=Required(result, calls=Exactly(1)),
        ) -> Receipt:
            """Reject ambiguous or unauthorized filtering."""
            ...
