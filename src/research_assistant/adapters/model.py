"""Bounded local Ollama calls share the host ledger; transport success is not research quality."""

import asyncio
import hashlib
import json
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Literal, Protocol, Self

import httpx
from pydantic import AwareDatetime, Field, ValidationError, model_validator

from research_assistant.acquisition import _json_object, _reject_constant, read_regular
from research_assistant.budgets import BudgetError, BudgetLedger, Outcome
from research_assistant.config import Settings
from research_assistant.contracts import ModelIdentity as ModelIdentity
from research_assistant.contracts import NonBlank, Record, Sha256, text_sha256
from research_assistant.evidence import (
    CURRENT_PACKING_VERSION,
    SYSTEM_INSTRUCTION,
    ModelComparison,
    PackedEvidence,
    TokenCounter,
)

ProviderErrorKind = Literal["tool_call_parse", "json_parse", "template_render"]
ProviderJSONError = Literal["unexpected_eof", "invalid_character", "type_mismatch"]


class ProviderFailure(Record):
    schema_version: Literal["provider-failure-v1"] = "provider-failure-v1"
    phase: Literal["identity", "chat", "post_identity", "validation"]
    route: Literal["/api/version", "/api/tags", "/api/show", "/api/chat"] | None = None
    http_status: int | None = Field(default=None, strict=True, ge=100, le=599)
    category: Literal[
        "http_rejection",
        "http_server_error",
        "provider_error",
        "unexpected_status",
        "transport",
        "content_type",
        "encoding",
        "response_size",
        "json",
        "completion_truncated",
        "completion_invalid",
        "usage_invalid",
        "usage_missing",
        "host_rejection",
    ]
    payload_state: Literal[
        "unread",
        "valid_object",
        "invalid_json",
        "too_large",
        "unsupported_content_type",
        "unsupported_encoding",
        "transport_interrupted",
    ] = "unread"
    reported_input: int | None = Field(default=None, strict=True, ge=0)
    reported_output: int | None = Field(default=None, strict=True, ge=0)
    reported_error_kind: ProviderErrorKind | None = None
    reported_json_error: ProviderJSONError | None = None

    @model_validator(mode="after")
    def reported_kind_context(self) -> Self:
        if self.reported_error_kind is None:
            if self.reported_json_error is not None:
                raise ValueError("JSON fault requires a reported error kind")
            return self
        if (
            self.phase != "chat"
            or self.route != "/api/chat"
            or self.payload_state != "valid_object"
            or not (
                self.http_status is not None
                and self.http_status >= 500
                and self.category == "http_server_error"
                or self.http_status == 200
                and self.category == "provider_error"
            )
            or self.reported_json_error is not None
            and self.reported_error_kind not in {"tool_call_parse", "json_parse"}
        ):
            raise ValueError("incompatible reported error context")
        return self


def _reported_error_kind(
    value: dict[str, Any] | None, *, phase: str, status: int | None, model_tag: str
) -> tuple[ProviderErrorKind | None, ProviderJSONError | None]:
    """Classify a bounded provider prefix; never return any part of its private suffix."""
    if (
        phase != "chat"
        or status is None
        or not (status == 200 or status >= 500)
        or value is None
        or "model" in value
        and value["model"] != model_tag
        or not isinstance(value.get("error"), str)
    ):
        return None, None
    prefix = value["error"][:256]
    kind: ProviderErrorKind | None = None
    families: tuple[tuple[str, ProviderErrorKind], ...] = (
        ("error parsing tool call:", "tool_call_parse"),
        ("failed to parse model-generated tool call:", "tool_call_parse"),
        ("failed to parse JSON:", "json_parse"),
        ("Error rendering prompt with jinja template:", "template_render"),
        ("error rendering prompt:", "template_render"),
    )
    for marker, family in families:
        if prefix.startswith(marker):
            kind = family
            prefix = prefix[len(marker) :].lstrip(" ")
            break
    detail: ProviderJSONError | None = None
    # Only an anchored JSON fault is meaningful here. In particular, do not search a
    # tool-parser raw-output string for error-like text authored by the model.
    faults: tuple[tuple[str, ProviderJSONError], ...] = (
        ("unexpected end of JSON input", "unexpected_eof"),
        ("invalid character ", "invalid_character"),
        ("json: cannot unmarshal ", "type_mismatch"),
    )
    for marker, fault in faults:
        if prefix.startswith(marker) and kind != "template_render":
            kind = kind or "json_parse"
            detail = fault
            break
    return kind, detail


