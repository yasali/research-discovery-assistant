"""Diagnostic sidecar fixtures; exact byte forwarding and no private error values."""

import importlib.util
import json
import sys
from pathlib import Path

import httpx
import pytest
from integration.test_model_transport import setup_model as setup_model

PRIVATE = "PRIVATE-SIDECAR-CANARY"


@pytest.fixture
def observer_module():
    path = Path(__file__).resolve().parents[2] / "scripts/provider_error_observer.py"
    spec = importlib.util.spec_from_file_location("rda_error_observer", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class Chunks(httpx.AsyncByteStream):
    def __init__(self, chunks, fail=False):
        self.chunks, self.fail, self.produced, self.closed = chunks, fail, [], 0

    async def __aiter__(self):
        for chunk in self.chunks:
            self.produced.append(chunk)
            yield chunk
        if self.fail:
            raise httpx.ReadError(PRIVATE)

    async def aclose(self):
        self.closed += 1


def response(stream, status=500, **headers):
    return httpx.Response(
        status, stream=stream, headers={"content-type": "application/json"} | headers
    )


@pytest.mark.asyncio
async def test_stream_is_lazy_and_forwards_exact_bytes_headers_status_and_close(observer_module):
    observer = observer_module.SafeErrorObserver("fixture-model")
    chunks = [b'{"error":', b'"Failed to parse arguments: invalid type"}']
    stream = Chunks(chunks)
    original = response(stream, **{"x-fixture": PRIVATE})
    headers = list(original.headers.raw)
    wrapped = observer.wrap(original, phase="agent")
    assert wrapped is original and not stream.produced and observer.records == ()
    iterator = wrapped.aiter_raw()
    assert await anext(iterator) == chunks[0] and stream.produced == [chunks[0]]
    assert observer.records == ()
    assert await anext(iterator) == chunks[1]
    with pytest.raises(StopAsyncIteration):
        await anext(iterator)
    assert wrapped.status_code == 500 and list(wrapped.headers.raw) == headers
    assert stream.closed == 1 and len(observer.records) == 1
    record = observer.records[0]
    assert record.payload_state == "valid_object" and record.error_node == "string"
    assert set(record.terms) >= {"parse", "arguments", "invalid", "type"}
    assert PRIVATE not in record.model_dump_json()


@pytest.mark.parametrize(
    "body,node,path,structured,exception",
    [
        ({"error": "Failed to parse arguments " + PRIVATE}, "string", "error", None, None),
        (
            {
                "error": {
                    "message": "[json.exception.type_error.302] type must be string, but is array "
                    + PRIVATE,
                    "type": "server_error",
                    "code": 500,
                }
            },
            "object",
            "error.message",
            "server_error",
            "json_type_302",
        ),
        ({"message": "Invalid grammar " + PRIVATE}, "missing", "message", None, None),
        ({"detail": "Unexpected end " + PRIVATE}, "missing", "detail", None, None),
        ({"error": [PRIVATE]}, "array", "none", None, None),
        ({"error": True}, "boolean", "none", None, None),
        ({"error": 10}, "number", "none", None, None),
        ({"error": None}, "null", "none", None, None),
        ({PRIVATE: PRIVATE}, "missing", "none", None, None),
    ],
)
def test_shapes_and_fixed_exception_identifiers_do_not_retain_values(
    observer_module, body, node, path, structured, exception
):
    record = observer_module.inspect_envelope(
        json.dumps(body).encode(), status=500, phase="agent", model_tag="fixture-model"
    )
    assert record.error_node == node and record.message_path == path
    assert record.structured_type == structured and record.exception_code == exception
    assert PRIVATE not in record.model_dump_json()


@pytest.mark.parametrize(
    "model,binding", [(None, "absent"), ("fixture-model", "matching"), (PRIVATE, "different")]
)
def test_model_binding_is_an_enum_not_an_identity_or_counter_grant(observer_module, model, binding):
    body = {"error": "Invalid JSON " + PRIVATE}
    if model is not None:
        body["model"] = model
    record = observer_module.inspect_envelope(
        json.dumps(body).encode(), status=500, phase="agent", model_tag="fixture-model"
    )
    assert record.model_binding == binding and PRIVATE not in record.model_dump_json()
    assert "reported_input" not in record.model_dump()


@pytest.mark.parametrize(
    "raw", [b'{"error":1,"error":2}', b'{"error":NaN}', b'{"error":1e999}', b"{", b"\xff", b"[]"]
)
def test_invalid_json_and_nonobject_envelopes_are_not_scanned(observer_module, raw):
    record = observer_module.inspect_envelope(
        raw, status=500, phase="agent", model_tag="fixture-model"
    )
    assert record.payload_state in {"invalid_json", "not_object"}
    assert record.error_node is None and not record.terms


@pytest.mark.parametrize(
    "message",
    [
        PRIVATE + " Invalid JSON",
        'Error: raw="' + PRIVATE + ' invalid grammar"',
        'Error: "' + PRIVATE + ' invalid grammar"',
        "Error: <think>" + PRIVATE + " invalid grammar",
    ],
)
def test_private_or_raw_output_suffix_is_not_interpreted_as_backend_framing(
    observer_module, message
):
    record = observer_module.inspect_envelope(
        json.dumps({"error": message}).encode(),
        status=500,
        phase="agent",
        model_tag="fixture-model",
    )
    assert not {"invalid", "grammar"} & set(record.terms)
    assert PRIVATE not in record.model_dump_json()


@pytest.mark.asyncio
@pytest.mark.parametrize("mode", ["oversize", "encoding", "html", "interrupt", "closed_early"])
async def test_bounded_observation_never_changes_delivery_or_raises_a_new_error(
    observer_module, mode
):
    observer = observer_module.SafeErrorObserver("fixture-model")
    chunks = (
        [b"x" * 65536 for _ in range(6)]
        if mode == "oversize"
        else [b'{"error":"Invalid ', PRIVATE.encode() + b'"}']
    )
    stream = Chunks(chunks, fail=mode == "interrupt")
    headers = (
        {"content-encoding": "gzip"}
        if mode == "encoding"
        else {"content-type": "text/html"}
        if mode == "html"
        else {}
    )
    wrapped = observer.wrap(response(stream, **headers), phase="agent")
    if mode == "closed_early":
        iterator = wrapped.aiter_raw()
        assert await anext(iterator) == chunks[0]
        await wrapped.aclose()
    elif mode == "interrupt":
        with pytest.raises(httpx.ReadError):
            await wrapped.aread()
        await wrapped.aclose()
    else:
        assert b"".join([chunk async for chunk in wrapped.aiter_raw()]) == b"".join(chunks)
    assert len(observer.records) == 1
    assert (
        observer.records[0].payload_state
        == {
            "oversize": "too_large",
            "encoding": "unsupported_encoding",
            "html": "unsupported_content_type",
            "interrupt": "interrupted",
            "closed_early": "interrupted",
        }[mode]
    )
    assert PRIVATE not in observer.records[0].model_dump_json()
    assert observer.buffered_bytes == 0


@pytest.mark.asyncio
async def test_success_is_not_observed_and_record_storage_is_bounded(observer_module):
    observer = observer_module.SafeErrorObserver("fixture-model", max_records=2)
    success = response(Chunks([b'{"message":"' + PRIVATE.encode() + b'"}']), status=200)
    assert observer.wrap(success, phase="agent") is success
    await success.aread()
    assert observer.records == ()
    for _ in range(3):
        r = observer.wrap(response(Chunks([b'{"error":"Invalid JSON"}'])), phase="agent")
        await r.aread()
    assert len(observer.records) == 2 and observer.records_truncated
    assert observer.buffered_bytes == 0


@pytest.mark.asyncio
@pytest.mark.parametrize("size", ["999999", "not-a-number", "²", "999999999999999"])
async def test_bad_length_is_diagnostic_only_and_does_not_read_body(observer_module, size):
    observer = observer_module.SafeErrorObserver("fixture-model")
    stream = Chunks([PRIVATE.encode()])
    r = httpx.Response(
        500,
        stream=stream,
        headers=[(b"content-type", b"application/json"), (b"content-length", size.encode("utf-8"))],
    )
    assert observer.wrap(r, phase="agent") is r and not stream.produced
    assert observer.records[0].payload_state == "too_large"
    assert r.headers["content-length"] == size
    await r.aclose()


@pytest.mark.asyncio
async def test_double_wrap_and_diagnostic_failure_do_not_change_delivery(
    observer_module, monkeypatch
):
    observer = observer_module.SafeErrorObserver("fixture-model")
    raw = b'{"error":"Invalid JSON"}'
    stream = Chunks([raw])
    r = observer.wrap(response(stream), phase="agent")
    wrapped_stream = r.stream
    assert observer.wrap(r, phase="agent").stream is wrapped_stream

    def failed(_record):
        raise OSError(PRIVATE)

    monkeypatch.setattr(observer, "_emit", failed)
    assert await r.aread() == raw
    assert observer.inspection_failed and observer.records == () and observer.buffered_bytes == 0
    assert stream.closed == 1


def test_already_consumed_response_does_not_get_reinterpreted(observer_module):
    observer = observer_module.SafeErrorObserver("fixture-model")
    r = httpx.Response(500, json={"error": PRIVATE})
    assert observer.wrap(r, phase="agent") is r
    assert observer.records[0].payload_state == "already_consumed"
    assert observer.records[0].error_node is None


def test_import_does_not_provision_or_contact_a_provider(observer_module, monkeypatch):
    import runpy
    import socket
    import subprocess

    def denied(*args, **kwargs):
        pytest.fail("passive observer import performed work")

    monkeypatch.setattr(Path, "mkdir", denied)
    monkeypatch.setattr(socket.socket, "connect", denied)
    monkeypatch.setattr(subprocess, "Popen", denied)
    runpy.run_path(str(Path(observer_module.__file__)))


@pytest.mark.asyncio
@pytest.mark.parametrize("partial", [False, True])
async def test_sidecar_preserves_normal_adapter_usage_and_error_shielding(
    observer_module, setup_model, partial
):
    from integration.test_model_transport import response_for

    from research_assistant.adapters.model import ModelAdapter, ModelError
    from research_assistant.config import Settings

    _, ledger, packet, counter = setup_model
    observer = observer_module.SafeErrorObserver("fixture-model")
    chats = []

    def serve(req):
        if req.url.path != "/api/chat":
            return httpx.Response(200, json=response_for(req.url.path))
        chats.append(req.content)
        raw = json.dumps(
            {
                "model": "fixture-model",
                "prompt_eval_count": 100,
                "eval_count": True if partial else 20,
                "error": {
                    "message": "[json.exception.type_error.302] type must be string, but is array "
                    + PRIVATE,
                    "type": "server_error",
                    "code": 500,
                },
            }
        ).encode()
        return observer.wrap(response(Chunks([raw])), phase="agent")

    adapter = ModelAdapter(
        Settings(model_tag="fixture-model", expected_model_digest="0" * 64),
        counter=counter,
        transport=httpx.MockTransport(serve),
        qualification_mode=True,
    )
    with pytest.raises(ModelError, match="model_http_error") as caught:
        await adapter.generate(packet, ledger, "task:1", "owner:1")
    usage = ledger.usage("task:1", "owner:1")
    assert chats == [packet.wire_json.encode()]
    assert usage.input_tokens == 100 and usage.output_tokens == (
        packet.output_limit if partial else 20
    )
    assert usage.unresolved == int(partial)
    assert observer.records[0].exception_code == "json_type_302"
    assert PRIVATE not in observer.records[0].model_dump_json() + str(caught.value)


@pytest.mark.parametrize(
    "message,expected",
    [
        ("map::at", "cpp_map_at"),
        ("map::at: key not found", "cpp_map_at"),
        ("unordered_map::at", "cpp_map_at"),
        ("stoi", "cpp_string_conversion"),
        ("std::bad_alloc", "cpp_allocation"),
        ("vector::_M_range_check: " + PRIVATE, "cpp_vector_range"),
        ("basic_string::substr: " + PRIVATE, "cpp_string_range"),
        ("\n\t[json.exception.type_error.302] type must be string " + PRIVATE, "json_type_302"),
    ],
)
def test_fixed_scalar_labels_and_bounded_whitespace(observer_module, message, expected):
    record = observer_module.inspect_envelope(
        json.dumps({"error": message}).encode(),
        status=500,
        phase="agent",
        model_tag="fixture-model",
    )
    assert record.exception_code == expected
    assert PRIVATE not in record.model_dump_json()


def test_exact_scalar_cannot_gain_a_private_suffix_or_exceed_bound(observer_module):
    for message in ["map::at" + PRIVATE, " " * 256 + "map::at"]:
        record = observer_module.inspect_envelope(
            json.dumps({"error": message}).encode(),
            status=500,
            phase="agent",
            model_tag="fixture-model",
        )
        assert record.exception_code is None and PRIVATE not in record.model_dump_json()


def test_one_encoded_error_object_is_classified_without_text(observer_module):
    inside = {
        "error": {
            "message": "[json.exception.type_error.302] type must be string, but is array "
            + PRIVATE,
            "type": "server_error",
            "code": 500,
        }
    }
    record = observer_module.inspect_envelope(
        json.dumps({"error": json.dumps(inside)}).encode(),
        status=500,
        phase="agent",
        model_tag="fixture-model",
    )
    assert record.message_form == "json_object_string"
    assert record.encoded.error_node == "object" and record.encoded.message_path == "error.message"
    assert record.encoded.exception_code == "json_type_302"
    assert record.encoded.structured_type == "server_error"
    assert PRIVATE not in record.model_dump_json()


@pytest.mark.parametrize("inside", ['{"error":1,"error":2}', '{"error":NaN}', '{"error":1e999}'])
def test_invalid_wrapped_json_is_not_interpreted(observer_module, inside):
    record = observer_module.inspect_envelope(
        json.dumps({"error": inside}).encode(), status=500, phase="agent", model_tag="fixture-model"
    )
    assert record.message_form == "json_invalid_string" and record.encoded is None


def test_encoded_inspection_is_exactly_one_layer(observer_module):
    inner = {"error": json.dumps({"error": "Invalid grammar " + PRIVATE})}
    record = observer_module.inspect_envelope(
        json.dumps({"error": json.dumps(inner)}).encode(),
        status=500,
        phase="agent",
        model_tag="fixture-model",
    )
    assert record.encoded.error_node == "string" and not record.encoded.terms
    assert not hasattr(record.encoded, "encoded") and PRIVATE not in record.model_dump_json()


def test_old_v1_sidecar_metadata_still_validates(observer_module):
    record = observer_module.EnvelopeShape.model_validate(
        {
            "schema_version": "diagnostic-error-envelope-v1",
            "phase": "agent",
            "status": 500,
            "payload_state": "valid_object",
            "error_node": "string",
        }
    )
    assert record.encoded is None and record.message_form is None


@pytest.mark.parametrize(
    "message,code,fault",
    [
        (
            'llama-server returned invalid tool call arguments for "ModelComparison": '
            "unexpected end of JSON input",
            "native_tool_arguments_invalid",
            "unexpected_eof",
        ),
        (
            '\n\tllama-server returned invalid tool call arguments for "'
            + PRIVATE
            + ' template": unexpected end of JSON input',
            "native_tool_arguments_invalid",
            "unexpected_eof",
        ),
        ("llama-server chat error: " + PRIVATE, "native_chat_error", None),
        (
            'llama-server returned invalid tool call arguments for "<think>'
            + PRIVATE
            + '": unexpected end of JSON input',
            "native_tool_arguments_invalid",
            None,
        ),
        (
            'llama-server returned invalid tool call arguments for "x": invalid character '
            + PRIVATE,
            "native_tool_arguments_invalid",
            None,
        ),
    ],
)
def test_source_derived_native_error_sites_are_fixed_private_free_metadata(
    observer_module, message, code, fault
):
    record = observer_module.inspect_envelope(
        json.dumps({"error": message}).encode(),
        status=500,
        phase="agent",
        model_tag="fixture-model",
    )
    assert record.schema_version == "diagnostic-error-envelope-v3"
    assert record.exception_code == code and record.json_fault == fault
    assert PRIVATE not in record.model_dump_json() and "template" not in record.terms


@pytest.mark.parametrize(
    "message",
    [
        'llama-server returned invalid tool call arguments for "x": unexpected end of JSON input '
        + PRIVATE,
        'llama-server returned invalid tool call arguments for "'
        + PRIVATE
        + ": unexpected end of JSON input",
        " " * 256
        + 'llama-server returned invalid tool call arguments for "x": unexpected end of JSON input',
        'llama-server-evil returned invalid tool call arguments for "x": '
        "unexpected end of JSON input",
        PRIVATE + ' llama-server returned invalid tool call arguments for "x": '
        "unexpected end of JSON input",
    ],
)
def test_native_fault_does_not_survive_suffix_lookalike_or_bounds(observer_module, message):
    record = observer_module.inspect_envelope(
        json.dumps({"error": message}).encode(),
        status=500,
        phase="agent",
        model_tag="fixture-model",
    )
    assert record.json_fault is None and PRIVATE not in record.model_dump_json()
    if message.startswith("llama-server-evil") or message.startswith(PRIVATE):
        assert record.exception_code is None and not record.terms


def test_v2_metadata_still_validates_without_native_fault(observer_module):
    record = observer_module.EnvelopeShape.model_validate(
        dict(
            schema_version="diagnostic-error-envelope-v2",
            phase="agent",
            status=500,
            payload_state="valid_object",
        )
    )
    assert record.json_fault is None


def test_unescaped_control_in_function_slot_is_not_a_native_eof_fault(observer_module):
    message = (
        'llama-server returned invalid tool call arguments for "bad\nname": '
        "unexpected end of JSON input"
    )
    record = observer_module.inspect_envelope(
        json.dumps({"error": message}).encode(),
        status=500,
        phase="agent",
        model_tag="fixture-model",
    )
    assert record.json_fault is None


def test_encoded_native_error_keeps_one_layer_and_discards_quoted_name(observer_module):
    message = (
        'llama-server returned invalid tool call arguments for "'
        + PRIVATE
        + '": unexpected end of JSON input'
    )
    record = observer_module.inspect_envelope(
        json.dumps({"error": json.dumps({"error": message})}).encode(),
        status=500,
        phase="agent",
        model_tag="fixture-model",
    )
    assert record.json_fault is None and record.encoded.json_fault == "unexpected_eof"
    assert record.encoded.exception_code == "native_tool_arguments_invalid"
    assert PRIVATE not in record.model_dump_json() and not hasattr(record.encoded, "encoded")
