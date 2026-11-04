"""Synthetic four-phase harness checks; no actual-model qualification."""

import importlib.util
import json
import sys
from pathlib import Path

import httpx
import pytest
from test_scoped_qualifications import (
    agent_files as agent_files,
)
from test_scoped_qualifications import (
    candidate as candidate,
)
from test_scoped_qualifications import (
    counter_files as counter_files,
)
from test_scoped_qualifications import (
    scoped as scoped,
)

from research_assistant.adapters.model import ModelError
from research_assistant.agent_capabilities import load_capability_plan
from research_assistant.agent_capability_experiment import load_experiment
from research_assistant.agent_state import user_content
from research_assistant.agent_tokens import agent_tool_definitions, counter_probe_wires
from research_assistant.contracts import ResearchRequest
from research_assistant.finish_policies import synthesis_tool_definitions
from research_assistant.investigate import FINAL, SYSTEM

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location(
    "scoped_readiness_trial_driver", ROOT / "scripts/scoped_readiness_trial.py"
)
assert SPEC and SPEC.loader
driver = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = driver
SPEC.loader.exec_module(driver)


def encoded(value):
    return json.dumps(
        value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False
    )


def fixtures():
    plan = json.loads(
        (ROOT / "docs/evidence/investigate/required-gaps-trial-plan.json").read_bytes()
    )
    probes = load_capability_plan(ROOT / "configs/agent-capability-probes.json")
    policy = load_experiment(ROOT / "configs/agent-query-copy-experiment.json", probes)
    parent = {"probes": []}
    for probe in probes.probes:
        body = json.loads(counter_probe_wires(plan["model_tag"])["simple_tools"])
        body["messages"][0]["content"] = policy.parent_system
        body["messages"][1]["content"] = probe.prompt
        parent["probes"].append(dict(probe_id=probe.probe_id, wire_json=encoded(body)))
    expected = driver.native_wires(
        parent,
        policy,
        agent_tool_definitions(),
        synthesis_tool_definitions("findings-on-synthesis-required-gaps-v1"),
    )
    expected["counter"] = list(
        counter_probe_wires(
            plan["model_tag"], finish_policy="findings-on-synthesis-required-gaps-v1"
        ).values()
    )
    guard = driver.RequestGuard(
        plan,
        agent_tool_definitions(),
        synthesis_tool_definitions("findings-on-synthesis-required-gaps-v1"),
        expected,
    )
    return guard, expected


def enter(guard, phase):
    for name in driver.PHASES:
        guard.enter_phase(name)
        if name == phase:
            return


def initial_agent(guard):
    plan = json.loads((ROOT / "configs/agent-runtime-check.json").read_bytes())
    body = dict(
        model=guard.plan["model_tag"],
        messages=[
            dict(role="system", content=SYSTEM),
            dict(
                role="user",
                content=user_content(
                    ResearchRequest(
                        question=plan["question"], corpus_id=plan["corpus_id"], mode="single"
                    )
                ),
            ),
        ],
        tools=guard.tools,
        stream=False,
        think=False,
        options=dict(temperature=0, seed=0, num_ctx=24000, num_predict=512),
    )
    assert driver.digest(encoded(body).encode()) == guard.plan["initial_agent_wire_sha256"]
    return body


def req(wire, url="http://127.0.0.1:11434/api/chat"):
    return httpx.Request("POST", url, content=wire)


@pytest.mark.parametrize("phase", ["counter", "native_research", "native_synthesis"])
@pytest.mark.parametrize("fault", ["none", "duplicate", "tools", "system", "options", "prompt"])
def test_exact_phase_wires_are_ordered_and_cannot_expand_permissions(phase, fault):
    guard, expected = fixtures()
    enter(guard, phase)
    wire = expected[phase][0]
    body = json.loads(wire)
    if fault == "duplicate":
        wire = wire[:-1] + ',"think":false}'
    elif fault == "tools":
        body["tools"] = guard.tools[-1:]
    elif fault == "system":
        body["messages"][0]["content"] += " changed"
    elif fault == "options":
        body["options"]["num_predict"] = 2048
    elif fault == "prompt":
        body["messages"][1]["content"] = "Changed prompt"
    if fault != "duplicate":
        wire = encoded(body)
    if fault == "none":
        for value in expected[phase]:
            guard.admit(req(value), phase)
        with pytest.raises(ValueError):
            guard.admit(req(expected[phase][0]), phase)
        assert len(guard.requests) == len(expected[phase])
    else:
        with pytest.raises(ValueError):
            guard.admit(req(wire), phase)
        assert not guard.requests


