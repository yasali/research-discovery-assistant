"""Passive diagnostic sidecar. No CLI, requests, provisioning, or raw-error retention."""

import json
import math
import re
from collections.abc import AsyncIterator
from typing import Any, Literal, get_args

import httpx
from pydantic import Field

from research_assistant.acquisition import _json_object, _reject_constant
from research_assistant.contracts import Record

LIMIT = 262_144
Phase = Literal["counter", "agent", "fixture"]
Node = Literal["missing", "null", "string", "object", "array", "number", "boolean"]
KnownField = Literal[
    "error",
    "message",
    "detail",
    "code",
    "type",
    "status",
    "model",
    "prompt_eval_count",
    "eval_count",
    "error_code",
]
BackendTerm = Literal[
    "error",
    "failed",
    "failure",
    "invalid",
    "unexpected",
    "unsupported",
    "cannot",
    "exception",
    "parsing",
    "parse",
    "json",
    "grammar",
    "schema",
    "template",
    "argument",
    "arguments",
    "object",
    "array",
    "string",
    "null",
    "number",
    "boolean",
    "integer",
    "type",
    "mismatch",
    "expected",
    "input",
    "output",
    "length",
    "limit",
    "context",
    "memory",
    "allocate",
    "allocation",
    "terminated",
    "exit",
    "status",
    "runner",
    "backend",
    "response",
    "generation",
    "incomplete",
    "end",
    "eof",
    "tool",
    "call",
    "rendering",
    "render",
    "value",
    "syntax",
    "server",
    "process",
    "key",
    "keys",
    "map",
    "missing",
    "unmarshal",
    "must",
    "exceeds",
    "token",
    "tokens",
]
VOCABULARY = frozenset(get_args(BackendTerm))
KNOWN_FIELDS = frozenset(get_args(KnownField))
STRUCTURED_TYPES = frozenset(
    {
        "server_error",
        "invalid_request_error",
        "internal_error",
        "invalid_json",
        "context_length_exceeded",
        "type_error",
        "schema_error",
    }
)


class EncodedFields(Record):
    known_fields: tuple[KnownField, ...] = ()
    other_field_count: int | None = Field(default=None, ge=0)
    error_node: Node | None = None
    message_path: Literal["error", "error.message", "message", "detail", "none"] = "none"
    model_binding: Literal["absent", "matching", "different"] | None = None
    code_matches_status: bool | None = None
    structured_type: (
        Literal[
            "server_error",
            "invalid_request_error",
            "internal_error",
            "invalid_json",
            "context_length_exceeded",
            "type_error",
            "schema_error",
        ]
        | None
    ) = None
    exception_code: (
        Literal[
            "json_type_302",
            "json_parse_101",
            "json_range_403",
            "cpp_map_at",
            "cpp_string_conversion",
            "cpp_allocation",
            "cpp_vector_range",
            "cpp_string_range",
            "native_tool_arguments_invalid",
            "native_chat_error",
        ]
        | None
    ) = None
    terms: tuple[BackendTerm, ...] = Field(default=(), max_length=64)
    json_fault: Literal["unexpected_eof"] | None = None


class EnvelopeShape(EncodedFields):
    schema_version: Literal[
        "diagnostic-error-envelope-v1",
        "diagnostic-error-envelope-v2",
        "diagnostic-error-envelope-v3",
    ] = "diagnostic-error-envelope-v3"
    phase: Phase
    status: int = Field(ge=100, le=599)
    payload_state: Literal[
        "valid_object",
        "not_object",
        "invalid_json",
        "too_large",
        "unsupported_content_type",
        "unsupported_encoding",
        "interrupted",
        "already_consumed",
        "inspection_failed",
    ]
    message_form: Literal["empty", "text", "json_object_string", "json_invalid_string"] | None = (
        None
    )
    encoded: EncodedFields | None = None


def _node(value: object, present: bool) -> str:
    if not present:
        return "missing"
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, str):
        return "string"
    if isinstance(value, dict):
        return "object"
    if isinstance(value, list):
        return "array"
    return "number"


def _finite(value: str) -> float:
    number = float(value)
    if not math.isfinite(number):
        raise ValueError("nonfinite number")
    return number


