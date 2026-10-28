"""Installed SDK + controlled HTTP fixtures; no research or actual-model quality evidence."""

import hashlib
import json

import httpx
import pytest

from research_assistant.adapters.model import ModelError
from research_assistant.budgets import BudgetError, BudgetLedger
from research_assistant.config import Settings
from research_assistant.evidence import ByteCounter, pack_evidence
from research_assistant.storage import Store, migrate


class Counter(ByteCounter):
    name = "fixture-counter"
    model_tag = "fixture-model"
    expected_digest = "0" * 64
    profile_hash = "1" * 64
    runtime_version = "0.40.11"
    template_hash = hashlib.sha256(b"fixture-template").hexdigest()

    def validate_assets(self):
        pass


def response_for(path):
    if path == "/api/version":
        return {"version": "0.40.11"}
    if path == "/api/tags":
        return {"models": [{"name": "fixture-model", "digest": "0" * 64}]}
    if path == "/api/show":
        return {
            "template": "fixture-template",
            "template_source": "gguf_chat_template",
            "capabilities": ["completion", "tools"],
            "model_info": {"tokenizer.ggml.model": "gpt2", "qwen3.context_length": 262144},
        }
    return {
        "model": "fixture-model",
        "done": True,
        "done_reason": "stop",
        "message": {
            "role": "assistant",
            "content": json.dumps({"completeness": "insufficient", "gaps": ["Synthetic only"]}),
        },
        "prompt_eval_count": 100,
        "eval_count": 20,
    }


@pytest.fixture
def setup(tmp_path, sample_corpus, sample_task):
    migrate(tmp_path / "state.sqlite3")
    store = Store(tmp_path / "state.sqlite3")
    manifest, passages, raw = sample_corpus
    store.publish_corpus(manifest, passages, lambda source: raw[source.source_id])
    store.create_task(sample_task)
    store.transition_task(sample_task.task_id, sample_task.owner_id, "running")
    packet = pack_evidence(
        sample_task.request,
        manifest,
        producer_id="fixture:call",
        paper_ids=("paper:1",),
        candidate_ids=("passage:1",),
        read_passage=lambda key: passages[0],
        model_tag="fixture-model",
        counter=Counter(),
        output_limit=100,
    )
    return (
        Settings(data_dir=tmp_path, model_tag="fixture-model", expected_model_digest="0" * 64),
        BudgetLedger(store),
        packet,
    )


