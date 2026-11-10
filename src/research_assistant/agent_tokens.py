"""Separate conservative full-history counter; never inference or provisioning on import."""

import hashlib
import json
from functools import lru_cache
from importlib.metadata import version
from pathlib import Path
from typing import Any, Literal

from jinja2.sandbox import ImmutableSandboxedEnvironment
from pydantic import Field

from research_assistant.acquisition import _json_object, _reject_constant, read_regular
from research_assistant.adapters.model import ModelError
from research_assistant.adapters.tokenizer import QwenCounter
from research_assistant.agent_variants import BoundDescriptionVariant, DescriptionVariantRecord
from research_assistant.contracts import Identifier, Record, Sha256, canonical_json, text_sha256
from research_assistant.evidence import ModelComparison
from research_assistant.finish_policies import (
    SynthesisCounterProfile,
    SynthesisFinishBinding,
    SynthesisPolicy,
    synthesis_tool_definitions,
)
from research_assistant.finish_schemas import FinishSchemaBinding, FinishView, finish_schema
from research_assistant.single_readiness import SingleReadinessScope, readiness_result

MAX_WIRE_BYTES = 1_048_576
CONTROL = (
    "<|im_start|>",
    "<|im_end|>",
    "<|endoftext|>",
    "<tool_call>",
    "</tool_call>",
    "<tool_response>",
    "</tool_response>",
)


def _json(value: object) -> str:
    return json.dumps(
        value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False
    )


def agent_tool_definitions(
    *, description_variant: DescriptionVariantRecord | None = None, finish_view: FinishView = "full"
) -> list[dict[str, Any]]:
    if description_variant is None:
        tools: list[dict[str, Any]] = json.loads(_fixed_tool_definitions_json(finish_view))
        return tools
    return _tool_definitions(description_variant=description_variant, finish_view=finish_view)


@lru_cache(maxsize=3)
def _fixed_tool_definitions_json(finish_view: FinishView) -> str:
    # Only immutable code-defined schemas; callers always receive independent decoded views.
    return _json(_tool_definitions(finish_view=finish_view))


def _tool_definitions(
    *, description_variant: DescriptionVariantRecord | None = None, finish_view: FinishView = "full"
) -> list[dict[str, Any]]:
    from langchain_core.utils.function_calling import convert_to_openai_tool

    from research_assistant.langchain_tools import research_tool_definitions

    if description_variant is not None and finish_view != "full":
        raise ValueError("unsupported_mixed_variants")
    finish = ModelComparison if finish_view == "full" else finish_schema(finish_view)
    return research_tool_definitions(description_variant=description_variant) + [
        convert_to_openai_tool(finish)
    ]


class AgentCounterProfile(Record):
    profile_version: Literal["agent-counter-v1"]
    base_profile_sha256: Sha256
    tool_schema_sha256: Sha256
    langchain_core_version: str
    jinja2_version: str
    fixed_guard: Literal[256]
    message_guard: Literal[16]
    tool_guard: Literal[32]


class _Function(Record):
    name: Identifier
    arguments: dict[str, Any]


class _Call(Record):
    function: _Function
    type: Literal["function"] = "function"
    id: str | None = Field(default=None, min_length=1, max_length=128)


class _Message(Record):
    role: Literal["system", "user", "assistant", "tool"]
    content: str = Field(max_length=262_144)
    tool_calls: tuple[_Call, ...] = Field(default=(), max_length=6)
    tool_name: Identifier | None = None


class _Options(Record):
    temperature: Literal[0]
    seed: Literal[0]
    num_ctx: Literal[24000]
    num_predict: int = Field(ge=1, le=2048)


class _Request(Record):
    model: str
    stream: Literal[False]
    think: Literal[False]
    messages: tuple[_Message, ...] = Field(min_length=2, max_length=32)
    tools: list[dict[str, Any]]
    format: dict[str, Any] | None = None
    options: _Options


class CountEstimate(Record):
    request_hash: Sha256
    frame_hash: Sha256
    counter_profile_hash: Sha256
    tool_schema_hash: Sha256
    message_count: int = Field(ge=2, le=32)
    wire_bytes: int = Field(gt=0, le=MAX_WIRE_BYTES)
    wire_tokens: int = Field(ge=0)
    rendered_tokens: int = Field(ge=0)
    estimated_input: int = Field(gt=0)
    exact: Literal[False] = False


