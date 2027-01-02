"""Launch every documented example through the installed Summonpot CLI."""

from __future__ import annotations

import argparse
import importlib.metadata
import json
import os
import secrets
import shutil
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class ExampleCase:
    source: str
    method: str
    path: str
    payload: dict[str, Any] | None = None
    schema_path: str | None = None


CASES = (
    ExampleCase("basic_app.py", "POST", "/review", {"text": "Clear contract."}),
    ExampleCase(
        "02_required_capability.py",
        "POST",
        "/quotes",
        {"unit_price_cents": 1299, "quantity": 3, "tax_rate_percent": "8.25"},
    ),
    ExampleCase(
        "03_agentic_order.py",
        "POST",
        "/orders",
        {
            "customer_id": "customer-7",
            "sku": "red-mug",
            "quantity": 2,
            "allow_substitute": True,
        },
    ),
    ExampleCase(
        "04_http_methods.py",
        "GET",
        "/products?category=stationery&max_price_cents=1500",
    ),
    ExampleCase(
        "05_bounded_runtime.py",
        "POST",
        "/summaries",
        {"text": "Summonpot keeps endpoint authority bounded.", "max_sentences": 2},
    ),
    ExampleCase(
        "05_bounded_runtime.py",
        "POST",
        "/summaries/fast",
        {"text": "Summonpot keeps endpoint authority bounded.", "max_sentences": 2},
    ),
    ExampleCase(
        "04_http_methods.py",
        "POST",
        "/products",
        {"customer_id": "smoke-customer", "sku": "notebook"},
    ),
    ExampleCase(
        "06_support_service/app.py",
        "POST",
        "/support",
        {"customer_id": "customer-1", "message": "The API is unavailable."},
    ),
    ExampleCase(
        "07_bound_operation.py",
        "POST",
        "/customers/view",
        {"customer_id": "customer-7"},
    ),
    ExampleCase(
        "08_direct_execution.py",
        "POST",
        "/quotes/direct",
        {"unit_price_cents": 1299, "quantity": 3, "tax_rate_percent": "8.25"},
    ),
    ExampleCase(
        "09_contract_boundaries/app.py",
        "POST",
        "/customers/view",
        {"customerId": "customer-7"},
    ),
    ExampleCase(
        "10_result_chain/app.py",
        "POST",
        "/reservations",
        {"sku": "notebook", "quantity": 2, "idempotency_key": "smoke-10"},
    ),
    ExampleCase(
        "11_linear_result_chain/app.py",
        "POST",
        "/reservations",
        {"sku": "notebook", "quantity": 2, "idempotency_key": "smoke-11"},
    ),
    ExampleCase(
        "12_producer_choice/app.py",
        "POST",
        "/orders",
        {
            "query": "blue notebook",
            "order_id": "smoke-12",
            "idempotency_key": "smoke-12",
        },
    ),
    ExampleCase(
        "13_multiple_producer_choices/app.py",
        "POST",
        "/orders",
        {"category": "coffee", "quantity": 1, "idempotency_key": "smoke-order"},
    ),
    ExampleCase(
        "13_authenticated_context/app.py",
        "POST",
        "/notes",
        {"note_id": "smoke", "text": "persisted note", "idempotency_key": "smoke-key"},
    ),
    ExampleCase(
        "14_bounded_audit/app.py",
        "POST",
        "/audits",
        {"audit_id": "smoke-audit"},
    ),
    ExampleCase(
        "15_repeated_stage/app.py", "POST", "/audits", {"audit_id": "smoke-stage"}
    ),
    ExampleCase(
        "16_stage_chain/app.py", "POST", "/reviews", {"order_id": "order-valid"}
    ),
    ExampleCase(
        "17_choice_stage/app.py",
        "POST",
        "/supplier-reviews",
        {"category": "paper", "review_id": "smoke-choice-stage"},
    ),
    ExampleCase(
        "18_checkpoint_cleanup/app.py",
        "POST",
        "/checkpoint-cleanup",
        {"record_id": "needs-review"},
    ),
    ExampleCase(
        "19_checkpoint_status/app.py",
        "POST",
        "/checkpoint-status",
        {"job_id": "pending"},
    ),
    ExampleCase(
        "20_branch_join/app.py",
        "POST",
        "/quotes/combined",
        {"unit_price_cents": 1299, "quantity": 3, "unit_weight_grams": 250},
    ),
    ExampleCase(
        "21_path_methods/app.py",
        "GET",
        "/transport/7?text=query-evidence",
        None,
        schema_path="/transport/{item_id}",
    ),
    ExampleCase(
        "21_path_methods/app.py",
        "POST",
        "/transport/7",
        {"text": "body-evidence", "item_id": 999},
        schema_path="/transport/{item_id}",
    ),
    ExampleCase(
        "21_path_methods/app.py",
        "PUT",
        "/transport/7",
        {"text": "body-evidence", "item_id": 999},
        schema_path="/transport/{item_id}",
    ),
    ExampleCase(
        "21_path_methods/app.py",
        "PATCH",
        "/transport/7",
        {"text": "body-evidence", "item_id": 999},
        schema_path="/transport/{item_id}",
    ),
    ExampleCase(
        "21_path_methods/app.py",
        "DELETE",
        "/transport/7",
        None,
        schema_path="/transport/{item_id}",
    ),
    ExampleCase(
        "21_path_methods/app.py",
        "HEAD",
        "/transport/7",
        None,
        schema_path="/transport/{item_id}",
    ),
    ExampleCase(
        "22_contract_defaults/app.py",
        "POST",
        "/quotes/defaults",
        {"unit_price_cents": 199, "quantity": 3},
    ),
    ExampleCase(
        "24_multiple_choice_branch_join/app.py",
        "POST",
        "/quotes/fulfillment",
        {"units": 2, "goods_cents": 1000, "rush": False, "protective": False},
    ),
    ExampleCase(
        "26_closed_stage_choice/app.py",
        "POST",
        "/delivery-quote",
        {
            "units": 3,
            "unit_price_cents": 1250,
            "available_units": 4,
            "maximum_unit_price_cents": 1300,
        },
    ),
    ExampleCase(
        "34_multi_source_eligibility/app.py",
        "POST",
        "/available-delivery",
        {"units": 5, "max_cents": 900},
    ),
    ExampleCase(
        "33_filtered_stage_choices/app.py",
        "POST",
        "/capped-delivery-estimate",
        {"units": 5, "max_cents": 600},
    ),
    ExampleCase(
        "32_multi_stage_choices/app.py",
        "POST",
        "/delivery-estimate",
        {"units": 5},
    ),
    ExampleCase(
        "31_multiple_repeat_stages/app.py",
        "POST",
        "/checkout-quote",
        {"units": 10, "local": 3, "regional": 8, "unit_cents": 100},
    ),
    ExampleCase(
        "30_repeat_stage_helpers/app.py",
        "POST",
        "/eligible-shipping-quote",
        {"units": 10, "local_pairs": 2, "regional_pairs": 4},
    ),
    ExampleCase(
        "29_dependent_repeat_stages/app.py",
        "POST",
        "/shipping-quote",
        {"units": 10, "local_units": 3, "regional_units": 8},
    ),
    ExampleCase(
        "28_independent_repeat_stages/app.py",
        "POST",
        "/quote",
        {"units": 10, "local_units": 3, "regional_units": 14, "unit_price_cents": 500},
    ),
    ExampleCase(
        "27_direct_closed_stage_choice/app.py",
        "POST",
        "/direct-delivery-quote",
        {
            "units": 3,
            "unit_price_cents": 1250,
            "available_units": 4,
            "maximum_unit_price_cents": 1300,
        },
    ),
    ExampleCase(
        "25_repeated_branch_join/app.py",
        "POST",
        "/quote-inspection",
        {
            "units": 3,
            "unit_price_cents": 1250,
            "available_units": 4,
            "maximum_unit_price_cents": 1200,
        },
    ),
    ExampleCase(
        "23_choice_branch_join/app.py",
        "POST",
        "/quotes/shipping-choice",
        {
            "unit_price_cents": 150,
            "quantity": 2,
            "unit_weight_grams": 700,
            "max_delivery_days": 4,
        },
    ),
)