def _framing(message: str) -> tuple[str | None, tuple[str, ...]]:
    prefix = message[:256].lstrip(" \t\r\n")
    scalars = {
        "map::at": "cpp_map_at",
        "map::at: key not found": "cpp_map_at",
        "unordered_map::at": "cpp_map_at",
        "stoi": "cpp_string_conversion",
        "std::bad_alloc": "cpp_allocation",
    }
    if len(message) <= 256 and prefix in scalars:
        return scalars[prefix], ()
    for marker, label in (
        ("vector::_M_range_check:", "cpp_vector_range"),
        ("basic_string::substr:", "cpp_string_range"),
    ):
        if prefix.startswith(marker):
            return label, ()
    if (
        re.match(
            r"^(?:error|failed|invalid|unexpected|cannot|unsupported|expected|exception|llama(?:-server)?|json)"
            r"(?:\s|:|\.)|^\[json\.exception\.",
            prefix,
            re.IGNORECASE,
        )
        is None
    ):
        return None, ()
    exception = None
    for marker, label in (
        ("llama-server returned invalid tool call arguments for ", "native_tool_arguments_invalid"),
        ("llama-server chat error: ", "native_chat_error"),
    ):
        if prefix.startswith(marker):
            exception = label
            break
    for marker, label in (
        ("[json.exception.type_error.302]", "json_type_302"),
        ("[json.exception.parse_error.101]", "json_parse_101"),
        ("[json.exception.out_of_range.403]", "json_range_403"),
    ):
        if prefix.startswith(marker):
            exception = label
            prefix = prefix[len(marker) :]
            break
    folded = prefix.casefold()
    stops = [
        folded.find(marker)
        for marker in (
            "raw=",
            "raw =",
            "raw:",
            "<think",
            "<analysis",
            "```",
            "response=",
            "content=",
        )
    ]
    prefix = prefix[: min((index for index in stops if index >= 0), default=len(prefix))]

    def quoted(match: re.Match[str]) -> str:
        value = match.group(0)[1:-1]
        return (
            value
            if value in {"array", "object", "string", "number", "boolean", "null", "integer"}
            else " "
        )

    prefix = re.sub(r"""(["'`])(?:\\.|(?!\1).)*\1""", quoted, prefix)
    unmatched = re.search(r"""["'`]""", prefix)
    if unmatched:
        prefix = prefix[: unmatched.start()]
    terms = tuple(sorted(set(re.findall(r"\b[a-z]+\b", prefix.casefold())) & VOCABULARY))
    return exception, terms


def _native_json_fault(message: str | None) -> str | None:
    if message is None or len(message) > 256:
        return None
    prefix = message.lstrip(" \t\r\n")
    if any(
        marker in prefix.casefold()
        for marker in (
            "raw=",
            "raw =",
            "raw:",
            "<think",
            "<analysis",
            "```",
            "response=",
            "content=",
        )
    ):
        return None
    if re.fullmatch(
        r'llama-server returned invalid tool call arguments for "'
        r'(?:[^"\\\x00-\x1f]|\\.){0,128}": unexpected end of JSON input',
        prefix,
    ):
        return "unexpected_eof"
    return None


def inspect_envelope(raw: bytes, *, status: int, phase: Phase, model_tag: str) -> EnvelopeShape:
    base: dict[str, Any] = {"phase": phase, "status": status, "payload_state": "valid_object"}
    if len(raw) > LIMIT:
        return EnvelopeShape.model_validate(base | {"payload_state": "too_large"})
    try:
        body = json.loads(
            raw,
            object_pairs_hook=_json_object,
            parse_constant=_reject_constant,
            parse_float=_finite,
        )
    except (ValueError, TypeError, RecursionError):
        return EnvelopeShape.model_validate(base | {"payload_state": "invalid_json"})
    if not isinstance(body, dict):
        return EnvelopeShape.model_validate(base | {"payload_state": "not_object"})
    fields, message = _fields(body, status=status, model_tag=model_tag)
    form = None if message is None else "text" if message else "empty"
    encoded = None
    if message is not None and message[:256].lstrip(" \t\r\n").startswith("{"):
        form = "json_invalid_string"
        try:
            wrapped = message.encode("utf-8")
            if len(wrapped) <= LIMIT:
                decoded = json.loads(
                    wrapped,
                    object_pairs_hook=_json_object,
                    parse_constant=_reject_constant,
                    parse_float=_finite,
                )
                if isinstance(decoded, dict):
                    encoded, _ = _fields(decoded, status=status, model_tag=model_tag)
                    form = "json_object_string"
        except (ValueError, TypeError, RecursionError):
            pass
    return EnvelopeShape.model_validate(
        base | fields.model_dump() | {"message_form": form, "encoded": encoded}
    )


