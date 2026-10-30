"""Guarded two-message integration only; no agent tools/history or hosted tracing."""

import asyncio
import contextvars
import json
import math
from collections.abc import Awaitable, Callable
from importlib.metadata import version
from typing import Any

import httpx

from research_assistant.acquisition import _json_object, _reject_constant
from research_assistant.adapters.model import ModelAdapter, ModelDispatch, ModelError, _count
from research_assistant.budgets import BudgetError
from research_assistant.contracts import text_sha256
from research_assistant.evidence import PackedEvidence


def _decode(raw: bytes | str) -> dict[str, Any]:
    try:
        value = json.loads(raw, object_pairs_hook=_json_object, parse_constant=_reject_constant)
        if not isinstance(value, dict):
            raise ValueError()
        return value
    except (ValueError, RecursionError, UnicodeError):
        raise ModelError("framework_request_rejected") from None


def _canonical(value: object) -> str:
    return json.dumps(
        value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False
    )


class _DenySync(httpx.BaseTransport):
    def handle_request(self, request: httpx.Request) -> httpx.Response:
        raise ModelError("framework_sync_denied")


class _PacketTransport(httpx.AsyncBaseTransport):
    def __init__(
        self,
        packet: PackedEvidence,
        url: str,
        forward: Callable[[], Awaitable[dict[str, Any]]],
        check_active: Callable[[], float],
    ) -> None:
        self.packet, self.url, self.forward, self.check_active = (
            packet,
            httpx.URL(url),
            forward,
            check_active,
        )
        self.attempted = False
        self.forwarded = False
        self.raw: dict[str, Any] | None = None
        self.error: ModelError | BudgetError | None = None
        self.sdk_hash: str | None = None
        self.normalizations: list[str] = []

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        try:
            if self.attempted:
                raise ModelError("framework_duplicate_dispatch")
            self.attempted = True
            if request.method != "POST" or request.url != self.url:
                raise ModelError("framework_request_rejected")
            raw = bytearray()
            if not isinstance(request.stream, httpx.AsyncByteStream):
                raise ModelError("framework_request_rejected")
            async for chunk in request.stream:
                raw.extend(chunk)
                if len(raw) > 1_048_576:
                    raise ModelError("framework_request_rejected")
            self.sdk_hash = text_sha256(raw.decode())
            actual, expected = _decode(bytes(raw)), _decode(self.packet.wire_json)
            if "tools" in actual:
                if type(actual["tools"]) is not list or actual["tools"]:
                    raise ModelError("framework_request_rejected")
                actual.pop("tools")
                self.normalizations.append("empty_tools_removed")
            options = actual.get("options")
            if isinstance(options, dict) and "temperature" in options:
                value = options["temperature"]
                target = expected["options"]["temperature"]
                if type(value) not in (int, float) or not math.isfinite(value) or value != target:
                    raise ModelError("framework_request_rejected")
                if type(value) is not type(target):
                    options["temperature"] = target
                    self.normalizations.append("temperature_numeric_representation")
            if _canonical(actual) != _canonical(expected):
                raise ModelError("framework_request_rejected")
            self.check_active()
            self.forwarded = True
            self.raw = await self.forward()  # Sends host bytes/headers, never SDK credentials.
            if self.raw.get("model") != self.packet.model_tag or self.raw.get("done") is not True:
                raise ModelError("invalid_model_completion")
            if self.raw.get("done_reason") != "stop":
                raise ModelError("model_output_truncated")
            if (
                _count(self.raw.get("prompt_eval_count")) is None
                or _count(self.raw.get("eval_count")) is None
            ):
                raise ModelError("model_usage_unavailable")
            message = self.raw.get("message")
            if isinstance(message, dict) and (message.get("thinking") or message.get("tool_calls")):
                raise ModelError("unexpected_model_channel")
            if not isinstance(message, dict) or message.get("role") != "assistant":
                raise ModelError("invalid_model_message")
            if not isinstance(message.get("content"), str):
                raise ModelError("invalid_model_output")
            return httpx.Response(200, json=self.raw)
        except (ModelError, BudgetError) as error:
            self.error = error
            # Do not expose raw private channels or provider errors to SDK normalization.
            return httpx.Response(502, json={"error": "host_integration_rejected"})


