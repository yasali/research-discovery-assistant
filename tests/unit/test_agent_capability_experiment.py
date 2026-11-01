"""Exact one-variable comparison over public synthetic snapshots; never model evidence."""

import hashlib
import json
from pathlib import Path

import httpx
import pytest
from test_agent_capabilities import finish
from test_agent_readiness import response_for
from test_agent_tokens import agent_files as agent_files
from test_tokenizer import counter_files as counter_files

from research_assistant.agent_capabilities import (
    SYSTEM,
    _prepare,
    load_capability_plan,
    run_capability_probes,
)
from research_assistant.agent_capability_experiment import (
    ID_COPY_INSTRUCTION,
    QUERY_COPY_INSTRUCTION,
    assert_wire_delta,
    load_experiment,
    reuse_fixture,
)
from research_assistant.agent_readiness import smoke_agent_counter
from research_assistant.agent_tokens import AgentCounter
from research_assistant.config import Settings
from research_assistant.contracts import canonical_json, text_sha256
from research_assistant.corpus import source_reader

ROOT = Path(__file__).resolve().parents[2]


def test_approved_policy_loads_without_writing_and_rejects_other_changes(tmp_path):
    plan = load_capability_plan(ROOT / "configs/agent-capability-probes.json")
    path = ROOT / "configs/agent-id-copy-experiment.json"
    original = path.read_bytes()
    experiment = load_experiment(path, plan)
    assert experiment.instruction == ID_COPY_INSTRUCTION
    assert path.read_bytes() == original
    changed = json.loads(original)
    changed["instruction"] = "A different prompt"
    invalid = tmp_path / "invalid.json"
    invalid.write_text(json.dumps(changed))
    with pytest.raises(ValueError):
        load_experiment(invalid, plan)


@pytest.mark.parametrize("instruction", [ID_COPY_INSTRUCTION, QUERY_COPY_INSTRUCTION])
@pytest.mark.parametrize(
    "change", ["none", "user", "tools", "model", "options", "format", "seeded_result"]
)
def test_only_system_append_can_change_in_complete_wire(change, instruction):
    body = {
        "model": "fixture",
        "messages": [
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": "Exact question"},
            {"role": "tool", "content": "Frozen seed"},
        ],
        "tools": [{"name": "get_paper"}],
        "options": {"seed": 0},
    }
    if instruction == QUERY_COPY_INSTRUCTION:
        body["messages"][0]["content"] += "\n\n" + ID_COPY_INSTRUCTION
    old = json.dumps(body)
    body["messages"][0]["content"] += "\n\n" + instruction
    if change == "user":
        body["messages"][1]["content"] = "Changed question"
    elif change == "tools":
        body["tools"] = []
    elif change == "model":
        body["model"] = "other"
    elif change == "options":
        body["options"]["seed"] = 1
    elif change == "format":
        body["format"] = "json"
    elif change == "seeded_result":
        body["messages"][2]["content"] = "Changed seed"
    if change == "none":
        assert_wire_delta(old, json.dumps(body), instruction)
    else:
        with pytest.raises(ValueError):
            assert_wire_delta(old, json.dumps(body), instruction)


def test_reuse_keeps_all_snapshot_identities_and_original_files(tmp_path):
    plan = load_capability_plan(ROOT / "configs/agent-capability-probes.json")
    probe = plan.probes[-1]
    original, task = _prepare(tmp_path / "baseline", "a" * 32, probe, "1" * 64, 120.0)
    before = {
        p.relative_to(original.data_dir): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in original.data_dir.rglob("*")
        if p.is_file()
    }
    copied, new_task = reuse_fixture(
        tmp_path / "experiment", "b" * 32, probe, "1" * 64, 120.0, original.data_dir, task.task_id
    )
    assert task.task_id != new_task.task_id and task.request == new_task.request
    assert task.limits == new_task.limits
    manifest = original.store.get_manifest(task.request.corpus_id)
    assert canonical_json(copied.store.get_manifest(new_task.request.corpus_id)) == canonical_json(
        manifest
    )
    old_passages = original.store.list_passages(
        manifest.corpus_id, source_reader(original.data_dir, manifest)
    )
    new_passages = copied.store.list_passages(
        manifest.corpus_id, source_reader(copied.data_dir, manifest)
    )
    assert old_passages == new_passages
    assert before == {
        p.relative_to(original.data_dir): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in original.data_dir.rglob("*")
        if p.is_file()
    }


