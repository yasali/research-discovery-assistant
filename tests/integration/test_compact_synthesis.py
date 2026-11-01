"""Controlled SDK tests for an opt-in output-economy candidate; no model-quality evidence."""

import json

import httpx
import pytest
from integration.test_investigate import call, finish
from integration.test_investigate import setup as setup
from test_agent_tokens import agent_files as agent_files
from test_tokenizer import counter_files as counter_files

from research_assistant.adapters.model import ModelError
from research_assistant.contracts import RootLimits


def select(runner, style):
    from research_assistant.investigate import InvestigationRunner

    return InvestigationRunner(
        runner.settings,
        counter=runner.counter,
        capability_plan=runner.capability_plan,
        policy=runner.policy_path,
        transport=runner.transport,
        synthesis_style=style,
    )


@pytest.mark.asyncio
async def test_compact_changes_only_final_instruction_and_keeps_native_default_omission(setup):
    from research_assistant.investigate import COMPACT_FINAL, FINAL, SYSTEM

    baseline, service, replies, captured, configure, _, _ = setup
    runner = select(baseline, "compact-v1")
    task = configure(RootLimits(max_model_calls=2))
    with service.store.transaction(write=True) as connection:
        service.store._save_task(
            connection,
            task.model_copy(update={"configuration_hash": runner.configuration_hash(task.limits)}),
        )
    paper = service.store.get_manifest(service.context.corpus_id).papers[0].paper_id
    replies.extend([[call("get_paper", {"paper_id": paper})], [finish()]])
    result = await runner.propose("task:tools", "owner:tools")
    assert result.finish is not None and result.stop_code is None
    assert captured[0]["messages"][0]["content"] == SYSTEM
    assert captured[1]["messages"][0]["content"] == SYSTEM + FINAL + COMPACT_FINAL
    assert captured[0]["tools"] == runner.counter.tools
    assert captured[1]["tools"] == runner.counter.tools[-1:]
    assert captured[1]["messages"][1] == captured[0]["messages"][1]
    assert [m["role"] for m in captured[1]["messages"]] == ["system", "user", "assistant", "tool"]
    assert all(w["options"]["num_predict"] == 512 for w in captured)
    assert result.usage.model_calls == 2 and result.usage.tool_attempts == 1
    for observed, sent in zip(result.calls, captured, strict=True):
        assert json.loads(observed["wire_json"]) == sent and observed["sdk_matches"]
        assert observed["estimate"] == runner.counter.estimate(observed["wire_json"]).model_dump(
            mode="json"
        )


@pytest.mark.parametrize("style", ["compact", "COMPACT-V1", "", None, 1])
def test_unknown_or_free_form_style_rejected_before_dispatch(setup, style):
    runner, _, _, captured, *_ = setup
    with pytest.raises(ModelError, match="invalid_agent_policy"):
        select(runner, style)
    assert not captured


@pytest.mark.asyncio
async def test_compact_cannot_reuse_baseline_root_or_checkpoint(setup):
    baseline, _, replies, captured, configure, _, _ = setup
    task = configure(RootLimits(max_model_calls=1))
    compact = select(baseline, "compact-v1")
    assert compact.configuration_hash(task.limits) != baseline.configuration_hash(task.limits)
    with pytest.raises(ModelError, match="agent_root_incompatible"):
        await compact.propose(task.task_id, task.owner_id)
    assert not captured
    replies.append([finish()])
    await baseline.propose(task.task_id, task.owner_id)
    from research_assistant.agent_state import AgentState
    from research_assistant.storage import StorageError

    current = baseline.store.get_task(task.task_id, task.owner_id)
    with pytest.raises(StorageError, match="checkpoint_incompatible"):
        AgentState(compact).load(current)
    assert len(captured) == 1


@pytest.mark.asyncio
async def test_compact_failure_keeps_unknown_usage_and_has_no_retry(setup):
    baseline, service, _, _, configure, _, blocked = setup
    task = configure(RootLimits(max_model_calls=1))
    runner = select(baseline, "compact-v1")
    with service.store.transaction(write=True) as connection:
        service.store._save_task(
            connection,
            task.model_copy(update={"configuration_hash": runner.configuration_hash(task.limits)}),
        )
    chats = []
    from test_agent_readiness import response_for

    def serve(request):
        if request.url.path == "/api/chat":
            chats.append(request.content)
            return httpx.Response(500, json={"error": "fixture only"})
        return httpx.Response(200, json=response_for(request.url.path))

    runner.transport = httpx.MockTransport(serve)
    result = await runner.propose(task.task_id, task.owner_id)
    assert result.stop_code == "model_http_error" and result.finish is None
    assert len(chats) == 1 and result.usage.model_calls == 1 and result.usage.unresolved == 1
    assert result.usage.output_tokens == 512 and result.usage.tool_attempts == 0 and blocked


def test_baseline_identity_stays_compatible_and_selection_is_read_only(setup):
    from research_assistant.agent_state import InvestigationCheckpoint
    from research_assistant.contracts import canonical_json, text_sha256
    from research_assistant.investigate import FINAL, SYSTEM
    from research_assistant.tracing import record_schema_hash

    baseline, _, _, _, configure, *_ = setup
    limits = configure().limits
    expected = text_sha256(
        baseline.settings.model_dump_json()
        + canonical_json(limits)
        + baseline.counter.profile_hash
        + baseline.policy_hash
        + text_sha256(SYSTEM)
    )
    assert baseline.configuration_hash(limits) == expected
    assert baseline.synthesis_instruction == FINAL
    assert (
        record_schema_hash(InvestigationCheckpoint)
        == "d2a173b63747e2aa3c93892809c4c0feb3362f4fd7f340c0b02d8f97e642c8dd"
    )
    compact = select(baseline, "compact-v1")
    with pytest.raises(AttributeError):
        compact.synthesis_instruction = "free form"
    with pytest.raises(AttributeError):
        compact.synthesis_style = "free form"


@pytest.mark.asyncio
async def test_changed_candidate_instruction_cannot_reuse_its_task(setup, monkeypatch):
    import research_assistant.investigate as module

    baseline, service, _, captured, configure, *_ = setup
    compact = select(baseline, "compact-v1")
    task = configure()
    with service.store.transaction(write=True) as connection:
        service.store._save_task(
            connection,
            task.model_copy(update={"configuration_hash": compact.configuration_hash(task.limits)}),
        )
    monkeypatch.setattr(module, "COMPACT_FINAL", module.COMPACT_FINAL + "changed")
    with pytest.raises(ModelError, match="agent_root_incompatible"):
        await compact.propose(task.task_id, task.owner_id)
    assert not captured
