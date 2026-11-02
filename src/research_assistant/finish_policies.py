"""Passive fixed conditional finish identities; no runtime or qualification authority."""

import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any, Literal, Self

from pydantic import field_validator, model_validator

from research_assistant.contracts import Record, Sha256, canonical_json, text_sha256
from research_assistant.evidence import ModelComparison
from research_assistant.finish_schemas import FinishView, finish_schema

SynthesisPolicy = Literal[
    "findings-on-synthesis-v1",
    "findings-on-synthesis-limits-v1",
    "findings-on-synthesis-gaps-v1",
    "findings-on-synthesis-required-gaps-v1",
]
SYNTHESIS_LIMIT_GUIDANCE = (
    " Return at most 3 findings and at most 3 gaps. Each gap must be at most 240 characters. "
    "Combine related missing-context details within those entries without dropping necessary "
    "limitations or distinctions. If the available representation cannot preserve necessary "
    "distinctions, report insufficient evidence with an explicit scope limitation. "
    "Never invent evidence or claim completion to fit a limit."
)
SYNTHESIS_GAPS_GUIDANCE = (
    " When completeness is partial or insufficient, include a non-empty gaps array with 1 to 3 "
    "explicit missing-context limitations. Qualifiers and uncertainty on a finding do not replace "
    "the required gaps array. Preserve necessary limitations; never claim complete or invent "
    "evidence or a gap to satisfy this requirement."
)


def _json(value: object) -> str:
    return json.dumps(
        value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False
    )


def synthesis_finish_view(policy: SynthesisPolicy) -> FinishView:
    """Derive the exact native view; never add a field to historical serialized bindings."""
    if policy == "findings-on-synthesis-required-gaps-v1":
        return "findings-required-gaps-v1"
    if policy in (
        "findings-on-synthesis-v1",
        "findings-on-synthesis-limits-v1",
        "findings-on-synthesis-gaps-v1",
    ):
        return "findings-v1"
    raise ValueError("unsupported_synthesis_policy")


def synthesis_tool_definitions(
    policy: SynthesisPolicy = "findings-on-synthesis-v1",
) -> list[dict[str, Any]]:
    from research_assistant.agent_tokens import agent_tool_definitions

    tools = agent_tool_definitions(finish_view=synthesis_finish_view(policy))[-1:]
    if policy in (
        "findings-on-synthesis-limits-v1",
        "findings-on-synthesis-gaps-v1",
        "findings-on-synthesis-required-gaps-v1",
    ):
        tools[0]["function"]["description"] += SYNTHESIS_LIMIT_GUIDANCE
    if policy in ("findings-on-synthesis-gaps-v1", "findings-on-synthesis-required-gaps-v1"):
        tools[0]["function"]["description"] += SYNTHESIS_GAPS_GUIDANCE
    return tools