def _free_port() -> int:
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        return int(listener.getsockname()[1])


def _request(
    base_url: str,
    method: str,
    path: str,
    payload: dict[str, Any] | None = None,
    *,
    headers: dict[str, str] | None = None,
) -> tuple[int, bytes]:
    data = None
    headers = dict(headers or {})
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(
        f"{base_url}{path}", data=data, headers=headers, method=method
    )
    try:
        with urllib.request.urlopen(request, timeout=5) as response:
            return response.status, response.read()
    except urllib.error.HTTPError as error:
        return error.code, error.read()


def _wait_until_ready(base_url: str, process: subprocess.Popen[str]) -> None:
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        if process.poll() is not None:
            stdout, stderr = process.communicate()
            raise RuntimeError(
                f"server exited with {process.returncode}\nstdout:\n{stdout}\nstderr:\n{stderr}"
            )
        try:
            status, _ = _request(base_url, "GET", "/openapi.json")
        except (OSError, TimeoutError):
            time.sleep(0.05)
            continue
        if status == 200:
            return
        time.sleep(0.05)
    raise TimeoutError(f"server did not become ready at {base_url}")


def _cli_path() -> str:
    beside_python = Path(sys.executable).with_name("summonpot")
    if beside_python.is_file():
        return str(beside_python)
    discovered = shutil.which("summonpot")
    if discovered is None:
        raise RuntimeError("summonpot console script is not installed")
    return discovered


def _smoke_environment(**updates: str) -> dict[str, str]:
    environment = os.environ.copy()
    environment.pop("PYTHONPATH", None)
    environment.update(updates)
    return environment


def _verify_installed_version() -> str:
    expected = importlib.metadata.version("summonpot")
    result = subprocess.run(
        [_cli_path(), "--version"],
        check=False,
        capture_output=True,
        env=_smoke_environment(),
        text=True,
        timeout=15,
    )
    if result.returncode != 0:
        raise AssertionError(
            f"summonpot --version exited with {result.returncode}: {result.stderr}"
        )
    reported = result.stdout.strip()
    if reported != f"summonpot {expected}":
        raise AssertionError(
            f"summonpot --version reported {reported!r}; expected {expected!r}"
        )
    return expected


