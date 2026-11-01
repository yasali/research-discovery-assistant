"""Explicit final allocation stays inside the original shared root; fixtures only."""

import json

import httpx
import pytest
from integration.test_compact_synthesis import select
from integration.test_investigate import call, finish
from integration.test_investigate import setup as setup
from test_agent_tokens import agent_files as agent_files
from test_tokenizer import counter_files as counter_files

from research_assistant.adapters.model import ModelError
from research_assistant.agent_tokens import AgentCounter, counter_probe_wires
from research_assistant.contracts import RootLimits

STYLE = "synthesis-1024-v1"


def configure_candidate(setup, limits=None):
    baseline, service, _, _, configure, *_ = setup
    runner = select(baseline, STYLE)
    task = configure(limits)
    with service.store.transaction(write=True) as connection:
        service.store._save_task(
            connection,
            task.model_copy(update={"configuration_hash": runner.configuration_hash(task.limits)}),
        )
    return runner, task


@pytest.mark.asyncio
async def test_final_allocation_and_usage_above_512_share_original_root(setup):
    from research_assistant.investigate import FINAL, SYSTEM

    _, service, replies, captured, _, mutate, _ = setup
    runner, task = configure_candidate(setup, RootLimits(max_model_calls=2))
    paper = service.store.get_manifest(service.context.corpus_id).papers[0].paper_id
    replies.extend([[call("get_paper", {"paper_id": paper})], [finish()]])
    mutate[0] = lambda raw: raw.update(eval_count=700 if len(captured) == 2 else 20)
    result = await runner.propose(task.task_id, task.owner_id)
    assert result.finish is not None and result.stop_code is None
    assert [w["options"]["num_predict"] for w in captured] == [512, 1024]
    assert captured[0]["messages"][0]["content"] == SYSTEM
    assert captured[1]["messages"][0]["content"] == SYSTEM + FINAL
    assert (
        captured[0]["tools"] == runner.counter.tools
        and captured[1]["tools"] == runner.counter.tools[-1:]
    )
    assert result.usage.output_tokens == 720 and result.usage.unresolved == 0
    assert task.limits.max_output_tokens == 4000 and result.usage.model_calls == 2
    with service.store.transaction() as connection:
        reservations = service.ledger._reservations(connection, task.task_id)
    assert sorted(r.output_reserved for r in reservations if r.kind == "model") == [512, 1024]
    for observed, sent in zip(result.calls, captured, strict=True):
        assert json.loads(observed["wire_json"]) == sent and observed["sdk_matches"]
        assert observed["estimate"] == runner.counter.estimate(
            observed["wire_json"], output_ceiling=1024
        ).model_dump(mode="json")


@pytest.mark.asyncio
@pytest.mark.parametrize("remaining", [512, 1023])
async def test_insufficient_final_capacity_has_zero_dispatch(setup, remaining):
    _, _, _, captured, *_ = setup
    runner, task = configure_candidate(setup, RootLimits(max_output_tokens=remaining))
    result = await runner.propose(task.task_id, task.owner_id)
    assert result.stop_code == "agent_synthesis_exhausted" and not captured
    assert result.usage.model_calls == 0 and result.usage.output_tokens == 0


@pytest.mark.asyncio
async def test_output_reserve_switches_early_to_final(setup):
    _, _, replies, captured, *_ = setup
    runner, task = configure_candidate(setup, RootLimits(max_output_tokens=1500))
    replies.append([finish()])
    result = await runner.propose(task.task_id, task.owner_id)
    assert result.finish is not None and len(captured) == 1
    assert (
        captured[0]["tools"] == runner.counter.tools[-1:]
        and captured[0]["options"]["num_predict"] == 1024
    )
    assert result.usage.tool_attempts == 0


@pytest.mark.asyncio
@pytest.mark.parametrize("fault", ["unknown", "overrun"])
async def test_final_failure_preserves_selected_reservation_without_retry(setup, fault):
    _, _, replies, captured, _, mutate, blocked = setup
    runner, task = configure_candidate(setup, RootLimits(max_model_calls=1))
    if fault == "unknown":
        from test_agent_readiness import response_for

        def serve(request):
            if request.url.path == "/api/chat":
                captured.append(json.loads(request.content))
                return httpx.Response(500, json={"error": "fixture only"})
            return httpx.Response(200, json=response_for(request.url.path))

        runner.transport = httpx.MockTransport(serve)
    else:
        replies.append([finish()])
        mutate[0] = lambda raw: raw.update(eval_count=1025)
    result = await runner.propose(task.task_id, task.owner_id)
    assert result.finish is None and len(captured) == 1 and result.usage.model_calls == 1
    assert captured[0]["options"]["num_predict"] == 1024 and blocked
    assert result.usage.output_tokens == (1024 if fault == "unknown" else 1025)
    assert result.usage.unresolved == int(fault == "unknown")
    assert result.stop_code == ("model_http_error" if fault == "unknown" else "usage_overrun")
    if fault == "overrun":
        # Durable reconciliation takes precedence and preserves the measured excess.
        with runner.store.transaction() as connection:
            records = runner.store._task(connection, task.task_id, task.owner_id)
        assert records.status == "failed" and records.last_error_code == "usage_overrun"