class SynthesisCounterProfile(Record):
    profile_version: Literal[
        "agent-counter-synthesis-v1",
        "agent-counter-synthesis-limits-v1",
        "agent-counter-synthesis-gaps-v1",
        "agent-counter-synthesis-required-gaps-v1",
    ]
    base_profile_sha256: Sha256
    tool_schema_sha256: Sha256
    synthesis_tool_schema_sha256: Sha256
    framework_schema_sha256: Sha256
    synthesis_schema_sha256: Sha256
    langchain_core_version: str
    jinja2_version: str
    fixed_guard: Literal[256]
    message_guard: Literal[16]
    tool_guard: Literal[32]

    @property
    def policy(self) -> SynthesisPolicy:
        if self.profile_version == "agent-counter-synthesis-v1":
            return "findings-on-synthesis-v1"
        if self.profile_version == "agent-counter-synthesis-limits-v1":
            return "findings-on-synthesis-limits-v1"
        if self.profile_version == "agent-counter-synthesis-required-gaps-v1":
            return "findings-on-synthesis-required-gaps-v1"
        return "findings-on-synthesis-gaps-v1"

    @property
    def synthesis_view(self) -> FinishView:
        return synthesis_finish_view(self.policy)

    @field_validator("fixed_guard", "message_guard", "tool_guard", mode="before")
    @classmethod
    def exact_integer(cls, value: Any) -> Any:
        if type(value) is not int:
            raise ValueError("profile_guard_type")
        return value

    @model_validator(mode="after")
    def fixed_definitions(self) -> Self:
        from research_assistant.agent_tokens import agent_tool_definitions

        if (
            self.tool_schema_sha256 != text_sha256(_json(agent_tool_definitions()))
            or self.synthesis_tool_schema_sha256
            != text_sha256(_json(synthesis_tool_definitions(self.policy)))
            or self.framework_schema_sha256
            != text_sha256(_json(ModelComparison.model_json_schema()))
            or self.synthesis_schema_sha256
            != text_sha256(_json(finish_schema(self.synthesis_view)))
        ):
            raise ValueError("conditional_profile_identity")
        return self

    @classmethod
    def from_baseline(
        cls, profile: dict[str, Any], *, policy: SynthesisPolicy = "findings-on-synthesis-v1"
    ) -> Self:
        from research_assistant.agent_tokens import AgentCounterProfile, agent_tool_definitions

        view = synthesis_finish_view(policy)
        baseline = AgentCounterProfile.model_validate_json(_json(profile))
        if _json(profile) != _json(
            baseline.model_dump(mode="json")
        ) or baseline.tool_schema_sha256 != text_sha256(_json(agent_tool_definitions())):
            raise ValueError("full_baseline_profile_required")
        return cls.model_validate_json(
            _json(
                profile
                | {
                    "profile_version": {
                        "findings-on-synthesis-v1": "agent-counter-synthesis-v1",
                        "findings-on-synthesis-limits-v1": "agent-counter-synthesis-limits-v1",
                        "findings-on-synthesis-gaps-v1": "agent-counter-synthesis-gaps-v1",
                        "findings-on-synthesis-required-gaps-v1": (
                            "agent-counter-synthesis-required-gaps-v1"
                        ),
                    }[policy],
                    "synthesis_tool_schema_sha256": text_sha256(
                        _json(synthesis_tool_definitions(policy))
                    ),
                    "framework_schema_sha256": text_sha256(
                        _json(ModelComparison.model_json_schema())
                    ),
                    "synthesis_schema_sha256": text_sha256(_json(finish_schema(view))),
                }
            )
        )


class SynthesisFinishBinding(Record):
    schema_version: Literal["synthesis-finish-binding-v1"] = "synthesis-finish-binding-v1"
    policy: SynthesisPolicy = "findings-on-synthesis-v1"
    profile: SynthesisCounterProfile
    profile_hash: Sha256
    research_registry_hash: Sha256
    synthesis_registry_hash: Sha256
    framework_schema_hash: Sha256
    synthesis_schema_hash: Sha256

    @property
    def synthesis_view(self) -> FinishView:
        return self.profile.synthesis_view

    @model_validator(mode="after")
    def exact_identity(self) -> Self:
        if (
            self.policy != self.profile.policy
            or self.profile_hash != text_sha256(canonical_json(self.profile))
            or self.research_registry_hash != self.profile.tool_schema_sha256
            or self.synthesis_registry_hash != self.profile.synthesis_tool_schema_sha256
            or self.framework_schema_hash != self.profile.framework_schema_sha256
            or self.synthesis_schema_hash != self.profile.synthesis_schema_sha256
        ):
            raise ValueError("conditional_binding_identity")
        return self

    @classmethod
    def for_profile(cls, profile: SynthesisCounterProfile) -> Self:
        return cls.model_validate_json(
            _json(
                {
                    "policy": profile.policy,
                    "profile": profile.model_dump(mode="json"),
                    "profile_hash": text_sha256(canonical_json(profile)),
                    "research_registry_hash": profile.tool_schema_sha256,
                    "synthesis_registry_hash": profile.synthesis_tool_schema_sha256,
                    "framework_schema_hash": profile.framework_schema_sha256,
                    "synthesis_schema_hash": profile.synthesis_schema_sha256,
                }
            )
        )

    @property
    def identity_hash(self) -> str:
        return text_sha256(canonical_json(self))

    @property
    def baseline_profile_hash(self) -> str:
        from research_assistant.agent_tokens import AgentCounterProfile

        baseline = AgentCounterProfile.model_validate_json(
            _json(
                {
                    key: value
                    for key, value in self.profile.model_dump(mode="json").items()
                    if key
                    not in {
                        "synthesis_tool_schema_sha256",
                        "framework_schema_sha256",
                        "synthesis_schema_sha256",
                    }
                }
                | {"profile_version": "agent-counter-v1"}
            )
        )
        return text_sha256(canonical_json(baseline))