@pytest.mark.asyncio
async def test_guarded_sdk_uses_exact_admitted_wire_and_root_accounting(setup, monkeypatch):
    from research_assistant.adapters.langchain_model import LangChainModelAdapter

    settings, ledger, packet = setup
    calls = []
    monkeypatch.setenv("OLLAMA_API_KEY", "synthetic-ambient-secret")
    monkeypatch.setenv("LANGSMITH_TRACING", "true")
    monkeypatch.setenv("LANGCHAIN_TRACING_V2", "true")
    monkeypatch.setenv("LANGSMITH_API_KEY", "synthetic-trace-secret")
    monkeypatch.setenv("LANGSMITH_ENDPOINT", "https://synthetic-tracer.invalid")
    import requests

    forbidden = []

    def deny_external(*args, **kwargs):
        forbidden.append(True)
        raise AssertionError("Unexpected external tracing")

    monkeypatch.setattr(requests.Session, "send", deny_external)
    original_send = httpx.Client.send
    original_async_send = httpx.AsyncClient.send

    def checked_send(self, request, *args, **kwargs):
        if request.url.host != "127.0.0.1":
            deny_external()
        return original_send(self, request, *args, **kwargs)

    async def checked_async_send(self, request, *args, **kwargs):
        if request.url.host != "127.0.0.1":
            deny_external()
        return await original_async_send(self, request, *args, **kwargs)

    monkeypatch.setattr(httpx.Client, "send", checked_send)
    monkeypatch.setattr(httpx.AsyncClient, "send", checked_async_send)

    def serve(request):
        calls.append(request)
        assert ledger.usage("task:1", "owner:1").model_calls == 1
        assert "synthetic-ambient-secret" not in str(request.headers)
        assert "synthetic-trace-secret" not in str(request.headers)
        if request.url.path == "/api/chat":
            assert request.content.decode() == packet.wire_json
        return httpx.Response(200, json=response_for(request.url.path))

    adapter = LangChainModelAdapter(
        settings, counter=Counter(), transport=httpx.MockTransport(serve), qualification_mode=True
    )
    result = await adapter.generate(packet, ledger, "task:1", "owner:1")
    assert result.comparison.completeness == "insufficient"
    assert len([r for r in calls if r.url.path == "/api/chat"]) == 1
    assert not forbidden
    usage = ledger.usage("task:1", "owner:1")
    assert (usage.model_calls, usage.input_tokens, usage.output_tokens, usage.unresolved) == (
        1,
        100,
        20,
        0,
    )
    assert result.integration_observation["public_content_matches"] is True
    assert result.integration_observation["usage_matches"] is True
    with pytest.raises(BudgetError, match="operation_already_reserved"):
        await adapter.generate(packet, ledger, "task:1", "owner:1")


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "fault", ["done", "truncated", "usage_boolean", "usage_missing", "thinking", "tool_call"]
)
async def test_raw_rejections_never_enter_sdk_normalization(setup, fault):
    from research_assistant.adapters.langchain_model import _PacketTransport

    settings, _, packet = setup
    raw = response_for("/api/chat")
    if fault == "done":
        raw["done"] = False
    if fault == "truncated":
        raw["done_reason"] = "length"
    if fault == "usage_boolean":
        raw["prompt_eval_count"] = True
    if fault == "usage_missing":
        raw.pop("eval_count")
    if fault == "thinking":
        raw["message"]["thinking"] = "synthetic-private-channel"
    if fault == "tool_call":
        raw["message"]["tool_calls"] = [{"function": {"name": "unknown"}}]

    async def forward():
        return raw

    guard = _PacketTransport(packet, settings.model_endpoint + "/api/chat", forward, lambda: 60)
    response = await guard.handle_async_request(
        httpx.Request("POST", settings.model_endpoint + "/api/chat", content=packet.wire_json)
    )
    assert response.status_code == 502
    assert "synthetic-private-channel" not in response.text
    assert guard.raw == raw and guard.error is not None


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "fault",
    [
        "stream",
        "tools",
        "history",
        "model",
        "schema",
        "temperature_bool",
        "output_limit",
        "url",
        "query",
        "method",
    ],
)
async def test_mutated_sdk_intent_is_denied_before_forward(setup, fault):
    from research_assistant.adapters.langchain_model import _PacketTransport

    settings, _, packet = setup
    body = json.loads(packet.wire_json)
    url = settings.model_endpoint + "/api/chat"
    method = "POST"
    if fault == "stream":
        body["stream"] = True
    if fault == "tools":
        body["tools"] = [{"type": "function"}]
    if fault == "history":
        body["messages"].append({"role": "tool", "content": "not admitted"})
    if fault == "model":
        body["model"] = "another-model"
    if fault == "schema":
        body["format"] = {}
    if fault == "temperature_bool":
        body["options"]["temperature"] = False
    if fault == "output_limit":
        body["options"]["num_predict"] += 1
    if fault == "url":
        url = settings.model_endpoint + "/api/pull"
    if fault == "query":
        url += "?unadmitted=1"
    if fault == "method":
        method = "GET"
    calls = []

    async def forward():
        calls.append(True)
        return response_for("/api/chat")

    guard = _PacketTransport(packet, settings.model_endpoint + "/api/chat", forward, lambda: 60)
    response = await guard.handle_async_request(
        httpx.Request(method, url, content=json.dumps(body))
    )
    assert response.status_code == 502 and not calls and not guard.forwarded


