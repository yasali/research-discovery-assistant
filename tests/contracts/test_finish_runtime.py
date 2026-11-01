"""Real installed SDK over synthetic HTTP; never actual-model or semantic acceptance."""

import json

import pytest
from integration.test_investigate import call, finish
from integration.test_investigate import setup as setup
from test_agent_tokens import agent_files as agent_files
from test_tokenizer import counter_files as counter_files

from research_assistant.adapters.model import ModelError
from research_assistant.agent_readiness import qualification_directory
from research_assistant.agent_tokens import (
    AgentCounter,
    agent_tool_definitions,
    counter_probe_wires,
)
from research_assistant.contracts import RootLimits, text_sha256
from research_assistant.tracing import verify_bundle


def encoded(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def selected(files):
    data, base, profile = files
    value = json.loads(profile.read_bytes()) | {
        "tool_schema_sha256": text_sha256(
            encoded(agent_tool_definitions(finish_view="findings-v1"))
        )
    }
    candidate = profile.with_name("candidate-profile.json")
    candidate.write_text(encoded(value))
    return AgentCounter(data, base, candidate, finish_view="findings-v1")


@pytest.mark.parametrize("fault", ["fixed_guard", "message_guard", "tool_guard", "duplicate"])
def test_candidate_profile_rejects_numeric_coercion_or_duplicate_keys(agent_files, fault):
    selected(agent_files)
    data, base, original = agent_files
    path = original.with_name("candidate-profile.json")
    value = json.loads(path.read_bytes())
    if fault == "duplicate":
        raw = encoded(value).replace('"fixed_guard":256', '"fixed_guard":256,"fixed_guard":256')
    else:
        value[fault] = float(value[fault])
        raw = encoded(value)
    path.write_text(raw)
    with pytest.raises(ModelError, match="agent_counter_unavailable_or_changed"):
        AgentCounter(data, base, path, finish_view="findings-v1")


@pytest.mark.asyncio
@pytest.mark.parametrize("model_calls", [1, 10])
async def test_installed_sdk_binds_same_view_through_count_wire_trace_and_bundle(
    setup, agent_files, model_calls
):
    runner, _, replies, captured, configure, _, _ = setup
    runner.counter = selected(agent_files)
    runner._synthesis_style = "synthesis-2048-v1"
    configure(RootLimits(max_model_calls=model_calls))
    replies.append([finish()])
    report = await runner.execute("task:tools", "owner:tools")
    assert report.error_code is None and len(captured) == 1
    assert captured[0]["tools"] == (
        runner.counter.tools[-1:] if model_calls == 1 else runner.counter.tools
    )
    assert captured[0]["options"]["num_predict"] == (2048 if model_calls == 1 else 512)
    bundle = runner.export_bundle("task:tools", "owner:tools")
    assert verify_bundle(bundle) == report
    objects = {obj.digest: obj.text for obj in bundle.objects}
    provenance = json.loads(objects[bundle.task.manifest_hash])
    saved = json.loads(objects[provenance["agent_trace_hash"]])["calls"][0]
    assert saved["sdk_matches"] and saved[
        "finish_binding"
    ] == runner.counter.finish_binding.model_dump(mode="json")
    assert json.loads(saved["wire_json"])["tools"] == captured[0]["tools"]
    assert bundle.reservations[0].output_reserved == captured[0]["options"]["num_predict"]


@pytest.mark.asyncio
@pytest.mark.parametrize("fault", ["none", "oversized", "unknown", "overrun", "cancelled"])
async def test_research_then_final_keeps_root_usage_and_candidate_invalidation_scope(
    setup, agent_files, monkeypatch, fault
):
    import research_assistant.investigate as module
    from research_assistant.storage import StorageError

    runner, service, replies, captured, configure, mutate, _ = setup
    runner.counter = selected(agent_files)
    runner._synthesis_style = "synthesis-2048-v1"
    configure(RootLimits(max_model_calls=2))
    paper = service.store.get_manifest(service.context.corpus_id).papers[0].paper_id
    final = finish()
    if fault == "oversized":
        final["function"]["arguments"]["gaps"] = ["x" * 241]
    replies.extend([[call("get_paper", {"paper_id": paper})], [final]])
    invalidations = []
    monkeypatch.setattr(module, "_blocked_counter", lambda *args: invalidations.append(args))

    def alter(raw):
        if len(captured) == 2:
            if fault == "unknown":
                raw.pop("eval_count")
            elif fault == "overrun":
                raw["eval_count"] = 2049
            elif fault == "cancelled":
                service.store.transition_task("task:tools", "owner:tools", "cancelled")

    mutate[0] = alter
    if fault in {"cancelled", "overrun"}:
        with pytest.raises(StorageError, match="task_inactive"):
            await runner.execute("task:tools", "owner:tools")
    else:
        report = await runner.execute("task:tools", "owner:tools")
        assert (report.error_code is None) == (fault == "none")
        assert verify_bundle(runner.export_bundle("task:tools", "owner:tools")) == report
    assert len(captured) == 2
    assert [body["options"]["num_predict"] for body in captured] == [512, 2048]
    assert captured[0]["tools"] == runner.counter.tools
    assert captured[1]["tools"] == runner.counter.tools[-1:]
    if fault in {"unknown", "overrun"}:
        assert len(invalidations) == 1
        assert invalidations[0][2] == qualification_directory(runner.settings, runner.counter)
    usage = service.ledger.usage("task:tools", "owner:tools")
    assert usage.model_calls == 2 and usage.tool_attempts == 1
    if fault == "unknown":
        assert usage.unresolved == 1 and usage.output_tokens == 2068
    elif fault == "overrun":
        assert usage.output_tokens == 2069
        assert service.store.get_task("task:tools", "owner:tools").status == "failed"


@pytest.mark.asyncio
@pytest.mark.parametrize("fault", ["schema", "description"])
async def test_framework_schema_mutation_rejects_before_any_dispatch(
    setup, agent_files, monkeypatch, fault
):
    import research_assistant.investigate as module

    runner, service, _, captured, configure, _, _ = setup
    runner.counter = selected(agent_files)
    configure(RootLimits(max_model_calls=1))
    original = module.finish_schema

    def changed(view):
        schema = original(view)
        if fault == "schema":
            schema["properties"]["gaps"]["maxItems"] = 4
        else:
            schema["description"] += " changed"
        return schema

    monkeypatch.setattr(module, "finish_schema", changed)
    report = await runner.execute("task:tools", "owner:tools")
    assert report.error_code == "framework_request_rejected" and not captured
    assert service.ledger.usage("task:tools", "owner:tools").model_calls == 0


@pytest.mark.parametrize("fault", ["none", "tools", "schema", "options", "messages"])
def test_only_exact_declared_schema_restores_for_copy_policy_inspection(agent_files, fault):
    from research_assistant.agent_capabilities import SYSTEM
    from research_assistant.agent_capability_experiment import (
        ID_COPY_INSTRUCTION,
        assert_wire_delta,
    )

    counter = selected(agent_files)
    old = json.loads(counter_probe_wires(counter.model_tag)["simple_tools"])
    old["messages"][0]["content"] = SYSTEM
    new = json.loads(
        counter_probe_wires(counter.model_tag, finish_view="findings-v1")["simple_tools"]
    )
    new["messages"][0]["content"] = SYSTEM + "\n\n" + ID_COPY_INSTRUCTION
    if fault == "tools":
        new["tools"][0]["function"]["description"] += "altered"
    elif fault == "schema":
        new["tools"][-1]["function"]["parameters"]["additionalProperties"] = True
    elif fault == "options":
        new["options"]["seed"] = 1
    elif fault == "messages":
        new["messages"][1]["content"] = "altered"
    if fault == "none":
        restored = counter.finish_binding.restore_wire_for_comparison(encoded(new))
        assert_wire_delta(encoded(old), restored, ID_COPY_INSTRUCTION)
        assert new["tools"] == counter.tools  # Inspection never rewrites counted/dispatched input.
    else:
        with pytest.raises(ValueError):
            restored = counter.finish_binding.restore_wire_for_comparison(encoded(new))
            assert_wire_delta(encoded(old), restored, ID_COPY_INSTRUCTION)
