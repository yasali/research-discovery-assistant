"""One trusted, file-bound description delta; no global mutation or execution permission."""

import copy
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal, Self

from pydantic import Field, model_validator

from research_assistant.acquisition import _json_object, _reject_constant, read_regular
from research_assistant.adapters.model import ModelError
from research_assistant.contracts import Record, Sha256, canonical_json, text_sha256


def _json(value: object) -> str:
    return json.dumps(
        value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False
    )


class DescriptionVariantRecord(Record):
    schema_version: Literal["single-description-variant-v1"] = "single-description-variant-v1"
    parent_plan_hash: Sha256
    tool: Literal["search_passages"] = "search_passages"
    baseline_description: str = Field(min_length=1, max_length=2000)
    description: str = Field(min_length=1, max_length=2000)
    baseline_registry_hash: Sha256
    variant_registry_hash: Sha256
    baseline_profile_hash: Sha256
    variant_profile_hash: Sha256
    variant_profile: dict[str, Any]

    @model_validator(mode="after")
    def exact_delta(self) -> Self:
        from research_assistant.agent_tokens import AgentCounterProfile, agent_tool_definitions

        registry = agent_tool_definitions()
        variant = self.apply(registry)
        profile = AgentCounterProfile.model_validate_json(_json(self.variant_profile))
        baseline_profile = profile.model_dump(mode="json") | {
            "tool_schema_sha256": self.baseline_registry_hash
        }
        if (
            not self.description.strip()
            or self.description == self.baseline_description
            or _json(self.variant_profile) != _json(profile.model_dump(mode="json"))
            or profile.tool_schema_sha256 != text_sha256(_json(variant))
            or text_sha256(_json(self.variant_profile)) != self.variant_profile_hash
            or text_sha256(_json(baseline_profile)) != self.baseline_profile_hash
        ):
            raise ValueError("undeclared profile delta")
        return self

    @property
    def identity_hash(self) -> str:
        return text_sha256(canonical_json(self))

    def apply(self, registry: list[dict[str, Any]]) -> list[dict[str, Any]]:
        if text_sha256(_json(registry)) != self.baseline_registry_hash:
            raise ValueError("baseline registry changed")
        changed = copy.deepcopy(registry)
        tool = next(t for t in changed if t["function"]["name"] == self.tool)
        if tool["function"]["description"] != self.baseline_description:
            raise ValueError("baseline description changed")
        tool["function"]["description"] = self.description
        if text_sha256(_json(changed)) != self.variant_registry_hash:
            raise ValueError("undeclared registry delta")
        return changed

    def restore_wire(self, wire: str) -> str:
        from research_assistant.agent_tokens import agent_tool_definitions

        body = json.loads(wire)
        standard = agent_tool_definitions()
        variant = self.apply(standard)
        if body["tools"] == variant:
            body["tools"] = standard
        elif body["tools"] != variant[-1:]:
            raise ValueError("undeclared wire delta")
        return _json(body)


def _record(path: Path, expected: str) -> DescriptionVariantRecord:
    try:
        raw = read_regular(path, 65_536)
        if text_sha256(raw.decode()) != expected:
            raise ValueError("parent changed")
        plan = json.loads(raw, object_pairs_hook=_json_object, parse_constant=_reject_constant)
        context, change = plan["frozen_context"], plan["one_variable"]
        if (
            plan["schema_version"] != "investigate-comparison-plan-v1"
            or plan["purpose"] != "public_development_plan_only"
            or plan["execution_state"] != "blocked_not_executable"
            or change["kind"] != "tool_description"
            or change["tool"] != "search_passages"
            or change["json_pointer"] != "/2/function/description"
        ):
            raise ValueError("invalid variant declaration")
        return DescriptionVariantRecord.model_validate_json(
            _json(
                {
                    "parent_plan_hash": expected,
                    "tool": change["tool"],
                    "baseline_description": change["baseline"],
                    "description": change["variant"],
                    "baseline_registry_hash": context["baseline_registry_hash"],
                    "variant_registry_hash": change["variant_registry_hash"],
                    "baseline_profile_hash": context["baseline_profile_hash"],
                    "variant_profile_hash": change["expected_derived_variant_profile_hash"],
                    "variant_profile": change["expected_derived_variant_profile"],
                }
            )
        )
    except Exception:
        raise ModelError("invalid_description_variant") from None


@dataclass(frozen=True)
class BoundDescriptionVariant:
    plan_path: Path
    record: DescriptionVariantRecord

    @classmethod
    def load(cls, path: Path, expected_sha256: str) -> Self:
        path = path.resolve()
        return cls(path, _record(path, expected_sha256))

    @property
    def identity_hash(self) -> str:
        return self.record.identity_hash

    def validate_source(self) -> None:
        if _record(self.plan_path, self.record.parent_plan_hash) != self.record:
            raise ModelError("invalid_description_variant")
