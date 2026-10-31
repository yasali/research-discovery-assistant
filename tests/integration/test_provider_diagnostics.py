"""Bounded, private-by-construction provider diagnostics; fixture HTTP only."""

import httpx
import pytest
from integration.test_investigate import finish
from integration.test_investigate import setup as setup
from integration.test_model_transport import setup_model as setup_model
from test_agent_readiness import response_for
from test_agent_tokens import agent_files as agent_files
from test_tokenizer import counter_files as counter_files

from research_assistant.adapters.model import ModelAdapter, ModelError
from research_assistant.config import Settings
from research_assistant.contracts import RootLimits

PRIVATE = "PRIVATE-PROVIDER-CANARY"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "status,category",
    [(400, "http_rejection"), (500, "http_server_error"), (307, "unexpected_status")],
)
async def test_error_status_counts_and_category_never_expose_error_text(
    setup_model, status, category
):
    _, _, packet, counter = setup_model
    chats = []

    def serve(request):
        chats.append(request)
        return httpx.Response(
            status,
            json={
                "model": "fixture-model",
                "prompt_eval_count": 100,
                "eval_count": 20,
                "error": PRIVATE,
                "message": {"content": PRIVATE, "thinking": PRIVATE},
                "error_code": "schema_error:" + PRIVATE,
            },
        )

    adapter = ModelAdapter(
        Settings(model_tag="fixture-model", expected_model_digest="0" * 64),
        counter=counter,
        transport=httpx.MockTransport(serve),
        qualification_mode=True,
    )
    async with adapter.client(1) as client:
        with pytest.raises(ModelError) as caught:
            await adapter._json(client, "POST", "/api/chat", wire=packet.wire_json)
    error = caught.value
    assert error.code == "model_http_error" and len(chats) == 1
    diagnostic = error.diagnostic
    assert diagnostic.http_status == status and diagnostic.category == category
    assert diagnostic.phase == "chat" and diagnostic.route == "/api/chat"
    assert diagnostic.reported_input == 100 and diagnostic.reported_output == 20
    assert PRIVATE not in diagnostic.model_dump_json() + str(error) + repr(error)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "fault",
    ["html", "encoded", "oversize", "duplicate", "nonobject", "bad_json", "wrong_model", "partial"],
)
async def test_error_body_bounds_and_partial_usage_are_conservative(setup_model, fault):
    _, _, packet, counter = setup_model
    payload = {
        "model": "fixture-model",
        "error": PRIVATE,
        "prompt_eval_count": 80,
        "eval_count": 10,
    }
    if fault == "html":
        response = httpx.Response(500, text=PRIVATE, headers={"content-type": "text/html"})
    elif fault == "encoded":
        response = httpx.Response(
            500,
            content=b"",
            headers={"content-type": "application/json", "content-encoding": "gzip"},
        )
    elif fault == "oversize":
        response = httpx.Response(500, json=payload, headers={"content-length": "999999"})
    elif fault == "duplicate":
        response = httpx.Response(
            500,
            content='{"model":"fixture-model","eval_count":1,"eval_count":2}',
            headers={"content-type": "application/json"},
        )
    elif fault == "nonobject":
        response = httpx.Response(500, json=[payload])
    elif fault == "bad_json":
        response = httpx.Response(500, content=b"{", headers={"content-type": "application/json"})
    else:
        payload["model"] = "other-model" if fault == "wrong_model" else "fixture-model"
        if fault == "partial":
            payload["eval_count"] = True
        response = httpx.Response(500, json=payload)
    adapter = ModelAdapter(
        Settings(model_tag="fixture-model", expected_model_digest="0" * 64),
        counter=counter,
        transport=httpx.MockTransport(lambda r: response),
        qualification_mode=True,
    )
    async with adapter.client(1) as client:
        with pytest.raises(ModelError) as caught:
            await adapter._json(client, "POST", "/api/chat", wire=packet.wire_json)
    diagnostic = caught.value.diagnostic
    assert diagnostic.http_status == 500 and diagnostic.category == "http_server_error"
    assert diagnostic.reported_output is None
    assert diagnostic.reported_input == (80 if fault == "partial" else None)
    assert PRIVATE not in diagnostic.model_dump_json()