@pytest.mark.parametrize(
    "fault",
    [
        "none",
        "first_wire",
        "schema",
        "instruction",
        "output",
        "bool",
        "format",
        "retry",
        "after_final",
    ],
)
def test_agent_research_and_final_are_bound_to_host_shapes_and_no_retry(fault):
    guard, _ = fixtures()
    enter(guard, "agent")
    first = initial_agent(guard)
    if fault == "first_wire":
        first["messages"][1]["content"] += " changed"
        with pytest.raises(ValueError):
            guard.admit(req(encoded(first)), "agent")
        return
    guard.admit(req(encoded(first)), "agent")
    if fault == "retry":
        with pytest.raises(ValueError):
            guard.admit(req(encoded(first)), "agent")
        return
    final = json.loads(encoded(first))
    final["messages"][0]["content"] = SYSTEM + FINAL
    final["tools"] = guard.synthesis_tools
    final["options"]["num_predict"] = 2048
    if fault == "schema":
        final["tools"] = guard.tools[-1:]
    elif fault == "instruction":
        final["messages"][0]["content"] += " changed"
    elif fault == "output":
        final["options"]["num_predict"] = 4096
    elif fault == "bool":
        final["options"]["seed"] = False
    elif fault == "format":
        final["format"] = "json"
    if fault in {"none", "after_final"}:
        guard.admit(req(encoded(final)), "agent")
        assert len(guard.requests) == 2
        if fault == "after_final":
            with pytest.raises(ValueError):
                guard.admit(req(encoded(first)), "agent")
    else:
        with pytest.raises(ValueError):
            guard.admit(req(encoded(final)), "agent")
        assert len(guard.requests) == 1


@pytest.mark.parametrize(
    "fault",
    [
        "host",
        "route",
        "query",
        "userinfo",
        "phase",
        "credential",
        "phase_time",
        "total_time",
        "show",
        "identity_body",
    ],
)
def test_endpoint_identity_headers_phase_and_time_cannot_expand(fault):
    guard, expected = fixtures()
    guard.enter_phase("counter")
    request = req(expected["counter"][0])
    phase = "counter"
    if fault == "host":
        request = req(request.content, "https://example.org/api/chat")
    elif fault == "route":
        request = req(request.content, "http://127.0.0.1:11434/api/pull")
    elif fault == "query":
        request = req(request.content, "http://127.0.0.1:11434/api/chat?x=1")
    elif fault == "userinfo":
        request = req(request.content, "http://secret@127.0.0.1:11434/api/chat")
    elif fault == "phase":
        phase = "native_synthesis"
    elif fault == "credential":
        request.headers["Authorization"] = "synthetic-secret"
    elif fault == "phase_time":
        guard.phase_started -= 121
    elif fault == "total_time":
        guard.started -= 1441
    elif fault == "show":
        request = req(
            encoded({"model": "other", "verbose": False}), "http://127.0.0.1:11434/api/show"
        )
    else:
        request = httpx.Request("GET", "http://127.0.0.1:11434/api/tags", content=b"unexpected")
    with pytest.raises(ValueError):
        guard.admit(request, phase)
    assert not guard.requests and len(guard.denials) == 1
    assert "synthetic-secret" not in encoded(guard.denials)


def test_phase_entry_and_total_http_ceiling_cannot_reset():
    guard, _ = fixtures()
    with pytest.raises(ValueError):
        guard.enter_phase("agent")
    request = httpx.Request("GET", "http://127.0.0.1:11434/api/tags")
    for phase, maximum in zip(driver.PHASES, [25, 50, 15, 50], strict=True):
        guard.enter_phase(phase)
        for _ in range(maximum):
            guard.admit(request, phase)
        with pytest.raises(ValueError):
            guard.admit(request, phase)
    assert len(guard.requests) == 140
    with pytest.raises(ValueError):
        guard.enter_phase("counter")


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "failure", ["counter", "native_research", "native_synthesis", "agent", "none"]
)
async def test_sequence_uses_actual_gate_flags_and_stops_at_first_failed_phase(failure):
    seen = []

    async def run(name):
        seen.append(name)
        return dict(
            status="failed" if failure == name == "counter" else "passed",
            evidence_kind="actual_local_model",
            native_gate_passed=failure != name,
            actual_agent_check_passed=failure != name,
        )

    state = await driver.run_phases(*(lambda name=name: run(name) for name in driver.PHASES))
    count = len(driver.PHASES) if failure == "none" else driver.PHASES.index(failure) + 1
    assert seen == list(driver.PHASES[:count])
    assert state == (
        "agent_passed_activation_not_published"
        if failure == "none"
        else f"stopped_{failure}_failed"
    )


