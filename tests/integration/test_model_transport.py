"""Owned model attempts with fixture HTTP responses; no actual-model quality is implied."""

import asyncio
import hashlib
import json

import httpx
import pytest

from research_assistant.adapters.model import ModelAdapter, ModelError
from research_assistant.budgets import BudgetError, BudgetLedger
from research_assistant.config import Settings
from research_assistant.evidence import ByteCounter, pack_evidence
from research_assistant.storage import Store, migrate


class FixtureCounter(ByteCounter):
    model_tag = "fixture-model"
    expected_digest = "0" * 64
    name = "fixture-counter"
    profile_hash = "1" * 64
    runtime_version = "0.40.11"
    template_hash = hashlib.sha256(b"fixture-template").hexdigest()

    def validate_assets(self) -> None:
        pass


@pytest.fixture
def setup_model(tmp_path, sample_corpus, sample_task):
    migrate(tmp_path / "state.sqlite3")
    store = Store(tmp_path / "state.sqlite3")
    manifest, passages, raw = sample_corpus
    store.publish_corpus(manifest, passages, lambda source: raw[source.source_id])
    store.create_task(sample_task)
    store.transition_task(sample_task.task_id, sample_task.owner_id, "running")
    counter = FixtureCounter()
    packet = pack_evidence(
        sample_task.request,
        manifest,
        producer_id="model:1",
        paper_ids=("paper:1",),
        candidate_ids=("passage:1",),
        read_passage=lambda key: passages[0],
        model_tag="fixture-model",
        counter=counter,
        output_limit=100,
    )
    return store, BudgetLedger(store), packet, counter


def response_for(path):
    if path == "/api/version":
        return {"version": "0.40.11"}
    if path == "/api/tags":
        return {"models": [{"name": "fixture-model", "digest": "0" * 64}]}
    if path == "/api/show":
        return {
            "template": "fixture-template",
            "template_source": "gguf_chat_template",
            "capabilities": ["completion"],
            "model_info": {"tokenizer.ggml.model": "gpt2", "qwen3.context_length": 262144},
        }
    return {
        "model": "fixture-model",
        "done": True,
        "done_reason": "stop",
        "message": {
            "role": "assistant",
            "content": json.dumps(
                {"completeness": "insufficient", "gaps": ["Synthetic protocol fixture"]}
            ),
        },
        "prompt_eval_count": 100,
        "eval_count": 20,
    }


@pytest.mark.asyncio
async def test_reservation_precedes_chat_and_usage_is_reconciled(setup_model) -> None:
    store, ledger, packet, counter = setup_model
    paths = []

    def serve(request):
        paths.append(request.url.path)
        assert ledger.usage("task:1", "owner:1").model_calls == 1
        if request.url.path == "/api/chat":
            assert request.content.decode() == packet.wire_json
        return httpx.Response(200, json=response_for(request.url.path))

    adapter = ModelAdapter(
        Settings(model_tag="fixture-model", expected_model_digest="0" * 64),
        counter=counter,
        transport=httpx.MockTransport(serve),
        qualification_mode=True,
    )
    result = await adapter.generate(packet, ledger, "task:1", "owner:1")
    assert result.comparison.completeness == "insufficient"
    assert paths.count("/api/chat") == 1
    usage = ledger.usage("task:1", "owner:1")
    assert (usage.model_calls, usage.input_tokens, usage.output_tokens, usage.unresolved) == (
        1,
        100,
        20,
        0,
    )
    with pytest.raises(BudgetError, match="operation_already_reserved"):
        await adapter.generate(packet, ledger, "task:1", "owner:1")
    assert paths.count("/api/chat") == 1


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "fault",
    [
        "timeout",
        "malformed",
        "truncated",
        "missing_usage",
        "late_cancel",
        "overrun",
        "identity",
        "oversize",
        "redirect",
        "thinking",
        "tool_call",
        "usage_boolean",
    ],
)
async def test_transport_failures_keep_usage_and_exclude_late_output(setup_model, fault) -> None:
    store, ledger, packet, counter = setup_model
    chats = []

    def serve(request):
        payload = response_for(request.url.path)
        if fault == "redirect" and request.url.path == "/api/version":
            return httpx.Response(307, headers={"location": "https://example.org/forbidden"})
        if fault == "identity" and request.url.path == "/api/tags":
            payload["models"][0]["digest"] = "2" * 64
        if request.url.path == "/api/chat":
            chats.append(request)
            if fault == "timeout":
                raise httpx.ReadTimeout("private backend detail must not escape")
            if fault == "malformed":
                payload["message"]["content"] = "invalid JSON"
            if fault == "truncated":
                payload["done_reason"] = "length"
            if fault == "missing_usage":
                payload.pop("eval_count")
            if fault == "late_cancel":
                store.transition_task("task:1", "owner:1", "cancelled")
            if fault == "oversize":
                payload["message"]["content"] = "x" * 270000
            if fault == "thinking":
                payload["message"]["thinking"] = "Private fixture reasoning must not escape"
            if fault == "tool_call":
                payload["message"]["tool_calls"] = [{"function": {"name": "forbidden"}}]
            if fault == "usage_boolean":
                payload["prompt_eval_count"] = True
            if fault == "overrun":
                payload["prompt_eval_count"] = packet.input_tokens + 1
        return httpx.Response(200, json=payload)

    adapter = ModelAdapter(
        Settings(model_tag="fixture-model", expected_model_digest="0" * 64),
        counter=counter,
        transport=httpx.MockTransport(serve),
        qualification_mode=True,
    )
    with pytest.raises((ModelError, BudgetError)) as failure:
        await adapter.generate(packet, ledger, "task:1", "owner:1")
    assert "private backend" not in str(failure.value)
    usage = ledger.usage("task:1", "owner:1")
    assert usage.model_calls == 1
    assert len(chats) == (0 if fault in {"identity", "redirect"} else 1)
    if fault == "timeout":
        assert usage.input_tokens == packet.input_tokens and usage.unresolved == 1
    if fault == "missing_usage":
        assert usage.output_tokens == packet.output_limit and usage.unresolved == 1
    if fault == "late_cancel":
        assert store.get_task("task:1", "owner:1").status == "cancelled"
    if fault == "overrun":
        assert usage.input_tokens == packet.input_tokens + 1


