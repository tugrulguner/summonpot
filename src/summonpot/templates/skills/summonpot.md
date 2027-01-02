# summonpot

Included from version 0.15.0: `Operation(fn, bind=...)` may omit `output=` when the
callable has a resolved, non-empty return annotation. Registration snapshots the full
annotation, including `Annotated` metadata; explicit `output=` remains authoritative.
The original Operation is not mutated. Input bindings are never inferred. Missing
return contracts or unsupported shapes fail registration; published v0.14.0 still
requires explicit outputs.

summonpot modernizes APIs for AI without replacing the endpoint with a separate agent
layer. The endpoint remains the stable public abstraction while its contract combines
exact application behavior with explicitly bounded agentic decisions. You declare the
request model, the goal, the exact capabilities, and the response model.

One fully resolved `Exactly(1)` operation path, with the operation required as the sole declared capability,
executes without a model when the endpoint uses a Pydantic request model, has at least one
`FromRequest` binding, and resolves every input through `FromRequest`, authenticated
`FromContext` (from version 0.13.0), or supported immutable identity-stable callable defaults.
The operation output is exactly the endpoint response model, including its full annotated
contract. Uniquely ordered sequential required `Exactly(1)` chains also execute without a
model with the same Pydantic request and at-least-one-`FromRequest` requirements, all inputs
resolved through request/result/authenticated-context bindings or supported immutable
defaults, and an exact full terminal output annotation matching the endpoint response.
Context-only and scalar-request declarations remain agent-mediated, as does any direct
`AgentChoice`. Published v0.13.0 chains with producer-backed `AgentChoice` remained agent-mediated, even for a singleton. Included from version 0.14.0 is a narrow optimization for exactly one producer-backed choice in an otherwise eligible chain; multiple candidates hand off to its existing agent-mediated suffix. Included from version 0.15.0 extends this to one or more producer-backed choices and owns progression between decisions: all domains at a ready consumer are checked first, singleton choices bind locally, and only ambiguous tokens go to a private decision selector with no business-operation tools. The shared kernel validates and invokes each consumer; progression continues locally and returns the canonical terminal result without a final model acknowledgment. Request/principal, usage, reservations and one deadline are shared across all frontiers and corrections; model resolution is lazy and once per request. The Pydantic request, at least one `FromRequest`, supported immutable defaults and request/result/context sources, unique required `Exactly(1)` chain, and exact full terminal response annotation remain required. The 128-candidate/65,536-character limits are per binding. Prefix effects may precede provider-configuration failure and are not rolled back; there is no durable cross-request resume or effect replay. Explicit `tool_calls_limit`, `allow_direct=False`, and other noneligible declarations retain their existing route. The single-stage sequential extension of the original two-operation repeated-stage source slice is described below; it is separate from both that sole-operation repeated-call path and the existing `Exactly(1)`/producer-choice chain optimizations. Repeated-result chains are therefore no longer wholly planned, while repeated consumers, feedback workflows, and broader graphs remain planned. Historical v0.14.0 remains exactly-one-choice. Bare legacy capabilities still use the provider-neutral agent runtime. Version 0.11.0 supports sequential chains with exactly one ready operation at each step; that release's chains are agent-mediated. Broader multi-operation deterministic execution and graph execution remain planned. Unsupported explicit contracts are rejected before serving. Historical v0.10.0 does not include the 0.11.0 agent-mediated chain either.
The framework
owns execution, including any agent loop. **The ellipsis is a complete declaration body**,
not an implementation waiting to be written. Calling the decorated declaration directly is
rejected; execution goes through the served endpoint.

## Version 0.15.0 multiple-choice execution