class ModelError(RuntimeError):
    def __init__(
        self, code: str, *, retryable: bool = False, diagnostic: ProviderFailure | None = None
    ):
        self.code = code
        self.retryable = retryable
        self.diagnostic = diagnostic
        super().__init__(code)


class ModelCounter(TokenCounter, Protocol):
    @property
    def model_tag(self) -> str: ...
    @property
    def expected_digest(self) -> str: ...
    @property
    def profile_hash(self) -> str: ...
    @property
    def runtime_version(self) -> str: ...
    @property
    def template_hash(self) -> str: ...

    def validate_assets(self) -> None: ...


class Qualification(Record):
    checked_at: AwareDatetime
    identity: ModelIdentity
    counter_profile_hash: Sha256
    packing_version: NonBlank
    schema_hash: Sha256
    system_hash: Sha256
    probe_count: int = Field(ge=1, le=10)
    passed: bool
    purpose: str = "protocol_and_accounting_only_not_research_quality"


class ModelCallResult(Record):
    comparison: ModelComparison
    identity: ModelIdentity
    prompt_hash: Sha256
    response_hash: Sha256
    actual_input: int = Field(ge=0)
    actual_output: int = Field(ge=0)
    duration_seconds: float = Field(ge=0)
    response_json: str = Field(max_length=262_144)
    integration_observation: dict[str, Any] | None = None

    @model_validator(mode="after")
    def public_response_only(self) -> Self:
        if text_sha256(self.response_json) != self.response_hash or (
            ModelComparison.model_validate_json(self.response_json) != self.comparison
        ):
            raise ValueError("changed validated model response")
        return self


def schema_hash() -> str:
    return text_sha256(json.dumps(ModelComparison.model_json_schema(), sort_keys=True))


def _count(value: object) -> int | None:
    if value is None:
        return None
    if type(value) is not int or value < 0:
        raise ModelError("invalid_model_usage")
    return value


def _known_count(value: object) -> int | None:
    return value if type(value) is int and value >= 0 else None


@dataclass(frozen=True)
class ModelDispatch:
    payload: dict[str, Any]
    error: ModelError | BudgetError | asyncio.CancelledError | None = None
    observation: dict[str, Any] | None = None