@pytest.mark.asyncio
async def test_denied_or_unqualified_dispatch_never_calls_http(setup_model) -> None:
    store, ledger, packet, counter = setup_model

    def denied(request):
        raise AssertionError("no HTTP call was authorized")

    adapter = ModelAdapter(
        Settings(model_tag="fixture-model", expected_model_digest="0" * 64),
        counter=counter,
        transport=httpx.MockTransport(denied),
    )
    with pytest.raises(ModelError, match="model_not_qualified"):
        await adapter.generate(packet, ledger, "task:1", "owner:1")
    assert ledger.usage("task:1", "owner:1").model_calls == 0
    store.transition_task("task:1", "owner:1", "cancelled")
    adapter = ModelAdapter(
        Settings(model_tag="fixture-model", expected_model_digest="0" * 64),
        counter=counter,
        transport=httpx.MockTransport(denied),
        qualification_mode=True,
    )
    with pytest.raises(BudgetError, match="task_inactive"):
        await adapter.generate(packet, ledger, "task:1", "owner:1")


@pytest.mark.asyncio
async def test_client_cancellation_keeps_unknown_usage_reserved(setup_model) -> None:
    store, ledger, packet, counter = setup_model
    started = asyncio.Event()
    blocked = asyncio.Event()

    async def serve(request):
        if request.url.path == "/api/chat":
            started.set()
            await blocked.wait()
        return httpx.Response(200, json=response_for(request.url.path))

    adapter = ModelAdapter(
        Settings(model_tag="fixture-model", expected_model_digest="0" * 64),
        counter=counter,
        transport=httpx.MockTransport(serve),
        qualification_mode=True,
    )
    job = asyncio.create_task(adapter.generate(packet, ledger, "task:1", "owner:1"))
    await started.wait()
    store.transition_task("task:1", "owner:1", "cancelled")
    job.cancel()
    with pytest.raises(asyncio.CancelledError):
        await job
    usage = ledger.usage("task:1", "owner:1")
    assert usage.model_calls == 1 and usage.unresolved == 1
    assert usage.input_tokens == packet.input_tokens and usage.output_tokens == packet.output_limit


@pytest.mark.asyncio
async def test_legacy_evidence_is_readable_but_cannot_start_new_model_dispatch(setup_model):
    _, ledger, packet, counter = setup_model
    paths = []

    def serve(request):
        paths.append(request.url.path)
        return httpx.Response(200, json=response_for(request.url.path))

    adapter = ModelAdapter(
        Settings(model_tag="fixture-model", expected_model_digest="0" * 64),
        counter=counter,
        transport=httpx.MockTransport(serve),
        qualification_mode=True,
    )
    legacy = packet.model_copy(update={"packing_version": "evidence-v2"})
    with pytest.raises(ModelError, match="legacy_evidence_read_only"):
        await adapter.generate(legacy, ledger, "task:1", "owner:1")
    assert paths == []
    usage = ledger.usage("task:1", "owner:1")
    assert usage.model_calls == 0 and usage.unresolved == 0


@pytest.mark.asyncio
async def test_old_packet_qualification_does_not_admit_current_packets(setup_model, tmp_path):
    from datetime import UTC, datetime

    from research_assistant.adapters.model import Qualification, schema_hash
    from research_assistant.contracts import ModelIdentity, canonical_json, text_sha256
    from research_assistant.evidence import SYSTEM_INSTRUCTION

    _, ledger, packet, counter = setup_model
    paths = []

    def serve(request):
        paths.append(request.url.path)
        return httpx.Response(200, json=response_for(request.url.path))

    adapter = ModelAdapter(
        Settings(model_tag="fixture-model", expected_model_digest="0" * 64),
        counter=counter,
        transport=httpx.MockTransport(serve),
    )
    adapter.qualification_path = tmp_path / "old-qualification.json"
    qualification = Qualification(
        checked_at=datetime.now(UTC),
        identity=ModelIdentity(
            model_tag="fixture-model",
            digest="0" * 64,
            runtime_version="0.40.11",
            template_hash=counter.template_hash,
            template_source="gguf_chat_template",
            context_tokens=262144,
            tokenizer_model="gpt2",
        ),
        counter_profile_hash=counter.profile_hash,
        packing_version="evidence-v2",
        schema_hash=schema_hash(),
        system_hash=text_sha256(SYSTEM_INSTRUCTION),
        probe_count=2,
        passed=True,
    )
    adapter.qualification_path.write_text(canonical_json(qualification))
    with pytest.raises(ModelError, match="model_not_qualified"):
        await adapter.generate(packet, ledger, "task:1", "owner:1")
    assert paths == []
    assert ledger.usage("task:1", "owner:1").model_calls == 0