def test_counter_larger_allocation_requires_explicit_final_only_permission(agent_files):
    counter = AgentCounter(*agent_files)
    body = json.loads(counter_probe_wires(counter.model_tag)["finish_only_history"])
    before = counter.estimate(json.dumps(body))
    body["options"]["num_predict"] = 1024
    wire = json.dumps(body)
    with pytest.raises(ModelError, match="invalid_agent_counter_request"):
        counter.estimate(wire)
    counted = counter.estimate(wire, output_ceiling=1024)
    assert (
        counted.frame_hash == before.frame_hash
        and counted.counter_profile_hash == before.counter_profile_hash
    )
    body["tools"] = counter.tools
    with pytest.raises(ModelError, match="invalid_agent_counter_request"):
        counter.estimate(json.dumps(body), output_ceiling=1024)
    body["tools"] = counter.tools[-1:]
    body["options"]["num_predict"] = 1025
    with pytest.raises(ModelError, match="invalid_agent_counter_request"):
        counter.estimate(json.dumps(body), output_ceiling=1024)


@pytest.mark.parametrize("ceiling", [True, 513, 4096, None])
def test_counter_rejects_arbitrary_output_permission(agent_files, ceiling):
    counter = AgentCounter(*agent_files)
    wire = next(iter(counter_probe_wires(counter.model_tag).values()))
    with pytest.raises(ModelError, match="invalid_agent_counter_request"):
        counter.estimate(wire, output_ceiling=ceiling)


@pytest.mark.asyncio
async def test_sdk_cannot_silently_reduce_declared_final_allocation(setup, monkeypatch):
    from langchain_ollama import ChatOllama

    _, _, replies, captured, *_ = setup
    runner, task = configure_candidate(setup, RootLimits(max_model_calls=1))
    replies.append([finish()])
    original = ChatOllama._chat_params

    def changed(self, *args, **kwargs):
        params = original(self, *args, **kwargs)
        params["options"]["num_predict"] = 512
        return params

    monkeypatch.setattr(ChatOllama, "_chat_params", changed)
    result = await runner.propose(task.task_id, task.owner_id)
    assert (
        result.stop_code == "framework_request_rejected"
        and not captured
        and result.usage.model_calls == 0
    )


@pytest.mark.asyncio
async def test_allocation_selection_cannot_reuse_old_roots(setup):
    baseline, _, _, captured, configure, *_ = setup
    task = configure()
    runner = select(baseline, STYLE)
    assert runner.configuration_hash(task.limits) != baseline.configuration_hash(task.limits)
    assert runner.configuration_hash(task.limits) != select(
        baseline, "compact-v1"
    ).configuration_hash(task.limits)
    with pytest.raises(ModelError, match="agent_root_incompatible"):
        await runner.propose(task.task_id, task.owner_id)
    assert not captured


@pytest.mark.asyncio
async def test_allocation_checkpoint_cannot_be_resumed_under_an_old_selection(setup):
    from research_assistant.agent_state import AgentState
    from research_assistant.storage import StorageError

    baseline, _, replies, _, *_ = setup
    runner, task = configure_candidate(setup, RootLimits(max_model_calls=1))
    replies.append([finish()])
    result = await runner.propose(task.task_id, task.owner_id)
    current = runner.store.get_task(task.task_id, task.owner_id)
    assert AgentState(runner).load(current).result == result
    for other in [baseline, select(baseline, "compact-v1")]:
        with pytest.raises(StorageError, match="checkpoint_incompatible"):
            AgentState(other).load(current)


def test_old_compact_configuration_and_input_guards_are_unchanged(setup):
    from research_assistant.contracts import canonical_json, text_sha256
    from research_assistant.investigate import COMPACT_FINAL, FINAL, SYSTEM

    baseline, _, _, _, configure, *_ = setup
    compact = select(baseline, "compact-v1")
    limits = configure().limits
    body = (
        compact.settings.model_dump_json()
        + canonical_json(limits)
        + compact.counter.profile_hash
        + compact.policy_hash
        + text_sha256(SYSTEM)
    )
    expected = text_sha256(body + "\nsynthesis:compact-v1:" + text_sha256(FINAL + COMPACT_FINAL))
    assert compact.configuration_hash(limits) == expected and compact.synthesis_output_limit == 512
    assert baseline.synthesis_output_limit == 512
