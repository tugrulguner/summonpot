"""One bounded stage closes before its readers and never interleaves siblings."""

import asyncio
import json
from dataclasses import replace
from pathlib import Path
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
from summonpot._execution import _REGISTERED_PLANS, _compile_endpoint
from summonpot.runtime import Runtime, _runtime_deadline
from summonpot.server import build_app


class Request(BaseModel):
    units: int


class Quote(BaseModel):
    cents: int


class Review(BaseModel):
    check: str


class Report(BaseModel):
    cents: int
    final_check: str


def make_app(
    events,
    *,
    review_first=False,
    finish=False,
    limit=2,
    fail=False,
    invalid=None,
    tool_limit=None,
    linear=False,
):
    def quote(units: int) -> Quote:
        events.append("quote")
        return Quote(cents=units * 1250)

    def review(units: int, check: Literal["stock", "packing"]) -> Review:
        assert units == 3
        events.append(check)
        if fail and check == "packing":
            raise ValueError("private detail")
        return Review(check=check)

    def combine(cents: int, final_check: str) -> Report:
        events.append("combine")
        return Report(cents=cents, final_check=final_check)

    def select(messages, info):
        assert not info.function_tools
        evidence = json.loads(messages[-1].parts[-1].content)
        previous = evidence["previous_result"]
        if previous is None:
            decision = {"decision": "invoke", "argument_0": "stock"}
        else:
            assert previous == {"check": "stock"}
            decision = (
                {"decision": "finish"}
                if finish
                else {"decision": "invoke", "argument_0": "packing"}
            )
        events.append("select")
        return ModelResponse(parts=[ToolCallPart(info.output_tools[0].name, decision)])

    quoted = Operation(quote, bind={"units": FromRequest("units")})
    checked = Operation(
        review,
        bind={"units": FromRequest("units"), "check": AgentChoice()},
        after=(quoted,) if linear else (),
    )
    bindings: dict[str, FromResult | FromRequest] = {
        "cents": FromResult(quoted, "cents"),
        "final_check": FromResult(checked, "check", invocation="final"),
    }
    if invalid == "disconnected":
        bindings["cents"] = FromRequest("units")
    if invalid == "unclosed":
        bindings["final_check"] = FromResult(checked, "check")
    combined = Operation(combine, bind=bindings)
    app = Summon(
        "repeat-branch",
        runtime=Runtime(
            model=FunctionModel(select),
            retries=0,
            usage_limits=UsageLimits(request_limit=limit, tool_calls_limit=tool_limit),
        ),
    )
    markers = [
        Required(quoted, calls=Exactly(1)),
        Required(checked, calls=Between(1, 2)),
    ]
    if review_first:
        markers.reverse()

    @app("/review")
    def endpoint(
        request: Request,
        report=Required(combined, calls=Exactly(1)),
        first=markers[0],
        second=markers[1],
    ) -> Report:
        """Return a quote with the final bounded review observation."""
        ...

    return app


def post(app):
    with TestClient(build_app(app)) as client:
        return client.post("/review", json={"units": 3})


@pytest.mark.parametrize("review_first", [False, True])
@pytest.mark.parametrize("finish", [False, True])
def test_independent_stage_runs_to_closure_before_join(review_first, finish):
    events = []
    response = post(make_app(events, review_first=review_first, finish=finish))
    assert response.status_code == 200, response.text
    assert response.json() == {
        "cents": 3750,
        "final_check": "stock" if finish else "packing",
    }
    stage = ["select", "stock", "select"] + ([] if finish else ["packing"])
    expected = (
        [*stage, "quote", "combine"] if review_first else ["quote", *stage, "combine"]
    )
    assert events == expected


@pytest.mark.parametrize("invalid", ["disconnected", "unclosed"])
def test_invalid_stage_graph_rejects_before_work(invalid):
    events = []
    with pytest.raises(TypeError):
        make_app(events, invalid=invalid)
    assert events == []


@pytest.mark.parametrize(
    ("limit", "fail", "expected"), [(1, False, 429), (2, True, 500)]
)
def test_failed_stage_never_releases_join(limit, fail, expected):
    events = []
    response = post(make_app(events, limit=limit, fail=fail))
    assert response.status_code == expected, response.text
    assert "private detail" not in response.text
    assert events == ["quote", "select", "stock"] + (
        ["select", "packing"] if fail else []
    )


