"""Constructed phase traces only; no conditional runtime/model acceptance."""

import json

import pytest
from integration.test_investigate import finish
from integration.test_investigate import setup as setup
from test_agent_tokens import agent_files as agent_files
from test_finish_binding import constructed_candidate
from test_synthesis_finish_policy import policy_files as policy_files
from test_synthesis_finish_policy import selected
from test_tokenizer import counter_files as counter_files

from research_assistant.agent_evidence import InvestigationResult, verify_agent_bundle, verify_trace
from research_assistant.agent_state import InvestigationCheckpoint, SavedCall
from research_assistant.contracts import RootLimits
from research_assistant.evidence import EvidenceError
from research_assistant.finish_policies import (
    synthesis_binding_for_calls,
    synthesis_binding_from_runtime,
    synthesis_runtime,
)
from research_assistant.storage import StorageError
from research_assistant.tracing import record_schema_hash, verify_bundle


def encoded(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def test_phase_declarations_are_consistent_and_runtime_is_self_contained(policy_files):
    binding = selected(policy_files).synthesis_binding
    raw = binding.model_dump(mode="json")
    assert synthesis_binding_for_calls([{}, {}]) is None
    assert synthesis_binding_for_calls([{"synthesis_finish_binding": raw}] * 2) == binding
    assert synthesis_binding_from_runtime(synthesis_runtime(binding)) == binding
    for calls in [
        [{"synthesis_finish_binding": raw}, {}],
        [{"synthesis_finish_binding": raw, "finish_binding": {}}],
        [{"synthesis_finish_binding": raw, "description_variant": {}}],
    ]:
        with pytest.raises(ValueError):
            synthesis_binding_for_calls(calls)
    for value in [
        {"synthesis_finish_binding": synthesis_runtime(binding)["synthesis_finish_binding"]},
        synthesis_runtime(binding) | {"synthesis_finish_binding_hash": "0" * 64},
    ]:
        with pytest.raises(ValueError):
            synthesis_binding_from_runtime(value)


@pytest.mark.asyncio
@pytest.mark.parametrize("forced", [False, True])
async def test_both_phase_bundles_verify_without_assets_and_old_bundles_still_verify(
    setup, policy_files, monkeypatch, forced
):
    runner, _, replies, _, configure, _, _ = setup
    configure(RootLimits(max_model_calls=1 if forced else 10))
    replies.append([finish()])
    report = await runner.execute("task:tools", "owner:tools")
    original = runner.export_bundle("task:tools", "owner:tools")
    counter = selected(policy_files)
    candidate, expected, _, result = constructed_candidate(
        original, report, counter, conditional=True
    )

    def denied(*a, **k):
        pytest.fail("passive phase verification attempted asset read")

    monkeypatch.setattr("research_assistant.agent_tokens.read_regular", denied)
    monkeypatch.setattr("research_assistant.adapters.tokenizer.read_regular", denied)
    assert verify_bundle(candidate) == expected
    assert verify_bundle(original) == report
    call = SavedCall.model_validate_json(encoded(result.calls[0]))
    assert call.synthesis_finish_binding == counter.synthesis_binding
    assert call.synthesis_only is forced
    assert (
        record_schema_hash(InvestigationCheckpoint)
        == "d2a173b63747e2aa3c93892809c4c0feb3362f4fd7f340c0b02d8f97e642c8dd"
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "fault",
    [
        "phase",
        "profile",
        "tools",
        "options",
        "system",
        "binding_missing",
        "runtime",
        "runtime_profile",
        "arguments",
        "identity",
        "reservation_state",
    ],
)
async def test_phase_identity_mutation_rejects(setup, policy_files, fault):
    runner, _, replies, _, configure, _, _ = setup
    configure(RootLimits(max_model_calls=1))
    replies.append([finish()])
    report = await runner.execute("task:tools", "owner:tools")
    counter = selected(policy_files)
    bundle, report, provenance, result = constructed_candidate(
        runner.export_bundle("task:tools", "owner:tools"), report, counter, conditional=True
    )
    value = result.model_dump(mode="json")
    reservations = bundle.reservations
    call = value["calls"][0]
    body = json.loads(call["wire_json"])
    if fault == "phase":
        call["synthesis_only"] = False
    elif fault == "profile":
        call["estimate"]["counter_profile_hash"] = "0" * 64
    elif fault == "tools":
        body["tools"] = counter.tools[-1:]
    elif fault == "options":
        body["options"]["num_predict"] = 512
    elif fault == "system":
        body["messages"][0]["content"] = "Changed"
    elif fault == "binding_missing":
        call.pop("synthesis_finish_binding")
    elif fault == "runtime":
        provenance = provenance.model_copy(update={"host_runtime": {}})
    elif fault == "runtime_profile":
        provenance = provenance.model_copy(update={"counter_profile_hash": "0" * 64})
    elif fault == "identity":
        reservations = tuple(r.model_copy(update={"model_identity": None}) for r in reservations)
    elif fault == "reservation_state":
        reservations = tuple(r.model_copy(update={"state": "uncertain"}) for r in reservations)
    else:
        call["public_response"]["tool_calls"][0]["function"]["arguments"]["gaps"] = ["x" * 241]
    call["wire_json"] = encoded(body)
    changed = InvestigationResult.model_validate_json(encoded(value))
    if fault.startswith("runtime"):
        with pytest.raises((EvidenceError, ValueError)):
            verify_agent_bundle(
                bundle, report, provenance, {o.digest: o.text for o in bundle.objects}
            )
    else:
        with pytest.raises((EvidenceError, ValueError)):
            verify_trace(changed, bundle.task, bundle.corpus, reservations)


@pytest.mark.asyncio
async def test_early_full_finish_is_not_silently_narrowed(setup, policy_files):
    runner, _, replies, _, configure, _, _ = setup
    configure(RootLimits(max_model_calls=10))
    replies.append([finish()])
    report = await runner.execute("task:tools", "owner:tools")
    _, _, _, result = constructed_candidate(
        runner.export_bundle("task:tools", "owner:tools"),
        report,
        selected(policy_files),
        conditional=True,
    )
    raw = dict(result.calls[0])
    raw["public_response"] = json.loads(encoded(raw["public_response"]))
    raw["public_response"]["tool_calls"][0]["function"]["arguments"]["gaps"] = ["x" * 241]
    assert SavedCall.model_validate_json(encoded(raw)).synthesis_only is False


@pytest.mark.asyncio
async def test_conditional_finish_keeps_source_membership_authority(setup, policy_files):
    from research_assistant.agent_evidence import report_content

    runner, _, replies, _, configure, _, _ = setup
    configure(RootLimits(max_model_calls=1))
    replies.append([finish()])
    report = await runner.execute("task:tools", "owner:tools")
    bundle, _, _, result = constructed_candidate(
        runner.export_bundle("task:tools", "owner:tools"),
        report,
        selected(policy_files),
        conditional=True,
    )
    value = result.model_dump(mode="json")
    proposed = {
        "completeness": "complete",
        "findings": [
            {
                "claim": "Synthetic unread claim",
                "evidence_ids": ["evidence:unread"],
                "level": "full_text",
            }
        ],
    }
    value["finish"] = proposed
    value["calls"][0]["public_response"]["tool_calls"][0]["function"]["arguments"] = proposed
    value["calls"][0]["decision"][0]["args"] = proposed
    SavedCall.model_validate_json(encoded(value["calls"][0]))
    fields, producer, _ = report_content(
        InvestigationResult.model_validate_json(encoded(value)), bundle.corpus
    )
    assert fields["error_code"] is not None and not fields["findings"]
    assert producer.startswith("host:")


@pytest.mark.asyncio
async def test_empty_conditional_checkpoint_rejects_baseline_resume_before_dispatch(
    setup, policy_files
):
    from research_assistant.investigate import _Session

    runner, _, _, captured, configure, _, _ = setup
    baseline = runner.counter
    runner.counter = selected(policy_files)
    runner._synthesis_style = "synthesis-2048-v1"
    task = configure()
    _Session(runner, task, runner.check(task)).persist()
    runner.counter = baseline
    with pytest.raises(StorageError, match="checkpoint_incompatible"):
        await runner.resume(task.task_id, task.owner_id)
    assert not captured