class AgentCounter:
    exact = False

    def __init__(
        self,
        data_dir: Path,
        base_profile: Path,
        profile: Path,
        *,
        description_variant: BoundDescriptionVariant | None = None,
        finish_view: FinishView = "full",
        finish_policy: SynthesisPolicy | None = None,
        readiness_scope: SingleReadinessScope | None = None,
    ):
        try:
            if (
                readiness_scope is not None
                and finish_policy != "findings-on-synthesis-required-gaps-v1"
            ):
                raise ValueError("unsupported_readiness_policy")
            if finish_policy is not None and (
                finish_policy
                not in (
                    "findings-on-synthesis-v1",
                    "findings-on-synthesis-limits-v1",
                    "findings-on-synthesis-gaps-v1",
                    "findings-on-synthesis-required-gaps-v1",
                )
                or finish_view != "full"
                or description_variant is not None
            ):
                raise ValueError("unsupported_finish_policy")
            self._finish_policy = finish_policy
            if finish_view not in ("full", "findings-v1") or (
                finish_view != "full" and description_variant is not None
            ):
                raise ValueError("unsupported_finish_selection")
            self._finish_view: FinishView = finish_view
            self.description_variant = description_variant
            if description_variant is not None:
                description_variant.validate_source()
            raw = read_regular(profile, 65_536)
            self.profile: AgentCounterProfile | SynthesisCounterProfile = (
                SynthesisCounterProfile.model_validate_json(raw)
                if finish_policy is not None
                else AgentCounterProfile.model_validate_json(raw)
            )
            if (
                isinstance(self.profile, SynthesisCounterProfile)
                and self.profile.policy != finish_policy
            ):
                raise ValueError("conditional_profile_policy_mismatch")
            if (finish_view != "full" or finish_policy is not None) and _json(
                json.loads(raw, object_pairs_hook=_json_object, parse_constant=_reject_constant)
            ) != _json(self.profile.model_dump(mode="json")):
                raise ValueError("finish profile coercion")
            if (
                description_variant is not None
                and self.profile.model_dump(mode="json")
                != description_variant.record.variant_profile
            ):
                raise ValueError("variant profile identity")
            base_raw = read_regular(base_profile, 65_536)
            if (
                hashlib.sha256(base_raw).hexdigest() != self.profile.base_profile_sha256
                or version("langchain-core") != self.profile.langchain_core_version
                or version("jinja2") != self.profile.jinja2_version
            ):
                raise ValueError("profile identity")
            self._tools_json = _json(self._registry())
            self.tool_schema_hash = text_sha256(self._tools_json)
            if self.tool_schema_hash != self.profile.tool_schema_sha256:
                raise ValueError("tool identity")
            self.profile_hash = text_sha256(_json(self.profile.model_dump(mode="json")))
            self._finish_binding_json = (
                FinishSchemaBinding.for_profile(
                    self.profile.model_dump(mode="json")
                ).model_dump_json()
                if finish_view != "full"
                else None
            )
            self._synthesis_binding_json = (
                SynthesisFinishBinding.for_profile(self.profile).model_dump_json()
                if isinstance(self.profile, SynthesisCounterProfile)
                else None
            )
            readiness_result(readiness_scope, binding=self.synthesis_binding)
            self._readiness_scope_json = (
                canonical_json(readiness_scope) if readiness_scope is not None else None
            )
            self._synthesis_tools_json = (
                _json(
                    synthesis_tool_definitions()
                    if finish_policy == "findings-on-synthesis-v1"
                    else synthesis_tool_definitions(finish_policy)
                )
                if finish_policy is not None
                else None
            )
            self.base = QwenCounter(data_dir, base_profile)
            if (
                isinstance(self.profile, SynthesisCounterProfile)
                and text_sha256(self._synthesis_tools_json or "")
                != self.profile.synthesis_tool_schema_sha256
            ):
                raise ValueError("synthesis tool identity")
            self.name = "qwen3_agent_history_guard_v1:" + self.profile_hash[:16]
            self.model_tag = self.base.model_tag
            self.expected_digest = self.base.expected_digest
            self.runtime_version = self.base.runtime_version
            self.template_hash = self.base.template_hash
            self._profile_paths = [
                (profile, hashlib.sha256(raw).hexdigest()),
                (base_profile, hashlib.sha256(base_raw).hexdigest()),
            ]
            path = data_dir / Path(
                self.base.profile["tokenizer"]["assets"]["tokenizer_config.json"]["path"]
            ).relative_to("data")
            template = json.loads(read_regular(path, 65_536))["chat_template"]
            self.template = ImmutableSandboxedEnvironment(autoescape=False).from_string(template)
        except Exception:
            raise ModelError("agent_counter_unavailable_or_changed") from None

    def validate_assets(self) -> None:
        try:
            self.base.validate_assets()
            for path, digest in self._profile_paths:
                if hashlib.sha256(read_regular(path, 65_536)).hexdigest() != digest:
                    raise ValueError("profile changed")
            if self.description_variant is not None:
                self.description_variant.validate_source()
            if text_sha256(_json(self._registry())) != self.tool_schema_hash:
                raise ValueError("schema changed")
            if self._synthesis_binding_json is not None:
                SynthesisFinishBinding.model_validate_json(self._synthesis_binding_json)
        except Exception:
            raise ModelError("agent_counter_unavailable_or_changed") from None

    def _registry(self) -> list[dict[str, Any]]:
        if self.finish_view != "full":
            return agent_tool_definitions(finish_view=self.finish_view)
        return agent_tool_definitions(
            description_variant=(
                self.description_variant.record if self.description_variant else None
            )
        )

    @property
    def finish_view(self) -> FinishView:
        return self._finish_view

    @property
    def finish_policy(self) -> SynthesisPolicy | None:
        return self._finish_policy

    @property
    def synthesis_binding(self) -> SynthesisFinishBinding | None:
        return (
            SynthesisFinishBinding.model_validate_json(self._synthesis_binding_json)
            if self._synthesis_binding_json is not None
            else None
        )

    @property
    def readiness_scope(self) -> SingleReadinessScope | None:
        return (
            SingleReadinessScope.model_validate_json(self._readiness_scope_json)
            if self._readiness_scope_json is not None
            else None
        )

    @property
    def synthesis_tools(self) -> list[dict[str, Any]]:
        if self._synthesis_tools_json is not None:
            tools: list[dict[str, Any]] = json.loads(self._synthesis_tools_json)
            return tools
        return self.tools[-1:]

    @property
    def finish_binding(self) -> FinishSchemaBinding | None:
        return (
            FinishSchemaBinding.model_validate_json(self._finish_binding_json)
            if self._finish_binding_json is not None
            else None
        )

    @property
    def tools(self) -> list[dict[str, Any]]:
        tools: list[dict[str, Any]] = json.loads(self._tools_json)
        return tools  # Independent public views cannot mutate the identity.

    def estimate(self, wire: str, *, output_ceiling: int = 512) -> CountEstimate:
        try:
            if type(output_ceiling) is not int or output_ceiling not in (512, 1024, 2048):
                raise ValueError("output permission")
            if not isinstance(wire, str) or not 0 < len(wire.encode()) <= MAX_WIRE_BYTES:
                raise ValueError("wire bound")
            body = json.loads(wire, object_pairs_hook=_json_object, parse_constant=_reject_constant)
            request = _Request.model_validate_json(_json(body))
            if request.options.num_predict > output_ceiling or (
                request.options.num_predict > 512
                and (request.tools != self.synthesis_tools or request.format is not None)
            ):
                raise ValueError("output allocation")
            # Literal validation can conflate JSON booleans and numeric literals; bind exact JSON.
            if request.model != self.model_tag or _json(request.tools) not in (
                self._tools_json,
                _json(self.synthesis_tools),
            ):
                raise ValueError("request identity")
            if (
                body["stream"] is not False
                or body["think"] is not False
                or any(
                    type(body["options"][key]) is not int
                    for key in ("seed", "temperature", "num_ctx")
                )
            ):
                raise ValueError("options identity")
            if (
                self.finish_policy is not None
                and request.tools == self.synthesis_tools
                and request.format is not None
            ):
                raise ValueError("conditional_finish_format_denied")
            if request.format is not None and _json(request.format) != _json(
                finish_schema(self.finish_view)
            ):
                raise ValueError("finish schema")
            if any(marker in _json(body["messages"]) for marker in CONTROL):
                raise ValueError("unescaped delimiter")
            if [m.role for m in request.messages[:2]] != ["system", "user"]:
                raise ValueError("history start")
            names = {tool["function"]["name"] for tool in self.tools}
            pending: list[str] = []
            for index, message in enumerate(request.messages):
                if message.role == "system" and index != 0:
                    raise ValueError("late system message")
                if message.role == "tool":
                    if message.tool_calls or not pending or message.tool_name != pending.pop(0):
                        raise ValueError("uncorrelated result")
                else:
                    if pending or message.tool_name is not None:
                        raise ValueError("unresolved calls")
                    if message.tool_calls:
                        if message.role != "assistant" or any(
                            call.function.name not in names for call in message.tool_calls
                        ):
                            raise ValueError("invalid calls")
                        pending = [call.function.name for call in message.tool_calls]
            if pending:
                raise ValueError("incomplete tool group")
            rendered = self.template.render(
                messages=body["messages"],
                tools=request.tools,
                add_generation_prompt=True,
                enable_thinking=False,
            )
            rendered_tokens = len(
                self.base.tokenizer.encode(rendered, add_special_tokens=False).ids
            )
            wire_tokens = len(self.base.tokenizer.encode(wire, add_special_tokens=False).ids)
            estimate = (
                rendered_tokens
                + max(wire_tokens, (len(wire.encode()) + 3) // 4)
                + self.profile.fixed_guard
                + len(request.messages) * self.profile.message_guard
                + len(self.tools) * self.profile.tool_guard
            )
            return CountEstimate(
                request_hash=text_sha256(wire),
                frame_hash=text_sha256(rendered),
                counter_profile_hash=self.profile_hash,
                tool_schema_hash=text_sha256(_json(request.tools)),
                message_count=len(request.messages),
                wire_bytes=len(wire.encode()),
                wire_tokens=wire_tokens,
                rendered_tokens=rendered_tokens,
                estimated_input=estimate,
            )
        except Exception:
            raise ModelError("invalid_agent_counter_request") from None

    def count(self, wire: str) -> int:
        return self.estimate(wire).estimated_input


def counter_probe_wires(
    model_tag: str,
    *,
    description_variant: DescriptionVariantRecord | None = None,
    finish_view: FinishView = "full",
    finish_policy: SynthesisPolicy | None = None,
) -> dict[str, str]:
    """Five declared public counting shapes; synthetic past calls never execute tools."""
    if finish_view not in ("full", "findings-v1"):
        raise ModelError("unsupported_finish_selection")
    if finish_policy is not None and (
        finish_policy
        not in (
            "findings-on-synthesis-v1",
            "findings-on-synthesis-limits-v1",
            "findings-on-synthesis-gaps-v1",
            "findings-on-synthesis-required-gaps-v1",
        )
        or finish_view != "full"
        or description_variant is not None
    ):
        raise ModelError("unsupported_mixed_variants")
    system = {
        "role": "system",
        "content": (
            "Public token-counting check only. No research claims. "
            "Reply briefly; do not call tools."
        ),
    }
    user = {"role": "user", "content": "Reply OK. This synthetic fixture is not research evidence."}
    one = [
        system,
        user,
        {
            "role": "assistant",
            "content": "",
            "tool_calls": [
                {
                    "function": {
                        "name": "get_paper",
                        "arguments": {"paper_id": "paper:public-fixture"},
                    }
                }
            ],
        },
        {
            "role": "tool",
            "tool_name": "get_paper",
            "content": '{"status":"unavailable","purpose":"synthetic counting fixture"}',
        },
    ]
    parallel = [
        system,
        user,
        {
            "role": "assistant",
            "content": "",
            "tool_calls": [
                {"function": {"name": name, "arguments": args}}
                for name, args in [
                    ("search_papers", {"query": "synthetic"}),
                    ("get_paper", {"paper_id": "paper:public-fixture"}),
                ]
            ],
        },
        {
            "role": "tool",
            "tool_name": "search_papers",
            "content": '{"status":"empty","purpose":"synthetic counting fixture"}',
        },
        {
            "role": "tool",
            "tool_name": "get_paper",
            "content": '{"status":"unavailable","purpose":"synthetic counting fixture"}',
        },
    ]
    repeated = parallel + [
        {"role": "assistant", "content": "These synthetic results supply no research evidence."},
        {
            "role": "user",
            "content": (
                'Public Unicode café 🧪 and "quotes". Return an insufficient result with no claims '
                "and one gap saying counting probe only."
            ),
        },
    ]
    result = {}
    for name, messages in [
        ("simple_tools", [system, user]),
        ("one_result", one),
        ("parallel_results", parallel),
        ("repeated_context_format", repeated),
    ]:
        body = {
            "model": model_tag,
            "messages": messages,
            "tools": agent_tool_definitions(
                description_variant=description_variant, finish_view=finish_view
            ),
            "stream": False,
            "think": False,
            "options": {"temperature": 0, "seed": 0, "num_ctx": 24000, "num_predict": 128},
        }
        if name == "repeated_context_format":
            body["format"] = finish_schema(finish_view)
        result[name] = _json(body)
    final = json.loads(result["one_result"])
    final["messages"][0]["content"] = "Public synthetic counting fixture. Reply OK."
    final["messages"][1]["content"] = "OK"
    final["messages"][2]["tool_calls"][0]["function"]["arguments"]["paper_id"] = "paper:p"
    final["messages"][-1]["content"] = '{"status":"unavailable"}'
    final["tools"] = agent_tool_definitions(
        description_variant=description_variant, finish_view=finish_view
    )[-1:]
    if finish_policy is not None:
        final["tools"] = (
            synthesis_tool_definitions()
            if finish_policy == "findings-on-synthesis-v1"
            else synthesis_tool_definitions(finish_policy)
        )
    result["finish_only_history"] = _json(final)
    return result
