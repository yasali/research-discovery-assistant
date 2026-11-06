"""Prospective research-description binding and full-wire counter; no public activation.

Legacy description/finish combinations remain unsupported. This separate type keeps the
required-gap finish unchanged and counts the actual changed research registry and wire.
"""

import json
from typing import Any, Final, Literal, Self

from pydantic import model_validator

from research_assistant.acquisition import _json_object, _reject_constant
from research_assistant.adapters.model import ModelError
from research_assistant.agent_tokens import (
    MAX_WIRE_BYTES,
    AgentCounter,
    CountEstimate,
    _json,
    agent_tool_definitions,
    counter_probe_wires,
)
from research_assistant.contracts import Record, Sha256, canonical_json, text_sha256
from research_assistant.finish_policies import (
    SynthesisCounterProfile,
    SynthesisFinishBinding,
    SynthesisPolicy,
    synthesis_tool_definitions,
)
from research_assistant.finish_schemas import FinishView
from research_assistant.single_readiness import public_single_recipe

PROPOSAL_HASH: Final = "92e27c4b1c6c62080bae975e3dd8a3b890dc28c2c9aa8eac7ef9fea8cfab05ec"
BASELINE: Final = "Find up to twenty exact passages from one to five registered papers."
REPLACEMENT = BASELINE + (
    " Call read_passage with a returned passage ID when you need to inspect it again."
)


def description_tools() -> list[dict[str, Any]]:
    tools = agent_tool_definitions()
    if (
        tools[2]["function"]["name"] != "search_passages"
        or tools[2]["function"]["description"] != BASELINE
    ):
        raise ValueError("comparison_baseline_registry_drift")
    tools[2]["function"]["description"] = REPLACEMENT
    return tools


class ConditionalDescriptionProfile(Record):
    """A substantive registry delta over the exact existing counting algorithm/guards."""

    profile_version: Literal["conditional-description-counter-v1"]
    baseline: SynthesisCounterProfile
    research_registry_hash: Sha256
    rendering_policy: Literal["actual-wire-and-actual-tools-v1"]

    @model_validator(mode="after")
    def supported_profile(self) -> Self:
        if (
            self.baseline != public_single_recipe().binding.profile
            or self.research_registry_hash != text_sha256(_json(description_tools()))
        ):
            raise ValueError("comparison_profile_identity")
        return self

    @property
    def identity_hash(self) -> str:
        return text_sha256(canonical_json(ConditionalDescriptionProfile.model_validate(self)))


class ConditionalDescriptionBinding(Record):
    schema_version: Literal["conditional-description-binding-v1"]
    proposal_hash: Literal["92e27c4b1c6c62080bae975e3dd8a3b890dc28c2c9aa8eac7ef9fea8cfab05ec"]
    baseline_binding: SynthesisFinishBinding
    tool: Literal["search_passages"]
    pointer: Literal["/2/function/description"]
    baseline_description: Literal[
        "Find up to twenty exact passages from one to five registered papers."
    ]
    replacement: str
    profile: ConditionalDescriptionProfile
    profile_hash: Sha256
    research_registry_hash: Sha256

    @model_validator(mode="after")
    def supported_delta(self) -> Self:
        if (
            self.baseline_binding != public_single_recipe().binding
            or self.replacement != REPLACEMENT
            or self.profile.baseline != self.baseline_binding.profile
            or self.profile_hash != self.profile.identity_hash
            or self.research_registry_hash != self.profile.research_registry_hash
        ):
            raise ValueError("comparison_description_identity")
        return self

    @property
    def identity_hash(self) -> str:
        return text_sha256(canonical_json(ConditionalDescriptionBinding.model_validate(self)))

    @property
    def policy(self) -> SynthesisPolicy:
        return self.baseline_binding.policy

    @property
    def synthesis_view(self) -> FinishView:
        return self.baseline_binding.synthesis_view

    @property
    def framework_schema_hash(self) -> str:
        return self.baseline_binding.framework_schema_hash

    @property
    def synthesis_registry_hash(self) -> str:
        return self.baseline_binding.synthesis_registry_hash


def description_binding() -> ConditionalDescriptionBinding:
    baseline = public_single_recipe().binding
    registry_hash = text_sha256(_json(description_tools()))
    profile = ConditionalDescriptionProfile(
        profile_version="conditional-description-counter-v1",
        baseline=baseline.profile,
        research_registry_hash=registry_hash,
        rendering_policy="actual-wire-and-actual-tools-v1",
    )
    return ConditionalDescriptionBinding(
        schema_version="conditional-description-binding-v1",
        proposal_hash=PROPOSAL_HASH,
        baseline_binding=baseline,
        tool="search_passages",
        pointer="/2/function/description",
        baseline_description=BASELINE,
        replacement=REPLACEMENT,
        profile=profile,
        profile_hash=profile.identity_hash,
        research_registry_hash=registry_hash,
    )