class LangChainModelAdapter(ModelAdapter):
    async def _dispatch_chat(
        self, client: httpx.AsyncClient, packet: PackedEvidence, check_active: Callable[[], float]
    ) -> ModelDispatch:
        # Lazy imports/clients: importing the application and doctor remain passive.
        from langchain_ollama import ChatOllama
        from langsmith import tracing_context

        async def forward() -> dict[str, Any]:
            return await self._json(client, "POST", "/api/chat", wire=packet.wire_json)

        guard = _PacketTransport(
            packet, self.settings.model_endpoint + "/api/chat", forward, check_active
        )
        model = None
        error: ModelError | BudgetError | asyncio.CancelledError | None = None
        public_matches, usage_matches = False, False
        try:
            host = _decode(packet.wire_json)
            model = ChatOllama(
                model=packet.model_tag,
                base_url=self.settings.model_endpoint,
                reasoning=False,
                validate_model_on_init=False,
                disable_streaming=True,
                cache=False,
                callbacks=[],
                verbose=False,
                format=host["format"],
                temperature=host["options"]["temperature"],
                seed=host["options"]["seed"],
                num_ctx=host["options"]["num_ctx"],
                num_predict=host["options"]["num_predict"],
                client_kwargs={
                    "trust_env": False,
                    "follow_redirects": False,
                    "timeout": min(90, check_active()),
                },
                sync_client_kwargs={"transport": _DenySync()},
                async_client_kwargs={"transport": guard},
            )

            async def invoke() -> Any:
                assert model is not None
                with tracing_context(enabled=False):
                    return await model.ainvoke(
                        [(message["role"], message["content"]) for message in host["messages"]],
                        config={"callbacks": []},
                        stream=False,
                    )

            # Authority is explicit in the closure; inherited runnable callbacks cannot escape.
            result = await asyncio.create_task(invoke(), context=contextvars.Context())
            if guard.error:
                raise guard.error
            if guard.raw is None:
                raise ModelError("framework_missing_dispatch")
            public_matches = result.content == guard.raw["message"]["content"]
            counts = result.usage_metadata
            usage_matches = bool(
                counts is not None
                and type(counts["input_tokens"]) is int
                and type(counts["output_tokens"]) is int
                and counts["input_tokens"] == guard.raw.get("prompt_eval_count")
                and counts["output_tokens"] == guard.raw.get("eval_count")
            )
            if not public_matches or not usage_matches:
                raise ModelError("framework_response_mismatch")
        except asyncio.CancelledError as caught:
            error = caught
        except (ModelError, BudgetError) as caught:
            error = caught
        except Exception:
            error = guard.error or ModelError("framework_integration_failed")
        finally:
            if model is not None:
                await model._async_client._client.aclose()
                model._client._client.close()
        raw = guard.raw or {
            "prompt_eval_count": None if guard.forwarded else 0,
            "eval_count": None if guard.forwarded else 0,
        }
        observation = {
            "driver": "langchain-ollama",
            "versions": {
                name: version(name)
                for name in ("langchain", "langchain-core", "langchain-ollama", "ollama")
            },
            "sdk_request_hash": guard.sdk_hash,
            "admitted_wire_hash": packet.prompt_hash,
            "normalizations": guard.normalizations,
            "public_content_matches": public_matches,
            "usage_matches": usage_matches,
        }
        if isinstance(error, ModelError) and error.diagnostic is not None:
            observation["provider_failure"] = error.diagnostic.model_dump(mode="json")
        return ModelDispatch(raw, error or guard.error, observation)