@pytest.mark.asyncio
@pytest.mark.parametrize("fault", ["complete", "partial", "invalid_input", "missing"])
async def test_agent_error_usage_is_retained_and_no_tool_or_retry_runs(setup, fault):
    runner, _, _, _, configure, _, _ = setup
    configure(RootLimits(max_model_calls=1))
    chats = []

    def serve(request):
        if request.url.path != "/api/chat":
            return httpx.Response(200, json=response_for(request.url.path))
        chats.append(request)
        body = {
            "model": "fixture-model",
            "error": PRIVATE,
            "prompt_eval_count": 100,
            "eval_count": 20,
        }
        if fault == "partial":
            body["eval_count"] = True
        if fault == "invalid_input":
            body["prompt_eval_count"] = True
        if fault == "missing":
            body.pop("prompt_eval_count")
            body.pop("eval_count")
        return httpx.Response(500, json=body)

    runner.transport = httpx.MockTransport(serve)
    result = await runner.propose("task:tools", "owner:tools")
    assert len(chats) == 1 and result.usage.model_calls == 1 and result.usage.tool_attempts == 0
    assert result.stop_code == "model_http_error" and result.finish is None
    assert result.usage.unresolved == (0 if fault == "complete" else 1)
    assert result.usage.input_tokens == (
        100 if fault in {"complete", "partial"} else result.calls[0]["estimate"]["estimated_input"]
    )
    assert result.usage.output_tokens == (20 if fault in {"complete", "invalid_input"} else 512)
    assert result.calls[0]["provider_failure"]["http_status"] == 500
    assert PRIVATE not in result.model_dump_json()


@pytest.mark.asyncio
@pytest.mark.parametrize("phase", ["identity", "post_identity", "validation"])
async def test_host_phase_prevents_identity_error_counts_from_overwriting_chat_usage(setup, phase):
    runner, _, _, _, configure, _, _ = setup
    configure(RootLimits(max_model_calls=1))
    chats, tags = [], []

    def serve(request):
        raw = response_for(request.url.path)
        if request.url.path == "/api/tags":
            tags.append(True)
        if (phase == "identity" and request.url.path == "/api/version") or (
            phase == "post_identity" and request.url.path == "/api/tags" and len(tags) == 2
        ):
            return httpx.Response(
                500,
                json={
                    "model": "fixture-model",
                    "prompt_eval_count": 999,
                    "eval_count": 999,
                    "error": PRIVATE,
                },
            )
        if request.url.path == "/api/chat":
            chats.append(True)
            raw.update(prompt_eval_count=100, eval_count=20)
            raw["message"] = {"role": "assistant", "content": "", "tool_calls": [finish()]}
            if phase == "validation":
                raw["done_reason"] = "length"
        return httpx.Response(200, json=raw)

    runner.transport = httpx.MockTransport(serve)
    result = await runner.propose("task:tools", "owner:tools")
    assert result.calls[0]["provider_failure"]["phase"] == phase
    assert result.usage.input_tokens == (0 if phase == "identity" else 100)
    assert result.usage.output_tokens == (0 if phase == "identity" else 20)
    assert len(chats) == (0 if phase == "identity" else 1) and result.finish is None
    if phase == "validation":
        assert result.calls[0]["provider_failure"]["category"] == "completion_truncated"


@pytest.mark.asyncio
@pytest.mark.parametrize("framework", [False, True])
@pytest.mark.parametrize("post_identity", [False, True])
async def test_fixed_and_framework_error_envelopes_retain_known_usage(
    setup_model, framework, post_identity
):
    from integration.test_model_transport import response_for as fixed_response

    from research_assistant.adapters.langchain_model import LangChainModelAdapter

    _, ledger, packet, counter = setup_model
    chats = []
    tags = []

    def serve(request):
        if request.url.path == "/api/tags":
            tags.append(True)
        if request.url.path == "/api/chat":
            chats.append(request)
        if (not post_identity and request.url.path == "/api/chat") or (
            post_identity and request.url.path == "/api/tags" and len(tags) == 2
        ):
            return httpx.Response(
                500,
                json={
                    "model": "fixture-model",
                    "prompt_eval_count": 100,
                    "eval_count": 20,
                    "error": PRIVATE,
                },
            )
        return httpx.Response(200, json=fixed_response(request.url.path))

    adapter_type = LangChainModelAdapter if framework else ModelAdapter
    adapter = adapter_type(
        Settings(model_tag="fixture-model", expected_model_digest="0" * 64),
        counter=counter,
        transport=httpx.MockTransport(serve),
        qualification_mode=True,
    )
    with pytest.raises(ModelError, match="model_http_error") as caught:
        await adapter.generate(packet, ledger, "task:1", "owner:1")
    usage = ledger.usage("task:1", "owner:1")
    assert len(chats) == 1 and usage.input_tokens == 100 and usage.output_tokens == 20
    assert usage.unresolved == 0 and PRIVATE not in caught.value.diagnostic.model_dump_json()
    assert caught.value.diagnostic.phase == ("post_identity" if post_identity else "chat")


