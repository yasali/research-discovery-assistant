"""Synthetic four-phase harness checks; no actual-model qualification."""

import importlib.util
import json
import sys
from pathlib import Path

import httpx
import pytest

from research_assistant.agent_capabilities import load_capability_plan
from research_assistant.agent_capability_experiment import load_experiment
from research_assistant.agent_state import user_content
from research_assistant.agent_tokens import agent_tool_definitions, counter_probe_wires
from research_assistant.contracts import ResearchRequest
from research_assistant.finish_policies import SYNTHESIS_GAPS_GUIDANCE, synthesis_tool_definitions
from research_assistant.investigate import FINAL, SYSTEM

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location(
    "required_gaps_trial_driver", ROOT / "scripts/required_gaps_trial.py"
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
        "agent_passed_pending_acceptance_decision"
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
    runpy.run_path(str(ROOT / "scripts/required_gaps_trial.py"), run_name="passive_synthesis_trial")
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
    "fault",
    ["declaration", "driver", "pins", "plan", "state", "wheel", "outside_pin", "changed_pin"],
)
def test_preflight_rejects_changed_inputs_before_assets_or_provider_work(
    tmp_path, monkeypatch, fault
):
    from types import SimpleNamespace

    monkeypatch.chdir(ROOT)

    def denied(*a, **k):
        pytest.fail("rejected preflight reached model assets")

    monkeypatch.setattr(driver, "AgentCounter", denied)
    pins = {}
    if fault == "outside_pin":
        pins = {str(tmp_path / "outside"): "0" * 64}
    elif fault == "changed_pin":
        pins = {"configs/agent-profile.json": "0" * 64}
    pin_path = tmp_path / "pins.json"
    pin_path.write_text(encoded(pins))
    wheel = tmp_path / "test.whl"
    wheel.write_bytes(b"synthetic wrong wheel")
    value = dict(
        schema_version="required-gaps-execution-v1",
        state="frozen_not_started",
        prepared_plan_hash=driver.PREPARED_PLAN_SHA,
        driver_hash=driver.digest(Path(driver.__file__).read_bytes()),
        pins_hash=driver.digest(pin_path.read_bytes()),
        wheel_hash=json.loads(
            (ROOT / "docs/evidence/investigate/required-gaps-trial-plan.json").read_bytes()
        )["wheel_hash"],
        harness_commit="0" * 40,
    )
    if fault in {"driver", "pins", "plan"}:
        key = {"driver": "driver_hash", "pins": "pins_hash", "plan": "prepared_plan_hash"}[fault]
        value[key] = "0" * 64
    if fault == "state":
        value["state"] = "approved"
    declaration = tmp_path / "declaration.json"
    declaration.write_text(encoded(value))
    args = SimpleNamespace(
        root=ROOT,
        declaration=declaration,
        pins=pin_path,
        wheel=wheel,
        expected_declaration_sha="0" * 64
        if fault == "declaration"
        else driver.digest(declaration.read_bytes()),
    )
    with pytest.raises(ValueError):
        driver.checked_context(args)


@pytest.mark.asyncio
async def test_fixture_gate_cannot_advance_to_supplemental_synthesis():
    seen = []

    async def counter():
        seen.append("counter")
        return dict(status="passed")

    async def research():
        seen.append("research")
        return dict(status="passed", native_gate_passed=True, evidence_kind="fixture")

    async def denied():
        pytest.fail("fixture-only gate advanced")

    assert (
        await driver.run_phases(counter, research, denied, denied)
        == "stopped_native_research_failed"
    )
    assert seen == ["counter", "research"]


@pytest.mark.parametrize("phase", ["counter", "native_research", "native_synthesis", "agent"])
@pytest.mark.parametrize("fault", ["none", "count", "receipt"])
def test_success_requires_saved_result_and_observed_dispatch_counts(phase, fault):
    returned = dict(status="passed", usage=dict(model_calls=driver.CALL_LIMITS[phase]))
    saved = json.loads(encoded(returned))
    count = driver.CALL_LIMITS[phase]
    if fault == "count":
        count += 1
    if fault == "receipt":
        saved["usage"]["model_calls"] -= 1
    assert driver.result_agrees(phase, returned, saved, count) is (fault == "none")


