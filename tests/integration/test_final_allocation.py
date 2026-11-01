"""One fixed final allocation value; controlled SDK/budget evidence only."""

import json

import httpx
import pytest
from integration.test_compact_synthesis import select
from integration.test_investigate import finish
from integration.test_investigate import setup as setup
from test_agent_tokens import agent_files as agent_files
from test_tokenizer import counter_files as counter_files

from research_assistant.adapters.model import ModelError
from research_assistant.agent_tokens import AgentCounter, counter_probe_wires
from research_assistant.contracts import RootLimits

STYLE = "synthesis-2048-v1"


def configured(setup, limits):
    baseline, service, *_ = setup
    runner = select(baseline, STYLE)
    task = setup[4](limits)
    with service.store.transaction(write=True) as connection:
        service.store._save_task(
            connection,
            task.model_copy(update={"configuration_hash": runner.configuration_hash(task.limits)}),
        )
    return runner, task


@pytest.mark.asyncio
@pytest.mark.parametrize("fault", ["none", "unknown", "overrun"])
async def test_final_selected_usage_and_failure_are_not_clamped_or_retried(setup, fault):
    _, _, replies, captured, _, mutate, blocked = setup
    runner, task = configured(setup, RootLimits(max_model_calls=1))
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
        mutate[0] = lambda raw: raw.update(eval_count=1500 if fault == "none" else 2049)
    result = await runner.propose(task.task_id, task.owner_id)
    assert len(captured) == 1 and captured[0]["options"]["num_predict"] == 2048
    assert (
        result.usage.model_calls == 1
        and result.usage.output_tokens == {"none": 1500, "unknown": 2048, "overrun": 2049}[fault]
    )
    assert result.usage.unresolved == int(fault == "unknown") and bool(blocked) == (fault != "none")
    assert (
        result.stop_code
        == {"none": None, "unknown": "model_http_error", "overrun": "usage_overrun"}[fault]
    )
    assert (result.finish is not None) == (
        fault == "none"
    ) and task.limits.max_output_tokens == 4000


@pytest.mark.asyncio
@pytest.mark.parametrize("capacity,can_fit", [(2047, False), (2500, True)])
async def test_insufficient_capacity_stops_and_reserve_chooses_final(setup, capacity, can_fit):
    _, _, replies, captured, *_ = setup
    runner, task = configured(setup, RootLimits(max_output_tokens=capacity))
    if can_fit:
        replies.append([finish()])
    result = await runner.propose(task.task_id, task.owner_id)
    if not can_fit:
        assert (
            result.stop_code == "agent_synthesis_exhausted"
            and not captured
            and result.usage.model_calls == 0
        )
    else:
        assert (
            result.finish is not None
            and len(captured) == 1
            and captured[0]["tools"] == runner.counter.tools[-1:]
        )
        assert captured[0]["options"]["num_predict"] == 2048 and result.usage.tool_attempts == 0


def test_counter_old_permissions_do_not_admit_final_2048(agent_files):
    counter = AgentCounter(*agent_files)
    body = json.loads(counter_probe_wires(counter.model_tag)["finish_only_history"])
    body["options"]["num_predict"] = 2048
    wire = json.dumps(body)
    for ceiling in [512, 1024]:
        with pytest.raises(ModelError, match="invalid_agent_counter_request"):
            counter.estimate(wire, output_ceiling=ceiling)
    assert counter.estimate(wire, output_ceiling=2048).counter_profile_hash == counter.profile_hash
    body["tools"] = counter.tools
    with pytest.raises(ModelError, match="invalid_agent_counter_request"):
        counter.estimate(json.dumps(body), output_ceiling=2048)
    body["tools"] = counter.tools[-1:]
    body["options"]["num_predict"] = 2049
    with pytest.raises(ModelError, match="invalid_agent_counter_request"):
        counter.estimate(json.dumps(body), output_ceiling=2048)


@pytest.mark.asyncio
async def test_new_allocation_cannot_reuse_1024_root(setup):
    baseline, service, _, captured, configure, *_ = setup
    task = configure()
    runner = select(baseline, STYLE)
    old = select(baseline, "synthesis-1024-v1")
    with service.store.transaction(write=True) as connection:
        service.store._save_task(
            connection,
            task.model_copy(update={"configuration_hash": old.configuration_hash(task.limits)}),
        )
    assert runner.configuration_hash(task.limits) != old.configuration_hash(task.limits)
    with pytest.raises(ModelError, match="agent_root_incompatible"):
        await runner.propose(task.task_id, task.owner_id)
    assert not captured
