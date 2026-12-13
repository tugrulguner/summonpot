"""Select directly from one declared list in a closed repeated stage."""

import json
from typing import Literal

import pytest
from fastapi.testclient import TestClient
from pydantic import BaseModel, Field, RootModel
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


class Candidate(BaseModel):
    service: str
    internal: str = Field(default="candidate-private", exclude=True)


class Snapshot(BaseModel):
    offers: list[Candidate] = Field(serialization_alias="publicOffers")
    private_notes: str = "stage-private"
    hidden_offers: list[Candidate] = Field(default_factory=list, exclude=True)
    conditional_offers: list[Candidate] = Field(
        default_factory=list, exclude_if=lambda items: not items
    )


class Quote(BaseModel):
    subtotal: int


class NamedRoot(BaseModel):
    root: list[Candidate]


class Report(BaseModel):
    subtotal: int
    service: str


def make_app(
    events,
    *,
    linear,
    offers,
    budget,
    finish,
    direct,
    fail=False,
    field="offers",
    single_start=False,
    expire=False,
    mixed=False,
    snapshot_type: type[BaseModel] = Snapshot,
):
    def quote(units: int) -> Quote:
        events.append("quote")
        return Quote(subtotal=units * 100)

    async def review(units: int, check: Literal["stock", "window"]) -> BaseModel:
        events.append(check)
        assert units == 3
        if fail and check == "window":
            raise ValueError("private inspection detail")
        if expire and check == "window":
            _runtime_deadline.set(0.0)
        services = ["stock-only"] if check == "stock" and not finish else offers
        candidates = [Candidate(service=service) for service in services]
        if snapshot_type is Snapshot:
            return Snapshot(offers=candidates)
        return snapshot_type.model_validate(
            candidates if issubclass(snapshot_type, RootModel) else {"root": candidates}
        )

    # Register each concrete output type with the same inspection behavior.
    review.__annotations__["return"] = snapshot_type

    def eligible_offers(offers: list[Candidate]) -> list[Candidate]:
        events.append(("offers", [item.service for item in offers]))
        return offers

    def choose_report(
        subtotal: int, offer: Candidate, ignored: Candidate | None = None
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
            assert "candidate-private" not in prompt and "stage-private" not in prompt
            domain = json.loads(prompt.splitlines()[-1])["decision_slot_0"]
            assert domain["argument"] == "offer"
            assert [
                entry["value"]["service"] for entry in domain["candidates"]
            ] == offers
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
        bind={
            "offers": FromResult(
                stage,
                field if snapshot_type is not Snapshot else "offers",
                invocation="final",
            )
        },
    )
    source = (
        AgentChoice(from_result=stage, final_field=field)
        if direct
        else AgentChoice(from_result=domain)
    )
    bindings: dict[str, FromResult | AgentChoice] = {
        "subtotal": FromResult(cost, "subtotal"),
        "offer": source,
    }
    if mixed:
        bindings["ignored"] = AgentChoice(from_result=domain)
    chosen = Operation(choose_report, bind=bindings)
    app = Summon(
        "closed-stage-offer",
        runtime=Runtime(
            model=FunctionModel(select),
            retries=0,
            usage_limits=UsageLimits(request_limit=budget),
        ),
    )

    if direct and not mixed:

        @app("/quote")
        def direct_endpoint(
            request: Request,
            a=Required(cost, calls=Exactly(1)),
            b=Required(stage, calls=Exactly(1) if single_start else Between(1, 2)),
            d=Required(chosen, calls=Exactly(1)),
        ) -> Report:
            """Use the final inspection to quote an allowed delivery offer."""
            ...
    else:

        @app("/quote")
        def projected_endpoint(
            request: Request,
            a=Required(cost, calls=Exactly(1)),
            b=Required(stage, calls=Between(1, 2)),
            c=Required(domain, calls=Exactly(1)),
            d=Required(chosen, calls=Exactly(1)),
        ) -> Report:
            """Use the final inspection to quote an allowed delivery offer."""
            ...

    return app


