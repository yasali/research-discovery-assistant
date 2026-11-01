"""Constructed portable candidate traces; no candidate SDK or actual-model acceptance."""

import copy
import json

import pytest
from integration.test_investigate import finish
from integration.test_investigate import setup as setup
from test_agent_tokens import agent_files as agent_files
from test_tokenizer import counter_files as counter_files

from research_assistant.agent_evidence import InvestigationResult, verify_agent_bundle, verify_trace
from research_assistant.agent_state import InvestigationCheckpoint, SavedCall, reservation_hash
from research_assistant.agent_tokens import AgentCounter, agent_tool_definitions
from research_assistant.contracts import RootLimits, canonical_json, text_sha256
from research_assistant.evidence import EvidenceError
from research_assistant.finish_schemas import (
    binding_from_runtime,
    finish_binding_for_calls,
    finish_runtime,
)
from research_assistant.storage import StorageError, _root
from research_assistant.tracing import (
    PortableObject,
    RunProvenance,
    record_schema_hash,
    verify_bundle,
)


def encoded(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def selected(files):
    data, base, profile = files
    value = json.loads(profile.read_bytes()) | {
        "tool_schema_sha256": text_sha256(
            encoded(agent_tool_definitions(finish_view="findings-v1"))
        )
    }
    path = profile.with_name("candidate-profile.json")
    path.write_text(encoded(value))
    return AgentCounter(data, base, path, finish_view="findings-v1")


@pytest.fixture
def binding(agent_files):
    return selected(agent_files).finish_binding


def test_runtime_binding_is_canonical_self_contained_and_asset_free(binding, monkeypatch):
    import socket
    import subprocess
    from pathlib import Path

    def denied(*args, **kwargs):
        pytest.fail("passive binding attempted asset/network/process access")

    monkeypatch.setattr(Path, "read_bytes", denied)
    monkeypatch.setattr(Path, "read_text", denied)
    monkeypatch.setattr(socket.socket, "connect", denied)
    monkeypatch.setattr(subprocess, "Popen", denied)
    runtime = finish_runtime(binding)
    assert binding_from_runtime(runtime) == binding
    assert binding_from_runtime({}) is None and finish_runtime(None) == {}
    assert finish_binding_for_calls([{}, {}]) is None
    declaration = binding.model_dump(mode="json")
    assert finish_binding_for_calls([{"finish_binding": declaration}] * 2) == binding
    with pytest.raises(ValueError):
        finish_binding_for_calls([{"finish_binding": declaration}, {}])
    for damaged in (
        {"finish_schema_binding": runtime["finish_schema_binding"]},
        runtime | {"finish_schema_binding_hash": "0" * 64},
        runtime | {"finish_schema_binding": runtime["finish_schema_binding"] + " "},
    ):
        with pytest.raises(ValueError):
            binding_from_runtime(damaged)


def constructed_candidate(bundle, report, counter, *, conditional=False):
    """Rebuild only synthetic public records, without mutating any source journal or object."""
    objects = {obj.digest: obj.text for obj in bundle.objects}
    provenance = RunProvenance.model_validate_json(objects[bundle.task.manifest_hash])
    original = InvestigationResult.model_validate_json(objects[provenance.agent_trace_hash])
    calls, packets, estimates = [], [], {}
    for raw in original.calls:
        changed = copy.deepcopy(raw)
        body = json.loads(changed["wire_json"])
        if conditional:
            body["tools"] = counter.synthesis_tools if changed["synthesis_only"] else counter.tools
            body["options"]["num_predict"] = 2048 if changed["synthesis_only"] else 512
        else:
            body["tools"] = counter.tools[-1:] if len(body["tools"]) == 1 else counter.tools
        wire = encoded(body)
        estimate = (
            counter.estimate(wire, output_ceiling=2048)
            if conditional and changed["synthesis_only"]
            else counter.estimate(wire)
        )
        changed.update(
            wire_json=wire,
            estimate=estimate.model_dump(mode="json"),
            sdk_request_hash=text_sha256(wire),
        )
        changed["synthesis_finish_binding" if conditional else "finish_binding"] = (
            counter.synthesis_binding if conditional else counter.finish_binding
        ).model_dump(mode="json")
        calls.append(changed)
        estimates[changed["operation_id"]] = estimate
        for packet in original.evidence_packets:
            if packet.operation_id == changed["operation_id"]:
                packets.append(
                    packet.model_copy(update={"wire_json": wire, "prompt_hash": text_sha256(wire)})
                )
    result = original.model_copy(update={"calls": tuple(calls), "evidence_packets": tuple(packets)})
    reservations = tuple(
        r.model_copy(
            update={
                "input_reserved": estimates[r.operation_id].estimated_input,
                **(
                    {
                        "output_reserved": next(
                            json.loads(c["wire_json"])["options"]["num_predict"]
                            for c in calls
                            if c["operation_id"] == r.operation_id
                        )
                    }
                    if conditional
                    else {}
                ),
            }
        )
        if r.operation_id in estimates
        else r
        for r in bundle.reservations
    )
    task = bundle.task.model_copy(update={"configuration_hash": "c" * 64})
    checkpoint = InvestigationCheckpoint.model_validate_json(objects[task.checkpoint_hash])
    checkpoint = checkpoint.model_copy(
        update={
            "result": result,
            "profile_hash": counter.profile_hash,
            "root_hash": text_sha256(_root(task)),
            "reservations_hash": reservation_hash(reservations),
        }
    )
    packet = packets[-1]
    from research_assistant.finish_policies import synthesis_runtime

    provenance = provenance.model_copy(
        update={
            "agent_trace_hash": text_sha256(canonical_json(result)),
            "counter_profile_hash": counter.profile_hash,
            "configuration_hash": task.configuration_hash,
            "prompt_hash": packet.prompt_hash,
            "packet_object_hash": text_sha256(canonical_json(packet)),
            "host_runtime": provenance.host_runtime
            | (
                synthesis_runtime(counter.synthesis_binding)
                if conditional
                else finish_runtime(counter.finish_binding)
            ),
        }
    )
    report = report.model_copy(
        update={"run_manifest_hash": text_sha256(canonical_json(provenance))}
    )
    task = task.model_copy(
        update={
            "manifest_hash": report.run_manifest_hash,
            "report_hash": text_sha256(canonical_json(report)),
            "checkpoint_hash": text_sha256(canonical_json(checkpoint)),
        }
    )
    # This controlled root has one final packet, no supplied source tools or source claims.
    for value in (result, packet, checkpoint, provenance, report):
        objects[text_sha256(canonical_json(value))] = canonical_json(value)
    required = {
        task.manifest_hash,
        task.report_hash,
        task.checkpoint_hash,
        provenance.agent_trace_hash,
        provenance.packet_object_hash,
        provenance.response_object_hash,
    }
    return (
        bundle.model_copy(
            update={
                "task": task,
                "reservations": reservations,
                "objects": tuple(
                    PortableObject(digest=k, text=v) for k, v in objects.items() if k in required
                ),
            }
        ),
        report,
        provenance,
        result,
    )


@pytest.mark.asyncio
async def test_constructed_candidate_bundle_and_old_bundle_verify_without_assets(
    setup, agent_files, monkeypatch
):
    runner, _, replies, _, configure, _, _ = setup
    configure(RootLimits(max_model_calls=1))
    replies.append([finish()])
    report = await runner.execute("task:tools", "owner:tools")
    original = runner.export_bundle("task:tools", "owner:tools")
    counter = selected(agent_files)
    candidate, expected, _, result = constructed_candidate(original, report, counter)
    before = canonical_json(original)
    import socket
    from pathlib import Path

    def denied(*args, **kwargs):
        pytest.fail("passive bundle attempted asset or network access")

    monkeypatch.setattr(Path, "read_bytes", denied)
    monkeypatch.setattr(socket.socket, "connect", denied)
    monkeypatch.setattr("research_assistant.agent_tokens.read_regular", denied)
    monkeypatch.setattr("research_assistant.adapters.tokenizer.read_regular", denied)
    assert verify_bundle(candidate) == expected
    assert verify_bundle(original) == report and canonical_json(original) == before
    assert finish_binding_for_calls(result.calls) == counter.finish_binding
    for raw in result.calls:
        SavedCall.model_validate_json(encoded(raw))
    assert record_schema_hash(InvestigationCheckpoint) == (
        "d2a173b63747e2aa3c93892809c4c0feb3362f4fd7f340c0b02d8f97e642c8dd"
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "fault", ["missing", "profile", "schema", "runtime", "runtime_hash", "reservation", "arguments"]
)
async def test_candidate_trace_or_provenance_relabelling_rejects(setup, agent_files, fault):
    runner, _, replies, _, configure, _, _ = setup
    configure(RootLimits(max_model_calls=1))
    replies.append([finish()])
    report = await runner.execute("task:tools", "owner:tools")
    bundle, report, provenance, result = constructed_candidate(
        runner.export_bundle("task:tools", "owner:tools"), report, selected(agent_files)
    )
    raw = result.model_dump(mode="json")
    reservations = bundle.reservations
    if fault == "missing":
        raw["calls"][0].pop("finish_binding")
    elif fault == "profile":
        raw["calls"][0]["estimate"]["counter_profile_hash"] = "0" * 64
    elif fault == "schema":
        body = json.loads(raw["calls"][0]["wire_json"])
        body["tools"] = agent_tool_definitions()[-1:]
        raw["calls"][0]["wire_json"] = encoded(body)
    elif fault in {"runtime", "runtime_hash"}:
        runtime = dict(provenance.host_runtime)
        runtime.pop("finish_schema_binding" if fault == "runtime" else "finish_schema_binding_hash")
        provenance = provenance.model_copy(update={"host_runtime": runtime})
    elif fault == "reservation":
        reservations = (reservations[0].model_copy(update={"input_reserved": 1}),)
    else:
        raw["calls"][0]["public_response"]["tool_calls"][0]["function"]["arguments"]["gaps"] = [
            "x" * 241
        ]
    changed = InvestigationResult.model_validate_json(encoded(raw))
    if fault in {"runtime", "runtime_hash"}:
        with pytest.raises((EvidenceError, ValueError)):
            verify_agent_bundle(
                bundle, report, provenance, {o.digest: o.text for o in bundle.objects}
            )
    else:
        with pytest.raises((EvidenceError, ValueError)):
            verify_trace(changed, bundle.task, bundle.corpus, reservations)


@pytest.mark.asyncio
async def test_empty_candidate_checkpoint_rejects_baseline_resume_before_dispatch(
    setup, agent_files
):
    from research_assistant.investigate import _Session

    runner, _, _, captured, configure, _, _ = setup
    baseline = runner.counter
    runner.counter = selected(agent_files)
    task = configure()
    _Session(runner, task, runner.check(task)).persist()
    runner.counter = baseline
    with pytest.raises(StorageError, match="checkpoint_incompatible"):
        await runner.resume(task.task_id, task.owner_id)
    assert not captured


@pytest.mark.asyncio
async def test_bounded_native_claim_still_needs_producing_packet_source_membership(
    setup, agent_files
):
    from research_assistant.agent_evidence import report_content

    runner, _, replies, _, configure, _, _ = setup
    configure(RootLimits(max_model_calls=1))
    replies.append([finish()])
    report = await runner.execute("task:tools", "owner:tools")
    bundle, _, _, result = constructed_candidate(
        runner.export_bundle("task:tools", "owner:tools"), report, selected(agent_files)
    )
    raw = result.model_dump(mode="json")
    proposed = {
        "completeness": "complete",
        "findings": [
            {
                "claim": "Synthetic unsupported claim",
                "evidence_ids": ["evidence:unread"],
                "level": "full_text",
            }
        ],
    }
    raw["finish"] = proposed
    raw["calls"][0]["public_response"]["tool_calls"][0]["function"]["arguments"] = proposed
    raw["calls"][0]["decision"][0]["args"] = proposed
    changed = InvestigationResult.model_validate_json(encoded(raw))
    # Its shape is legal, but the packet contains no supplied evidence supporting this claim.
    SavedCall.model_validate_json(encoded(raw["calls"][0]))
    fields, producer, _ = report_content(changed, bundle.corpus)
    assert fields["error_code"] is not None and not fields["findings"]
    assert producer.startswith("host:")


@pytest.mark.asyncio
async def test_rejected_unbounded_native_finish_is_retained_as_failure_not_accepted(
    setup, agent_files
):
    runner, _, replies, _, configure, _, _ = setup
    configure(RootLimits(max_model_calls=1))
    replies.append([finish()])
    report = await runner.execute("task:tools", "owner:tools")
    _, _, _, result = constructed_candidate(
        runner.export_bundle("task:tools", "owner:tools"), report, selected(agent_files)
    )
    raw = copy.deepcopy(result.calls[0])
    raw["public_response"]["tool_calls"][0]["function"]["arguments"]["gaps"] = ["x" * 241]
    raw["sdk_matches"] = False
    raw["decision"] = None
    saved = SavedCall.model_validate_json(encoded(raw))
    assert not saved.sdk_matches and saved.public_response is not None
    raw["sdk_matches"] = True
    with pytest.raises(ValueError):
        SavedCall.model_validate_json(encoded(raw))