@pytest.mark.asyncio
async def test_duplicate_sdk_send_cannot_reuse_one_permit(setup):
    from research_assistant.adapters.langchain_model import _DenySync, _PacketTransport

    settings, _, packet = setup
    calls = []

    async def forward():
        calls.append(True)
        return response_for("/api/chat")

    guard = _PacketTransport(packet, settings.model_endpoint + "/api/chat", forward, lambda: 60)

    def request():
        return httpx.Request(
            "POST", settings.model_endpoint + "/api/chat", content=packet.wire_json
        )

    assert (await guard.handle_async_request(request())).status_code == 200
    assert (await guard.handle_async_request(request())).status_code == 502
    assert len(calls) == 1 and guard.error.code == "framework_duplicate_dispatch"
    with pytest.raises(ModelError, match="framework_sync_denied"):
        _DenySync().handle_request(request())


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "fault", ["sdk_failure", "sdk_content", "late_cancel", "timeout", "missing_usage", "thinking"]
)
async def test_failures_preserve_raw_or_unknown_usage_without_retry(setup, monkeypatch, fault):
    from langchain_ollama import ChatOllama

    from research_assistant.adapters.langchain_model import LangChainModelAdapter

    settings, ledger, packet = setup
    chats = []
    if fault in {"sdk_failure", "sdk_content"}:
        original = ChatOllama.ainvoke

        async def invoke(self, *args, **kwargs):
            result = await original(self, *args, **kwargs)
            if fault == "sdk_failure":
                raise RuntimeError("synthetic-private-driver-error")
            return result.model_copy(update={"content": "mutated content"})

        monkeypatch.setattr(ChatOllama, "ainvoke", invoke)

    def serve(request):
        body = response_for(request.url.path)
        if request.url.path == "/api/chat":
            chats.append(True)
            if fault == "late_cancel":
                ledger.store.transition_task("task:1", "owner:1", "cancelled")
            if fault == "timeout":
                raise httpx.ReadTimeout("synthetic-private-network-error")
            if fault == "missing_usage":
                body.pop("eval_count")
            if fault == "thinking":
                body["message"]["thinking"] = "synthetic-private-thinking"
        return httpx.Response(200, json=body)

    adapter = LangChainModelAdapter(
        settings, counter=Counter(), transport=httpx.MockTransport(serve), qualification_mode=True
    )
    expected = BudgetError if fault == "late_cancel" else ModelError
    with pytest.raises(expected) as stopped:
        await adapter.generate(packet, ledger, "task:1", "owner:1")
    assert "synthetic-private" not in str(stopped.value)
    assert len(chats) == 1
    usage = ledger.usage("task:1", "owner:1")
    assert usage.model_calls == 1
    if fault == "timeout":
        assert usage.unresolved == 1 and usage.input_tokens == packet.input_tokens
    elif fault == "missing_usage":
        assert (
            usage.input_tokens == 100
            and usage.output_tokens == packet.output_limit
            and usage.unresolved == 1
        )
    else:
        assert (usage.input_tokens, usage.output_tokens, usage.unresolved) == (100, 20, 0)


@pytest.mark.asyncio
async def test_unqualified_or_cancelled_roots_cannot_dispatch(setup):
    from research_assistant.adapters.langchain_model import LangChainModelAdapter

    settings, ledger, packet = setup
    calls = []

    def serve(request):
        calls.append(True)
        return httpx.Response(200, json=response_for(request.url.path))

    adapter = LangChainModelAdapter(
        settings, counter=Counter(), transport=httpx.MockTransport(serve)
    )
    with pytest.raises(ModelError, match="model_not_qualified"):
        await adapter.generate(packet, ledger, "task:1", "owner:1")
    assert not calls and ledger.usage("task:1", "owner:1").model_calls == 0
    adapter.qualification_mode = True
    ledger.store.transition_task("task:1", "owner:1", "cancelled")
    with pytest.raises(BudgetError, match="task_inactive"):
        await adapter.generate(packet, ledger, "task:1", "owner:1")
    assert not calls


@pytest.mark.asyncio
async def test_cancellation_during_io_keeps_unknown_reservation(setup):
    import asyncio

    from research_assistant.adapters.langchain_model import LangChainModelAdapter

    settings, ledger, packet = setup
    started = asyncio.Event()

    async def serve(request):
        if request.url.path == "/api/chat":
            started.set()
            await asyncio.Event().wait()
        return httpx.Response(200, json=response_for(request.url.path))

    adapter = LangChainModelAdapter(
        settings, counter=Counter(), transport=httpx.MockTransport(serve), qualification_mode=True
    )
    job = asyncio.create_task(adapter.generate(packet, ledger, "task:1", "owner:1"))
    await asyncio.wait_for(started.wait(), 5)
    job.cancel()
    with pytest.raises(asyncio.CancelledError):
        await job
    usage = ledger.usage("task:1", "owner:1")
    assert (
        usage.model_calls == 1
        and usage.unresolved == 1
        and usage.input_tokens == packet.input_tokens
    )


@pytest.mark.asyncio
async def test_inherited_framework_callbacks_do_not_receive_the_packet(setup):
    from langchain_core.callbacks import BaseCallbackHandler
    from langchain_core.runnables.config import var_child_runnable_config

    from research_assistant.adapters.langchain_model import LangChainModelAdapter

    settings, ledger, packet = setup
    leaked = []

    class Canary(BaseCallbackHandler):
        def on_chat_model_start(self, *args, **kwargs):
            leaked.append(True)

    token = var_child_runnable_config.set({"callbacks": [Canary()]})
    try:
        adapter = LangChainModelAdapter(
            settings,
            counter=Counter(),
            transport=httpx.MockTransport(
                lambda request: httpx.Response(200, json=response_for(request.url.path))
            ),
            qualification_mode=True,
        )
        await adapter.generate(packet, ledger, "task:1", "owner:1")
    finally:
        var_child_runnable_config.reset(token)
    assert leaked == []