@pytest.mark.asyncio
@pytest.mark.parametrize("invalid", ["input", "output"])
async def test_validation_retains_the_other_valid_counter(setup, invalid):
    runner, _, replies, _, configure, mutate, _ = setup
    configure(RootLimits(max_model_calls=1))
    replies.append([finish()])
    mutate[0] = lambda raw: raw.update(
        {"prompt_eval_count" if invalid == "input" else "eval_count": True}
    )
    result = await runner.propose("task:tools", "owner:tools")
    assert result.stop_code == "invalid_model_usage" and result.usage.unresolved == 1
    failure = result.calls[0]["provider_failure"]
    assert failure["category"] == "usage_invalid" and failure["phase"] == "validation"
    assert (failure["reported_input"], failure["reported_output"]) == (
        (None, 20) if invalid == "input" else (100, None)
    )


@pytest.mark.asyncio
async def test_free_form_diagnostic_cannot_be_exported_as_safe_trace(setup):
    from research_assistant.agent_evidence import verify_trace
    from research_assistant.budgets import BudgetLedger
    from research_assistant.evidence import EvidenceError

    runner, service, replies, _, configure, _, _ = setup
    configure(RootLimits(max_model_calls=1))
    replies.append([finish()])
    result = await runner.propose("task:tools", "owner:tools")
    call = result.calls[0].copy()
    call["provider_failure"] = {"phase": "chat", "category": PRIVATE}
    changed = result.model_copy(update={"calls": (call,)})
    with service.store.transaction() as connection:
        reservations = BudgetLedger(service.store)._reservations(connection, "task:tools")
    with pytest.raises(EvidenceError, match="agent_trace_integrity"):
        verify_trace(
            changed,
            service.store.get_task("task:tools", "owner:tools"),
            service.store.get_manifest(service.context.corpus_id),
            reservations,
        )


@pytest.mark.asyncio
async def test_stream_bound_stops_before_reading_an_entire_error_body(setup_model):
    _, _, packet, counter = setup_model
    produced = []

    class Stream(httpx.AsyncByteStream):
        async def __aiter__(self):
            for i in range(20):
                produced.append(i)
                yield b"x" * 65536

    adapter = ModelAdapter(
        Settings(model_tag="fixture-model", expected_model_digest="0" * 64),
        counter=counter,
        transport=httpx.MockTransport(
            lambda r: httpx.Response(
                500, stream=Stream(), headers={"content-type": "application/json"}
            )
        ),
        qualification_mode=True,
    )
    async with adapter.client(1) as client:
        with pytest.raises(ModelError) as caught:
            await adapter._json(client, "POST", "/api/chat", wire=packet.wire_json)
    assert len(produced) == 5 and caught.value.diagnostic.payload_state == "too_large"
    assert caught.value.diagnostic.reported_input is None


@pytest.mark.asyncio
async def test_transport_exception_keeps_only_safe_phase_and_category(setup_model):
    _, _, packet, counter = setup_model

    def timeout(request):
        raise httpx.ReadTimeout(PRIVATE)

    adapter = ModelAdapter(
        Settings(model_tag="fixture-model", expected_model_digest="0" * 64),
        counter=counter,
        transport=httpx.MockTransport(timeout),
        qualification_mode=True,
    )
    async with adapter.client(1) as client:
        with pytest.raises(ModelError) as caught:
            await adapter._json(client, "POST", "/api/chat", wire=packet.wire_json)
    d = caught.value.diagnostic
    assert d.category == "transport" and d.http_status is None and d.phase == "chat"
    assert PRIVATE not in d.model_dump_json() + str(caught.value)


