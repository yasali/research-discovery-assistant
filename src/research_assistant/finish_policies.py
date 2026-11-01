"""Passive fixed conditional finish identities; no runtime or qualification authority."""

import json
from typing import Any, Literal, Self

from pydantic import field_validator, model_validator

from research_assistant.contracts import Record, Sha256, canonical_json, text_sha256
from research_assistant.evidence import ModelComparison
from research_assistant.finish_schemas import finish_schema

SynthesisPolicy = Literal["findings-on-synthesis-v1"]


def _json(value: object) -> str:
    return json.dumps(
        value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False
    )


def synthesis_tool_definitions() -> list[dict[str, Any]]:
    from research_assistant.agent_tokens import agent_tool_definitions

    return agent_tool_definitions(finish_view="findings-v1")[-1:]


class SynthesisCounterProfile(Record):
    profile_version: Literal["agent-counter-synthesis-v1"]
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
            or self.synthesis_tool_schema_sha256 != text_sha256(_json(synthesis_tool_definitions()))
            or self.framework_schema_sha256
            != text_sha256(_json(ModelComparison.model_json_schema()))
            or self.synthesis_schema_sha256 != text_sha256(_json(finish_schema("findings-v1")))
        ):
            raise ValueError("conditional_profile_identity")
        return self

    @classmethod
    def from_baseline(cls, profile: dict[str, Any]) -> Self:
        from research_assistant.agent_tokens import AgentCounterProfile, agent_tool_definitions

        baseline = AgentCounterProfile.model_validate_json(_json(profile))
        if _json(profile) != _json(
            baseline.model_dump(mode="json")
        ) or baseline.tool_schema_sha256 != text_sha256(_json(agent_tool_definitions())):
            raise ValueError("full_baseline_profile_required")
        return cls.model_validate_json(
            _json(
                profile
                | {
                    "profile_version": "agent-counter-synthesis-v1",
                    "synthesis_tool_schema_sha256": text_sha256(
                        _json(synthesis_tool_definitions())
                    ),
                    "framework_schema_sha256": text_sha256(
                        _json(ModelComparison.model_json_schema())
                    ),
                    "synthesis_schema_sha256": text_sha256(_json(finish_schema("findings-v1"))),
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

    @model_validator(mode="after")
    def exact_identity(self) -> Self:
        if (
            self.profile_hash != text_sha256(canonical_json(self.profile))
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
