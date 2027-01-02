"""The shipped skill is documentation; these guard what it must keep saying.

Each assertion pins a rule the framework enforces at registration. If the framework
changes, the skill has to change with it, and this test is what forces that.
"""

from __future__ import annotations

import re

import pytest

from summonpot.skills.content import SKILL_DESCRIPTION, SKILL_NAME, skill_body


def test_skill_limits_multi_source_choices():
    section = (
        skill_body()
        .split("## Unreleased: combine final results", 1)[1]
        .split("\n## ", 1)[0]
    )
    assert 'FromResult(capacity, "available", invocation="final")' in section
    assert "counts as the one choice for every contributing stage" in section
    assert "must not take an `AgentChoice`" in section


def test_skill_limits_filtered_stage_choices():
    section = (
        skill_body()
        .split("## Version 0.23.0: filter a final list before choosing", 1)[1]
        .split("\n## ", 1)[0]
    )
    assert 'FromResult(rates, "services", invocation="final")' in section
    assert "AgentChoice(from_result=eligible)" in section
    assert "one choice per stage, either filtered or direct" in section


def test_skill_limits_choices_across_repeat_stages():
    section = (
        skill_body()
        .split("## Version 0.22.0: choices across ordered repeat stages", 1)[1]
        .split("\n## ", 1)[0]
    )
    assert "unique dependency order" in section
    assert 'final_field="services"' in section
    assert "one direct list choice per repeated producer" in section
    assert "one request budget and deadline" in section


def test_skill_explains_multiple_bounded_stages():
    section = (
        skill_body()
        .split("## Version 0.21.0: multiple bounded stages", 1)[1]
        .split("\n## ", 1)[0]
    )
    assert 'invocation="final"' in section
    assert "declaration order" in section
    assert "request budget and deadline" in section
    assert "one resolved terminal" in section


def test_skill_distinguishes_helper_results_from_closed_stage_results():
    section = (
        skill_body()
        .split("## Version 0.20.0: deterministic helpers with two repeat stages", 1)[1]
        .split("\n## ", 1)[0]
    )
    assert 'FromResult(stock, "available", invocation="final")' in section
    assert 'FromResult(policy, "eligible")' in section
    assert "`Exactly(1)`" in section
    assert "`after` alone" in section


def test_skill_explains_dependent_repeat_stages():
    section = (
        skill_body()
        .split("## Version 0.19.0: dependent repeat stages", 1)[1]
        .split("\n## ", 1)[0]
    )
    assert 'FromResult(stock, "available", invocation="final")' in section
    assert "shared request budget and deadline" in section
    assert "`after` alone" in section


def test_skill_ships_inside_the_package():
    assert skill_body().strip()
    assert SKILL_NAME == "summonpot"


def test_skill_documents_annotated_endpoint_metadata():
    body = " ".join(skill_body().split())
    assert "Annotated[RequestModel, ...]" in body
    assert "Annotated[ResponseModel, ...]" in body
    assert "not again during HTTP serialization" in body
    assert "registered serializers and inert output-storage audit" in body
    assert "exact response annotation, including its metadata" in body
    assert "`self` or `cls` remain ordinary request fields" in body


def test_description_says_when_to_load_it():
    """An agent reads only the description when deciding to open the skill."""
    assert "@summon" in SKILL_DESCRIPTION
    assert "bounded checkpoints" in SKILL_DESCRIPTION
    assert "branch/join" in SKILL_DESCRIPTION
    assert len(SKILL_DESCRIPTION) < 500


@pytest.mark.parametrize(
    "rule",
    [
        "Use `...`",  # complete declaration syntax, not an abstract implementation
        "docstring",  # required, and it is the goal
        "start with `/`",  # path validation
        "(path, method)",  # duplicate-route rule
        "OpenAPI `operationId`",  # stable endpoint-derived schema identifier
        "TYPE_CHECKING",  # unresolvable annotations are rejected
        "unbound method",  # capability must be bound
        "stream=True",  # not implemented, raises
        "query-string",  # bodyless methods
        "{customer_id}",  # path parameters bind from the URL
        "excluded from the generated request body model",  # one value, one place
        "call it with nothing but the path",  # a path-only body route needs no body
        "SUMMONPOT_MODEL=test",  # keyless trial
        "worker thread",  # thread-affine resources
        "usage_limits",  # bounding a call
    ],
)
def test_skill_documents_an_enforced_rule(rule):
    assert rule in skill_body()