class ModelAdapter:
    def __init__(
        self,
        settings: Settings,
        *,
        counter: ModelCounter,
        transport: httpx.AsyncBaseTransport | None = None,
        qualification_mode: bool = False,
    ) -> None:
        # Revalidate copied settings too; a transport never accepts arbitrary URLs or credentials.
        self.settings = Settings.model_validate(settings.model_dump())
        if (counter.model_tag, counter.expected_digest) != (
            self.settings.model_tag,
            self.settings.expected_model_digest,
        ):
            raise ModelError("model_profile_mismatch")
        self.counter = counter
        self.transport = transport
        self.qualification_mode = qualification_mode
        self.qualification_path = settings.data_dir / "models" / "research-qualification.json"

    def _qualification(self, packet: PackedEvidence) -> Qualification | None:
        if self.qualification_mode:
            return None  # Explicit host-only bootstrap for bounded public protocol probes.
        try:
            record = Qualification.model_validate_json(
                read_regular(self.qualification_path, 65_536)
            )
        except (ValueError, RuntimeError):
            raise ModelError("model_not_qualified") from None
        if (
            not record.passed
            or record.counter_profile_hash != self.counter.profile_hash
            or record.packing_version != packet.packing_version
            or record.schema_hash != schema_hash()
            or record.system_hash != text_sha256(SYSTEM_INSTRUCTION)
        ):
            raise ModelError("model_not_qualified")
        return record

    async def _json(
        self,
        client: httpx.AsyncClient,
        method: str,
        path: str,
        *,
        body: dict[str, Any] | None = None,
        wire: str | None = None,
        phase: Literal["identity", "chat", "post_identity", "validation"] | None = None,
    ) -> dict[str, Any]:
        if (method, path) not in {
            ("GET", "/api/version"),
            ("GET", "/api/tags"),
            ("POST", "/api/show"),
            ("POST", "/api/chat"),
        }:
            raise ModelError("unsupported_model_route")
        if phase is None:
            phase = "chat" if path == "/api/chat" else "identity"
        status: int | None = None

        def failure(
            code: str,
            category: Any,
            state: Any = "unread",
            value: dict[str, Any] | None = None,
        ) -> ModelError:
            if status is not None and status != 200:
                code = "model_http_error"
                category = (
                    "http_server_error"
                    if status >= 500
                    else "http_rejection"
                    if status >= 400
                    else "unexpected_status"
                )
            counts = (
                value
                if phase == "chat"
                and value is not None
                and value.get("model") == self.settings.model_tag
                else {}
            )
            reported_kind, json_fault = _reported_error_kind(
                value, phase=phase, status=status, model_tag=self.settings.model_tag
            )
            return ModelError(
                code,
                retryable=category == "transport" or (status is not None and status >= 500),
                diagnostic=ProviderFailure.model_validate(
                    {
                        "phase": phase,
                        "route": path,
                        "http_status": status,
                        "category": category,
                        "payload_state": state,
                        "reported_input": _known_count(counts.get("prompt_eval_count")),
                        "reported_output": _known_count(counts.get("eval_count")),
                        "reported_error_kind": reported_kind,
                        "reported_json_error": json_fault,
                    }
                ),
            )

        try:
            kwargs: dict[str, Any] = (
                {"content": wire.encode()} if wire is not None else {"json": body}
            )
            async with client.stream(method, path, **kwargs) as response:
                status = response.status_code
                if response.headers.get("content-type", "").split(";")[0] != "application/json":
                    raise failure(
                        "invalid_model_content_type", "content_type", "unsupported_content_type"
                    )
                if response.headers.get("content-encoding", "identity").lower() != "identity":
                    raise failure("unsupported_model_encoding", "encoding", "unsupported_encoding")
                size = response.headers.get("content-length")
                if size is not None and (
                    not size.isdigit() or len(size) > 10 or int(size) > 262_144
                ):
                    raise failure("model_response_too_large", "response_size", "too_large")
                raw = bytearray()
                async for chunk in response.aiter_bytes(chunk_size=65_536):
                    if len(raw) + len(chunk) > 262_144:
                        raise failure("model_response_too_large", "response_size", "too_large")
                    raw.extend(chunk)
            try:
                value = json.loads(
                    raw, object_pairs_hook=_json_object, parse_constant=_reject_constant
                )
                if not isinstance(value, dict):
                    raise ValueError("object required")
            except (ValueError, TypeError, RecursionError):
                raise failure("invalid_model_response", "json", "invalid_json") from None
            if status != 200:
                raise failure("model_http_error", "unexpected_status", "valid_object", value)
            if value.get("error") is not None:
                raise failure("model_provider_error", "provider_error", "valid_object", value)
            return value
        except (httpx.HTTPError, OSError):
            # Preserve transport classification even if a status arrived before interruption.
            error = failure("model_transport_error", "transport", "transport_interrupted")
            assert error.diagnostic is not None
            raise ModelError(
                "model_transport_error",
                retryable=True,
                diagnostic=error.diagnostic.model_copy(update={"category": "transport"}),
            ) from None

    def _tag(self, tags: dict[str, Any]) -> None:
        models = tags.get("models")
        if not isinstance(models, list) or len(models) > 1000:
            raise ModelError("model_identity_mismatch")
        matching = [
            item
            for item in models
            if isinstance(item, dict) and item.get("name") == self.settings.model_tag
        ]
        if len(matching) != 1 or matching[0].get("digest") != self.settings.expected_model_digest:
            raise ModelError("model_identity_mismatch")

    async def inspect_identity(self, client: httpx.AsyncClient) -> ModelIdentity:
        version = await self._json(client, "GET", "/api/version")
        self._tag(await self._json(client, "GET", "/api/tags"))
        shown = await self._json(
            client, "POST", "/api/show", body={"model": self.settings.model_tag, "verbose": False}
        )
        try:
            info = shown["model_info"]
            identity = ModelIdentity(
                model_tag=self.settings.model_tag,
                digest=self.settings.expected_model_digest,
                runtime_version=version["version"],
                template_hash=hashlib.sha256(shown["template"].encode()).hexdigest(),
                template_source=shown["template_source"],
                context_tokens=info["qwen3.context_length"],
                tokenizer_model=info["tokenizer.ggml.model"],
            )
            if (
                identity.runtime_version != self.counter.runtime_version
                or identity.template_hash != self.counter.template_hash
                or identity.template_source != "gguf_chat_template"
                or identity.tokenizer_model != "gpt2"
                or "completion" not in shown["capabilities"]
            ):
                raise ValueError("unqualified rendering identity")
            return identity
        except (ValueError, TypeError, KeyError, AttributeError):
            raise ModelError("model_identity_mismatch") from None

    def client(self, timeout: float) -> httpx.AsyncClient:
        return httpx.AsyncClient(
            base_url=self.settings.model_endpoint,
            timeout=httpx.Timeout(timeout, connect=min(3, timeout)),
            transport=self.transport,
            trust_env=False,
            follow_redirects=False,
            headers={"Content-Type": "application/json", "Accept-Encoding": "identity"},
        )

    async def generate(
        self,
        packet: PackedEvidence,
        ledger: BudgetLedger,
        task_id: str,
        owner_id: str,
        *,
        retry_of: str | None = None,
        operation_id: str | None = None,
    ) -> ModelCallResult:
        packet = PackedEvidence.model_validate(packet)
        if packet.packing_version != CURRENT_PACKING_VERSION:
            raise ModelError("legacy_evidence_read_only")
        if (
            packet.model_tag != self.settings.model_tag
            or packet.count_method != self.counter.name
            or packet.input_tokens != self.counter.count(packet.wire_json)
        ):
            raise ModelError("model_packet_mismatch")
        self.counter.validate_assets()
        admission = self._qualification(packet)
        task = ledger.store.get_task(task_id, owner_id)
        if task.request != packet.request:
            raise ModelError("task_packet_mismatch")
        operation = packet.producer_id if operation_id is None else operation_id
        ledger.reserve(
            task_id,
            owner_id,
            operation,
            "model",
            input_tokens=packet.input_tokens,
            output_tokens=packet.output_limit,
            retry_of=retry_of,
        )
        actual_input: int | None = 0
        actual_output: int | None = 0
        outcome: Outcome = "fatal_error"
        start = time.monotonic()
        try:
            timeout = min(90.0, ledger.remaining_seconds(task_id, owner_id))
            async with asyncio.timeout(timeout), self.client(timeout) as client:
                identity = await self.inspect_identity(client)
                if admission is not None and identity != admission.identity:
                    raise ModelError("model_not_qualified")
                ledger.observe_model_identity(task_id, owner_id, operation, identity)
                ledger.remaining_seconds(task_id, owner_id)  # No late/cancelled dispatch.
                actual_input = actual_output = (
                    None  # Once IO may start, missing usage stays charged.
                )
                dispatch = await self._dispatch_chat(
                    client, packet, lambda: ledger.remaining_seconds(task_id, owner_id)
                )
                response = dispatch.payload
                actual_input = _known_count(response.get("prompt_eval_count"))
                actual_output = _known_count(response.get("eval_count"))
                _count(response.get("prompt_eval_count"))
                _count(response.get("eval_count"))
                if dispatch.error is not None:
                    raise dispatch.error
                if actual_input is None or actual_output is None:
                    raise ModelError("model_usage_unavailable")
                if (
                    response.get("model") != self.settings.model_tag
                    or response.get("done") is not True
                ):
                    raise ModelError("invalid_model_completion")
                if response.get("done_reason") != "stop":
                    raise ModelError("model_output_truncated")
                message = response.get("message")
                if not isinstance(message, dict) or message.get("role") != "assistant":
                    raise ModelError("invalid_model_message")
                if message.get("thinking") or message.get("tool_calls"):
                    raise ModelError("unexpected_model_channel")
                text = message.get("content")
                if not isinstance(text, str):
                    raise ModelError("invalid_model_output")
                try:
                    comparison = ModelComparison.model_validate_json(text)
                except ValidationError:
                    raise ModelError("invalid_model_output") from None
                ledger.remaining_seconds(task_id, owner_id)
                self._tag(await self._json(client, "GET", "/api/tags", phase="post_identity"))
                result = ModelCallResult(
                    comparison=comparison,
                    identity=identity,
                    prompt_hash=packet.prompt_hash,
                    response_hash=text_sha256(text),
                    actual_input=actual_input,
                    actual_output=actual_output,
                    duration_seconds=time.monotonic() - start,
                    response_json=text,
                    integration_observation=dispatch.observation,
                )
                outcome = "ok"
        except TimeoutError:
            outcome = "retryable_error"
            raise ModelError("model_timeout", retryable=True) from None
        except ModelError as error:
            if (
                error.diagnostic is not None
                and error.diagnostic.phase == "chat"
                and error.diagnostic.route == "/api/chat"
            ):
                actual_input, actual_output = (
                    error.diagnostic.reported_input,
                    error.diagnostic.reported_output,
                )
            outcome = "retryable_error" if error.retryable else "fatal_error"
            raise
        finally:
            # Runs after cancellation too; observed usage is retained and unknown usage is not zero.
            ledger.reconcile(
                task_id,
                owner_id,
                operation,
                actual_input=actual_input,
                actual_output=actual_output,
                outcome=outcome,
            )
        ledger.remaining_seconds(task_id, owner_id)
        return result

    async def _dispatch_chat(
        self, client: httpx.AsyncClient, packet: PackedEvidence, check_active: Callable[[], float]
    ) -> ModelDispatch:
        check_active()
        return ModelDispatch(await self._json(client, "POST", "/api/chat", wire=packet.wire_json))
