"""Fixed opt-in finish views; typed validity never establishes source or semantic validity."""

import json
from collections.abc import Sequence
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Any, Literal, Self

from pydantic import Field, StringConstraints, model_validator

from research_assistant.contracts import (
    EvidenceItem,
    Identifier,
    NonBlank,
    Record,
    Sha256,
    canonical_json,
    text_sha256,
)
from research_assistant.evidence import ModelComparison

FinishView = Literal["full", "findings-v1", "findings-required-gaps-v1"]
_Short = Annotated[NonBlank, StringConstraints(max_length=240)]
_Qualifier = Annotated[NonBlank, StringConstraints(max_length=120)]
_Uncertainty = Annotated[NonBlank, StringConstraints(max_length=160)]


def _json(value: object) -> str:
    return json.dumps(
        value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False
    )


class _Finding(EvidenceItem):
    claim: _Short
    evidence_ids: tuple[Identifier, ...] = Field(min_length=1, max_length=3)
    qualifiers: tuple[_Qualifier, ...] = Field(default=(), max_length=2)
    uncertainty: _Uncertainty | None = None


class _FindingsV1(Record):
    completeness: Literal["complete", "partial", "insufficient"]
    findings: tuple[_Finding, ...] = Field(default=(), max_length=3)
    gaps: tuple[_Short, ...] = Field(default=(), max_length=3)

    @model_validator(mode="after")
    def original_rules(self) -> Self:
        ModelComparison.model_validate_json(self.model_dump_json())
        return self


class _RequiredGapsV1(_FindingsV1):
    gaps: tuple[_Short, ...] = Field(..., max_length=3)


def finish_schema(view: FinishView = "full") -> dict[str, Any]:
    """Return an independent fixed schema; no file, model or provider access."""
    if view not in ("full", "findings-v1", "findings-required-gaps-v1"):
        raise ValueError("unsupported_finish_view")
    schema: dict[str, Any] = json.loads(_fixed_finish_schema_json(view))
    return schema


@lru_cache(maxsize=3)
def _fixed_finish_schema_json(view: FinishView) -> str:
    if view == "full":
        return _json(ModelComparison.model_json_schema())
    model = _RequiredGapsV1 if view == "findings-required-gaps-v1" else _FindingsV1
    schema = model.model_json_schema()
    schema["title"] = "ModelComparison"
    schema["description"] = (
        "Bounded research findings and explicit gaps; original source validation still applies."
    )
    return _json(schema)


def validate_finish_arguments(
    arguments: dict[str, Any], view: FinishView = "full"
) -> ModelComparison:
    if view in ("findings-v1", "findings-required-gaps-v1"):
        model = _RequiredGapsV1 if view == "findings-required-gaps-v1" else _FindingsV1
        bounded = model.model_validate_json(_json(arguments))
        return ModelComparison.model_validate_json(bounded.model_dump_json())
    if view != "full":
        raise ValueError("unsupported_finish_view")
    return ModelComparison.model_validate_json(_json(arguments))


