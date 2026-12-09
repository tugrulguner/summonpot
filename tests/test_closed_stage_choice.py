"""A choice may use only the explicit projection of the closed stage."""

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
from summonpot.runtime import Runtime
from summonpot.server import build_app


class Request(BaseModel):
    units: int


class Candidate(BaseModel):
    service: str


class Snapshot(BaseModel):
    offers: list[Candidate]


class Quote(BaseModel):
    subtotal: int


class Report(BaseModel):
    subtotal: int
    service: str


def make_app(events, *, linear, offers, budget, finish, invalid, fail=False):
    def quote(units: int) -> Quote:
        events.append("quote")
        return Quote(subtotal=units * 100)

    def review(units: int, check: Literal["stock", "window"]) -> Snapshot:
        events.append(check)
        assert units == 3
        if fail and check == "window":
            raise ValueError("private inspection detail")
        return Snapshot(
            offers=[
                Candidate(service=service)
                for service in (
                    ["stock-only"] if check == "stock" and not finish else offers
                )
            ]
        )

    def eligible_offers(offers: list[Candidate]) -> list[Candidate]:
        events.append(("offers", [item.service for item in offers]))
        return offers

    def choose_report(
        subtotal: int, offer: Candidate, ignored: list[Candidate] | None = None
    ) -> Report:
        events.append("report")
        return Report(subtotal=subtotal, service=offer.service)

    def select(messages, info):
        assert not info.function_tools
        prompt = messages[-1].parts[-1].content
        if "previous_result" in prompt:
            starts = json.loads(prompt)["starts"]
            args = (
                {"decision": "finish"}
                if starts and finish
                else {"decision": "invoke", "argument_0": ("stock", "window")[starts]}
            )
        else:
            domain = json.loads(prompt.splitlines()[-1])["decision_slot_0"]
            assert domain["argument"] == "offer"
            assert [entry["value"]["service"] for entry in domain["candidates"]] == [
                "standard",
                "express",
            ]
            args = {"decision_slot_0": domain["candidates"][1]["token"]}
        events.append("model")
        return ModelResponse(parts=[ToolCallPart(info.output_tools[0].name, args)])

    cost = Operation(quote, bind={"units": FromRequest("units")})
    stage = Operation(
        review,
        bind={"units": FromRequest("units"), "check": AgentChoice()},
        after=(cost,) if linear else (),
    )
    domain = Operation(
        eligible_offers,
        bind={"offers": FromResult(stage, "offers", invocation="final")},
    )
    if invalid:

        def unrelated(units: int) -> list[Candidate]:
            raise AssertionError("must not run")

        domain = Operation(
            unrelated, bind={"units": FromRequest("units")}, after=(stage,)
        )
    chosen = Operation(
        choose_report,
        bind={
            "subtotal": FromResult(cost, "subtotal"),
            "offer": AgentChoice(from_result=domain),
            **(
                {"ignored": FromResult(stage, "offers", invocation="final")}
                if invalid
                else {}
            ),
        },
    )
    app = Summon(
        "closed-stage-offer",
        runtime=Runtime(
            model=FunctionModel(select),
            retries=0,
            usage_limits=UsageLimits(request_limit=budget),
        ),
    )

    @app("/quote")
    def endpoint(
        request: Request,
        a=Required(cost, calls=Exactly(1)),
        b=Required(stage, calls=Between(1, 2)),
        c=Required(domain, calls=Exactly(1)),
        d=Required(chosen, calls=Exactly(1)),
    ) -> Report:
        """Use the final inspection to quote an allowed delivery offer."""
        ...

    return app


@pytest.mark.parametrize("linear", [True, False])
@pytest.mark.parametrize("finish", [True, False])
@pytest.mark.parametrize(
    "offers,budget,status,selected",
    [
        (["standard", "express"], 3, 200, "express"),
        (["standard"], 2, 200, "standard"),
        ([], 3, 409, None),
        (["offer"] * 129, 3, 409, None),
        (["standard", "express"], 2, 429, None),
    ],
)
def test_closed_stage_choice(linear, finish, offers, budget, status, selected):
    events = []
    app = make_app(
        events,
        linear=linear,
        offers=offers,
        budget=budget,
        finish=finish,
        invalid=False,
    )
    with TestClient(build_app(app)) as client:
        response = client.post("/quote", json={"units": 3})
    assert response.status_code == status, response.text
    expected: list[str | tuple[str, list[str]]] = ["quote", "model", "stock", "model"]
    if not finish:
        expected.append("window")
    expected.append(("offers", offers))
    if selected:
        assert response.json() == {"subtotal": 300, "service": selected}
        if len(offers) > 1:
            expected.append("model")
        expected.append("report")
    assert events == expected


def test_ordering_edge_is_not_a_final_result_binding():
    events = []
    with pytest.raises(TypeError, match="explicit contract unenforced"):
        make_app(
            events,
            linear=True,
            offers=["standard"],
            budget=3,
            finish=False,
            invalid=True,
        )
    assert events == []


def test_failed_last_iteration_never_projects_or_selects():
    events = []
    app = make_app(
        events,
        linear=False,
        offers=["standard", "express"],
        budget=3,
        finish=False,
        invalid=False,
        fail=True,
    )
    with TestClient(build_app(app)) as client:
        response = client.post("/quote", json={"units": 3})
    assert response.status_code == 500
    assert "private inspection detail" not in response.text
    assert events == ["quote", "model", "stock", "model", "window"]


def test_even_linear_closed_choice_requires_standard_compilation():
    app = make_app(
        [], linear=True, offers=["standard"], budget=2, finish=False, invalid=False
    )
    with pytest.raises(TypeError, match="closed-result choice"):
        _compile_endpoint(app.endpoints[0], allow_direct=False)