@pytest.mark.parametrize("name", ["native_research", "native_synthesis", "agent"])
def test_phase_summary_does_not_mistake_status_or_fixture_checks_for_actual_pass(name):
    value = dict(
        status="passed",
        checks_passed=True,
        evidence_kind="fixture",
        native_gate_passed=False,
        actual_agent_check_passed=False,
        probes=[dict(status="passed")],
    )
    assert driver.phase_status(name, value) == "failed"
    value.update(
        evidence_kind="actual_local_model", native_gate_passed=True, actual_agent_check_passed=True
    )
    assert driver.phase_status(name, value) == "passed"


def test_import_is_passive(tmp_path, monkeypatch):
    import runpy
    import socket
    import sqlite3
    import subprocess

    def denied(*a, **k):
        pytest.fail("import attempted network/database/provisioning")

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(Path, "mkdir", denied)
    monkeypatch.setattr(socket.socket, "connect", denied)
    monkeypatch.setattr(sqlite3, "connect", denied)
    monkeypatch.setattr(subprocess, "Popen", denied)
    runpy.run_path(
        str(ROOT / "scripts/scoped_readiness_trial.py"), run_name="passive_synthesis_trial"
    )
    assert not list(tmp_path.iterdir())


def test_agent_call_ceiling_cannot_expand_after_ten_research_calls():
    guard, _ = fixtures()
    enter(guard, "agent")
    body = initial_agent(guard)
    for index in range(10):
        if index:
            body["messages"].append(dict(role="assistant", content=f"Synthetic step {index}"))
        guard.admit(req(encoded(body)), "agent")
    body["messages"].append(dict(role="assistant", content="Synthetic overflow"))
    with pytest.raises(ValueError):
        guard.admit(req(encoded(body)), "agent")
    assert len(guard.requests) == 10


def test_exclusive_sequence_claim_cannot_replace_an_old_result(tmp_path):
    directory = tmp_path / "sequences/one"
    driver.claim_sequence(directory)
    record = directory / "result.json"
    record.write_text("preserved")
    with pytest.raises(FileExistsError):
        driver.claim_sequence(directory)
    assert record.read_text() == "preserved"


@pytest.mark.parametrize(
    "occupied", ["none", "experiment", "qualification", "sequence", "partial", "symlink"]
)
def test_prospective_epochs_stay_unoccupied_until_counter(tmp_path, occupied):
    plan = dict(
        planned_experiment_root="experiments/epochs/one",
        planned_qualification_root=str(tmp_path / "data/epochs/one"),
    )
    paths = [
        tmp_path / plan["planned_experiment_root"],
        Path(plan["planned_qualification_root"]),
        tmp_path / "experiments/scoped-readiness-sequences" / driver.PREPARED_PLAN_SHA,
    ]
    if occupied != "none":
        path = paths[
            {"experiment": 0, "qualification": 1, "sequence": 2, "partial": 0, "symlink": 0}[
                occupied
            ]
        ]
        path.parent.mkdir(parents=True, exist_ok=True)
        if occupied == "symlink":
            target = tmp_path / "elsewhere"
            target.mkdir()
            path.symlink_to(target, target_is_directory=True)
        else:
            path.mkdir()
    before = set(tmp_path.rglob("*"))
    if occupied == "none":
        assert driver.fresh_roots(tmp_path, plan) == paths[2]
    else:
        with pytest.raises(ValueError):
            driver.fresh_roots(tmp_path, plan)
    assert set(tmp_path.rglob("*")) == before