def _fields(
    body: dict[str, Any], *, status: int, model_tag: str
) -> tuple[EncodedFields, str | None]:
    error = body.get("error")
    known = tuple(sorted(set(body) & KNOWN_FIELDS))
    nested = error if isinstance(error, dict) else {}
    message = None
    path = "none"
    for candidate, value in (
        ("error", error),
        ("error.message", nested.get("message")),
        ("message", body.get("message")),
        ("detail", body.get("detail")),
    ):
        if isinstance(value, str):
            message, path = value, candidate
            break
    type_value = nested.get("type", body.get("type"))
    code = nested.get("code", body.get("code"))
    exception, terms = _framing(message) if message is not None else (None, ())
    fields = EncodedFields.model_validate(
        {
            "known_fields": known,
            "other_field_count": len(body) - len(known),
            "error_node": _node(error, "error" in body),
            "message_path": path,
            "model_binding": "absent"
            if "model" not in body
            else "matching"
            if body["model"] == model_tag
            else "different",
            "code_matches_status": code == status if type(code) is int else None,
            "structured_type": type_value
            if isinstance(type_value, str) and type_value in STRUCTURED_TYPES
            else None,
            "exception_code": exception,
            "json_fault": _native_json_fault(message),
            "terms": terms,
        }
    )

    return fields, message


class SafeErrorObserver:
    def __init__(self, model_tag: str, *, max_records: int = 16):
        if (
            not model_tag.strip()
            or len(model_tag) > 256
            or type(max_records) is not int
            or not 1 <= max_records <= 32
        ):
            raise ValueError("invalid diagnostic bounds")
        self.model_tag, self.max_records = model_tag, max_records
        self._records: list[EnvelopeShape] = []
        self._streams: set[_ObservedStream] = set()
        self.records_truncated = False
        self.inspection_failed = False

    @property
    def records(self) -> tuple[EnvelopeShape, ...]:
        return tuple(self._records)

    @property
    def buffered_bytes(self) -> int:
        return sum(len(stream.raw) for stream in self._streams)

    def _emit(self, record: EnvelopeShape) -> None:
        if len(self._records) < self.max_records:
            self._records.append(record)
        else:
            self.records_truncated = True

    def wrap(self, response: httpx.Response, *, phase: Phase) -> httpx.Response:
        if not 400 <= response.status_code <= 599 or isinstance(response.stream, _ObservedStream):
            return response
        state = None
        if response.headers.get("content-type", "").split(";")[0] != "application/json":
            state = "unsupported_content_type"
        elif response.headers.get("content-encoding", "identity").lower() != "identity":
            state = "unsupported_encoding"
        elif (size := response.headers.get("content-length")) is not None and (
            not size.isascii() or not size.isdecimal() or len(size) > 10 or int(size) > LIMIT
        ):
            state = "too_large"
        elif response.is_stream_consumed:
            state = "already_consumed"
        if state:
            self._emit(
                EnvelopeShape.model_validate(
                    {"status": response.status_code, "phase": phase, "payload_state": state}
                )
            )
            return response
        stream = _ObservedStream(response.stream, self, response.status_code, phase)
        self._streams.add(stream)
        response.stream = stream
        return response


class _ObservedStream(httpx.AsyncByteStream):
    def __init__(
        self,
        inner: httpx.SyncByteStream | httpx.AsyncByteStream,
        observer: SafeErrorObserver,
        status: int,
        phase: Phase,
    ):
        if not isinstance(inner, httpx.AsyncByteStream):
            raise TypeError("async stream required")
        self.inner, self.observer, self.status, self.phase = inner, observer, status, phase
        self.raw = bytearray()
        self.too_large = False
        self.finished = False

    def _finish(self, state: str | None = None) -> None:
        if self.finished:
            return
        self.finished = True
        try:
            record = (
                EnvelopeShape.model_validate(
                    {"status": self.status, "phase": self.phase, "payload_state": state}
                )
                if state
                else inspect_envelope(
                    bytes(self.raw),
                    status=self.status,
                    phase=self.phase,
                    model_tag=self.observer.model_tag,
                )
            )
            self.observer._emit(record)
        except Exception:
            # The diagnostic must not turn an otherwise available provider response into
            # a transport failure, change accounting, or expose its own exception text.
            self.observer.inspection_failed = True
        finally:
            self.raw.clear()
            self.observer._streams.discard(self)

    async def __aiter__(self) -> AsyncIterator[bytes]:
        complete = False
        try:
            async for chunk in self.inner:
                if not self.too_large:
                    if len(self.raw) + len(chunk) <= LIMIT:
                        self.raw.extend(chunk)
                    else:
                        self.too_large = True
                        self.raw.clear()
                yield chunk
            complete = True
        finally:
            self._finish("interrupted" if not complete else "too_large" if self.too_large else None)

    async def aclose(self) -> None:
        self._finish("interrupted")
        await self.inner.aclose()