def synthesis_binding_for_calls(calls: Sequence[dict[str, Any]]) -> SynthesisFinishBinding | None:
    bindings = [
        SynthesisFinishBinding.model_validate_json(_json(c["synthesis_finish_binding"]))
        if c.get("synthesis_finish_binding") is not None
        else None
        for c in calls
    ]
    binding = bindings[0] if bindings else None
    if any(b != binding for b in bindings) or (
        binding is not None
        and any(
            c.get("finish_binding") is not None or c.get("description_variant") is not None
            for c in calls
        )
    ):
        raise ValueError("mixed_synthesis_bindings")
    return binding


def synthesis_call_view(binding: SynthesisFinishBinding, wire: str, synthesis: bool) -> FinishView:
    """Validate host phase and its exact request representation without assets or dispatch."""
    from research_assistant.acquisition import _json_object, _reject_constant
    from research_assistant.agent_tokens import _Request, agent_tool_definitions
    from research_assistant.investigate import FINAL, SYSTEM

    if type(synthesis) is not bool:
        raise ValueError("host_phase_required")
    body = json.loads(wire, object_pairs_hook=_json_object, parse_constant=_reject_constant)
    request = _Request.model_validate_json(_json(body))
    expected = synthesis_tool_definitions(binding.policy) if synthesis else agent_tool_definitions()
    if (
        request.tools != expected
        or text_sha256(_json(expected))
        != (binding.synthesis_registry_hash if synthesis else binding.research_registry_hash)
        or body["stream"] is not False
        or body["think"] is not False
        or body.get("format") is not None
        or _json(body["options"])
        != _json(dict(temperature=0, seed=0, num_ctx=24000, num_predict=2048 if synthesis else 512))
        or body["messages"][0]
        != {"role": "system", "content": SYSTEM + (FINAL if synthesis else "")}
    ):
        raise ValueError("synthesis_phase_wire_identity")
    return binding.synthesis_view if synthesis else "full"


def synthesis_runtime(binding: SynthesisFinishBinding | None) -> dict[str, str]:
    if binding is None:
        return {}
    checked = SynthesisFinishBinding.model_validate_json(canonical_json(binding))
    return {
        "synthesis_finish_binding": canonical_json(checked),
        "synthesis_finish_binding_hash": checked.identity_hash,
    }


def synthesis_binding_from_runtime(runtime: dict[str, str | None]) -> SynthesisFinishBinding | None:
    keys = ("synthesis_finish_binding", "synthesis_finish_binding_hash")
    if not any(key in runtime for key in keys):
        return None
    raw = runtime.get(keys[0])
    if not isinstance(raw, str):
        raise ValueError("missing_synthesis_binding")
    binding = SynthesisFinishBinding.model_validate_json(raw)
    if raw != canonical_json(binding) or runtime.get(keys[1]) != binding.identity_hash:
        raise ValueError("synthesis_runtime_identity")
    return binding


def synthesis_result(binding: SynthesisFinishBinding | None) -> dict[str, Any]:
    if binding is None:
        return {}
    checked = SynthesisFinishBinding.model_validate_json(canonical_json(binding))
    return {
        "synthesis_finish_binding": checked.model_dump(mode="json"),
        "synthesis_finish_binding_hash": checked.identity_hash,
    }


def synthesis_binding_from_result(result: dict[str, Any]) -> SynthesisFinishBinding | None:
    keys = ("synthesis_finish_binding", "synthesis_finish_binding_hash")
    if not any(key in result for key in keys):
        return None
    binding = SynthesisFinishBinding.model_validate_json(_json(result.get(keys[0])))
    if result.get(keys[1]) != binding.identity_hash:
        raise ValueError("synthesis_result_identity")
    return binding


def synthesis_experiment_root(binding: SynthesisFinishBinding) -> Path:
    checked = SynthesisFinishBinding.model_validate_json(canonical_json(binding))
    return Path("experiments") / "synthesis-finish-variants" / checked.identity_hash
