"""Isolated description controls, fixture counting and SDK execution; no actual-model claims."""

import copy
import hashlib
import json
from pathlib import Path

import httpx
import pytest
from integration.test_investigate import finish
from integration.test_investigate import setup as setup
from test_agent_readiness import response_for
from test_agent_tokens import agent_files as agent_files
from test_tokenizer import counter_files as counter_files

from research_assistant.adapters.model import ModelError
from research_assistant.agent_state import InvestigationCheckpoint
from research_assistant.agent_tokens import (
    AgentCounter,
    agent_tool_definitions,
    counter_probe_wires,
)
from research_assistant.config import Settings
from research_assistant.contracts import RootLimits, text_sha256
from research_assistant.langchain_tools import build_langchain_tools, research_tool_definitions
from research_assistant.tracing import record_schema_hash, verify_bundle


def encoded(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def digest(value):
    return text_sha256(encoded(value))


@pytest.fixture
def variant_files(agent_files, tmp_path):
    data, base, profile_path = agent_files
    baseline_profile = json.loads(profile_path.read_text())
    registry = agent_tool_definitions()
    variant = copy.deepcopy(registry)
    old = registry[2]["function"]["description"]
    new = old + " Call read_passage with a returned passage ID when you need to inspect it again."
    variant[2]["function"]["description"] = new
    profile = baseline_profile | {"tool_schema_sha256": digest(variant)}
    plan = {
        "schema_version": "investigate-comparison-plan-v1",
        "purpose": "public_development_plan_only",
        "execution_state": "blocked_not_executable",
        "frozen_context": {
            "baseline_registry_hash": digest(registry),
            "baseline_profile_hash": digest(baseline_profile),
        },
        "one_variable": {
            "kind": "tool_description",
            "tool": "search_passages",
            "json_pointer": "/2/function/description",
            "baseline": old,
            "variant": new,
            "variant_registry_hash": digest(variant),
            "expected_derived_variant_profile": profile,
            "expected_derived_variant_profile_hash": digest(profile),
        },
    }
    plan_path = tmp_path / "description-plan.json"
    plan_path.write_text(encoded(plan))
    derived = tmp_path / "derived-profile.json"
    derived.write_text(encoded(profile))
    return data, base, profile_path, derived, plan_path, plan


def binding(files):
    from research_assistant.agent_variants import BoundDescriptionVariant

    path = files[4]
    return BoundDescriptionVariant.load(path, hashlib.sha256(path.read_bytes()).hexdigest())


def counter(files, selected):
    return AgentCounter(
        files[0],
        files[1],
        files[3] if selected else files[2],
        description_variant=binding(files) if selected else None,
    )


def test_default_checkpoint_schema_identity_is_unchanged():
    assert (
        record_schema_hash(InvestigationCheckpoint)
        == "d2a173b63747e2aa3c93892809c4c0feb3362f4fd7f340c0b02d8f97e642c8dd"
    )


def test_variant_is_one_leaf_and_never_mutates_default_views(variant_files):
    baseline = counter(variant_files, False)
    changed = counter(variant_files, True)
    before = agent_tool_definitions()
    expected = copy.deepcopy(before)
    expected[2]["function"]["description"] = binding(variant_files).record.description
    assert changed.tools == expected and baseline.tools == before == agent_tool_definitions()
    assert changed.profile_hash != baseline.profile_hash
    assert changed.tool_schema_hash == digest(expected)
    view = changed.tools
    view[2]["function"]["description"] = "mutated view"
    assert changed.tools == expected and agent_tool_definitions() == before
    changed.validate_assets()
    assert variant_files[2].read_bytes() != variant_files[3].read_bytes()


@pytest.mark.parametrize(
    "reason", ["hash", "pointer", "tool", "description", "profile_guard", "registry_hash"]
)
def test_undeclared_delta_or_bad_parent_is_rejected(variant_files, reason):
    from research_assistant.agent_variants import BoundDescriptionVariant

    path, plan = variant_files[4:]
    original_hash = text_sha256(path.read_text())
    if reason == "pointer":
        plan["one_variable"]["json_pointer"] = "/0/function/description"
    elif reason == "tool":
        plan["one_variable"]["tool"] = "read_passage"
    elif reason == "description":
        plan["one_variable"]["variant"] += " Undeclared text."
    elif reason == "profile_guard":
        plan["one_variable"]["expected_derived_variant_profile"]["fixed_guard"] = 0
    elif reason == "registry_hash":
        plan["frozen_context"]["baseline_registry_hash"] = "0" * 64
    path.write_text(encoded(plan) + (" " if reason == "hash" else ""))
    expected = original_hash if reason == "hash" else text_sha256(path.read_text())
    with pytest.raises(ModelError, match="invalid_description_variant"):
        BoundDescriptionVariant.load(path, expected)


def test_variant_counter_accepts_only_its_registry_and_detects_parent_changes(variant_files):
    base, changed = counter(variant_files, False), counter(variant_files, True)
    standard = counter_probe_wires(base.model_tag)
    altered = counter_probe_wires(
        changed.model_tag, description_variant=binding(variant_files).record
    )
    assert standard["finish_only_history"] == altered["finish_only_history"]
    assert changed.estimate(altered["simple_tools"]).counter_profile_hash == changed.profile_hash
    with pytest.raises(ModelError, match="invalid_agent_counter_request"):
        changed.estimate(standard["simple_tools"])
    with pytest.raises(ModelError, match="invalid_agent_counter_request"):
        base.estimate(altered["simple_tools"])
    variant_files[4].write_text(variant_files[4].read_text() + " ")
    with pytest.raises(ModelError):
        changed.validate_assets()


@pytest.mark.asyncio
async def test_wrapper_variant_changes_no_argument_or_execution_authority(
    variant_files, tool_service
):
    before = research_tool_definitions()
    selected = binding(variant_files).record
    wrapped = build_langchain_tools(tool_service, description_variant=selected)
    assert wrapped[2].description == selected.description
    for normal, altered in zip(build_langchain_tools(tool_service), wrapped, strict=True):
        assert normal.name == altered.name and normal.args_schema == altered.args_schema
    assert research_tool_definitions() == before
    paper = tool_service.store.get_manifest(tool_service.context.corpus_id).papers[0].paper_id
    result = await wrapped[1].ainvoke({"paper_id": paper})
    assert (
        result["status"] == "ok"
        and tool_service.ledger.usage("task:tools", "owner:tools").tool_attempts == 1
    )


def test_variant_qualification_read_has_no_baseline_fallback_or_provisioning(
    variant_files, monkeypatch
):
    import research_assistant.agent_readiness as readiness

    changed = counter(variant_files, True)
    settings = Settings(
        data_dir=variant_files[4].parent / "absent",
        model_tag="fixture-model",
        expected_model_digest="0" * 64,
    )
    seen = []
    original = readiness.read_regular

    def observe(path, *args):
        seen.append(path)
        return original(path, *args)

    monkeypatch.setattr(readiness, "read_regular", observe)
    with pytest.raises(ModelError, match="agent_counter_not_qualified"):
        readiness.load_agent_qualification(settings, changed)
    directory = readiness.qualification_directory(settings, changed)
    assert directory.is_relative_to(settings.data_dir / "qualifications/comparison-variants")
    assert seen == [directory / "agent-counter-active.json"] and not settings.data_dir.exists()


@pytest.mark.asyncio
@pytest.mark.parametrize("model_calls", [1, 10])
async def test_installed_graph_binds_the_variant_in_wire_checkpoint_and_bundle(
    setup, variant_files, model_calls
):
    runner, service, replies, captured, configure, _, _ = setup
    runner.counter = counter(variant_files, True)
    original_config = runner.configuration_hash(RootLimits())
    configure(RootLimits(max_model_calls=model_calls))
    replies.append([finish()])
    report = await runner.execute("task:tools", "owner:tools")
    assert report.error_code is None and len(captured) == 1
    tools = runner.counter.tools[-1:] if model_calls == 1 else runner.counter.tools
    assert captured[0]["tools"] == tools
    bundle = runner.export_bundle("task:tools", "owner:tools")
    assert verify_bundle(bundle) == report
    raw = next(o.text for o in bundle.objects if o.digest == bundle.task.checkpoint_hash)
    checkpoint = InvestigationCheckpoint.model_validate_json(raw)
    assert checkpoint.result.calls[0]["description_variant"] == binding(
        variant_files
    ).record.model_dump(mode="json")
    assert checkpoint.profile_hash == runner.counter.profile_hash
    baseline = counter(variant_files, False)
    runner.counter = baseline
    assert runner.configuration_hash(RootLimits()) != original_config
    assert agent_tool_definitions() == baseline.tools


def test_default_counter_shapes_remain_byte_identical():
    assert (
        text_sha256(json.dumps(counter_probe_wires("fixture-model"), sort_keys=True))
        == "4496004c75c503234c957a77411211efcdc5ccbb19faf4e5e3bec74389d16083"
    )


@pytest.mark.parametrize("extra", ["tool_schema", "message"])
def test_wire_lineage_allows_only_description_and_frozen_instruction(variant_files, extra):
    from research_assistant.agent_capability_experiment import (
        QueryCopyExperiment,
        assert_wire_delta,
    )

    selected = binding(variant_files).record
    policy_path = Path(__file__).resolve().parents[2] / "configs/agent-query-copy-experiment.json"
    policy = QueryCopyExperiment.model_validate_json(policy_path.read_bytes())
    original = json.loads(counter_probe_wires("fixture-model")["simple_tools"])
    original["messages"][0]["content"] = policy.parent_system
    standard = encoded(original)
    changed = json.loads(
        counter_probe_wires("fixture-model", description_variant=selected)["simple_tools"]
    )
    instruction = policy.instruction
    changed["messages"][0]["content"] = policy.system
    assert_wire_delta(standard, selected.restore_wire(encoded(changed)), instruction)
    if extra == "tool_schema":
        changed["tools"][0]["function"]["description"] += " Undeclared."
        with pytest.raises(ValueError):
            selected.restore_wire(encoded(changed))
    else:
        changed["messages"][1]["content"] = "Undeclared question."
        with pytest.raises(ValueError):
            assert_wire_delta(standard, selected.restore_wire(encoded(changed)), instruction)


@pytest.mark.asyncio
async def test_scoped_counter_qualification_and_failure_writes_preserve_baseline(
    variant_files, tmp_path, monkeypatch
):
    import shutil

    from research_assistant.agent_capabilities import _blocked_counter, _save
    from research_assistant.agent_readiness import (
        load_agent_qualification,
        qualification_directory,
        smoke_agent_counter,
    )
    from research_assistant.agent_variants import BoundDescriptionVariant

    monkeypatch.chdir(tmp_path)
    data, base, _, derived, plan_path, _ = variant_files
    selected = binding(variant_files)
    changed = counter(variant_files, True)
    settings = Settings(data_dir=data, model_tag="fixture-model", expected_model_digest="0" * 64)
    baseline = data / "qualifications"
    baseline.mkdir(exist_ok=True)
    for name in ["agent-counter-active.json", "agent-capability-active.json"]:
        (baseline / name).write_bytes(b"baseline sentinel, never a qualification")
    report = await smoke_agent_counter(
        settings,
        base,
        derived,
        description_variant=selected,
        qualify=True,
        transport=httpx.MockTransport(
            lambda request: httpx.Response(200, json=response_for(request.url.path))
        ),
    )
    assert report["status"] == "passed" and report["usage"]["model_calls"] == 5
    receipt = load_agent_qualification(settings, changed)
    directory = qualification_directory(settings, changed)
    assert (directory / "agent-counter-active.json").is_file()
    other_path = plan_path.with_name("other-parent.json")
    other_path.write_bytes(plan_path.read_bytes() + b" ")
    other = BoundDescriptionVariant.load(other_path, text_sha256(other_path.read_text()))
    other_counter = AgentCounter(data, base, derived, description_variant=other)
    other_directory = qualification_directory(settings, other_counter)
    assert other_directory != directory and other_counter.profile_hash == changed.profile_hash
    shutil.copytree(directory, other_directory)
    with pytest.raises(ModelError, match="agent_counter_not_qualified"):
        load_agent_qualification(settings, other_counter)
    fake_native = {
        "counter_profile_hash": changed.profile_hash,
        "tool_schema_hash": changed.tool_schema_hash,
        "plan_hash": "1" * 64,
        "code_hash": receipt.code_hash,
        "lock_hash": receipt.lock_hash,
        "system_hash": "2" * 64,
        "native_gate_passed": False,
        "evidence_kind": "fixture",
        "description_variant_hash": selected.identity_hash,
    }
    _save(settings, fake_native, receipt.identity, directory)
    assert json.loads((directory / "agent-capability-active.json").read_text())["passed"] is False
    _blocked_counter(settings, receipt, directory)
    with pytest.raises(ModelError, match="agent_counter_not_qualified"):
        load_agent_qualification(settings, changed)
    for name in ["agent-counter-active.json", "agent-capability-active.json"]:
        assert (baseline / name).read_bytes() == b"baseline sentinel, never a qualification"


@pytest.mark.asyncio
async def test_empty_checkpoint_cannot_resume_under_another_parent_with_same_profile(
    setup, variant_files
):
    from research_assistant.agent_variants import BoundDescriptionVariant
    from research_assistant.investigate import _Session
    from research_assistant.storage import StorageError

    runner, _, _, captured, configure, _, _ = setup
    runner.counter = counter(variant_files, True)
    task = configure()
    _Session(runner, task, runner.check(task)).persist()
    prior = runner.configuration_hash(task.limits)
    other_path = variant_files[4].with_name("other-parent.json")
    other_path.write_bytes(variant_files[4].read_bytes() + b" ")
    other = BoundDescriptionVariant.load(other_path, text_sha256(other_path.read_text()))
    original_profile = runner.counter.profile_hash
    runner.counter = AgentCounter(
        variant_files[0], variant_files[1], variant_files[3], description_variant=other
    )
    assert (
        runner.counter.profile_hash == original_profile
        and runner.configuration_hash(task.limits) != prior
    )
    with pytest.raises(StorageError, match="checkpoint_incompatible"):
        await runner.resume(task.task_id, task.owner_id)
    assert not captured


@pytest.mark.asyncio
async def test_uncertain_variant_call_invalidates_original_scope_after_host_binding_drift(
    setup, variant_files, monkeypatch
):
    import research_assistant.investigate as module
    from research_assistant.agent_readiness import qualification_directory
    from research_assistant.agent_variants import BoundDescriptionVariant
    from research_assistant.storage import StorageError

    runner, service, _, _, configure, _, _ = setup
    runner.counter = counter(variant_files, True)
    configure()
    expected_directory = qualification_directory(runner.settings, runner.counter)
    other_path = variant_files[4].with_name("other-parent.json")
    other_path.write_bytes(variant_files[4].read_bytes() + b" ")
    other = BoundDescriptionVariant.load(other_path, text_sha256(other_path.read_text()))
    changed_counter = AgentCounter(
        variant_files[0], variant_files[1], variant_files[3], description_variant=other
    )
    invalidations = []
    monkeypatch.setattr(module, "_blocked_counter", lambda *args: invalidations.append(args))

    def respond(request):
        if request.url.path == "/api/chat":
            runner.counter = changed_counter
            return httpx.Response(500, json={"error": "synthetic fixture"})
        return httpx.Response(200, json=response_for(request.url.path))

    runner.transport = httpx.MockTransport(respond)
    with pytest.raises(StorageError):
        await runner.execute("task:tools", "owner:tools")
    assert len(invalidations) == 1 and invalidations[0][2] == expected_directory
    usage = service.ledger.usage("task:tools", "owner:tools")
    assert usage.model_calls == 1 and usage.unresolved == 1
    assert service.store.get_task("task:tools", "owner:tools").report_hash is None


def test_declaration_excludes_local_paths_and_rejects_numeric_profile_coercion(variant_files):
    from research_assistant.agent_variants import BoundDescriptionVariant, DescriptionVariantRecord

    selected = binding(variant_files).record
    assert "plan_path" not in selected.model_dump()
    with pytest.raises(ValueError):
        DescriptionVariantRecord.model_validate_json(
            encoded(selected.model_dump(mode="json") | {"plan_path": "private-local-path"})
        )
    path, plan = variant_files[4:]
    profile = plan["one_variable"]["expected_derived_variant_profile"]
    profile["fixed_guard"] = 256.0
    plan["one_variable"]["expected_derived_variant_profile_hash"] = digest(profile)
    path.write_text(encoded(plan))
    with pytest.raises(ModelError, match="invalid_description_variant"):
        BoundDescriptionVariant.load(path, text_sha256(path.read_text()))


@pytest.mark.asyncio
@pytest.mark.parametrize("changed_field", ["host_binding", "profile"])
async def test_portable_agent_verifier_rejects_relabelled_variant_metadata(
    setup, variant_files, changed_field
):
    from research_assistant.agent_evidence import verify_agent_bundle
    from research_assistant.evidence import EvidenceError
    from research_assistant.tracing import RunProvenance

    runner, _, replies, _, configure, _, _ = setup
    runner.counter = counter(variant_files, True)
    configure(RootLimits(max_model_calls=1))
    replies.append([finish()])
    report = await runner.execute("task:tools", "owner:tools")
    bundle = runner.export_bundle("task:tools", "owner:tools")
    objects = {obj.digest: obj.text for obj in bundle.objects}
    provenance = RunProvenance.model_validate_json(objects[bundle.task.manifest_hash])
    if changed_field == "host_binding":
        changed = provenance.model_copy(
            update={
                "host_runtime": provenance.host_runtime | {"description_variant_hash": "0" * 64}
            }
        )
    else:
        changed = provenance.model_copy(update={"counter_profile_hash": "0" * 64})
    with pytest.raises(EvidenceError, match="agent_trace_integrity"):
        verify_agent_bundle(bundle, report, changed, objects)