@pytest.mark.parametrize(
    "fault",
    ["old_policy", "old_limits", "old_gaps", "binding_hash", "description", "missing_guidance"],
)
def test_gaps_guard_rejects_old_policy_or_unbound_description(fault):
    guard, expected = fixtures()
    plan = json.loads(encoded(guard.plan))
    tools = json.loads(encoded(guard.synthesis_tools))
    if fault in {"old_policy", "old_limits", "old_gaps"}:
        filename = (
            "synthesis-view-trial-plan.json"
            if fault == "old_policy"
            else "explicit-gaps-trial-plan.json"
            if fault == "old_gaps"
            else "synthesis-limits-trial-plan.json"
        )
        old = json.loads((ROOT / "docs/evidence/investigate" / filename).read_text())
        plan["synthesis_finish_binding"] = old["synthesis_finish_binding"]
        plan["synthesis_finish_binding_hash"] = old["synthesis_finish_binding_hash"]
        tools = synthesis_tool_definitions(old["synthesis_finish_binding"]["policy"])
    elif fault == "binding_hash":
        plan["synthesis_finish_binding_hash"] = "0" * 64
    elif fault == "description":
        tools[0]["function"]["description"] += " changed"
    else:
        tools[0]["function"]["description"] = tools[0]["function"]["description"].removesuffix(
            SYNTHESIS_GAPS_GUIDANCE
        )
    with pytest.raises(ValueError):
        driver.RequestGuard(plan, guard.tools, tools, expected)


def test_required_field_is_only_additional_native_delta():
    guard, expected = fixtures()
    prior = counter_probe_wires(
        guard.plan["model_tag"], finish_policy="findings-on-synthesis-gaps-v1"
    )
    assert list(prior.values())[:4] == expected["counter"][:4]
    assert list(prior.values())[-1] != expected["counter"][-1]
    before = synthesis_tool_definitions("findings-on-synthesis-gaps-v1")
    after = json.loads(encoded(guard.synthesis_tools))
    parameters = after[0]["function"]["parameters"]
    assert parameters["required"] == ["completeness", "gaps"]
    assert "default" not in parameters["properties"]["gaps"]
    assert "minItems" not in parameters["properties"]["gaps"]
    parameters["required"].remove("gaps")
    parameters["properties"]["gaps"]["default"] = []
    assert after == before
    assert all(SYNTHESIS_GAPS_GUIDANCE not in w for w in expected["native_research"])
    assert all(SYNTHESIS_GAPS_GUIDANCE in w for w in expected["native_synthesis"])


