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


@pytest.mark.parametrize(
    "change", ["none", "user", "tools", "model", "options", "format", "seeded_result"]
)
def test_only_system_append_can_change_in_complete_wire(change):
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
    old = json.dumps(body)
    body["messages"][0]["content"] += "\n\n" + ID_COPY_INSTRUCTION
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
        assert_wire_delta(old, json.dumps(body), ID_COPY_INSTRUCTION)
    else:
        with pytest.raises(ValueError):
            assert_wire_delta(old, json.dumps(body), ID_COPY_INSTRUCTION)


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
async def test_full_experiment_keeps_baseline_and_seeded_requests_exact(
    agent_files, tmp_path, monkeypatch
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
    # A mismatched baseline is rejected before creating another run or sending a request.
    policy["baseline_result_hash"] = "0" * 64
    path.write_text(json.dumps(policy))
    from research_assistant.adapters.model import ModelError

    with pytest.raises(ModelError, match="invalid_capability_experiment"):
        await run_capability_probes(
            settings, base, profile, plan_path, experiment=path, transport=transport
        )
    assert len(calls) == 20