def _support_smoke_wrapper(source: Path, workdir: Path) -> Path:
    wrapper = workdir / "support_smoke_app.py"
    wrapper.write_text(
        f'''"""Release-smoke wrapper for the legacy multi-operation example."""
import sys

sys.path.append({str(source.parent)!r})

import app as example
from pydantic_ai.messages import ModelResponse, ToolCallPart
from pydantic_ai.models.function import FunctionModel

from summonpot.runtime import Runtime

turn = 0


def model_function(messages, info):
    global turn
    turn += 1
    calls = (
        ("load_customer", {{"customer_id": "customer-1"}}),
        ("load_policy", {{"topic": "outage"}}),
        (
            "create_ticket",
            {{
                "customer_id": "customer-1",
                "priority": "urgent",
                "summary": "Confirmed API outage",
            }},
        ),
    )
    if turn <= len(calls):
        name, arguments = calls[turn - 1]
        return ModelResponse(parts=[ToolCallPart(name, arguments)])
    return ModelResponse(
        parts=[
            ToolCallPart(
                info.output_tools[0].name,
                {{
                    "ticket_id": "ticket-1-urgent",
                    "priority": "urgent",
                    "reply": "The outage is recorded without an invented ETA.",
                    "account_plan": "enterprise",
                }},
            )
        ]
    )


example.summon._runtime = Runtime(model=FunctionModel(model_function))
summon = example.summon
''',
        encoding="utf-8",
    )
    return wrapper


def _bounded_audit_smoke_wrapper(source: Path, workdir: Path) -> Path:
    """Use real repeated runtime with a keyless, decision-only provider fixture."""
    wrapper = workdir / "bounded_audit_smoke_app.py"
    wrapper.write_text(
        f"""import sys,json
sys.path.append({str(source.parent)!r})
import app as example
from pydantic_ai.messages import ModelResponse,ModelRequest,UserPromptPart,ToolCallPart
from pydantic_ai.models.function import FunctionModel
from summonpot.runtime import Runtime

def choose(messages,info):
    assert not info.function_tools
    assert len(info.output_tools)==1
    prompts=[p.content for m in messages if isinstance(m,ModelRequest) for p in m.parts if isinstance(p,UserPromptPart) and isinstance(p.content,str)]
    properties=set(info.output_tools[0].parameters_json_schema['properties'])
    if {source.parent.name in ("32_multi_stage_choices", "33_filtered_stage_choices", "34_multi_source_eligibility")!r}:
        if properties == {{'decision_slot_0'}}:
            domain=json.loads(prompts[0].splitlines()[-1])['decision_slot_0']
            target={{'supplier':'bulk','service':'van'}}[domain['argument']]
            tokens={{item['value']['name']:item['token'] for item in domain['candidates']}}
            if {source.parent.name in ("33_filtered_stage_choices", "34_multi_source_eligibility")!r} and domain['argument']=='service':
                assert set(tokens)=={{'pickup','van'}}
            payload={{'decision_slot_0':tokens[target]}}
        else:
            prompt=json.loads(prompts[0])
            actions={{'quote':('standard','discount'),'availability':('late','early'),'check_capacity':('nearby','regional')}}
            payload={{'decision':'invoke','argument_0':actions[prompt['operation']][prompt['starts']]}}
    elif {source.parent.name in ("28_independent_repeat_stages", "29_dependent_repeat_stages", "30_repeat_stage_helpers", "31_multiple_repeat_stages")!r}:
        prompt=json.loads(prompts[0])
        actions={{'inventory':('local','regional'),'pricing':('base','volume',None),
                 'delivery':('bike','van'),'payment':('card','transfer')}}
        action=actions[prompt['operation']][prompt['starts']]
        payload={{'decision':'finish'}} if action is None else {{'decision':'invoke','argument_0':action}}
    elif properties=={{'decision_slot_0'}} and {(source.parent.name in ("26_closed_stage_choice", "27_direct_closed_stage_choice"))!r}:
        domain=json.loads(prompts[0].splitlines()[-1])['decision_slot_0']
        options={{entry['value']['service']:entry['token'] for entry in domain['candidates']}}
        assert set(options)=={{'pickup','courier'}}
        payload={{'decision_slot_0':options['courier']}}
    else:
        assert properties=={{'decision','argument_0'}}
        starts=json.loads(prompts[0])['starts']
        payload={{'decision':'invoke','argument_0':('stock','prices')[starts]}} if starts<2 else {{'decision':'finish'}}
    return ModelResponse(parts=[ToolCallPart(info.output_tools[0].name,payload)])
example.summon._runtime=Runtime(model=FunctionModel(choose))
summon=example.summon
""",
        encoding="utf-8",
    )
    return wrapper


def _choice_stage_smoke_wrapper(source: Path, workdir: Path) -> Path:
    wrapper = workdir / "choice_stage_smoke_app.py"
    wrapper.write_text(
        f"""import sys,json
sys.path.append({str(source.parent)!r})
import app as example
from pydantic_ai.messages import ModelResponse,ToolCallPart,UserPromptPart
from pydantic_ai.models.function import FunctionModel
from summonpot.runtime import Runtime

def choose(messages,info):
    assert not info.function_tools
    props=info.output_tools[0].parameters_json_schema['properties']
    prompts=[p.content for m in messages for p in m.parts if isinstance(p,UserPromptPart)]
    data=json.loads(prompts[-1].splitlines()[-1])
    if 'decision' in props:
        starts=data['starts']
        payload={{'decision':'invoke','argument_0':('stock','prices')[starts]}} if starts<2 else {{'decision':'finish'}}
    else:
        slot=next(iter(props))
        selected=min(data[slot]['candidates'],key=lambda item:item['value']['price_cents'])
        payload={{slot:selected['token']}}
    return ModelResponse(parts=[ToolCallPart(info.output_tools[0].name,payload)])
example.summon._runtime=Runtime(model=FunctionModel(choose),retries=0)
summon=example.summon
""",
        encoding="utf-8",
    )
    return wrapper