class ConditionalDescriptionCounter:
    """Composition deliberately cannot pass as a legacy AgentCounter or finish binding."""

    exact = False

    def __init__(self, baseline: AgentCounter, binding: ConditionalDescriptionBinding):
        if type(baseline) is not AgentCounter or not isinstance(
            binding, ConditionalDescriptionBinding
        ):
            raise ValueError("comparison_counter_types")
        self._binding_json = canonical_json(
            ConditionalDescriptionBinding.model_validate_json(canonical_json(binding))
        )
        self._baseline = baseline
        self.validate_assets()

    @property
    def binding(self) -> ConditionalDescriptionBinding:
        return ConditionalDescriptionBinding.model_validate_json(self._binding_json)

    @property
    def profile_hash(self) -> str:
        return self.binding.profile_hash

    @property
    def tool_schema_hash(self) -> str:
        return self.binding.research_registry_hash

    @property
    def model_tag(self) -> str:
        return self._baseline.model_tag

    @property
    def tools(self) -> list[dict[str, Any]]:
        return description_tools()

    @property
    def synthesis_tools(self) -> list[dict[str, Any]]:
        return self._baseline.synthesis_tools

    @property
    def expected_digest(self) -> str:
        return self._baseline.expected_digest

    @property
    def runtime_version(self) -> str:
        return self._baseline.runtime_version

    @property
    def template_hash(self) -> str:
        return self._baseline.template_hash

    @property
    def name(self) -> str:
        return "conditional_description_actual_wire_v1:" + self.profile_hash[:16]

    @property
    def synthesis_binding(self) -> ConditionalDescriptionBinding:
        return self.binding

    @property
    def description_variant(self) -> None:
        return None

    @property
    def finish_binding(self) -> None:
        return None

    @property
    def readiness_scope(self) -> None:
        return None

    @property
    def finish_view(self) -> Literal["full"]:
        return "full"

    def validate_assets(self) -> None:
        base = self._baseline
        checked = self.binding
        base.validate_assets()
        if (
            base.synthesis_binding != checked.baseline_binding
            or base.profile_hash != checked.baseline_binding.profile_hash
            or base.finish_policy != checked.baseline_binding.policy
            or base.synthesis_tools != synthesis_tool_definitions(checked.baseline_binding.policy)
            or base.description_variant is not None
            or base.finish_view != "full"
            or base.readiness_scope is not None
            or base.tools != agent_tool_definitions()
        ):
            raise ModelError("comparison_baseline_changed")

    def estimate(self, wire: str, *, output_ceiling: int = 512) -> CountEstimate:
        try:
            self.validate_assets()
            if not isinstance(wire, str) or not 0 < len(wire.encode()) <= MAX_WIRE_BYTES:
                raise ValueError("comparison_wire_bound")
            body = json.loads(wire, object_pairs_hook=_json_object, parse_constant=_reject_constant)
            tools = body["tools"]
            restored = json.loads(_json(body))
            if _json(tools) == _json(self.tools):
                restored["tools"] = self._baseline.tools
            elif _json(tools) != _json(self.synthesis_tools):
                raise ValueError("comparison_registry_identity")
            # Validate the complete grammar using the original counter. These temporary
            # bytes are never dispatched or used as the candidate's count/hash/frame.
            self._baseline.estimate(_json(restored), output_ceiling=output_ceiling)
            base = self._baseline
            rendered = base.template.render(
                messages=body["messages"],
                tools=tools,
                add_generation_prompt=True,
                enable_thinking=False,
            )
            rendered_tokens = len(
                base.base.tokenizer.encode(rendered, add_special_tokens=False).ids
            )
            wire_tokens = len(base.base.tokenizer.encode(wire, add_special_tokens=False).ids)
            guards = self.binding.profile.baseline
            count = (
                rendered_tokens
                + max(wire_tokens, (len(wire.encode()) + 3) // 4)
                + guards.fixed_guard
                + len(body["messages"]) * guards.message_guard
                + len(self.tools) * guards.tool_guard
            )
            return CountEstimate(
                request_hash=text_sha256(wire),
                frame_hash=text_sha256(rendered),
                counter_profile_hash=self.profile_hash,
                tool_schema_hash=text_sha256(_json(tools)),
                message_count=len(body["messages"]),
                wire_bytes=len(wire.encode()),
                wire_tokens=wire_tokens,
                rendered_tokens=rendered_tokens,
                estimated_input=count,
            )
        except Exception:
            raise ModelError("invalid_comparison_counter_request") from None

    def count(self, wire: str) -> int:
        return self.estimate(wire).estimated_input


def description_probe_wires(counter: ConditionalDescriptionCounter) -> dict[str, str]:
    wires = counter_probe_wires(
        counter.model_tag, finish_policy=counter.binding.baseline_binding.policy
    )
    result = {}
    for name, wire in wires.items():
        body = json.loads(wire)
        if body["tools"] == agent_tool_definitions():
            body["tools"] = counter.tools
            wire = _json(body)
        result[name] = wire
    return result