@pytest.mark.parametrize("phase", driver.PHASES)
@pytest.mark.parametrize(
    "fault", ["none", "unresolved", "overrun", "missing", "bool", "dispatch", "denominator"]
)
def test_unknown_or_excess_usage_never_advances(phase, fault):
    models, inputs, outputs, tools = driver.BOUNDS[phase]
    value = dict(
        status="passed",
        evidence_kind="actual_local_model",
        native_gate_passed=True,
        actual_agent_check_passed=True,
        usage=dict(
            model_calls=models,
            input_tokens=inputs,
            output_tokens=outputs,
            tool_attempts=tools,
            unresolved=0,
        ),
    )
    chats = models
    if fault == "unresolved":
        value["usage"]["unresolved"] = 1
    elif fault == "overrun":
        value["usage"]["input_tokens"] += 1
    elif fault == "missing":
        value["usage"].pop("output_tokens")
    elif fault == "bool":
        value["usage"]["model_calls"] = True
    elif fault == "dispatch":
        chats -= 1
    elif fault == "denominator":
        chats = 0
        value["usage"]["model_calls"] = 0
    if fault == "none":
        driver.check_usage(phase, value, chats)
    else:
        with pytest.raises(ValueError):
            driver.check_usage(phase, value, chats)


@pytest.mark.parametrize("fault", ["none", "unknown", "input", "output", "model", "tool"])
def test_whole_sequence_accounting_is_bounded(fault):
    phases = [
        dict(
            usage=dict(
                zip(
                    ("model_calls", "input_tokens", "output_tokens", "tool_attempts", "unresolved"),
                    (*v, 0),
                    strict=True,
                )
            )
        )
        for v in driver.BOUNDS.values()
    ]
    if fault != "none":
        key = {
            "unknown": "unresolved",
            "input": "input_tokens",
            "output": "output_tokens",
            "model": "model_calls",
            "tool": "tool_attempts",
        }[fault]
        phases[-1]["usage"][key] += 1
        with pytest.raises(ValueError):
            driver.check_total(phases)
    else:
        assert driver.check_total(phases)["model_calls"] == 28


@pytest.mark.parametrize(
    "fault", ["declaration", "driver", "pins", "intent", "commit", "state", "plan"]
)
def test_frozen_declaration_denies_drift_before_assets(tmp_path, monkeypatch, fault):
    from types import SimpleNamespace

    monkeypatch.chdir(ROOT)
    monkeypatch.setattr(
        driver, "AgentCounter", lambda *a, **k: pytest.fail("unexpected asset work")
    )
    pins = tmp_path / "pins.json"
    pins.write_text("{}")
    intent = tmp_path / "intent.json"
    intent.write_text("{}")
    value = dict(
        schema_version="scoped-readiness-execution-v1",
        state="frozen_not_started",
        prepared_plan_hash=driver.PREPARED_PLAN_SHA,
        driver_hash=driver.digest(Path(driver.__file__).read_bytes()),
        pins_hash=driver.digest(pins.read_bytes()),
        intent_hash=driver.digest(intent.read_bytes()),
        wheel_hash="0" * 64,
        harness_commit="0" * 40,
    )
    key = {
        "driver": "driver_hash",
        "pins": "pins_hash",
        "intent": "intent_hash",
        "commit": "harness_commit",
        "state": "state",
        "plan": "prepared_plan_hash",
    }.get(fault)
    if key:
        value[key] = "1" * (40 if key == "harness_commit" else 64)
    declaration = tmp_path / "declaration.json"
    declaration.write_text(encoded(value))
    args = SimpleNamespace(
        root=ROOT,
        declaration=declaration,
        pins=pins,
        intent=intent,
        wheel=tmp_path / "wheel.whl",
        expected_declaration_sha="0" * 64
        if fault == "declaration"
        else driver.digest(declaration.read_bytes()),
        expected_harness_commit="0" * 40,
    )
    with pytest.raises(ValueError):
        driver.checked_context(args)