def test_skill_documents_redacted_failure_boundary():
    body = " ".join(skill_body().split())
    assert "allowlisted endpoint and failure categories" in body
    assert "exception text and chains" in body
    assert "HTTP request-validation errors are redacted too" in body
    assert "do not imply redesigned deadline or result-chain semantics" in body


@pytest.mark.parametrize("status", ["422", "429", "502", "504"])
def test_skill_documents_the_failure_statuses(status):
    assert status in skill_body()


@pytest.mark.parametrize(
    "contract_term",
    [
        "Operation(",
        "FromRequest",
        "FromResult",
        "FromContext",
        "AgentChoice",
        "output=",
        "after=",
        "reject only provable incompatibility",
    ],
)
def test_skill_documents_typed_operation_contracts(contract_term):
    assert contract_term in skill_body()


def test_skill_states_the_current_binding_execution_boundary():
    body = " ".join(skill_body().split())

    assert "one required typed operation" in body
    assert "calls=Exactly(1)" in body
    assert "trusted and defaulted arguments are hidden from the model" in body
    assert "Multi-operation chains" in body
    assert "rejected during registration" in body
    assert "exact built-in source types" in body
    assert "`Operation(fn)` is still an explicit contract" in body
    assert "executes it directly without resolving or constructing a model" in body
    assert "no model fallback after direct execution begins" in body.lower()
    assert "uses a Pydantic request model" in body
    assert "Scalar request declarations also remain agent-backed" in body
    assert "copy hooks are not proof of immutability" in body
    assert "receiving operation parameter" in body
    assert "strictly before application code starts" in body
    assert "not replaced by a coerced value" in body
    assert "exact primitive types" in body
    assert "primitive `Literal` values" in body
    assert "structurally checked Pydantic model instances" in body
    assert 'typed `extra="allow"` fields' in body
    assert "float `multiple_of`" in body
    assert "enum receiver contracts" in body
    assert "Bare Decimal receivers require finite values" in body
    assert "Decimal `allow_inf_nan=True`" in body
    assert "callable discriminators" in body
    assert "string `pattern` constraints" in body
    assert "non-pattern string constraints remain supported" in body
    assert "custom functional validators" in body
    assert "rejected at registration" in body


def test_skill_documents_sequential_chain_authority_and_version_boundary():
    body = " ".join(skill_body().split())
    assert "sequential chain of two or more operations" in body
    assert "exactly one operation is ready at each step" in body
    assert "unique terminal operation's full output annotation" in body
    assert "canonical validated terminal result, not model-authored claims" in body
    assert "From version 0.12.0, fully resolved chains run model-free only" in body
    assert "producer-backed `AgentChoice` remained agent-mediated" in body
    assert "Tool results are completion acknowledgments" in body
    assert "separately disclose bounded inert candidate evidence" in body
    assert "call maxima count starts" in body
    assert "uncertain starts retain their reservations" in body
    assert "Direct `AgentChoice` remains supported" in body
    assert "Version 0.11.0 supports" in body
    assert (
        "historical v0.10.0 does not include the 0.11.0 agent-mediated chain either"
        in body.lower()
    )


def test_skill_documents_producer_backed_choices_and_limits():
    body = " ".join(skill_body().split())

    assert "`AgentChoice(from_result=producer)`" in body
    assert "`output=list[ConcreteModel]`" in body
    assert "128 candidates" in body
    assert "65,536 JSON characters per binding" in body
    assert "opaque request-local tokens" in body
    assert "Python equality is not authority" in body
    assert "fixed redacted 409" in body
    assert "before model decision and before downstream work" in body
    assert "there is no extra model request" in body
    assert "not a model-free execution path" in body