@pytest.mark.asyncio
async def test_cancelled_error_call_keeps_usage_without_publication(setup):
    from research_assistant.storage import StorageError

    runner, service, _, _, configure, _, _ = setup
    configure(RootLimits(max_model_calls=1))

    def serve(request):
        if request.url.path == "/api/chat":
            service.store.transition_task("task:tools", "owner:tools", "cancelled")
            return httpx.Response(
                500,
                json={
                    "model": "fixture-model",
                    "prompt_eval_count": 100,
                    "eval_count": 20,
                    "error": PRIVATE,
                },
            )
        return httpx.Response(200, json=response_for(request.url.path))

    runner.transport = httpx.MockTransport(serve)
    with pytest.raises(StorageError, match="task_inactive"):
        await runner.execute("task:tools", "owner:tools")
    assert service.store.get_task("task:tools", "owner:tools").report_hash is None
    usage = service.ledger.usage("task:tools", "owner:tools")
    assert usage.input_tokens == 100 and usage.output_tokens == 20 and usage.unresolved == 0


@pytest.mark.asyncio
async def test_200_error_envelope_cannot_masquerade_as_a_valid_finish(setup):
    runner, _, replies, _, configure, mutate, _ = setup
    configure(RootLimits(max_model_calls=1))
    replies.append([finish()])
    mutate[0] = lambda raw: raw.update(error=PRIVATE)
    result = await runner.propose("task:tools", "owner:tools")
    assert result.finish is None and result.stop_code == "model_provider_error"
    assert result.usage.input_tokens == 100 and result.usage.output_tokens == 20
    assert result.calls[0]["provider_failure"]["category"] == "provider_error"
    assert PRIVATE not in result.model_dump_json()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "message,kind,detail",
    [
        ("failed to parse JSON: unexpected end of JSON input", "json_parse", "unexpected_eof"),
        (
            "failed to parse JSON: invalid character '<' " + PRIVATE,
            "json_parse",
            "invalid_character",
        ),
        (
            "failed to parse JSON: json: cannot unmarshal string " + PRIVATE,
            "json_parse",
            "type_mismatch",
        ),
        (
            "error parsing tool call: unexpected end of JSON input",
            "tool_call_parse",
            "unexpected_eof",
        ),
        (
            "error parsing tool call: raw='" + PRIVATE + "', err=unexpected end of JSON input",
            "tool_call_parse",
            None,
        ),
        ("Error rendering prompt with jinja template: " + PRIVATE, "template_render", None),
        ("invalid character '<' " + PRIVATE, "json_parse", "invalid_character"),
        (PRIVATE + " failed to parse JSON: unexpected end of JSON input", None, None),
        ("unrecognized provider error " + PRIVATE, None, None),
        ({"error": "failed to parse JSON: " + PRIVATE}, None, None),
        (" " * 256 + "failed to parse JSON: unexpected end of JSON input", None, None),
        ("error parsing tool call: " + PRIVATE * 4000, "tool_call_parse", None),
    ],
)
async def test_bounded_reported_error_kind_never_retains_suffix(setup_model, message, kind, detail):
    _, _, packet, counter = setup_model
    adapter = ModelAdapter(
        Settings(model_tag="fixture-model", expected_model_digest="0" * 64),
        counter=counter,
        transport=httpx.MockTransport(lambda r: httpx.Response(500, json={"error": message})),
        qualification_mode=True,
    )
    async with adapter.client(1) as client:
        with pytest.raises(ModelError) as caught:
            await adapter._json(client, "POST", "/api/chat", wire=packet.wire_json)
    d = caught.value.diagnostic
    assert d.reported_error_kind == kind and d.reported_json_error == detail
    assert d.category == "http_server_error" and d.reported_input is None
    assert PRIVATE not in d.model_dump_json() + str(caught.value)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "fault", ["identity", "post_identity", "wrong_model", "rejection", "oversize", "duplicate"]
)
async def test_error_kind_does_not_expand_to_ineligible_responses(setup_model, fault):
    _, _, packet, counter = setup_model
    body = {"error": "failed to parse JSON: unexpected end of JSON input"}
    if fault == "wrong_model":
        body["model"] = "other-model"
    response = httpx.Response(400 if fault == "rejection" else 500, json=body)
    if fault == "oversize":
        response = httpx.Response(500, json=body, headers={"content-length": "999999"})
    if fault == "duplicate":
        response = httpx.Response(
            500,
            content='{"error":"failed to parse JSON:","error":"other"}',
            headers={"content-type": "application/json"},
        )
    adapter = ModelAdapter(
        Settings(model_tag="fixture-model", expected_model_digest="0" * 64),
        counter=counter,
        transport=httpx.MockTransport(lambda r: response),
        qualification_mode=True,
    )
    route = "/api/version" if fault == "identity" else "/api/chat"
    async with adapter.client(1) as client:
        with pytest.raises(ModelError) as caught:
            await adapter._json(
                client,
                "GET" if fault == "identity" else "POST",
                route,
                wire=packet.wire_json,
                phase="post_identity" if fault == "post_identity" else None,
            )
    assert caught.value.diagnostic.reported_error_kind is None
    assert caught.value.diagnostic.reported_json_error is None


