"""Intersect two final lists before selection."""

import json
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

    def stock(options: list[Option], step: Literal["old", "current"]) -> Quote:
        events.append(step)
        assert options[0].name == "forbidden"
        if step == "old":
            return Quote(options=options)
        if mode == "stock_fail":
            raise ValueError("private-quote")
        return Quote(options=[Option(name="stock_only"), *options[1:]])

    async def eligible(options: list[Option], inventory: list[Option]) -> list[Option]:
        events.append("filter")
        if mode == "deadline":
            _runtime_deadline.set(0.0)
        return [o for o in options if o in inventory]

    def choose(item: Option) -> Selected:
        events.append(item.name)
        return Selected(name=item.name)

    def choose_twice(item: Option, extra: Option) -> Selected:
        raise AssertionError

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
                "stock": ["old", "current"],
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
                and "stock_only" not in prompt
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
    final = FromResult(rates, "options", invocation="final")
    inventory = Operation(stock, bind={"options": final, "step": AgentChoice()})
    allowed = Operation(
        eligible,
        bind={
            "options": final,
            "inventory": FromResult(inventory, "options", invocation="final"),
        },
    )
    bindings = {"item": AgentChoice(from_result=allowed)}
    if mode in ("rates", "stock"):
        bindings["extra"] = AgentChoice(
            from_result=rates if mode == "rates" else inventory, final_field="options"
        )
    service = Operation(choose_twice if "extra" in bindings else choose, bind=bindings)
    result = Operation(finish, bind={"name": FromResult(service, "name")})
    app = Summon(
        "filtered",
        runtime=Runtime(
            model=FunctionModel(model),
            retries=0,
            usage_limits=UsageLimits(request_limit=4 if mode == "budget" else 5),
        ),
    )

    @app("/filtered")
    def endpoint(
        request: Order,
        report=Required(result, calls=Exactly(1)),
        slots=Required(inventory, calls=Between(1, 2)),
        chosen=Required(service, calls=Exactly(1)),
        policy=Required(allowed, calls=Exactly(1)),
        offers=Required(rates, calls=Between(1, 2)),
    ) -> Receipt:
        """Choose an in-stock offer."""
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
        (2, "stock_fail", 500),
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
        expected.extend(["old", "current"])
        if mode != "stock_fail":
            expected.append("filter")
    if status == 200:
        if count > 1:
            expected.append("select")
        expected.extend([str(count - 1), "finish"])
        assert response.json() == {"price": count - 1}
    assert events == expected


@pytest.mark.parametrize("mode", ["rates", "stock"])
def test_cannot_reuse_sources(mode):
    events = []
    with pytest.raises(
        TypeError,
        match="Direct final-field choices require a supported closed repeated stage",
    ):
        filtered(events, mode=mode)
    assert events == []
