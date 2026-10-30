"""Synthesis tool narrowing uses the installed framework, with controlled HTTP only."""

import copy
import json

import httpx
import pytest
from integration.test_investigate import call, finish
from integration.test_investigate import setup as setup
from test_agent_readiness import response_for
from test_agent_tokens import agent_files as agent_files
from test_tokenizer import counter_files as counter_files

from research_assistant.adapters.model import ModelError
from research_assistant.agent_tokens import AgentCounter, counter_probe_wires
from research_assistant.contracts import RootLimits, text_sha256


@pytest.mark.asyncio
async def test_final_binding_and_counted_wire_keep_research_history_but_only_finish_tool(setup):
    runner, service, replies, captured, configure, _, _ = setup
    configure(RootLimits(max_model_calls=2))
    paper = service.store.get_manifest(service.context.corpus_id).papers[0].paper_id
    replies.extend([[call("get_paper", {"paper_id": paper})], [finish()]])
    result = await runner.propose("task:tools", "owner:tools")
    assert result.finish is not None and result.stop_code is None
    assert result.usage.model_calls == 2 and result.usage.tool_attempts == 1
    assert captured[0]["tools"] == runner.counter.tools
    assert captured[1]["tools"] == runner.counter.tools[-1:]
    assert [m["role"] for m in captured[1]["messages"]] == ["system", "user", "assistant", "tool"]
    for observed, sent in zip(result.calls, captured, strict=True):
        assert json.loads(observed["wire_json"]) == sent and observed["sdk_matches"]
        assert observed["estimate"] == runner.counter.estimate(observed["wire_json"]).model_dump(
            mode="json"
        )
        assert observed["estimate"]["tool_schema_hash"] == text_sha256(
            json.dumps(sent["tools"], sort_keys=True, ensure_ascii=False, separators=(",", ":"))
        )


@pytest.mark.asyncio
async def test_ignored_final_tool_list_cannot_dispatch_research(setup):
    runner, service, replies, captured, configure, _, _ = setup
    configure(RootLimits(max_model_calls=1))
    paper = service.store.get_manifest(service.context.corpus_id).papers[0].paper_id
    replies.append([call("get_paper", {"paper_id": paper})])
    report = await runner.execute("task:tools", "owner:tools")
    assert captured[0]["tools"] == runner.counter.tools[-1:]
    assert report.error_code == "agent_synthesis_only" and not report.findings
    usage = service.ledger.usage("task:tools", "owner:tools")
    assert usage.model_calls == 1 and usage.tool_attempts == 0


@pytest.mark.asyncio
async def test_sdk_cannot_reinsert_research_tools_before_final_dispatch(setup, monkeypatch):
    from langchain_ollama import ChatOllama

    runner, _, replies, captured, configure, _, _ = setup
    configure(RootLimits(max_model_calls=1))
    replies.append([finish()])
    original = ChatOllama._chat_params

    def changed(self, *args, **kwargs):
        params = original(self, *args, **kwargs)
        params["tools"] = runner.counter.tools
        return params

    monkeypatch.setattr(ChatOllama, "_chat_params", changed)
    result = await runner.propose("task:tools", "owner:tools")
    assert result.stop_code == "framework_request_rejected"
    assert not captured and result.usage.model_calls == 0


@pytest.mark.asyncio
@pytest.mark.parametrize("fault", ["provider_rejection", "unknown_usage"])
async def test_final_provider_failure_is_charged_and_never_repaired(setup, fault):
    runner, _, _, _, configure, _, blocked = setup
    configure(RootLimits(max_model_calls=1))
    chats = []

    def serve(request):
        raw = response_for(request.url.path)
        if request.url.path == "/api/chat":
            chats.append(json.loads(request.content))
            if fault == "provider_rejection":
                return httpx.Response(400, json={"error": "synthetic rejection"})
            raw["message"] = {"role": "assistant", "content": "", "tool_calls": [finish()]}
            raw.pop("eval_count")
        return httpx.Response(200, json=raw)

    runner.transport = httpx.MockTransport(serve)
    result = await runner.propose("task:tools", "owner:tools")
    assert len(chats) == 1 and chats[0]["tools"] == runner.counter.tools[-1:]
    assert result.finish is None and result.stop_code is not None
    assert result.usage.model_calls == 1 and result.usage.tool_attempts == 0
    assert result.usage.unresolved == 1 and blocked


def test_counter_final_shape_counts_supplied_tools_and_keeps_all_guard_constants(agent_files):
    data, base, profile = agent_files
    counter = AgentCounter(data, base, profile)
    wires = counter_probe_wires(counter.model_tag)
    assert len(wires) == 5
    body = json.loads(wires["finish_only_history"])
    assert body["tools"] == counter.tools[-1:] and len(body["messages"]) == 4
    estimate = counter.estimate(wires["finish_only_history"])
    rendered = counter.template.render(
        messages=body["messages"],
        tools=body["tools"],
        add_generation_prompt=True,
        enable_thinking=False,
    )
    rendered_tokens = len(counter.base.tokenizer.encode(rendered, add_special_tokens=False).ids)
    assert estimate.rendered_tokens == rendered_tokens
    assert estimate.estimated_input == (
        rendered_tokens
        + max(estimate.wire_tokens, (estimate.wire_bytes + 3) // 4)
        + 256
        + len(body["messages"]) * 16
        + len(counter.tools) * 32
    )
    assert estimate.tool_schema_hash != counter.tool_schema_hash
    assert estimate.exact is False


@pytest.mark.parametrize("fault", ["subset", "empty", "mutated_finish"])
def test_counter_cannot_admit_other_tool_sets(agent_files, fault):
    data, base, profile = agent_files
    counter = AgentCounter(data, base, profile)
    body = json.loads(next(iter(counter_probe_wires(counter.model_tag).values())))
    body["tools"] = copy.deepcopy(counter.tools[-1:])
    if fault == "subset":
        body["tools"].insert(0, counter.tools[0])
    elif fault == "empty":
        body["tools"] = []
    else:
        body["tools"][0]["function"]["description"] = "changed finish"
    with pytest.raises(ModelError, match="invalid_agent_counter_request"):
        counter.estimate(json.dumps(body))


@pytest.mark.asyncio
async def test_trace_tool_hash_cannot_relabel_a_finish_only_wire_as_full_registry(setup):
    from research_assistant.agent_evidence import verify_trace
    from research_assistant.budgets import BudgetLedger
    from research_assistant.evidence import EvidenceError

    runner, service, replies, _, configure, _, _ = setup
    configure(RootLimits(max_model_calls=1))
    replies.append([finish()])
    result = await runner.propose("task:tools", "owner:tools")
    record = result.calls[0].copy()
    record["estimate"] = record["estimate"] | {"tool_schema_hash": runner.counter.tool_schema_hash}
    changed = result.model_copy(update={"calls": (record,)})
    book = BudgetLedger(service.store)
    with service.store.transaction() as connection:
        reservations = book._reservations(connection, "task:tools")
    with pytest.raises(EvidenceError, match="agent_trace_integrity"):
        verify_trace(
            changed,
            service.store.get_task("task:tools", "owner:tools"),
            service.store.get_manifest(service.context.corpus_id),
            reservations,
        )