def test_function_tool_quota_rejects_before_either_branch():
    events = []
    assert post(make_app(events, tool_limit=1)).status_code == 500
    assert events == []


def test_compatibility_compilation_rejects_graph_but_keeps_linear_stage():
    events = []
    with pytest.raises(TypeError, match="require standard endpoint compilation"):
        _compile_endpoint(make_app(events).endpoints[0], allow_direct=False)
    assert (
        _compile_endpoint(
            make_app(events, linear=True).endpoints[0], allow_direct=False
        ).repeated_order
        is not None
    )
    assert events == []


@pytest.mark.parametrize(
    ("audit_mode", "status"), [("normal", 200), ("expired", 504), ("invalid", 502)]
)
def test_final_audit_preserves_deadline_and_output_error(
    monkeypatch, audit_mode, status
):
    events = []
    app = make_app(events)
    key = id(app.endpoints[0])
    reference, plan = _REGISTERED_PLANS[key]
    auditor = plan.output_auditor
    assert auditor is not None
    audited = []

    def audit(result):
        audited.append(result.final_check)
        if audit_mode == "invalid":
            object.__setattr__(
                result, "__pydantic_extra__", {"cents": "private audit detail"}
            )
            return auditor(result)
        value = auditor(result)
        if audit_mode == "expired":
            # Expire the request at finalization without relying on host timing.
            _runtime_deadline.set(0.0)
        return value

    monkeypatch.setitem(
        _REGISTERED_PLANS, key, (reference, replace(plan, output_auditor=audit))
    )
    response = post(app)
    assert response.status_code == status, response.text
    assert audited == ["packing"]
    assert "private audit detail" not in response.text
    assert events == ["quote", "select", "stock", "select", "packing", "combine"]


def test_packaged_guidance_distinguishes_unreleased_stage_graph_from_v016():
    path = Path(__file__).parents[1] / "src/summonpot/templates/skills/summonpot.md"
    section = (
        path.read_text()
        .split("## Unreleased: one bounded repeated stage in branch/join\n", 1)[1]
        .split("\n## ", 1)[0]
    )
    assert 'invocation="final"' in section
    assert "run the whole stage to closure before advancing" in section
    assert "Published v0.16.0 retains the linear restriction" in section


def test_two_readers_join_the_same_closed_invocation_with_an_independent_helper():
    events = []

    def inspect(value: int, check: Literal["weight", "height"]) -> Review:
        assert value == 7
        events.append(check)
        return Review(check=check)

    def shipping(value: int) -> Quote:
        events.append("shipping")
        return Quote(cents=value * 2)

    def label(check: str) -> Review:
        events.append(f"label:{check}")
        return Review(check=check)

    def reconcile(cents: int, label_check: str, check: str) -> Report:
        events.append(f"reconcile:{check}")
        assert label_check == check
        return Report(cents=cents, final_check=check)

    def select(messages, info):
        evidence = json.loads(messages[-1].parts[-1].content)
        choice = ("weight", "height")[evidence["starts"]]
        return ModelResponse(
            parts=[
                ToolCallPart(
                    info.output_tools[0].name,
                    {"decision": "invoke", "argument_0": choice},
                )
            ]
        )

    stage = Operation(
        inspect, bind={"value": FromRequest("units"), "check": AgentChoice()}
    )
    charge = Operation(shipping, bind={"value": FromRequest("units")})
    closing_check = FromResult(stage, "check", invocation="final")
    printed = Operation(label, bind={"check": closing_check}, after=(stage,))
    reconciled = Operation(
        reconcile,
        bind={
            "cents": FromResult(charge, "cents"),
            "label_check": FromResult(printed, "check"),
            "check": closing_check,
        },
    )
    app = Summon("parcel", runtime=Runtime(model=FunctionModel(select), retries=0))

    @app("/parcel")
    def parcel(
        request: Request,
        result=Required(reconciled, calls=Exactly(1)),
        label_step=Required(printed, calls=Exactly(1)),
        measures=Required(stage, calls=Between(2, 2)),
        cost=Required(charge, calls=Exactly(1)),
    ) -> Report:
        """Join a shipping charge and a label with the final measurement."""
        ...

    result = asyncio.run(app._runtime.call(app.endpoints[0], {"units": 7}))
    assert result == Report(cents=14, final_check="height")
    assert events == [
        "weight",
        "height",
        "label:height",
        "shipping",
        "reconcile:height",
    ]