def test_skill_uses_the_current_ai_api_positioning_and_direct_runtime_boundary():
    body = " ".join(skill_body().split())
    body_lower = body.lower()

    assert "modernizes APIs for AI" in body
    assert "stable public abstraction" in body
    assert "exact application behavior" in body
    assert "explicitly bounded agentic decisions" in body
    assert "one fully resolved `exactly(1)` operation path" in body_lower
    assert (
        "bare legacy capabilities still use the provider-neutral agent runtime"
        in body_lower
    )
    assert "unsupported explicit contracts are rejected before serving" in body_lower
    assert "broader multi-operation deterministic execution" in body_lower
    assert "historical v0.10.0 does not include" in body_lower


def test_skill_documents_supported_request_declaration_shapes():
    body = " ".join(skill_body().split())
    body_lower = body.lower()

    assert "body-carrying methods" in body_lower
    assert "individual body parameters" in body_lower
    assert "exactly one Pydantic request model" in body
    assert "bodyless methods" in body_lower
    assert "scalar or sequences-of-scalars query parameters" in body_lower


def test_skill_documents_raw_runtime_and_http_input_parity():
    body = " ".join(skill_body().split())

    assert "Raw `Runtime.call` mappings use the same declared input contract" in body
    assert "required fields, defaults, aliases, and canonical typed values" in body
    assert "HTTP validation remains a one-shot handoff" in body
    assert "does not rerun request validators" in body
    assert "does not call field serializers or application copy/string hooks" in body
    assert "Parameterless endpoints accept only an empty raw mapping" in body
    assert "before model execution" in body


def test_skill_documents_runtime_extras_and_safe_network_exposure():
    body = " ".join(skill_body().split())

    assert 'pip install "summonpot[serve,cli,anthropic]"' in body
    assert "`serve` installs FastAPI and uvicorn" in body
    assert "`cli` installs the `summonpot` command" in body
    assert "provider extra installs that provider's client" in body
    assert '`host="127.0.0.1"` for local development' in body
    assert "authentication in front" in body
    assert "provider credit" in body


def test_skill_states_python_support_and_executor_neutral_contract_terms():
    body = " ".join(skill_body().split())

    assert "Python 3.11 through 3.14" in body
    assert "fixed execution goal" in body
    assert "available to execution" in body
    assert "On the agent-backed path" in body


def test_skill_documents_output_namespace_enforcement():
    body = " ".join(skill_body().split())

    for requirement in (
        "Output object keys must be unambiguous",
        "aliases, serialization aliases, or computed fields",
        "nested models, dataclasses, and typed dictionaries",
        'model with `extra="allow"`',
        "shadows a canonical field name or emitted alias",
        "application serializers, copy hooks, `repr`, or `str`",
    ):
        assert requirement in body


def test_skill_python_examples_compile():
    blocks = re.findall(r"```python\n(.*?)```", skill_body(), re.DOTALL)

    assert len(blocks) >= 4
    for index, block in enumerate(blocks, 1):
        compile(block, f"summonpot-skill:{index}", "exec")


@pytest.mark.parametrize(
    "rejection",
    [
        "a placeholder that no parameter is named after",
        "the same placeholder named twice",
        "a path parameter with a default",
        "a path parameter annotated with a non-scalar",
    ],
)
def test_skill_documents_the_path_parameter_rejections(rejection):
    """Each is a registration-time error the framework raises; the skill must say so."""
    assert rejection in skill_body()


def test_skill_names_every_supported_path_scalar():
    """The accepted set is closed, so an agent must be told all of it."""
    body = skill_body()
    section = body[body.index("## Path parameters") : body.index("## Running it")]
    for scalar in ("`str`", "`int`", "`float`", "`bool`", "`UUID`"):
        assert scalar in section


def test_skill_documents_current_source_checkpoint_boundary():
    body = " ".join(skill_body().split())
    assert '`Required(check, calls=Between(1, M), until="accepted")`' in body
    assert "stored, non-null strict Boolean field" in body
    assert "Mth false closes unresolved" in body
    assert "existing redacted 409, not unresolved" in body
    assert "Published v0.14.0 is unchanged" in body
    assert "no rollback, effect replay" in body