@pytest.mark.parametrize("checkpoint", ["T066", "T071"])
@pytest.mark.parametrize(
    "fault",
    [
        "none",
        "manifest",
        "path",
        "hash",
        "count",
        "float_count",
        "live_count",
        "package_name",
        "package_path",
        "package_hash",
        "active_hash",
        "snapshot_content",
        "retained_content",
        "outside_pin",
        "extra_manifest",
        "missing_manifest",
    ],
)
def test_two_historical_manifests_preserve_exact_archives_and_active_package(
    tmp_path, monkeypatch, checkpoint, fault
):
    scopes = json.loads(encoded(driver.HISTORICAL_SCOPES))
    plan = dict(files={}, historical_manifests={})
    for key, scope in scopes.items():
        pins = {}
        packaging = {}
        for name in driver.PACKAGING_NAMES:
            current = ("current-" + name).encode()
            (tmp_path / name).write_bytes(current)
            plan["files"][name] = driver.digest(current)
            old = (key + "-old-" + name).encode()
            frozen = Path(scope["packaging_root"]) / name
            (tmp_path / frozen).parent.mkdir(parents=True, exist_ok=True)
            (tmp_path / frozen).write_bytes(old)
            pins[name] = driver.digest(old)
            plan["files"][frozen.as_posix()] = driver.digest(old)
            packaging[name] = dict(path=frozen.as_posix(), sha256=driver.digest(old))
        retained = tmp_path / (key + "-retained.json")
        retained.write_bytes(b"old outcome")
        pins[retained.name] = driver.digest(retained.read_bytes())
        if fault == "outside_pin" and key == checkpoint:
            pins["../outside.json"] = "0" * 64
        manifest = tmp_path / scope["path"]
        manifest.parent.mkdir(parents=True, exist_ok=True)
        manifest.write_text(encoded(pins))
        scope["sha256"] = driver.digest(manifest.read_bytes())
        scope["pins"] = len(pins)
        plan["files"][scope["path"]] = scope["sha256"]
        plan["historical_manifests"][key] = dict(
            path=scope["path"],
            sha256=scope["sha256"],
            pins=len(pins),
            live_pins=len(pins) - 4,
            packaging=packaging,
        )
    monkeypatch.setattr(driver, "HISTORICAL_SCOPES", scopes)
    ref = plan["historical_manifests"][checkpoint]
    before = {key: (tmp_path / scope["path"]).read_bytes() for key, scope in scopes.items()}
    if fault == "manifest":
        (tmp_path / ref["path"]).write_bytes(before[checkpoint] + b" ")
    elif fault == "path":
        ref["path"] = "../outside.json"
    elif fault == "hash":
        ref["sha256"] = "0" * 64
    elif fault == "count":
        ref["pins"] += 1
    elif fault == "float_count":
        ref["pins"] = float(ref["pins"])
    elif fault == "live_count":
        ref["live_pins"] += 1
    elif fault == "package_name":
        ref["packaging"]["unknown"] = ref["packaging"]["README.md"]
    elif fault == "package_path":
        ref["packaging"]["README.md"]["path"] = "../outside.json"
    elif fault == "package_hash":
        ref["packaging"]["README.md"]["sha256"] = "0" * 64
    elif fault == "active_hash":
        plan["files"]["README.md"] = "0" * 64
    elif fault == "snapshot_content":
        (tmp_path / ref["packaging"]["README.md"]["path"]).write_bytes(b"changed")
    elif fault == "retained_content":
        (tmp_path / (checkpoint + "-retained.json")).write_bytes(b"changed")
    elif fault == "extra_manifest":
        plan["historical_manifests"]["unknown"] = ref
    elif fault == "missing_manifest":
        plan["historical_manifests"].pop(checkpoint)
    if fault == "none":
        result = driver.verify_historical_packaging(tmp_path, plan)
        for key in scopes:
            assert result[key] == dict(
                manifest_hash=scopes[key]["sha256"],
                historical_pins=5,
                live_artifacts=1,
                frozen_packaging=4,
            )
            assert (tmp_path / scopes[key]["path"]).read_bytes() == before[key]
        target = tmp_path / "trial"
        driver.archive_historical_packaging(tmp_path, target, plan)
        for key, reference in plan["historical_manifests"].items():
            assert (target / "historical" / key / "prior-pins.json").read_bytes() == before[key]
            assert (
                json.loads((target / "historical" / key / "reference.json").read_bytes())
                == reference
            )
            for name, snapshot in reference["packaging"].items():
                assert (
                    driver.digest((target / "historical" / key / "packaging" / name).read_bytes())
                    == snapshot["sha256"]
                )
        for name in driver.PACKAGING_NAMES:
            assert (
                driver.digest((target / "active-packaging" / name).read_bytes())
                == plan["files"][name]
            )
        (tmp_path / "README.md").write_bytes(b"changed after verification")
        with pytest.raises(ValueError, match="trial_archive_identity_changed"):
            driver.archive_historical_packaging(tmp_path, tmp_path / "changed-trial", plan)
    else:
        with pytest.raises(ValueError):
            driver.verify_historical_packaging(tmp_path, plan)


@pytest.mark.parametrize("fault", ["none", "experiment", "qualification", "outside"])
def test_unstarted_namespaces_are_passive_and_exclusive(tmp_path, fault):
    plan = dict(
        candidate_experiment_root="experiments/new", candidate_qualification_directory="data/new"
    )
    if fault == "experiment":
        (tmp_path / plan["candidate_experiment_root"]).mkdir(parents=True)
    elif fault == "qualification":
        (tmp_path / plan["candidate_qualification_directory"]).mkdir(parents=True)
    elif fault == "outside":
        plan["candidate_experiment_root"] = "../outside"
    before = set(tmp_path.rglob("*"))
    if fault == "none":
        driver.unstarted_namespaces(tmp_path, plan)
    else:
        with pytest.raises(ValueError):
            driver.unstarted_namespaces(tmp_path, plan)
    assert set(tmp_path.rglob("*")) == before


def test_later_pin_declaration_cannot_mask_a_conflicting_preservation_hash(tmp_path):
    (tmp_path / "file.json").write_bytes(b"unchanged")
    valid = {"file.json": driver.digest(b"unchanged")}
    driver.verify_pinned_files(tmp_path, valid, valid)
    with pytest.raises(ValueError, match="trial_pinned_file_changed"):
        driver.verify_pinned_files(tmp_path, {"file.json": "0" * 64}, valid)