class FinishSchemaBinding(Record):
    """Portable fixed view plus exact profile; it grants no execution/readiness permission."""

    schema_version: Literal["finish-schema-binding-v1"] = "finish-schema-binding-v1"
    view: Literal["findings-v1"] = "findings-v1"
    schema_hash: Sha256
    registry_hash: Sha256
    profile_hash: Sha256
    profile: dict[str, Any]

    @model_validator(mode="after")
    def exact_identity(self) -> Self:
        from research_assistant.agent_tokens import AgentCounterProfile, agent_tool_definitions

        profile = AgentCounterProfile.model_validate_json(_json(self.profile))
        registry = agent_tool_definitions(finish_view=self.view)
        if (
            self.schema_hash != text_sha256(_json(finish_schema(self.view)))
            or self.registry_hash != text_sha256(_json(registry))
            or self.profile_hash != text_sha256(_json(self.profile))
            or profile.tool_schema_sha256 != self.registry_hash
            or _json(self.profile) != _json(profile.model_dump(mode="json"))
        ):
            raise ValueError("finish_binding_identity")
        return self

    @classmethod
    def for_profile(cls, profile: dict[str, Any]) -> Self:
        # Validate a detached JSON view so a caller cannot mutate the binding through its input.
        return cls.model_validate_json(
            _json(
                {
                    "schema_hash": text_sha256(_json(finish_schema("findings-v1"))),
                    "registry_hash": profile["tool_schema_sha256"],
                    "profile_hash": text_sha256(_json(profile)),
                    "profile": profile,
                }
            )
        )

    @property
    def identity_hash(self) -> str:
        return text_sha256(canonical_json(self))

    @property
    def baseline_registry_hash(self) -> str:
        from research_assistant.agent_tokens import agent_tool_definitions

        return text_sha256(_json(agent_tool_definitions()))

    @property
    def baseline_profile_hash(self) -> str:
        return text_sha256(
            _json(self.profile | {"tool_schema_sha256": self.baseline_registry_hash})
        )

    def restore_wire_for_comparison(self, wire: str) -> str:
        """Inspect a declared schema substitution; never dispatch or count this restored view."""
        from research_assistant.acquisition import _json_object, _reject_constant
        from research_assistant.agent_tokens import agent_tool_definitions

        FinishSchemaBinding.model_validate_json(canonical_json(self))
        body = json.loads(wire, object_pairs_hook=_json_object, parse_constant=_reject_constant)
        candidate = agent_tool_definitions(finish_view=self.view)
        standard = agent_tool_definitions()
        if body["tools"] == candidate:
            body["tools"] = standard
        elif body["tools"] == candidate[-1:]:
            body["tools"] = standard[-1:]
        else:
            raise ValueError("undeclared_finish_schema_delta")
        return _json(body)


def finish_binding_for_calls(calls: Sequence[dict[str, Any]]) -> FinishSchemaBinding | None:
    declarations = [
        FinishSchemaBinding.model_validate_json(_json(call["finish_binding"]))
        if call.get("finish_binding") is not None
        else None
        for call in calls
    ]
    binding = declarations[0] if declarations else None
    if any(value != binding for value in declarations) or (
        binding is not None and any(call.get("description_variant") is not None for call in calls)
    ):
        raise ValueError("mixed_finish_bindings")
    return binding


def finish_runtime(binding: FinishSchemaBinding | None) -> dict[str, str]:
    if binding is None:
        return {}
    validated = FinishSchemaBinding.model_validate_json(canonical_json(binding))
    return {
        "finish_schema_binding": canonical_json(validated),
        "finish_schema_binding_hash": validated.identity_hash,
    }


def binding_from_runtime(runtime: dict[str, str | None]) -> FinishSchemaBinding | None:
    keys = ("finish_schema_binding", "finish_schema_binding_hash")
    if not any(key in runtime for key in keys):
        return None
    raw = runtime.get(keys[0])
    if not isinstance(raw, str):
        raise ValueError("missing_finish_binding")
    binding = FinishSchemaBinding.model_validate_json(raw)
    if raw != canonical_json(binding) or runtime.get(keys[1]) != binding.identity_hash:
        raise ValueError("finish_runtime_identity")
    return binding


def finish_result(binding: FinishSchemaBinding | None) -> dict[str, Any]:
    if binding is None:
        return {}
    validated = FinishSchemaBinding.model_validate_json(canonical_json(binding))
    return {
        "finish_binding": validated.model_dump(mode="json"),
        "finish_binding_hash": validated.identity_hash,
    }


def binding_from_result(result: dict[str, Any]) -> FinishSchemaBinding | None:
    if not any(key in result for key in ("finish_binding", "finish_binding_hash")):
        return None
    binding = FinishSchemaBinding.model_validate_json(_json(result.get("finish_binding")))
    if result.get("finish_binding_hash") != binding.identity_hash:
        raise ValueError("finish_result_identity")
    return binding


def finish_experiment_root(binding: FinishSchemaBinding | None) -> Path:
    root = Path("experiments")
    return root / "finish-schema-variants" / binding.identity_hash if binding is not None else root