@pytest.mark.asyncio
@pytest.mark.parametrize("finish_candidate", [False, True])
async def test_full_experiment_keeps_baseline_and_seeded_requests_exact(
    agent_files, tmp_path, monkeypatch, finish_candidate
):
    data, base, profile = agent_files
    monkeypatch.chdir(tmp_path)
    plan_path = ROOT / "configs/agent-capability-probes.json"
    plan = load_capability_plan(plan_path)
    counter = AgentCounter(data, base, profile)
    settings = Settings(
        data_dir=data, model_tag=counter.model_tag, expected_model_digest=counter.expected_digest
    )
    await smoke_agent_counter(
        settings,
        base,
        profile,
        qualify=True,
        transport=httpx.MockTransport(
            lambda req: httpx.Response(200, json=response_for(req.url.path))
        ),
    )
    calls = []

    def respond(request):
        body = response_for(request.url.path)
        if request.url.path == "/api/chat":
            probe = plan.probes[len(calls) % 10]
            calls.append(request)
            decisions = (
                [finish()]
                if probe.expected[0].name == "ModelComparison"
                else [{"function": expected.model_dump()} for expected in probe.expected]
            )
            body["message"] = {"role": "assistant", "content": "", "tool_calls": decisions}
        return httpx.Response(200, json=body)

    transport = httpx.MockTransport(respond)
    baseline = await run_capability_probes(settings, base, profile, plan_path, transport=transport)
    baseline_path = Path(baseline["record"])
    # The historical original result predates the optional system_hash result field.
    legacy_baseline = baseline.copy()
    legacy_baseline.pop("system_hash")
    baseline_path.write_text(json.dumps(legacy_baseline))
    before = {
        p.relative_to(baseline_path.parent): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in baseline_path.parent.rglob("*")
        if p.is_file()
    }
    policy = {
        "schema_version": "native-id-copy-experiment-v1",
        "baseline_run_id": baseline_path.parent.name,
        "baseline_result_hash": text_sha256(baseline_path.read_text()),
        "baseline_plan_hash": baseline["plan_hash"],
        "baseline_system_hash": text_sha256(SYSTEM),
        "instruction": ID_COPY_INSTRUCTION,
    }
    path = tmp_path / "experiment.json"
    path.write_text(json.dumps(policy))
    result = await run_capability_probes(
        settings, base, profile, plan_path, experiment=path, qualify=True, transport=transport
    )
    assert result["checks_passed"] and not result["native_gate_passed"] and len(calls) == 20
    assert result["experiment_hash"] == text_sha256(canonical_json(load_experiment(path, plan)))
    assert result["usage"]["tool_attempts"] == 9 and result["usage"]["model_calls"] == 10
    for old, new in zip(baseline["probes"], result["probes"], strict=True):
        assert new["wire_delta_verified"]
        assert_wire_delta(old["wire_json"], new["wire_json"], ID_COPY_INSTRUCTION)
        assert [x["result"] for x in old["tool_trace"] if x["seed"]] == [
            x["result"] for x in new["tool_trace"] if x["seed"]
        ]
    assert before == {
        p.relative_to(baseline_path.parent): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in baseline_path.parent.rglob("*")
        if p.is_file()
    }
    parent_path = Path(result["record"])
    parent_before = {
        p.relative_to(parent_path.parent): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in parent_path.parent.rglob("*")
        if p.is_file()
    }
    query_policy = {
        "schema_version": "native-query-copy-experiment-v1",
        "baseline_run_id": parent_path.parent.name,
        "baseline_result_hash": text_sha256(parent_path.read_text()),
        "baseline_plan_hash": result["plan_hash"],
        "baseline_system_hash": result["system_hash"],
        "parent_experiment_hash": result["experiment_hash"],
        "instruction": QUERY_COPY_INSTRUCTION,
    }
    query_path = tmp_path / "query.json"
    query_path.write_text(json.dumps(query_policy))
    candidate_args = {}
    selected_counter = counter
    baseline_active = (data / "qualifications/agent-counter-active.json").read_bytes()
    baseline_native = (data / "qualifications/agent-capability-active.json").read_bytes()
    if finish_candidate:
        from research_assistant.agent_tokens import agent_tool_definitions

        value = json.loads(profile.read_bytes())
        value["tool_schema_sha256"] = text_sha256(
            json.dumps(
                agent_tool_definitions(finish_view="findings-v1"),
                sort_keys=True,
                ensure_ascii=False,
                separators=(",", ":"),
            )
        )
        profile = profile.with_name("candidate-profile.json")
        profile.write_text(json.dumps(value))
        selected_counter = AgentCounter(data, base, profile, finish_view="findings-v1")
        candidate_args = {"finish_view": "findings-v1"}
        await smoke_agent_counter(
            settings,
            base,
            profile,
            qualify=True,
            **candidate_args,
            transport=httpx.MockTransport(
                lambda req: httpx.Response(200, json=response_for(req.url.path))
            ),
        )
    query = await run_capability_probes(
        settings,
        base,
        profile,
        plan_path,
        experiment=query_path,
        qualify=True,
        transport=transport,
        **candidate_args,
    )
    assert query["checks_passed"] and not query["native_gate_passed"] and len(calls) == 30
    assert Path(query["record"]).parent.parent.name == "agent-capability-query-copy"
    assert query["system_hash"] == text_sha256(
        SYSTEM + "\n\n" + ID_COPY_INSTRUCTION + "\n\n" + QUERY_COPY_INSTRUCTION
    )
    assert query["usage"]["model_calls"] == 10 and query["usage"]["tool_attempts"] == 9
    for old, new in zip(result["probes"], query["probes"], strict=True):
        assert new["wire_delta_verified"]
        compared = (
            selected_counter.finish_binding.restore_wire_for_comparison(new["wire_json"])
            if finish_candidate
            else new["wire_json"]
        )
        assert_wire_delta(old["wire_json"], compared, QUERY_COPY_INSTRUCTION)
        assert [x["result"] for x in old["tool_trace"] if x["seed"]] == [
            x["result"] for x in new["tool_trace"] if x["seed"]
        ]
    assert parent_before == {
        p.relative_to(parent_path.parent): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in parent_path.parent.rglob("*")
        if p.is_file()
    }
    assert before == {
        p.relative_to(baseline_path.parent): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in baseline_path.parent.rglob("*")
        if p.is_file()
    }
    from research_assistant.adapters.model import ModelError
    from research_assistant.agent_capabilities import load_capability_qualification

    if finish_candidate:
        assert query["finish_binding"] == selected_counter.finish_binding.model_dump(mode="json")
        assert (data / "qualifications/agent-counter-active.json").read_bytes() == baseline_active
        assert (
            data / "qualifications/agent-capability-active.json"
        ).read_bytes() == baseline_native
        with pytest.raises(ModelError, match="agent_native_capability_not_qualified"):
            load_capability_qualification(
                settings, selected_counter, plan_path, experiment=query_path
            )

    # Fixture transports cannot qualify either policy scope.
    for selected in (None, path, query_path):
        with pytest.raises(ModelError, match="agent_native_capability_not_qualified"):
            load_capability_qualification(settings, counter, plan_path, experiment=selected)
    # Parent policy and request lineage must match, before another run is provisioned.
    query_policy["parent_experiment_hash"] = "0" * 64
    query_path.write_text(json.dumps(query_policy))
    with pytest.raises(ModelError, match="invalid_capability_experiment"):
        await run_capability_probes(
            settings,
            base,
            profile,
            plan_path,
            experiment=query_path,
            transport=transport,
            **candidate_args,
        )
    assert len(calls) == 30
    # Even a rehashed parent cannot hide a changed request in the preserved lineage.
    parent_raw = parent_path.read_bytes()
    changed_parent = json.loads(parent_raw)
    changed_wire = json.loads(changed_parent["probes"][0]["wire_json"])
    changed_wire["messages"][1]["content"] = "Changed user prompt"
    changed_parent["probes"][0]["wire_json"] = json.dumps(changed_wire)
    parent_path.write_text(json.dumps(changed_parent))
    query_policy["parent_experiment_hash"] = result["experiment_hash"]
    query_policy["baseline_result_hash"] = text_sha256(parent_path.read_text())
    query_path.write_text(json.dumps(query_policy))
    try:
        with pytest.raises(ModelError, match="invalid_capability_experiment"):
            await run_capability_probes(
                settings,
                base,
                profile,
                plan_path,
                experiment=query_path,
                transport=transport,
                **candidate_args,
            )
        assert len(calls) == 30
    finally:
        parent_path.write_bytes(parent_raw)

    # A mismatched baseline is rejected before creating another run or sending a request.
    policy["baseline_result_hash"] = "0" * 64
    path.write_text(json.dumps(policy))
    from research_assistant.adapters.model import ModelError

    with pytest.raises(ModelError, match="invalid_capability_experiment"):
        await run_capability_probes(
            settings,
            base,
            profile,
            plan_path,
            experiment=path,
            transport=transport,
            **candidate_args,
        )
    assert len(calls) == 30


def test_query_policy_rejects_missing_id_rule_or_unapproved_query_instruction(tmp_path):
    plan = load_capability_plan(ROOT / "configs/agent-capability-probes.json")
    original = json.loads((ROOT / "configs/agent-query-copy-experiment.json").read_text())
    selected = load_experiment(ROOT / "configs/agent-query-copy-experiment.json", plan)
    assert selected.system == (
        SYSTEM + "\n\n" + ID_COPY_INSTRUCTION + "\n\n" + QUERY_COPY_INSTRUCTION
    )
    for key, value in (("instruction", "different"), ("baseline_system_hash", text_sha256(SYSTEM))):
        changed = original | {key: value}
        path = tmp_path / "invalid.json"
        path.write_text(json.dumps(changed))
        with pytest.raises(ValueError):
            load_experiment(path, plan)