def _fixture_smoke_wrapper(
    source: Path, workdir: Path, payload: dict[str, Any] | None
) -> Path:
    """Keep model-only routes keyless and copy real catalog receipts, never invent them."""
    wrapper = workdir / "fixture_smoke_app.py"
    wrapper.write_text(
        f"""import importlib.util,sys,json
from pydantic_ai.messages import ModelResponse,ModelRequest,ToolReturnPart,ToolCallPart
from pydantic_ai.models.function import FunctionModel
from summonpot.runtime import Runtime
spec=importlib.util.spec_from_file_location('smoke_example',{str(source)!r})
example=importlib.util.module_from_spec(spec)
sys.modules[spec.name]=example
spec.loader.exec_module(example)
payload={payload!r}
def model(messages,info):
    if {source.name!r}=='05_bounded_runtime.py':
        return ModelResponse(parts=[ToolCallPart(info.output_tools[0].name,{{'summary':'Keyless contract fixture.','key_points':['The configured HTTP contract completed.']}})])
    results=[p.content for m in messages if isinstance(m,ModelRequest) for p in m.parts if isinstance(p,ToolReturnPart) and p.tool_name=='reserve_product']
    if not results:
        return ModelResponse(parts=[ToolCallPart('reserve_product',{{'customer_id':payload['customer_id'],'sku':payload['sku']}})])
    result=results[-1]
    if isinstance(result,str):result=json.loads(result)
    return ModelResponse(parts=[ToolCallPart(info.output_tools[0].name,result)])
fixture=FunctionModel(model)
class FixtureRuntime(Runtime):
    def model_for(self,endpoint):
        return fixture
prior=example.summon._runtime
example.summon._runtime=FixtureRuntime(retries=prior.retries,usage_limits=prior.usage_limits,timeout=prior.timeout)
summon=example.summon
""",
        encoding="utf-8",
    )
    return wrapper


def _checkpoint_smoke_wrapper(source: Path, workdir: Path) -> Path:
    """Use the real checkpoint runtime with a keyless canonical-choice model."""
    wrapper = workdir / "checkpoint_smoke_app.py"
    wrapper.write_text(
        f"""import importlib.util,json,sys
from pydantic_ai.messages import ModelResponse,ToolCallPart,UserPromptPart
from pydantic_ai.models.function import FunctionModel
from summonpot.runtime import Runtime
spec=importlib.util.spec_from_file_location('checkpoint_smoke_example',{str(source)!r})
example=importlib.util.module_from_spec(spec)
sys.modules[spec.name]=example
spec.loader.exec_module(example)
def choose(messages,info):
    assert not info.function_tools
    text=next(p.content for m in reversed(messages) for p in m.parts if isinstance(p,UserPromptPart) and isinstance(p.content,str))
    envelope=json.loads(text[text.index('{{"decision_slot_') :])
    choice={{slot:domain['candidates'][0]['token'] for slot,domain in envelope.items()}}
    return ModelResponse(parts=[ToolCallPart(info.output_tools[0].name,choice)])
example.summon._runtime=Runtime(model=FunctionModel(choose),retries=0)
summon=example.summon
""",
        encoding="utf-8",
    )
    return wrapper


def _choice_graph_smoke_wrapper(
    source: Path,
    workdir: Path,
    *,
    argument: str = "offer",
    event_name: str = "choice-graph-events.jsonl",
) -> Path:
    """Exercise real graph execution with evidence-derived keyless selections."""
    wrapper = workdir / "choice_graph_smoke_app.py"
    wrapper.write_text(
        f"""import json,runpy
from pydantic_ai.messages import ModelResponse,ToolCallPart,UserPromptPart
from pydantic_ai.models.function import FunctionModel
from summonpot.runtime import Runtime
summon=runpy.run_path({str(source)!r})['summon']
def record(event):
    with open({str(workdir / event_name)!r},'a') as stream:
        stream.write(json.dumps({{'event':event}})+'\\n')
def choose(messages,info):
    assert not info.function_tools
    assert 'lowest-price' in info.instructions
    text=next(p.content for m in reversed(messages) for p in m.parts if isinstance(p,UserPromptPart) and isinstance(p.content,str))
    domain=json.loads(text.splitlines()[-1])['decision_slot_0']
    assert domain['argument']=={argument!r}
    selected=min(domain['candidates'],key=lambda entry:entry['value']['cents'])
    record('selection')
    return ModelResponse(parts=[ToolCallPart(info.output_tools[0].name,{{'decision_slot_0':selected['token']}})])
fixture=FunctionModel(choose)
class FixtureRuntime(Runtime):
    def model_for(self,endpoint):
        record('model_lookup')
        return fixture
summon._runtime=FixtureRuntime(retries=0)
""",
        encoding="utf-8",
    )
    return wrapper


def _path_methods_smoke_wrapper(source: Path, workdir: Path) -> Path:
    """Keyless SDK fixture; derive every echo from the actual model request."""
    wrapper = workdir / "path_methods_smoke_app.py"
    wrapper.write_text(
        f"""import json,runpy
from pydantic_ai.messages import ModelRequest,ModelResponse,ToolCallPart,UserPromptPart
from pydantic_ai.models.function import FunctionModel
from summonpot.runtime import Runtime
summon=runpy.run_path({str(source)!r})["summon"]
def echo(messages,info):
    prompt=next(p.content for m in reversed(messages) if isinstance(m,ModelRequest) for p in m.parts if isinstance(p,UserPromptPart) and isinstance(p.content,str))
    values={{}}
    for line in prompt.splitlines():
        if line.startswith("  "):
            name,value=line.strip().split(": ",1)
            values[name]=json.loads(value)
    assert type(values["item_id"]) is int
    return ModelResponse(parts=[ToolCallPart(info.output_tools[0].name,values)])
summon._runtime=Runtime(model=FunctionModel(echo))
""",
        encoding="utf-8",
    )
    return wrapper