For the full version 0.15.0 contract—including selector authority, prechecks, shared request-wide accounting, compatibility behavior and explicit non-goals—see the [framework-owned progression reference](https://summonpot.modepot.io/reference/operations/). In short, all domains at each ready consumer are checked before selection/start; only opaque tokens for ambiguous slots reach a private selector with no business tools. Singleton choices and later resolved operations progress through the shared invocation kernel; the canonical terminal result ends execution without a final model acknowledgment. This source extension is included from version 0.15.0; historical v0.14.0 remains exactly-one-choice.



<span id="unreleased-source-one-producer-backed-choice-in-required-dags"></span>

<span id="unreleased-source-multiple-producer-backed-choices-in-required-dags"></span>

## Version 0.16.0: producer-backed choices in required DAGs

Version 0.16.0 admits **one or more producer-backed** `AgentChoice(from_result=...)` bindings in a required `Exactly(1)` acyclic graph. Preserve Pydantic request/response contracts, at least one `FromRequest`, supported immutable defaults and request/result/context bindings, exact declared `list[ConcreteModel]` producers, a single sink reached by every operation, and one exact full response annotation owner. There is no arbitrary global two-choice cap.

Execution stays sequential in declaration-priority readiness order. All domains for the same consumer are checked before selection or its application call; its ambiguous arguments are selected together. Distinct consumers keep separate decision frontiers and are not batched ahead of effects. When all bound choices resolve to singletons, the endpoint needs no model lookup or call; ambiguity exposes only bounded current evidence and opaque tokens, with no business-function tools or model-authored terminal response. One request, principal, ledger, shared usage budget and deadline span all frontiers. There is no global choice barrier. An empty, unavailable or oversized domain returns HTTP 409 before selection or invocation of its consumer; earlier effects may remain.

Explicit function-tool quota and private `allow_direct=False` reject the non-linear shape before work; existing linear compatibility remains unchanged. Version 0.15.0 branch/join execution remains choice-free. This adds no public graph API, parallelism, optional branches, graph repetition/checkpoints, feedback or durable recovery. Milestones 3 and 4 remain partial. See [example 24](https://github.com/tugrulguner/summonpot/blob/main/examples/24_multiple_choice_branch_join/README.md).


<span id="unreleased-one-bounded-repeated-stage-in-branchjoin"></span>

## Version 0.17.0: bounded repetition in required branches

Version 0.17.0 admits a single bounded required repeated stage among fully resolved required `Exactly(1)` operations in a single-sink acyclic graph. Preserve the existing repeated-stage Pydantic, binding, finite-bound, direct string `Literal` choice, and exact terminal response contracts. Read the repeated output only via `FromResult(..., invocation="final")`. Stable declaration priority breaks readiness ties; run the whole stage to closure before advancing. Explicit function-tool quotas reject before work. Independent siblings are fully resolved unless they participate in the explicit closed-result choice described below. No interleaving or fallback to a compatibility executor.

<span id="unreleased-a-choice-after-a-bounded-stage-closes"></span>

## Version 0.17.0: choose from the closed stage

From version 0.17.0, a fully resolved required `Exactly(1)` operation can read `FromResult(stage, "field", invocation="final")` and return `list[Candidate]` for one downstream `AgentChoice(from_result=projection)`. Only the closed invocation feeds the projection; earlier results do not authorize candidates. The stage and suffix share one request budget and deadline. A singleton needs no additional model call. Do not mix this suffix choice with a producer-backed prefix choice or bind a choice directly to the repeated operation.

<span id="unreleased-filter-a-final-list-before-choosing"></span>

## Version 0.23.0: filter a final list before choosing

In a uniquely ordered endpoint with multiple bounded stages, use a required `Exactly(1)` Python operation to enforce eligibility. Bind its input with `FromResult(rates, "services", invocation="final")` and pass its validated list to `AgentChoice(from_result=eligible)`. For example, remove services above the request's price cap before asking which one to use.

In 0.23.0, the filter must not take an `AgentChoice` or read final results from two different stages. Use one choice per stage, either filtered or direct. A single eligible item skips selection; an empty list stops the request before the consumer runs. The request budget and deadline still apply.

## Unreleased: combine final results before choosing

A delivery service may fit the budget but lack room for the order. In an endpoint with a unique dependency order, bind `FromResult(rates, "services", invocation="final")` and `FromResult(capacity, "available", invocation="final")` to one required `Exactly(1)` Python operation. Return the services that meet both conditions. Only that validated list supplies `AgentChoice(from_result=eligible)`.

The filter must not take an `AgentChoice`. The selection counts as the one choice for every contributing stage. A second direct or filtered choice from any of them fails registration. A failed final attempt cannot supply an older result. One eligible service skips selection; none returns HTTP 409 before the consumer runs. Earlier stages still share the request budget and deadline.

<span id="unreleased-choices-across-ordered-repeat-stages"></span>

## Version 0.22.0: choices across ordered repeat stages

With two or more bounded stages in a unique dependency order, a single-call operation can choose a supplier from `AgentChoice(from_result=catalog)` before the first stage. After a stage closes, another single-call operation can use `AgentChoice(from_result=rates, final_field="services")` to select delivery from its last validated quote. Only that list supplies candidates, not earlier quotes or the whole result.

Use at most one prefix choice and one direct list choice per repeated producer. A singleton needs no selection call. An unavailable domain stops execution before its consumer. All stages and choices share one request budget and deadline. Keep data bindings between operations: `after` alone cannot supply candidates. This does not extend branched plans or change single-stage rules.

<span id="multiple-bounded-stages-unreleased"></span>

## Version 0.21.0: multiple bounded stages

For three or more required stages, use the same finite call bounds and direct string `Literal` choices as for two. Read each repeated producer with `invocation="final"`. Bind single-call results without an invocation selector. Use data bindings for every dependency before one resolved terminal; `after` alone is insufficient.

Stages run sequentially in dependency order, with declaration order breaking ties. Each has its own validated minimum and start limit. All share the request budget and deadline. A later failure stops the endpoint; never substitute an earlier success.

<span id="deterministic-helpers-with-two-repeat-stages-unreleased"></span>

## Version 0.20.0: deterministic helpers with two repeat stages

Use required `Exactly(1)` operations without agent choices to prepare inputs, transform a closed result or combine independent results. For example, bind the safety-stock policy to `FromResult(stock, "available", invocation="final")`. Bind each delivery check to `FromResult(policy, "eligible")` without an invocation qualifier because the policy runs once.

Use result bindings for every dependency before the terminal; `after` alone cannot connect the stages through a helper. Keep one resolved terminal, two bounded stages with direct string `Literal` choices, and a shared request budget and deadline.

<span id="dependent-repeat-stages-unreleased"></span>

## Version 0.19.0: dependent repeat stages

Bind a delivery check to `FromResult(stock, "available", invocation="final")` when every delivery attempt needs the closing inventory count. Inventory closes first, regardless of declaration order. An `after` alone cannot connect the stages. Version 0.18.0 only supports independent stages in this two-stage form.

Use two required bounded stages, each with a direct string `Literal` choice, and one fully resolved `Exactly(1)` terminal. The terminal reads the second stage’s final result and may also read the first. Each stage keeps its own limits and previous result within a shared request budget and deadline. Failure stops later work without replay or fallback to earlier results. Cycles and nested stages remain unsupported.

<span id="two-independent-bounded-stages-unreleased"></span>

## Version 0.18.0: two independent bounded stages

Declare exactly two required bounded repeat stages and one fully resolved `Required(..., calls=Exactly(1))` terminal operation. Each stage needs its own direct string `Literal` choice and a Pydantic result. The terminal reads both results using `FromResult(..., invocation="final")`. The stages cannot depend on one another, even through `after`. No other operations or producer-backed choices are supported in this shape.

Execution is sequential in stage declaration order. Each stage has separate bounds, previous-result evidence and closure. Both share the request budget and deadline. A failed stage prevents later starts; earlier effects are not rolled back.

<span id="direct-final-field-choice-unreleased"></span>

## Version 0.18.0: direct final-field choice

When the closing invocation already returns eligible candidates, use `AgentChoice(from_result=stage, final_field="offers")` on one required downstream `Exactly(1)` operation. `offers` is the declared Python field name of an included `list[Candidate]` on the repeated stage's Pydantic result. Aliases, excluded fields, history, checkpoints, and combining it with another producer-backed choice in the same repeat contract are not supported. Only the closing invocation supplies candidates. A singleton needs no extra model call; empty and oversized lists fail before the consumer starts. Keep the explicit projection form from version 0.17.0 if application code needs to filter or transform candidates.

## Version 0.15.0 bounded repeated calls

Version 0.15.0 adds bounded repetition of one required typed operation only: finite positive bounds (`minimum >= 1`, `maximum > 1`), Pydantic request with at least one `FromRequest`, closed direct `Literal[str]` choices, supported remaining request/context bindings or immutable defaults, and exact full operation-output/endpoint-response annotation identity with a Pydantic response. Summonpot owns sequential calls and enforces finish decisions, validates each selector decision locally, shares usage and deadline, lazily resolves one model, and returns the final successful canonical invocation result; any failure aborts. At maximum it finalizes without acknowledgment. An explicit `tool_calls_limit` fails before provider resolution or application effects, with no legacy repeated-call fallback. Evidence is capped at 65,536 characters per decision, not an aggregate prompt budget; caller request/evidence may be intentionally disclosed but principal/full ledger are not implicitly exposed. This does not add producers, `FromResult`, `after`, another capability, zero-minimum/unbounded bounds, implicit batching, or general graphs. Existing Exactly(1) and producer-choice paths stay unchanged; historical v0.14.0 remains unchanged. Milestone 3 is partial; broader repeated-result addressing beyond the two-operation stage remains planned. See https://summonpot.modepot.io/reference/operations/#version-0150-bounded-repeated-calls for the canonical contract.


## Version 0.15.0 repeated-stage final-result consumer

Version 0.15.0 supports a uniquely ordered chain with one nonterminal bounded repeated operation, an optional resolved prefix and a nonempty resolved suffix. Every other operation is required `Exactly(1)` with no agent choices. A Pydantic request needs at least one `FromRequest` across the whole chain, not necessarily on the repeated operation; supported request/result/authenticated-context bindings and immutable defaults remain required. The repeated operation has positive finite bounds (`minimum >= 1`, `maximum > 1`), direct closed plain-string `Literal` choices and a Pydantic intermediate distinct from the response. Ordinary `FromResult` reads single-invocation results; repeated results require `invocation="final"`, with at least one suffix consumer. Exactly one terminal operation owns the endpoint's exact full response annotation. Prefix operations run before one lazy model resolution; suffix operations run after immutable stage closure without further model decisions or acknowledgment. One principal, ledger, absolute deadline and usage budget span the request. Prefix results/context/ledger are not implicitly projected into model prompts; receiving constraints are checked before each start. Explicit function-tool quotas reject before all work. No feedback cycles, external choices, multiple repeated stages, aggregation, parallelism or durable recovery are added. Published behavior before v0.15.0 remains unchanged. See the [complete stage-chain contract](https://github.com/tugrulguner/summonpot/blob/main/docs/stage-chains.added.md).

`invocation="final"` refers only to the final successful invocation of a closed stage. Bare `FromResult(producer, field)` keeps its single-invocation meaning; repeated producers require the explicit selector, and no selector other than `"final"` is supported. All selected fields resolve from one immutable closure record (producer identity, invocation ordinal, canonical result). The stage closes only when no call is running, the effective minimum is met, and the selected final call succeeded—by legal finish or automatic maximum, without another acknowledgment. Meeting the minimum alone does not ready the terminal. Any failed, cancelled, or uncertain invocation aborts; earlier success is never a fallback. This is included from version 0.15.0 source, not v0.14.0 behavior. Aggregation, arbitrary ordinal/latest selection, repeated consumers/choices/stages, optional or unbounded calls, general graphs, cycles, parallelism, durable resume, and inspect/correct/verify workflows remain unsupported. See [the focused repeated-stage contract](https://github.com/tugrulguner/summonpot/blob/main/docs/repeated-stage-results.added.md).

## Version 0.15.0 prefix selection before repetition

Version 0.15.0 also composes exactly one producer-backed choice argument on one required `Exactly(1)` prefix consumer with one nonterminal bounded repeated stage and a resolved suffix. The candidate producer is an earlier single-start operation returning `list[ConcreteModel]`; repeated choices remain direct closed string `Literal` values, and all other operations remain resolved required `Exactly(1)`. Pydantic request/response, chain-wide `FromRequest`, unique ordering, final-invocation addressing and exact terminal response ownership remain required. Empty/unavailable/oversized candidate domains stop before selection or repeated work; a singleton binds locally, while ambiguity uses canonical request-local tokens. Singleton selection still leads to model-backed repeated decisions. One lazy model-configuration lookup, run, principal, ledger, deadline and usage budget span both phases. No business-function tools, reselection after same-run failure, effect replay or final model acknowledgment are added. A fresh request starts a fresh run. Published behavior before v0.15.0 remains unchanged. See the [complete contract](https://github.com/tugrulguner/summonpot/blob/main/docs/choice-before-stage.added.md).

## Version 0.15.0 bounded checkpoint progression

Version 0.15.0 admits one `Required(check, calls=Between(1, M), until="accepted")` checkpoint with finite `M >= 2`. The marker names a stored, non-null strict Boolean field in the validated Pydantic output; `until=None` preserves ordinary semantics. The uniquely ordered required region uses bounds `1..M`; a nonempty uniquely ordered optional negative continuation uses `0..M-1`. One `Required(..., calls=Exactly(1))` terminal returns the endpoint's exact full response annotation and reads only final checkpoint fields. Unsupported marked shapes reject at registration. True closes; false continues, and the Mth false closes unresolved without another continuation. Empty choice domains fail closed with the existing redacted 409, not unresolved. Only one frame operation is in flight; continuation admission atomically retires that round’s authority, so closure cannot race it. The existing shared kernel handles invocations. Request, context, invocation ledger, usage budget and deadline are shared. There is no rollback, effect replay, durable resume or recovery; effects may remain after later failure, and fresh requests are not recovery. Published behavior before v0.15.0 remains unchanged. See `docs/checkpoint-progression.added.md`.

## Find runnable contract examples

Use the [complete examples guide](https://github.com/tugrulguner/summonpot/blob/main/examples/README.md), including the separately labeled authenticated-context and multiple-choice level-13 applications. Stable existing example paths are preserved.

- [Example 21: path values and HTTP methods](https://github.com/tugrulguner/summonpot/blob/main/examples/21_path_methods/README.md) demonstrates typed URL-owned values, body/query/no-body contracts across six verbs and empty HEAD responses. Scalar declarations remain model-backed; this is stateless transport, not a fake CRUD store. Keyless fixtures read actual SDK request evidence and do not establish live-provider semantic quality.
- [Example 22: callable defaults and annotated contracts](https://github.com/tugrulguner/summonpot/blob/main/examples/22_contract_defaults/README.md) performs a real direct calculation. Its immutable callable default stays application-owned, receiving constraints are checked before the call, and the full annotated response metadata is preserved. Omitted output is shorthand included from version 0.15.0; the guide names the explicit-output alternative.

These are teaching examples of existing boundaries, not new graph, selector, scheduling or authentication APIs. Preserve historical published-version claims and earlier example compatibility.

## The endpoint shape

```python
from pydantic import BaseModel, Field
from summonpot import Depends, Required, Summon

from my_service.operations import record_research, search_web


class ResearchRequest(BaseModel):
    query: str = Field(min_length=3)
    depth: int = Field(default=3, ge=1, le=5)


class ResearchResponse(BaseModel):
    summary: str
    sources: list[str]


summon = Summon("my-service")


@summon("/research")
def research_topic(
    request: ResearchRequest,
    sources=Depends(search_web),
    receipt=Required(record_research),
) -> ResearchResponse:
    """Research this topic thoroughly and return a sourced report."""
    ...
```

Four parts, all load-bearing:

| Part | Becomes |
|---|---|
| Pydantic request model | the JSON body, its validation, and the OpenAPI input schema |
| docstring | the fixed execution goal; on the agent path, the agent's instructions |
| `Depends` / `Required` | the complete set of operations available to execution |
| return model | the final local validator; on the agent path, the structured-output schema |

`Annotated[RequestModel, ...]` and `Annotated[ResponseModel, ...]` keep their Pydantic
metadata through runtime validation and the generated OpenAPI request/response schemas.
Response validators run during runtime validation, not again during HTTP serialization;
the transport preserves the registered serializers and inert output-storage audit.
Use these annotations when attaching constraints or schema descriptions; the underlying
models remain available through endpoint inspection. Direct execution requires the exact
response annotation, including its metadata, as the operation output contract. Business
parameters named `self` or `cls` remain ordinary request fields; unbound endpoint methods
are rejected rather than hiding a receiver.

`Depends(op)` makes an operation available to execution. On the agent-backed path, the
agent *may* call it. `Required(op)` rejects a final response until the operation has
completed successfully. Required use is checked from runtime state, not asked for in the
prompt.

## Do not write these

These are the mistakes to avoid, because they contradict the framework's model:

- **Do not implement the declaration body.** Use `...`. Business logic lives in the
  capabilities passed to `Depends`/`Required`.
- **Do not build an agent, chain, graph, or planner.** There is no agent object to
  configure. You declare an endpoint; the runtime owns whatever execution it needs.
- **Do not add an `action` field** to the request model. The endpoint's goal is fixed
  by its docstring; request JSON carries business data only.
- **Do not expose raw database sessions, engines, connections, cursors, or arbitrary
  SQL** as capabilities. Pass exact, prepared operations.

When upgrading a 0.5 project, replace legacy imports from `summonpot.pot`, application
variables named `pot`, and method-style endpoint registration with the `Summon`, `summon`,
and direct callable-application shape above. The CLI loads the module-level `summon`
variable exactly.

## Rules enforced at registration

summonpot raises when the application module is imported, not at request time. Each of
these is a hard error:

- **Every endpoint needs a docstring.** It is the goal, so it cannot be empty.
- **Paths start with `/`.**
- **One endpoint per `(path, method)`.** `GET /orders` and `POST /orders` may coexist;
  two `GET /orders` may not.
- **Every route receives a stable OpenAPI `operationId`.** It is derived from the endpoint
  function name and HTTP method. Two routes that would produce the same ID are rejected
  during registration.
- **Annotations must resolve at runtime.** Under `from __future__ import annotations`,
  or with a quoted annotation, the name is looked up when the endpoint registers — so a
  `TYPE_CHECKING`-only import, or a model defined in a function scope that is no longer
  reachable, is rejected rather than silently degraded to an untyped body. A live class
  object passed directly as the annotation resolves fine. Declaring models at module
  scope and importing them normally avoids the question entirely.
- **Request declarations match the HTTP method.** Body-carrying methods may use
  individual body parameters or exactly one Pydantic request model. A Pydantic model
  must be the only request parameter; capability parameters are declaration-only and
  never become HTTP fields. Bodyless methods use individual scalar or
  sequences-of-scalars query parameters and reject Pydantic request models.
- **Capabilities must be callable and bound.** A plain function, a `functools.partial`,
  a bound method, or an object with `__call__`. An unbound method is rejected, because
  nothing can supply its receiver.
- **Capability names must be unique** within an endpoint.
- **`stream=True` is not implemented** and raises.

## Typed operation contracts

Use `Operation` when the source of each capability argument is part of the endpoint
contract. The supported forms include the single required `Exactly(1)` operation, the
uniquely ordered `Exactly(1)` chain, and the narrow version 0.15.0 repeated-stage form
described above; other explicit shapes fail registration.

```python
from my_service.models import Customer, OrderRequest, OrderResponse
from my_service.operations import load_customer
from summonpot import (
    AgentChoice,
    Exactly,
    FromRequest,
    Operation,
    Required,
    Summon,
)


customer = Operation(
    load_customer,
    bind={
        "customer_id": FromRequest("customer_id"),
        "format": AgentChoice(),
    },
    output=Customer,
)

summon = Summon("order-api")


@summon("/orders")
def create_order(
    request: OrderRequest,
    customer_result=Required(customer, calls=Exactly(1)),
) -> OrderResponse:
    """Load the customer and return the approved response."""
    ...
```

The argument sources mean:

| Source | Declaration |
|---|---|
| validated request field | `FromRequest("field")` |
| field from a declared producer's typed output | `FromResult(operation, "field")` |
| framework-owned context | `FromContext("key")` |
| direct or collection-backed model selection | `AgentChoice(...)` |

`FromResult(op, "field")` remains the single-invocation reference. For the one admitted
version 0.15.0 repeated-stage form, use `FromResult(producer, "field", invocation="final")`;
it binds only after the repeated producer is closed and all fields come from one immutable
closure record. It does not imply aggregation or make an open stage's latest result ready.

`FromResult` and `after` are enforced in a sequential chain of two or more operations from 0.11.0, provided exactly one operation is ready at each step. Such a chain may also use `AgentChoice(from_result=producer)` to choose from a producer's locally validated list of concrete Pydantic models.
`FromResult` itself establishes producer readiness; `after` independently requires
successful predecessor completion. From version 0.12.0, fully resolved chains run model-free only with a Pydantic request,
at least one `FromRequest` binding, a unique required `Exactly(1)` sequence, only
`FromRequest`/`FromResult` bindings or supported immutable callable defaults, and the
terminal operation's exact full endpoint response annotation. Its validated terminal result
is returned unchanged. In published v0.13.0, any `AgentChoice` keeps its chain agent-mediated. The narrow result-dependent exception above applies only to one producer-backed choice in the otherwise eligible chain; all other choices remain agent-mediated. Historical v0.11.0 chains
remain agent-mediated. Their unique terminal operation's full output
annotation must exactly equal the endpoint response annotation. Summonpot returns the
canonical validated terminal result, not model-authored claims. Intermediate canonical
results stay hidden from the model. Tool results are completion acknowledgments;
producer-backed choice arguments separately disclose bounded inert candidate evidence.
Collection-backed choices are supported in the sequential-chain contract below and, from 0.16.0, in the required-DAG contract described above. In chains they require a
declared producer with `output=list[ConcreteModel]`, and accept at most 128 candidates
and 65,536 JSON characters per binding. The model receives opaque request-local tokens
and inert projected candidate descriptions, not canonical result objects or full
canonical result context. The selected token is mapped locally to that exact canonical
validated member; Python equality is not authority. Projection respects field exclusions
and aliases without application serializers. Empty, unavailable, or oversized
sets fail with a fixed redacted 409 before model decision and before downstream work;
there is no extra model request. `FromContext` is supported only in the narrow authenticated-context slice described below, included from version 0.13.0. Unsupported graphs
fail closed. A two-or-more candidate choice still uses the agent runtime; it is not a
model-free execution path.

Binding sources must be exact built-in source types; subclasses are rejected. Once
`bind=` is present, bind every argument that has no default. Registration rejects
unknown arguments, missing request or result fields, undeclared producers, unreadable
outputs, invalid `after=` references, and unsupported selectable collection shapes.
Dependency cycles are structurally unrepresentable through the immutable public
`Operation` API rather than discovered by a separate cycle detector.

Known source, element, and destination types must be compatible. The policy is to
**reject only provable incompatibility**: missing annotations, `Any`, context values, and
relationships that cannot be established remain unknown. An unknown branch does not
erase a known contradiction.

`output=` is required before another operation can use `FromResult` or collection-backed
`AgentChoice`. Bare callable dependencies without an explicit contract remain valid and use
the legacy model-chosen argument path. `Operation(fn)` is still an explicit contract. It and
any other incomplete or unsupported `Operation` are rejected rather than silently downgraded.

Call-bound helpers can refine a marker declaratively:

```python
from summonpot import Exactly, Required

lookup = Required(customer, calls=Exactly(1))
```

For one required typed operation with `calls=Exactly(1)`, the runtime enforces bindings
when every non-default argument uses `FromRequest` or direct `AgentChoice`: trusted and
defaulted arguments are hidden from the model, the only start is reserved before execution,
and `output=` is locally validated before satisfying `Required`. When the endpoint uses a
Pydantic request model, has at least one `FromRequest` binding, uses only `FromRequest`
or supported immutable callable defaults, and `output=` is exactly the endpoint response model, Summonpot executes it directly
without resolving or constructing a model. There is no model fallback after direct
execution begins. Multi-operation chains are admitted only as a supported sequential chain: two or more required `Exactly(1)` operations connected by `FromResult` or `after`, using
`FromRequest`/`FromResult` and supported immutable callable defaults. These fully resolved
chains run without model resolution and return the unique terminal operation's canonical
validated result; a producer-backed `AgentChoice` keeps its chain agent-mediated.
`FromContext` outside the supported narrow shapes, unsupported choice containers, broader bounds and unsupported graphs are
rejected during registration. The version 0.15.0 repeated-stage shape above is the only
admitted repeated-producer consumer extension; it does not alter the historical single-
operation repetition or result-chain contracts. Direct `AgentChoice` remains supported in the existing
single-operation form. Bare `Depends(fn)` and `Required(fn)` calls keep their implicit
legacy bounds; explicit unsupported call bounds are not admitted.

For the chain, call maxima count starts and required minima count locally validated
successes. Failed, cancelled, or uncertain starts retain their reservations; model retries
never replay them. This is not rollback or distributed exactly-once execution. Applications
must implement cross-request idempotency, as the inventory example does.

For both direct and agent-backed execution in that supported slice, an injected
`FromRequest` value must satisfy its receiving operation parameter, including `Annotated`
primitive constraints, strictly before application code starts. Validation is noncoercive:
a broad request field does not authorize a narrower operation argument. A valid canonical
validated request value is passed unchanged, not replaced by a coerced value, and the check
does not rerun request-model validators.

The supported receiver vocabulary is exact primitive types with common non-transforming
numeric constraints and non-pattern string constraints, primitive `Literal` values with
exact-type semantics, unions when any branch safely matches, recursively checked built-in
containers, and structurally checked Pydantic model instances. The predicate uses unbound
built-in container operations, does not rebuild sets or dictionaries, and never calls a
serializer. Receiver models with typed `extra="allow"` fields have those extras checked
structurally too. Bare Decimal receivers require finite values before bounds or
`multiple_of` are checked. Decimal `allow_inf_nan=True`, float `multiple_of`, enum receiver
contracts, callable discriminators, and string `pattern` constraints are rejected at
registration because the hook-free predicate cannot reproduce their semantics exactly;
non-pattern string constraints remain supported. Integer and finite Decimal `multiple_of`
constraints remain supported. Receiver schemas containing custom functional validators
(`BeforeValidator`, `AfterValidator`, `WrapValidator`, or `PlainValidator`), transforming
string constraints, custom literal values, custom instance-checking metaclasses, or
unsupported core schemas are rejected at registration rather than silently stripped.

Runtime-enforced output schemas must not define a custom model `__init__`, including
nested models. Registration rejects that unsupported constructor path rather than
allowing it to bypass nested output validation. Use Pydantic model validators instead.

Output object keys must be unambiguous. Registration checks aliases, serialization aliases,
or computed fields in their respective namespaces for every endpoint response model and every
declared operation `output=` shape, including unsupported and multi-operation runtime shapes.
Enabled direct validation aliases cannot claim the same input key under the model's configured
validation policy; declared fields,
serialization aliases, and computed fields cannot emit the same JSON key, including inside
nested models, dataclasses, and typed dictionaries. This admission does not provide runtime
structural validation for broader graphs, whose execution remains unsupported. For a model with
`extra="allow"` on a runtime-enforced path, validation rejects an extra from an instance or
raw mapping after construction if it shadows a canonical field name or emitted alias, while
preserving and validating noncolliding extras. The check does not invoke application
serializers, copy hooks, `repr`, or `str`.

HTTP request validation runs once. The adapter transfers a private, plan-bound validated
value graph to the runtime rather than revalidating its JSON prompt representation or
calling application-defined copy hooks. Mutable compatibility views cannot change bound
operation inputs, and consumed transports cannot be replayed through request defaults.
Compatibility projection preserves exact built-in JSON scalars and dictionaries with exact
string keys. Exact list, tuple, set, and frozenset containers are recursively detached;
typed views preserve their native kind when projected members remain safely hashable, while
prompts receive JSON arrays. Hashed containers whose projected members are not hashable use
the inert `"<unavailable>"` fallback instead of invoking application hash/equality hooks.
Pydantic model values are projected from declared field storage, including aliases and
supported nested values, without calling model serializers or representation hooks.
Exact UUID, date, datetime, time, timedelta,
Decimal, and bytes values remain usable: prompts receive framework-safe strings and
custom-runtime typed views retain native values, with UUIDs independently reconstructed.
Datetime/time zones must be absent or exact fixed-offset `datetime.timezone` or Pydantic
`TzInfo` values; application-defined timezone callbacks are not invoked.
Unsupported values (including subclasses and non-finite floats), cycles, and nesting
beyond 64 containers become `"<unavailable>"`; non-string keys are omitted without conversion. It calls no
application serializers, copy, string, representation, or container hooks. The runtime
prompt receives its own detached projection, while bound operations retain the exact
validated Python values. This does not change the HTTP adapter's earlier body serialization
or path-parameter rendering.
Raw runtime inputs still undergo validation; ordinary request wrappers are not trusted.
Raw `Runtime.call` mappings use the same declared input contract for required fields,
defaults, aliases, and canonical typed values, whether the endpoint declares a Pydantic
request model or individual parameters. HTTP validation remains a one-shot handoff: runtime
preparation does not rerun request validators. Raw preparation does not call field serializers
or application copy/string hooks when it builds the model-facing prompt projection.
For a custom-initialized request contract, a raw mapping containing a model instance is
rejected before its constructor runs; provide the equivalent nested mapping so Pydantic can
validate it once. Already validated HTTP transport graphs remain one-shot handoffs.
Parameterless endpoints accept only an empty raw mapping; undeclared raw keys are rejected
before model execution or application value hooks can run. Their HTTP routes still expose no
request fields.


Supported immutable callable defaults are exact built-in `None`, `bool`, `int`,
`float`, `complex`, `str`, and `bytes` values, plus tuples and frozensets containing
only those values recursively. Custom types (including subclasses of those built-ins)
and mutable defaults keep the endpoint agent-backed; copy hooks are not proof of
immutability. Scalar request declarations also remain agent-backed.


## Authenticated application context (included from version 0.13.0)

Included from version 0.13.0, authenticated application context supports `FromContext` only on a single required operation with `calls=Exactly(1)`, and an admitted uniquely ordered required `Exactly(1)` chain. This was not part of version 0.12.0. It is application-authenticated context, not built-in login or authorization.

```python
import os
import secrets
from pydantic import BaseModel, ConfigDict
from summonpot import Exactly, FromContext, FromRequest, Operation, Required, Summon
from my_service.models import TenantRequest, TenantResponse
from my_service.operations import fetch_tenant


class Principal(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    tenant_id: str


# In a real deployment, load a securely provisioned expected token and map
# verified credentials to the principal in your application's auth layer.
def authenticate(request) -> Principal:
    supplied = request.headers.get("authorization", "")
    expected = os.environ["SERVICE_TOKEN"]
    if not secrets.compare_digest(supplied, f"Bearer {expected}"):
        raise PermissionError
    return Principal(tenant_id=os.environ["SERVICE_TENANT"])


load_tenant = Operation(
    fetch_tenant,
    bind={"tenant_id": FromContext("tenant_id"), "record_id": FromRequest("record_id")},
    output=TenantResponse,
)
summon = Summon("service", context=authenticate)


@summon("/tenant")
def read_tenant(
    request: TenantRequest, result=Required(load_tenant, calls=Exactly(1))
) -> TenantResponse:
    """Read the authenticated tenant."""
    ...
```

The request object is only the HTTP-framework boundary for credential extraction. A real authenticator must verify credentials and return the server-derived identity; never create a success receipt, trust a body/header value without verification, or accept model-selected identity. The provider runs once per HTTP request inside the runtime timeout, before operations/model resolution. Its frozen Pydantic result must use `extra="forbid"` and immutable primitive/typed tuple/frozenset fields. Context field names are canonical model names (not aliases), and context values are not implicitly added to model inputs. Authentication denial maps to fixed 401; unexpected provider or invalid-context failures map to fixed redacted 500. Raw `Runtime.call(..., context=principal)` is trusted application code only, never HTTP/JSON authority. The app remains responsible for login, operation authorization, and tenant isolation.
The framework does not insert the context object or its values into model instructions, request prompts, schemas, or error responses. This is not a guarantee that a value is secret if application code discloses it: operation outputs may intentionally be returned to the model on the existing single-operation agent path, and that disclosure remains the application's responsibility. FastAPI transport validation occurs before the provider; provider execution is within `Runtime.timeout`. `PermissionError` maps to 401 only when raised by the context provider; an operation's `PermissionError` is an application failure (500).

Admission inspects canonical principal values without copying or coercion. Principal
validation hooks, custom initialization/post-init hooks, and transforming model config
are rejected at registration; perform normalization in the authenticator instead.

The snippet imports the real application's request/response models and operation; its
`TenantRequest` must declare `record_id`. The full runnable implementation is
`examples/13_authenticated_context/app.py`. The provider protects every declared Summon
endpoint, even without a context binding; documentation and OpenAPI routes remain outside
this authentication hook. Context receiving constraints for the whole
chain are preflighted before any operation. Existing direct eligibility still requires a
Pydantic request and at least one `FromRequest` binding; context-only declarations remain
agent-mediated. Authenticated HTTP uses standard `Runtime.call`; overriding that method is
unsupported and fails closed. Context-unused custom runtimes retain their existing API.


## HTTP methods

`method=` defaults to `POST`. `GET`, `DELETE` and `HEAD` carry no body, so their
parameters become **query-string parameters** and a Pydantic request model is rejected:

```python
from typing import Literal


@summon("/tickets", method="GET")
def list_tickets(
    status: Literal["open", "closed"] = "open",
    ids: list[int] | None = None,
) -> TicketPage:
    """List tickets matching the given status."""
    ...
```

Query parameters must be scalars or sequences of scalars. A mapping such as
`dict[str, int]` has no query encoding and is rejected — use `POST` for that.

## Path parameters

A `{name}` placeholder in a route binds from the URL, on **every** method including
the body-carrying ones. Each placeholder must match exactly one declared parameter,
and that parameter must be **required** and annotated with a scalar the URL can
carry: `str`, `int`, `float`, `bool` or `UUID`.

```python
from uuid import UUID


@summon("/customers/{customer_id}", method="POST")
def update_customer(customer_id: UUID, name: str) -> Customer:
    """Update one customer."""
    ...
```

A path parameter is **excluded from the generated request body model**, so the value
lives in exactly one place. The URL is its only authority: a body that also carries
`customer_id` does not override the URL segment.

When the URL owns *every* declared parameter, the route takes **no request body at
all** — call it with nothing but the path:

```python
@summon("/items/{item_id}", method="POST")
def touch_item(item_id: int) -> Item:
    """Touch one item."""
    ...
```

```bash
curl -X POST http://localhost:8000/items/7    # no -d, no Content-Type
```

These are rejected at registration, not at request time:

- a placeholder that no parameter is named after;
- the same placeholder named twice in one route;
- a path parameter with a default — the URL always supplies it, so it is never optional;
- a path parameter annotated with a non-scalar such as `list[int]` or a model. A
  structured value belongs in the body.

Because a Pydantic request-model endpoint takes exactly one request parameter, it
cannot also declare a path parameter; that signature is rejected already.

## Running it

Install the server, command-line, and chosen provider integrations explicitly. For
Anthropic:

```bash
pip install "summonpot[serve,cli,anthropic]"
```

Python 3.11 through 3.14 is supported.

`serve` installs FastAPI and uvicorn, `cli` installs the `summonpot` command, and the
provider extra installs that provider's client. Replace `anthropic` with the provider
named by your model.

For local development, bind explicitly to loopback:

```python
summon.serve(host="127.0.0.1", port=8000)
```

```bash
summonpot serve app.py --host 127.0.0.1 --port 8000  # variable: `summon`
```

`Summon.serve()` defaults to `0.0.0.0`, exposing the service on every network interface.
Endpoints do not include built-in authentication, and every reachable request can spend
provider credit. Use `host="127.0.0.1"` for local development. Before deliberately
exposing a service, put authentication in front of it and configure usage limits and a
timeout.

To run with no provider account at all — useful for checking routing, validation and
capability wiring before any key exists:

```bash
export SUMMONPOT_MODEL=test
```

An eligible single-operation deterministic endpoint requires no provider model or
credentials. The environment setting above is needed only when a declaration takes the
agent path.

Otherwise choose a provider-qualified model and set that provider's key:

```bash
export SUMMONPOT_MODEL=anthropic:claude-sonnet-4-5
export ANTHROPIC_API_KEY=...
```

## Bounding a call

An endpoint served against a configured provider spends the operator's credit on every
request, so cap it:

```python
from summonpot import Summon, UsageLimits
from summonpot.runtime import Runtime

summon = Summon(
    "my-service",
    runtime=Runtime(
        usage_limits=UsageLimits(request_limit=8, total_tokens_limit=40_000),
        timeout=30.0,
    ),
)
```

`Summon(model=...)` sets the default model instead; the two are mutually exclusive,
because a supplied runtime already carries its own.

One monotonic deadline covers runtime request preparation, execution, and final output validation. HTTP body parsing and request validation occur before the route handler and are outside this runtime deadline. Synchronous preparation/finalization cannot be forcibly preempted; after each returns, the runtime checks the same deadline before starting effects or returning output. Async cancellation is cooperative, and synchronous capabilities running in worker threads can continue after timeout. A timeout therefore means the outcome may be unknown, not that no effect happened. Use application-level deadlines/idempotency for irreversible work; the runtime does not retry or switch to a model after an effect starts.

## Failure responses

| Status | Meaning |
|---|---|
| `422` | request validation failed, or a validated request value failed a receiving operation contract |
| `429` | the endpoint exceeded its configured usage limit, or the provider rate-limited it |
| `502` | the model failed to satisfy its contract, the provider failed, or operation output failed validation |
| `504` | the endpoint exceeded its timeout |
| `500` | provider misconfiguration or application capability failure |

Bodies use fixed messages. Normal logs include only allowlisted endpoint and failure categories; exception text and chains, provider bodies, validation inputs, prompts, outputs, and capability data are omitted. HTTP request-validation errors are redacted too. These mappings do not imply redesigned deadline or result-chain semantics.

## Writing capabilities

A capability is an ordinary function. It runs for real — summonpot never replaces its
implementation.

```python
def search_web(query: str) -> list[str]:
    """Search approved sources for the query."""
    return client.search(query)
```

The docstring becomes the operation's description for the model, and the annotations
become its schema, so both are worth writing carefully.

Two things to know:

- **Synchronous capabilities run in a worker thread.** Do not capture a thread-affine
  resource such as a default SQLite connection; open one per call.
- **Argument authority depends on the declaration shape.** The enforced single-operation
  form hides `FromRequest` and defaulted arguments and exposes only `AgentChoice`. Bare
  callable capabilities still receive model-supplied arguments. A fully resolved
  exact-response operation runs directly, and an admitted operation with direct
  `AgentChoice` uses the agent path. Unsupported explicit operation shapes are rejected at
  registration. Validate inputs and enforce authorization inside every capability.


## Version 0.15.0 branch/join execution

Version 0.15.0 supports one narrow model-free graph form: a Pydantic request/response, at least one `FromRequest`, required `Exactly(1)` acyclic operations using supported request/result/authenticated-context/default inputs, a unique sink reached by every operation, and exactly one exact full-response producer. `AgentChoice` is not supported in this form. Ready operations run sequentially with declaration-order tie-breaking; `after` imposes business ordering. This is not a public graph API, parallel scheduler, feedback, or general graph support. Existing chain/choice/repetition/checkpoint paths are unchanged. Published v0.14.0 is unchanged; milestone 4 is partial and milestone 3 remains partial. See the [contract](https://github.com/tugrulguner/summonpot/blob/main/docs/declarative-capabilities.md#version-0150-branchjoin-execution) and [example 20](https://github.com/tugrulguner/summonpot/blob/main/examples/20_branch_join/README.md).