@pytest.mark.asyncio
@pytest.mark.parametrize("failure", [*driver.PHASES, "none", "cancelled"])
async def test_exclusive_executor_passes_scope_to_every_producer_and_never_activates(
    tmp_path, monkeypatch, failure
):
    import shutil
    from types import SimpleNamespace

    import research_assistant.single_readiness as readiness

    guard, expected = fixtures()
    root = tmp_path
    (root / "scripts").mkdir()
    shutil.copyfile(
        ROOT / "scripts/provider_error_observer.py", root / "scripts/provider_error_observer.py"
    )
    pp = root / driver.PLAN_PATH
    pp.parent.mkdir(parents=True)
    pp.write_text("{}")
    monkeypatch.setattr(driver, "PREPARED_PLAN_SHA", driver.digest(pp.read_bytes()))
    monkeypatch.setattr(driver, "verify_history", lambda *a: {})
    monkeypatch.setattr(driver, "verify_pinned_files", lambda *a: None)
    monkeypatch.setattr(driver, "_sources", lambda *a: None)
    monkeypatch.setattr(readiness, "require_current_scope", lambda *a: None)
    epoch = root / "experiments/epochs/one"
    scope = SimpleNamespace(identity_hash="a" * 64)
    counter = SimpleNamespace(
        model_tag=guard.plan["model_tag"],
        tools=guard.tools,
        synthesis_tools=guard.synthesis_tools,
        validate_assets=lambda: None,
    )
    plan = dict(
        planned_experiment_root=str(epoch.relative_to(root)),
        planned_qualification_root=str(root / "data/epochs/one"),
        current_files={},
        historical_evidence={},
    )
    intent = dict(
        historical={},
        current_packaging={},
        local_runtime_assets=[
            dict(
                path=str((ROOT / "pyproject.toml").resolve()),
                bytes=(ROOT / "pyproject.toml").stat().st_size,
                sha256=driver.digest((ROOT / "pyproject.toml").read_bytes()),
            )
        ]
        * 2,
    )
    for name in driver.PACKAGING_NAMES:
        (root / name).write_text("packaging")
    context = SimpleNamespace(
        root=root,
        plan=plan,
        plan_raw=b"{}",
        pins={},
        pins_raw=b"{}",
        intent=intent,
        intent_raw=b"{}",
        declaration=dict(
            driver_hash=driver.digest(Path(driver.__file__).read_bytes()), harness_commit="0" * 40
        ),
        declaration_raw=b"{}",
        settings=SimpleNamespace(data_dir=root / "data"),
        scope=scope,
        counter=counter,
        directory=root / "experiments/scoped-readiness-sequences" / driver.PREPARED_PLAN_SHA,
        expected_wires=expected,
        wire_plan=guard.plan,
        historical={},
        definition=None,
    )
    seen = []

    async def http(*a, **k):
        return httpx.Response(200, json={"ok": True})

    monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", http)

    async def produce(name, *a, **kw):
        assert kw["readiness_scope"] is scope and "transport" not in kw
        assert not (root / "data/qualifications/public-single-active.json").exists()
        if name == "counter":
            assert not epoch.exists()
            assert not Path(plan["planned_qualification_root"]).exists()
            epoch.mkdir(parents=True)
        seen.append(name)
        if failure == "cancelled":
            raise __import__("asyncio").CancelledError()
        body = expected[name] if name != "agent" else [encoded(initial_agent(guard))]
        for wire in body:
            await httpx.AsyncHTTPTransport.handle_async_request(None, req(wire))
        models = len(body)
        passed = failure != name
        result = dict(
            status="passed" if passed else "failed",
            evidence_kind="actual_local_model",
            native_gate_passed=passed,
            actual_agent_check_passed=passed,
            usage=dict(
                model_calls=models, input_tokens=10, output_tokens=10, tool_attempts=0, unresolved=0
            ),
        )
        record = epoch / driver.DIRECTORIES[name] / ("2" * 32) / "result.json"
        record.parent.mkdir(parents=True)
        result["record"] = str(record)
        record.write_text(encoded(result))
        return result

    monkeypatch.setattr(
        driver, "smoke_agent_counter", lambda *a, **kw: produce("counter", *a, **kw)
    )
    monkeypatch.setattr(
        driver,
        "run_capability_probes",
        lambda *a, **kw: produce(
            "native_synthesis" if kw.get("synthesis_only") else "native_research", *a, **kw
        ),
    )
    monkeypatch.setattr(driver, "run_agent_check", lambda *a, **kw: produce("agent", *a, **kw))
    checked = []

    def verify(c, n, result, raw, chats):
        assert c.scope is scope and encoded(result).encode() == raw
        driver.check_usage(n, result, chats)
        checked.append(n)

    monkeypatch.setattr(driver, "verify_phase", verify)
    if failure == "cancelled":
        with pytest.raises(__import__("asyncio").CancelledError):
            await driver.execute(context)
        saved = json.loads((context.directory / "result.json").read_bytes())
        assert seen == ["counter"] and saved["phases"][0]["status"] == "interrupted"
    else:
        saved = await driver.execute(context)
        count = 4 if failure == "none" else driver.PHASES.index(failure) + 1
        assert seen == checked == list(driver.PHASES[:count])
        assert all(x["status"] == "not_started" for x in saved["phases"][count:])
        assert saved["state"] == (
            "agent_passed_activation_not_published"
            if failure == "none"
            else f"stopped_{failure}_failed"
        )
    assert saved["activation_writes"] == saved["public_owner_smoke_roots"] == 0
    before = (context.directory / "result.json").read_bytes()
    with pytest.raises(ValueError):
        await driver.execute(context)
    assert (context.directory / "result.json").read_bytes() == before