def _verify_case(
    case: ExampleCase, examples_root: Path, workdir: Path
) -> dict[str, Any]:
    source = (examples_root / case.source).resolve()
    if not source.is_file():
        raise FileNotFoundError(source)
    if case.source == "24_multiple_choice_branch_join/app.py":
        served_source = _choice_graph_smoke_wrapper(
            source,
            workdir,
            argument="option",
            event_name="multiple-choice-graph-events.jsonl",
        )
    elif case.source == "23_choice_branch_join/app.py":
        served_source = _choice_graph_smoke_wrapper(source, workdir)
    elif case.source == "21_path_methods/app.py":
        served_source = _path_methods_smoke_wrapper(source, workdir)
    elif case.source == "06_support_service/app.py":
        served_source = _support_smoke_wrapper(source, workdir)
    elif case.source in {"18_checkpoint_cleanup/app.py", "19_checkpoint_status/app.py"}:
        served_source = _checkpoint_smoke_wrapper(source, workdir)
    elif case.source == "17_choice_stage/app.py":
        served_source = _choice_stage_smoke_wrapper(source, workdir)
    elif case.source in {
        "14_bounded_audit/app.py",
        "15_repeated_stage/app.py",
        "16_stage_chain/app.py",
        "25_repeated_branch_join/app.py",
        "26_closed_stage_choice/app.py",
        "27_direct_closed_stage_choice/app.py",
        "28_independent_repeat_stages/app.py",
        "29_dependent_repeat_stages/app.py",
        "30_repeat_stage_helpers/app.py",
        "31_multiple_repeat_stages/app.py",
        "32_multi_stage_choices/app.py",
        "33_filtered_stage_choices/app.py",
        "34_multi_source_eligibility/app.py",
    }:
        served_source = _bounded_audit_smoke_wrapper(source, workdir)
    elif case.source == "05_bounded_runtime.py" or (
        case.source == "04_http_methods.py" and case.method == "POST"
    ):
        served_source = _fixture_smoke_wrapper(source, workdir, case.payload)
    else:
        served_source = source

    port = _free_port()
    base_url = f"http://127.0.0.1:{port}"
    environment = _smoke_environment(
        SUMMONPOT_MODEL="test",
        SUMMONPOT_ORDER_LOG=str(workdir / "orders.jsonl"),
        SUMMONPOT_TICKET_LOG=str(workdir / "tickets.jsonl"),
        INVENTORY_DB=str(workdir / "inventory.sqlite3"),
    )
    auth_headers: dict[str, str] = {}
    if case.source in {
        "22_contract_defaults/app.py",
        "08_direct_execution.py",
        "20_branch_join/app.py",
        "09_contract_boundaries/app.py",
        "10_result_chain/app.py",
        "11_linear_result_chain/app.py",
        "12_producer_choice/app.py",
    }:
        environment["SUMMONPOT_MODEL"] = "invalid:no-provider"
    if case.source == "18_checkpoint_cleanup/app.py":
        environment["CHECKPOINT_CLEANUP_DB"] = str(
            workdir / "checkpoint-cleanup.sqlite3"
        )
    if case.source == "19_checkpoint_status/app.py":
        environment["CHECKPOINT_STATUS_DB"] = str(workdir / "checkpoint-status.sqlite3")
    if case.source in {"18_checkpoint_cleanup/app.py", "19_checkpoint_status/app.py"}:
        environment["SUMMONPOT_MODEL"] = "invalid:no-provider"
    if case.source == "17_choice_stage/app.py":
        environment["CHOICE_STAGE_DB"] = str(workdir / "choice-stage.sqlite3")
    if case.source == "16_stage_chain/app.py":
        environment["STAGE_CHAIN_DB"] = str(workdir / "stage-chain.sqlite3")
    if case.source == "14_bounded_audit/app.py":
        environment["BOUNDED_AUDIT_DB"] = str(workdir / "bounded-audit.sqlite3")
    if case.source == "15_repeated_stage/app.py":
        environment["REPEATED_STAGE_DB"] = str(workdir / "repeated-stage.sqlite3")
    if case.source == "13_multiple_producer_choices/app.py":
        environment.update(
            MULTIPLE_CHOICE_DB=str(workdir / "multiple-choice.sqlite3"),
            SUMMONPOT_MODEL="invalid:no-provider",
        )
    if case.source == "13_authenticated_context/app.py":
        token = secrets.token_urlsafe(32)
        environment.update(
            TENANT_BEARER_TOKENS=f"smoke-tenant:{token}",
            AUTH_CONTEXT_DB=str(workdir / "authenticated-notes.sqlite3"),
            SUMMONPOT_MODEL="invalid:no-provider",
        )
        auth_headers["Authorization"] = f"Bearer {token}"
    process = subprocess.Popen(
        [
            _cli_path(),
            "serve",
            str(served_source),
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
        ],
        cwd=workdir,
        env=environment,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        _wait_until_ready(base_url, process)

        success, body = _request(
            base_url, case.method, case.path, payload=case.payload, headers=auth_headers
        )
        if success != 200:
            raise AssertionError(f"{case.source} success returned {success}: {body!r}")
        schema_status, schema_body = _request(base_url, "GET", "/openapi.json")
        assert schema_status == 200
        schema = json.loads(schema_body)
        actual_routes = {
            (method.upper(), path)
            for path, methods in schema["paths"].items()
            for method in methods
        }
        expected_routes = {
            (other.method, other.schema_path or urllib.parse.urlsplit(other.path).path)
            for other in CASES
            if other.source == case.source
        }
        assert actual_routes == expected_routes
        response_body: Any
        if case.method == "HEAD":
            assert body == b""
            response_body = None
        else:
            response_body = json.loads(body)
        if case.source == "21_path_methods/app.py" and case.method != "HEAD":
            expected_echo: dict[str, Any] = {"item_id": 7}
            if case.payload is not None:
                expected_echo["text"] = case.payload["text"]
            elif case.method == "GET":
                expected_echo["text"] = "query-evidence"
            assert response_body == expected_echo
        if case.source == "22_contract_defaults/app.py":
            assert response_body == {
                "subtotal_cents": 597,
                "discount_cents": 29,
                "total_cents": 568,
            }
            rejected, rejected_body = _request(
                base_url, "POST", case.path, {"unit_price_cents": 199, "quantity": 11}
            )
            assert rejected == 422
            assert json.loads(rejected_body) == {
                "detail": "Request data did not satisfy a receiving operation contract."
            }
        if case.source in {
            "26_closed_stage_choice/app.py",
            "27_direct_closed_stage_choice/app.py",
        }:
            assert response_body == {
                "subtotal_cents": 3750,
                "service": "courier",
                "total_cents": 4200,
            }
        if case.source == "28_independent_repeat_stages/app.py":
            assert response_body == {"can_fulfill": True, "total_cents": 4500}
        if case.source in {
            "32_multi_stage_choices/app.py",
            "33_filtered_stage_choices/app.py",
        }:
            assert response_body == {
                "service": "van",
                "day": "Wednesday",
                "total_cents": 600,
            }
        if case.source == "34_multi_source_eligibility/app.py":
            assert response_body == {"service": "van", "total_cents": 600}
        if case.source == "31_multiple_repeat_stages/app.py":
            assert response_body == {
                "units": 8,
                "service": "van",
                "method": "transfer",
                "total_cents": 800,
            }
        if case.source == "30_repeat_stage_helpers/app.py":
            assert response_body == {
                "service": "van",
                "units": 6,
                "shipping_cents": 800,
            }
        if case.source == "29_dependent_repeat_stages/app.py":
            assert response_body == {
                "service": "van",
                "units": 8,
                "shipping_cents": 800,
            }
        if case.source == "27_direct_closed_stage_choice/app.py":
            assert case.payload is not None
            singleton, singleton_body = _request(
                base_url,
                "POST",
                case.path,
                {**case.payload, "maximum_unit_price_cents": 1000},
            )
            assert singleton == 200, singleton_body
            assert json.loads(singleton_body) == {
                "subtotal_cents": 3750,
                "service": "pickup",
                "total_cents": 3750,
            }
        if case.source == "25_repeated_branch_join/app.py":
            assert response_body == {
                "subtotal_cents": 3750,
                "last_check": "prices",
                "last_check_passed": False,
            }
        if case.source == "24_multiple_choice_branch_join/app.py":
            assert response_body == {
                "shipping": "standard",
                "packaging": "lightweight",
                "total_cents": 1480,
            }
            assert case.payload is not None
            status, body = _request(
                base_url,
                "POST",
                case.path,
                {**case.payload, "rush": True, "protective": True},
            )
            assert status == 200
            assert json.loads(body) == {
                "shipping": "express",
                "packaging": "protective",
                "total_cents": 2060,
            }
            events = [
                json.loads(line)["event"]
                for line in (workdir / "multiple-choice-graph-events.jsonl")
                .read_text()
                .splitlines()
            ]
            assert events == ["model_lookup", "selection", "selection"]
            status, body = _request(
                base_url, "POST", case.path, {**case.payload, "rush": True}
            )
            assert status == 200
            assert json.loads(body) == {
                "shipping": "express",
                "packaging": "lightweight",
                "total_cents": 1890,
            }
            events = [
                json.loads(line)["event"]
                for line in (workdir / "multiple-choice-graph-events.jsonl")
                .read_text()
                .splitlines()
            ]
            assert events == [
                "model_lookup",
                "selection",
                "selection",
                "model_lookup",
                "selection",
            ]
            status, _ = _request(
                base_url, "POST", case.path, {**case.payload, "units": 0}
            )
            assert status == 422
        if case.source == "23_choice_branch_join/app.py":
            assert response_body == {
                "merchandise_cents": 300,
                "shipping_cents": 700,
                "service": "standard",
                "total_cents": 1000,
            }
            assert case.payload is not None
            singleton_status, singleton_body = _request(
                base_url, "POST", case.path, {**case.payload, "max_delivery_days": 1}
            )
            assert singleton_status == 200
            assert json.loads(singleton_body) == {
                "merchandise_cents": 300,
                "shipping_cents": 1350,
                "service": "express",
                "total_cents": 1650,
            }
            events = [
                json.loads(line)["event"]
                for line in (workdir / "choice-graph-events.jsonl")
                .read_text()
                .splitlines()
            ]
            assert events == ["model_lookup", "selection"]
            invalid_status, _ = _request(
                base_url, "POST", case.path, {**case.payload, "max_delivery_days": 0}
            )
            assert invalid_status == 422
        if case.source == "20_branch_join/app.py":
            assert case.payload is not None
            subtotal = case.payload["unit_price_cents"] * case.payload["quantity"]
            weight = case.payload["unit_weight_grams"] * case.payload["quantity"]
            blocks, remainder = divmod(max(0, weight - 500), 500)
            shipping = 499 + 199 * (blocks + bool(remainder))
            assert response_body == {
                "subtotal_cents": subtotal,
                "shipping_cents": shipping,
                "total_cents": subtotal + shipping,
            }
        side_effects: list[str] = []
        if case.source == "18_checkpoint_cleanup/app.py":
            with sqlite3.connect(environment["CHECKPOINT_CLEANUP_DB"]) as db:
                saved = db.execute(
                    "SELECT report_json FROM reports WHERE record_id='needs-review'"
                ).fetchone()
                corrections = db.execute(
                    "SELECT revision,action FROM corrections WHERE record_id='needs-review' ORDER BY revision"
                ).fetchall()
                record = db.execute(
                    "SELECT revision,name,sku,email FROM records WHERE record_id='needs-review'"
                ).fetchone()
            assert saved is not None and json.loads(saved[0]) == response_body
            assert corrections == [(1, "trim_name"), (2, "uppercase_sku")]
            assert record == (2, "Ada", "SKU-7", "ada@example.com")
            assert (
                response_body["status"] == "verified" and response_body["revision"] == 2
            )
            side_effects.append(
                "canonical cleanup report and independently read corrections/record"
            )
        if case.source == "19_checkpoint_status/app.py":
            with sqlite3.connect(environment["CHECKPOINT_STATUS_DB"]) as db:
                saved = db.execute(
                    "SELECT report_json FROM reports WHERE job_id='pending'"
                ).fetchone()
                refreshes = db.execute(
                    "SELECT revision,pace FROM refreshes WHERE job_id='pending' ORDER BY revision"
                ).fetchall()
                job = db.execute(
                    "SELECT revision,completed,target FROM jobs WHERE job_id='pending'"
                ).fetchone()
            assert saved is not None and json.loads(saved[0]) == response_body
            assert refreshes == [(1, "normal"), (2, "normal")]
            assert job == (2, 2, 2)
            assert (
                response_body["status"] == "verified" and response_body["revision"] == 2
            )
            side_effects.append(
                "canonical status report and independently read refreshes/job"
            )
        if case.source == "17_choice_stage/app.py":
            with sqlite3.connect(environment["CHOICE_STAGE_DB"]) as db:
                saved = db.execute(
                    "SELECT report_json FROM review_reports WHERE review_id='smoke-choice-stage'"
                ).fetchall()
                checks = db.execute(
                    "SELECT supplier_id,check_name,passed FROM review_checks WHERE review_id='smoke-choice-stage' ORDER BY check_name"
                ).fetchall()
            assert len(saved) == 1 and json.loads(saved[0][0]) == response_body
            assert (
                response_body["supplier_id"] == "S-101"
                and response_body["approved"] is True
            )
            assert checks == [("S-101", "prices", 1), ("S-101", "stock", 1)]
            side_effects.append(
                "canonical selected supplier, actual checks, verified persisted report"
            )
        if case.source == "16_stage_chain/app.py":
            with sqlite3.connect(environment["STAGE_CHAIN_DB"]) as db:
                stored = db.execute(
                    "SELECT report_json FROM review_reports WHERE review_id='review-valid'"
                ).fetchall()
                checks = db.execute(
                    "SELECT check_name,passed FROM review_checks WHERE review_id='review-valid' ORDER BY check_name"
                ).fetchall()
            assert len(stored) == 1 and json.loads(stored[0][0]) == response_body
            assert checks == [("prices", 1), ("stock", 1)]
            assert response_body["approved"] is True and response_body["checks"] == [
                "stock",
                "prices",
            ]
            side_effects.append(
                "resolved prefix, closed stage, policy verification and canonical SQLite report"
            )
        if case.source == "15_repeated_stage/app.py":
            with sqlite3.connect(environment["REPEATED_STAGE_DB"]) as db:
                reports = db.execute(
                    "SELECT report_json FROM audit_reports WHERE audit_id=?",
                    ("smoke-stage",),
                ).fetchall()
                checks = db.execute(
                    "SELECT check_name FROM audit_checks WHERE audit_id=? ORDER BY check_name",
                    ("smoke-stage",),
                ).fetchall()
            assert len(reports) == 1 and json.loads(reports[0][0]) == response_body
            assert checks == [("prices",), ("stock",)]
            assert (
                response_body["checks"] == ["prices", "stock"]
                and response_body["finding_count"] == 2
            )
            side_effects.append(
                "closed repeated stage and canonical persisted terminal report"
            )
        if case.source in {"10_result_chain/app.py", "11_linear_result_chain/app.py"}:
            assert case.payload is not None
            with sqlite3.connect(environment["INVENTORY_DB"]) as db:
                db.row_factory = sqlite3.Row
                receipt = dict(
                    db.execute(
                        "SELECT * FROM reservations WHERE idempotency_key=?",
                        (case.payload["idempotency_key"],),
                    ).fetchone()
                )
                assert receipt == response_body
                assert (
                    db.execute(
                        "SELECT available FROM inventory WHERE sku='notebook'"
                    ).fetchone()[0]
                    == response_body["remaining"]
                    == 23
                )
            side_effects.append("canonical SQLite reservation and exact stock")
        if case.source == "12_producer_choice/app.py":
            with sqlite3.connect(environment["INVENTORY_DB"]) as db:
                row = db.execute(
                    "SELECT item_id,remaining_stock FROM orders WHERE order_id='smoke-12'"
                ).fetchone()
                assert (
                    row == ("B", 11) and response_body["candidate"]["identifier"] == "B"
                )
                assert db.execute(
                    "SELECT stock FROM inventory WHERE item_id='B'"
                ).fetchone() == (11,)
            side_effects.append("singleton canonical SQLite order")
        if case.source == "13_multiple_producer_choices/app.py":
            with sqlite3.connect(environment["MULTIPLE_CHOICE_DB"]) as db:
                rows = db.execute(
                    "SELECT product_id,delivery_id,quantity,total_cents,remaining_stock FROM orders WHERE idempotency_key=?",
                    ("smoke-order",),
                ).fetchall()
                stock = db.execute(
                    "SELECT stock FROM products WHERE product_id='coffee'"
                ).fetchone()
            if len(rows) != 1 or rows[0][0:3] != ("coffee", "coffee-ground", 1):
                raise AssertionError(f"SQLite receipt mismatch: {rows!r}")
            if rows[0][3:] != (350, 4) or stock != (4,):
                raise AssertionError(
                    f"SQLite stock/total mismatch: {rows!r}, {stock!r}"
                )

        if auth_headers:
            denied, _ = _request(base_url, case.method, case.path, payload=case.payload)
            assert denied == 401
            repeat, repeated_body = _request(
                base_url,
                case.method,
                case.path,
                payload=case.payload,
                headers=auth_headers,
            )
            assert repeat == 200 and repeated_body == body
            with sqlite3.connect(environment["AUTH_CONTEXT_DB"]) as db:
                rows = db.execute(
                    "SELECT tenant_id,note_id,text,idempotency_key FROM notes"
                ).fetchall()
            assert rows == [("smoke-tenant", "smoke", "persisted note", "smoke-key")]

        missing, _ = _request(base_url, "GET", "/__missing__")
        if missing != 404:
            raise AssertionError(f"{case.source} missing route returned {missing}")

        mismatch_method = (
            "OPTIONS" if case.source == "21_path_methods/app.py" else "PUT"
        )
        mismatch_path = urllib.parse.urlsplit(case.path).path
        mismatch, _ = _request(base_url, mismatch_method, mismatch_path)
        if mismatch != 405:
            raise AssertionError(f"{case.source} method mismatch returned {mismatch}")

        if case.source == "21_path_methods/app.py":
            invalid, _ = _request(
                base_url,
                case.method,
                "/transport/not-an-int?text=invalid",
                payload=case.payload,
            )
        elif case.method == "POST":
            invalid, _ = _request(base_url, "POST", case.path, payload={})
        else:
            invalid, _ = _request(
                base_url, "GET", "/products?max_price_cents=not-an-integer"
            )
        if invalid != 422:
            raise AssertionError(f"{case.source} invalid request returned {invalid}")

        if case.source == "basic_app.py":
            oversized, _ = _request(
                base_url, "POST", case.path, payload={"text": "x" * 2001}
            )
            if oversized != 422:
                raise AssertionError(
                    f"{case.source} oversized request returned {oversized}"
                )
    finally:
        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=5)
        with socket.socket() as listener:
            if listener.connect_ex(("127.0.0.1", port)) == 0:
                raise AssertionError(f"owned listener {port} remains open")
    return {
        "source": case.source,
        "method": case.method,
        "path": case.path,
        "status": success,
        "body": response_body,
        "invalid_status": invalid,
        "missing_status": missing,
        "method_mismatch_status": mismatch,
        "side_effects": side_effects,
        "listener_closed": True,
        "lane": "keyless contract fixture or explicit no-model path; not live-provider quality",
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--examples-root", type=Path, required=True)
    parser.add_argument(
        "--report", type=Path, help="Write actual HTTP acceptance results as JSON"
    )
    arguments = parser.parse_args()
    import summonpot

    version = _verify_installed_version()
    applications = {case.source for case in CASES}
    discovered = {
        path.relative_to(arguments.examples_root).as_posix()
        for path in arguments.examples_root.rglob("*.py")
        if path.parent == arguments.examples_root or path.name == "app.py"
    }
    if applications != discovered:
        raise AssertionError(
            f"example verifier inventory mismatch: {applications ^ discovered}"
        )
    results: list[dict[str, Any]] = []
    with tempfile.TemporaryDirectory(prefix="summonpot-release-smoke-") as directory:
        for index, case in enumerate(CASES):
            workdir = Path(directory) / f"case-{index}"
            workdir.mkdir()
            results.append(_verify_case(case, arguments.examples_root, workdir))
            if arguments.report is not None:
                arguments.report.parent.mkdir(parents=True, exist_ok=True)
                arguments.report.write_text(
                    json.dumps(
                        {
                            "version": version,
                            "module_path": summonpot.__file__,
                            "cli": _cli_path(),
                            "application_count": len(applications),
                            "route_count": len(CASES),
                            "cases": results,
                        },
                        indent=2,
                    )
                    + "\n",
                    encoding="utf-8",
                )
    print(
        f"verified {len(applications)} example applications ({len(CASES)} HTTP routes) through the installed CLI"
    )


if __name__ == "__main__":
    main()