def test_kind_fields_are_optional_for_old_records_and_reject_contradictions():
    from research_assistant.adapters.model import ProviderFailure

    old = dict(
        phase="chat",
        route="/api/chat",
        http_status=500,
        category="http_server_error",
        payload_state="valid_object",
    )
    assert ProviderFailure.model_validate(old).reported_error_kind is None
    for change in [
        {"reported_error_kind": PRIVATE},
        {"reported_json_error": "unexpected_eof"},
        {"reported_error_kind": "template_render", "reported_json_error": "unexpected_eof"},
        {"reported_error_kind": "json_parse", "phase": "identity"},
        {"reported_error_kind": "json_parse", "payload_state": "unread"},
        {"reported_error_kind": "json_parse", "http_status": 400},
    ]:
        with pytest.raises(ValueError):
            ProviderFailure.model_validate(old | change)


@pytest.mark.asyncio
async def test_agent_kind_preserves_uncertain_charge_and_strict_saved_trace(setup):
    from research_assistant.agent_evidence import verify_trace
    from research_assistant.budgets import BudgetLedger

    runner, service, _, captured, configure, _, _ = setup
    configure(RootLimits(max_model_calls=1))

    def serve(request):
        if request.url.path != "/api/chat":
            return httpx.Response(200, json=response_for(request.url.path))
        captured.append(True)
        return httpx.Response(
            500, json={"error": "failed to parse JSON: invalid character '<' " + PRIVATE}
        )

    runner.transport = httpx.MockTransport(serve)
    result = await runner.propose("task:tools", "owner:tools")
    d = result.calls[0]["provider_failure"]
    assert (
        d["reported_error_kind"] == "json_parse" and d["reported_json_error"] == "invalid_character"
    )
    assert len(captured) == 1 and result.usage.unresolved == 1 and result.usage.output_tokens == 512
    assert result.usage.tool_attempts == 0 and PRIVATE not in result.model_dump_json()
    with service.store.transaction() as connection:
        records = BudgetLedger(service.store)._reservations(connection, "task:tools")
    verify_trace(
        result,
        service.store.get_task("task:tools", "owner:tools"),
        service.store.get_manifest(service.context.corpus_id),
        records,
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("framework", [False, True])
@pytest.mark.parametrize("status", [200, 500])
async def test_error_kind_preserves_fixed_sdk_counters_and_error_shielding(
    setup_model, framework, status
):
    from integration.test_model_transport import response_for as fixed_response

    from research_assistant.adapters.langchain_model import LangChainModelAdapter

    _, ledger, packet, counter = setup_model
    chats = []

    def serve(request):
        if request.url.path != "/api/chat":
            return httpx.Response(200, json=fixed_response(request.url.path))
        chats.append(True)
        return httpx.Response(
            status,
            json={
                "model": "fixture-model",
                "prompt_eval_count": 100,
                "eval_count": True,
                "error": "failed to parse JSON: unexpected end of JSON input " + PRIVATE,
            },
        )

    adapter = (LangChainModelAdapter if framework else ModelAdapter)(
        Settings(model_tag="fixture-model", expected_model_digest="0" * 64),
        counter=counter,
        transport=httpx.MockTransport(serve),
        qualification_mode=True,
    )
    with pytest.raises(ModelError) as caught:
        await adapter.generate(packet, ledger, "task:1", "owner:1")
    assert caught.value.diagnostic.reported_error_kind == "json_parse"
    assert caught.value.diagnostic.reported_json_error == "unexpected_eof"
    assert (
        len(chats) == 1
        and PRIVATE not in str(caught.value) + caught.value.diagnostic.model_dump_json()
    )
    usage = ledger.usage("task:1", "owner:1")
    assert (
        usage.input_tokens == 100
        and usage.unresolved == 1
        and usage.output_tokens == packet.output_limit
    )