@pytest.mark.asyncio
@pytest.mark.parametrize("cancel", [False, True])
async def test_explicit_protocol_probe_retains_both_driver_outcomes_under_one_root(
    setup, monkeypatch, tmp_path, cancel
):
    from datetime import UTC, datetime

    from research_assistant.adapters.model import Qualification, schema_hash
    from research_assistant.contracts import ModelIdentity, canonical_json, text_sha256
    from research_assistant.evidence import CURRENT_PACKING_VERSION, SYSTEM_INSTRUCTION
    from research_assistant.integration_readiness import smoke_integration

    settings, _, _ = setup
    path = settings.data_dir / "models/research-qualification.json"
    path.parent.mkdir()
    qualification = Qualification(
        checked_at=datetime.now(UTC),
        identity=ModelIdentity(
            model_tag="fixture-model",
            digest="0" * 64,
            runtime_version=Counter.runtime_version,
            template_hash=Counter.template_hash,
            template_source="gguf_chat_template",
            context_tokens=262144,
            tokenizer_model="gpt2",
        ),
        counter_profile_hash=Counter.profile_hash,
        packing_version=CURRENT_PACKING_VERSION,
        schema_hash=schema_hash(),
        system_hash=text_sha256(SYSTEM_INSTRUCTION),
        probe_count=2,
        passed=True,
    )
    path.write_text(canonical_json(qualification))
    monkeypatch.chdir(tmp_path)
    wires = []
    import asyncio

    started = asyncio.Event()

    async def serve(request):
        if request.url.path == "/api/chat":
            wires.append(request.content)
            if cancel:
                started.set()
                await asyncio.Event().wait()
        return httpx.Response(200, json=response_for(request.url.path))

    job = asyncio.create_task(
        smoke_integration(
            settings,
            tmp_path / "unused-profile",
            counter=Counter(),
            transport=httpx.MockTransport(serve),
        )
    )
    if cancel:
        await asyncio.wait_for(started.wait(), 5)
        job.cancel()
    result = await job
    if cancel:
        assert result["status"] == "cancelled" and len(wires) == 1
        assert result["usage"]["model_calls"] == 1 and result["usage"]["unresolved"] == 1
        assert [r["status"] for r in result["outcomes"]] == ["cancelled", "not_started"]
    else:
        assert result["status"] == "passed" and len(wires) == 2 and wires[0] == wires[1]
        assert result["usage"]["model_calls"] == 2 and result["usage"]["unresolved"] == 0
        assert result["usage"]["input_tokens"] == 200 and result["usage"]["output_tokens"] == 40
        assert result["outcomes"][1]["result"]["integration_observation"]["usage_matches"]
        assert len({r["operation_id"] for r in result["outcomes"]}) == 2
    from pathlib import Path

    assert json.loads(Path(result["record"]).read_text()) == result
    assert (
        json.loads((Path(result["record"]).parent / "outcomes.json").read_text())
        == result["outcomes"]
    )


def test_integration_backend_is_explicit_and_validated_before_provisioning(tmp_path, monkeypatch):
    from research_assistant.cli import main

    monkeypatch.chdir(tmp_path)
    with pytest.raises(SystemExit) as stopped:
        main(["integration-smoke", "--backend", "unapproved"])
    assert stopped.value.code == 2 and list(tmp_path.iterdir()) == []


@pytest.mark.asyncio
@pytest.mark.parametrize("code", ["task_inactive", "deadline_exhausted"])
async def test_last_moment_host_admission_failure_never_forwards(setup, code):
    from research_assistant.adapters.langchain_model import _PacketTransport

    settings, _, packet = setup
    calls = []

    async def forward():
        calls.append(True)
        return response_for("/api/chat")

    def inactive():
        raise BudgetError(code)

    guard = _PacketTransport(packet, settings.model_endpoint + "/api/chat", forward, inactive)
    result = await guard.handle_async_request(
        httpx.Request("POST", settings.model_endpoint + "/api/chat", content=packet.wire_json)
    )
    assert result.status_code == 502 and guard.error.code == code
    assert not guard.forwarded and not calls