@pytest.mark.parametrize("direct", [False, True])
@pytest.mark.parametrize("linear", [True, False])
@pytest.mark.parametrize("finish", [True, False])
@pytest.mark.parametrize(
    "offers,budget,status,selected",
    [
        (["standard", "express"], 3, 200, "express"),
        (["standard"], 2, 200, "standard"),
        ([], 3, 409, None),
        ([f"offer-{i}" for i in range(128)], 3, 200, "offer-1"),
        (["offer"] * 129, 3, 409, None),
        (["standard", "express"], 2, 429, None),
    ],
)
def test_closed_stage_choice(linear, finish, offers, budget, status, selected, direct):
    events = []
    app = make_app(
        events,
        linear=linear,
        offers=offers,
        budget=budget,
        finish=finish,
        direct=direct,
    )
    with TestClient(build_app(app)) as client:
        response = client.post("/quote", json={"units": 3})
    assert response.status_code == status, response.text
    expected: list[str | tuple[str, list[str]]] = ["quote", "model", "stock", "model"]
    if not finish:
        expected.append("window")
    if not direct:
        expected.append(("offers", offers))
    if selected:
        assert response.json() == {"subtotal": 300, "service": selected}
        if len(offers) > 1:
            expected.append("model")
        expected.append("report")
    assert events == expected


@pytest.mark.parametrize(
    "field",
    ["missing", "private_notes", "hidden_offers", "conditional_offers", "publicOffers"],
)
def test_field_must_be_declared_visible_candidate_list(field):
    events = []
    with pytest.raises(TypeError, match="visible typed candidate list"):
        make_app(
            events,
            linear=True,
            offers=["standard"],
            budget=2,
            finish=False,
            direct=True,
            field=field,
        )
    assert events == []


def test_exactly_once_producer_does_not_have_a_closed_stage():
    events = []
    with pytest.raises(TypeError, match="require a supported closed repeated stage"):
        make_app(
            events,
            linear=True,
            offers=["standard"],
            budget=2,
            finish=False,
            direct=True,
            single_start=True,
        )
    assert events == []


@pytest.mark.parametrize("snapshot_type", [RootModel[list[Candidate]], NamedRoot])
@pytest.mark.parametrize("direct", [True, False])
@pytest.mark.parametrize("finish", [True, False])
def test_root_list_choices(snapshot_type, direct, finish):
    events = []
    offers = ["standard", "express"] if finish else ["pickup"]
    app = make_app(
        events,
        linear=True,
        offers=offers,
        budget=3 if finish else 2,
        finish=finish,
        direct=direct,
        field="root",
        snapshot_type=snapshot_type,
    )
    with TestClient(build_app(app)) as client:
        response = client.post("/quote", json={"units": 3})
    assert response.status_code == 200, (response.text, events)
    assert response.json() == {"subtotal": 300, "service": offers[-1]}
    expected: list[object] = ["quote", "model", "stock", "model"]
    if not finish:
        expected.append("window")
    if not direct:
        expected.append(("offers", offers))
    if finish:
        expected.append("model")
    assert events == [*expected, "report"]


def test_failed_final_iteration_cannot_offer_earlier_results():
    events = []
    app = make_app(
        events,
        linear=False,
        offers=["standard", "express"],
        budget=3,
        finish=False,
        direct=True,
        fail=True,
    )
    with TestClient(build_app(app)) as client:
        response = client.post("/quote", json={"units": 3})
    assert response.status_code == 500
    assert events == ["quote", "model", "stock", "model", "window"]


def test_mixed_direct_and_projected_choices_refuse_at_registration():
    events = []
    with pytest.raises(TypeError, match="require a supported closed repeated stage"):
        make_app(
            events,
            linear=True,
            offers=["standard"],
            budget=3,
            finish=False,
            direct=True,
            mixed=True,
        )
    assert events == []


def test_deadline_during_closing_invocation_prevents_selection():
    events = []
    app = make_app(
        events,
        linear=False,
        offers=["standard", "express"],
        budget=3,
        finish=False,
        direct=True,
        expire=True,
    )
    with TestClient(build_app(app)) as client:
        response = client.post("/quote", json={"units": 3})
    assert response.status_code == 504, response.text
    assert events == ["quote", "model", "stock", "model", "window"]


def test_direct_final_choice_cannot_fall_back_to_compatibility_compilation():
    app = make_app(
        [], linear=True, offers=["standard"], budget=3, finish=False, direct=True
    )
    with pytest.raises(TypeError, match="closed-result choice"):
        _compile_endpoint(app.endpoints[0], allow_direct=False)