@pytest.mark.parametrize("candidate", ["findings-on-synthesis-required-gaps-v1"], indirect=True)
@pytest.mark.parametrize("fault", ["none", "bytes", "scope", "producer", "unknown"])
@pytest.mark.asyncio
async def test_phase_verifier_checks_real_scoped_counter_provenance(scoped, fault):
    from types import SimpleNamespace

    from test_scoped_qualifications import counter_phase

    from research_assistant.readiness_epochs import readiness_experiment_root

    s = scoped
    result = await counter_phase(s)
    context = SimpleNamespace(settings=s.c.settings, counter=s.counter, scope=s.scope, root=ROOT)
    raw = Path(result["record"]).read_bytes()
    if fault == "bytes":
        result = result | {"status": "changed"}
    elif fault == "scope":
        context.scope = context.scope.model_copy(update={"attempt_id": "f" * 32})
    elif fault == "producer":
        path = (
            readiness_experiment_root(s.counter.synthesis_binding, s.scope)
            / "phase-intents/counter/intent.json"
        )
        path.write_text("{}")
    elif fault == "unknown":
        result["usage"]["unresolved"] = 1
        raw = encoded(result).encode()
        Path(result["record"]).write_bytes(raw)
    if fault == "none":
        driver.verify_phase(context, "counter", result, raw, 5)
    else:
        with pytest.raises((ValueError, ModelError)):
            driver.verify_phase(context, "counter", result, raw, 5)


@pytest.mark.parametrize(
    "fault", ["none", "hash", "size", "directory", "symlink", "negative", "oversize", "missing"]
)
def test_existing_runtime_assets_are_only_read_and_never_repaired(tmp_path, fault):
    path = tmp_path / "existing-asset"
    path.write_bytes(b"existing public fixture")
    row = dict(path=str(path), bytes=path.stat().st_size, sha256=driver.digest(path.read_bytes()))
    if fault == "hash":
        row["sha256"] = "0" * 64
    elif fault == "size":
        row["bytes"] += 1
    elif fault == "directory":
        row["path"] = str(tmp_path)
    elif fault == "symlink":
        link = tmp_path / "link"
        link.symlink_to(path)
        row["path"] = str(link)
    elif fault == "negative":
        row["bytes"] = -1
    elif fault == "oversize":
        row["bytes"] = 3_000_000_001
    elif fault == "missing":
        row["path"] = str(tmp_path / "absent")
    before = {p: p.read_bytes() for p in tmp_path.iterdir() if p.is_file()}
    if fault == "none":
        driver.verify_runtime_assets(dict(local_runtime_assets=[row, row]))
    else:
        with pytest.raises((ValueError, OSError)):
            driver.verify_runtime_assets(dict(local_runtime_assets=[row, row]))
    assert all(p.read_bytes() == raw for p, raw in before.items())


def test_failed_unknown_consumption_remains_in_retained_totals():
    phases = [
        dict(
            status="failed",
            usage=dict(
                model_calls=1, input_tokens=123, output_tokens=128, tool_attempts=0, unresolved=1
            ),
        ),
        dict(status="not_started"),
    ]
    assert driver.retained_usage(phases) == dict(
        model_calls=1, input_tokens=123, output_tokens=128, tool_attempts=0, unresolved=1
    )
    with pytest.raises(ValueError):
        driver.check_total(phases)
