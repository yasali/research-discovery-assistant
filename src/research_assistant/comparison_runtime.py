"""Typed comparison runtime metadata; historical verification never grants admission."""

import json
from collections.abc import Mapping, Sequence
from typing import Any, Literal, Self

from pydantic import model_validator

from research_assistant.conditional_description import (
    PROPOSAL_HASH as PROPOSAL_HASH,
)
from research_assistant.conditional_description import (
    ConditionalDescriptionBinding,
    description_tools,
)
from research_assistant.contracts import (
    EvaluationBinding,
    Identifier,
    ModelIdentity,
    Record,
    Sha256,
    TaskRecord,
    canonical_json,
    text_sha256,
)
from research_assistant.finish_policies import (
    SynthesisFinishBinding,
    synthesis_binding_for_calls,
    synthesis_binding_from_runtime,
    synthesis_call_view,
    synthesis_runtime,
)
from research_assistant.finish_schemas import FinishView

AgentSynthesisBinding = SynthesisFinishBinding | ConditionalDescriptionBinding


class ComparisonReadiness(Record):
    """An authenticated new chain, never a legacy counter receipt."""

    scope_hash: Sha256
    chain_hash: Sha256
    counter_profile_hash: Sha256
    identity: ModelIdentity


class ComparisonRootBinding(Record):
    schema_version: Literal["supported-comparison-root-v1"]
    proposal_hash: Literal["92e27c4b1c6c62080bae975e3dd8a3b890dc28c2c9aa8eac7ef9fea8cfab05ec"]
    purpose: Literal["qualification", "comparison"]
    scope_hash: Sha256
    arm: Literal["matched_fixed_report2048", "single_required_gaps", "single_variant"]
    slot: str
    root_id: Identifier
    request_hash: Sha256
    base_configuration_hash: Sha256
    code_hash: Sha256
    lock_hash: Sha256
    settings_hash: Sha256
    corpus_hash: Sha256
    profile_hash: Sha256
    model_identity: ModelIdentity
    binding_hash: Sha256
    qualification_hash: Sha256 | None
    evaluation: EvaluationBinding | None
    evidence_kind: Literal["fixture", "actual_local_model"]

    @model_validator(mode="after")
    def purpose_identity(self) -> Self:
        if self.purpose == "comparison":
            evaluation = self.evaluation
            if (
                evaluation is None
                or evaluation.evaluation_id != "supported-comparison:" + self.scope_hash
                or self.slot != f"proposal-v1:{self.arm}:{evaluation.development_task_id}:1"
                or self.qualification_hash is None
                or evaluation.repetition != 1
                or evaluation.review_basis != "human_source_review"
            ):
                raise ValueError("comparison_root_evaluation")
        elif self.evaluation is not None or self.slot != "qualification:" + self.arm:
            raise ValueError("comparison_trial_evaluation")
        if self.arm != "matched_fixed_report2048" and self.qualification_hash is None:
            raise ValueError("comparison_native_qualification_required")
        return self

    @property
    def identity_hash(self) -> str:
        checked = ComparisonRootBinding.model_validate_json(canonical_json(self))
        return text_sha256(canonical_json(checked))


def comparison_runtime(binding: ComparisonRootBinding) -> dict[str, str]:
    checked = ComparisonRootBinding.model_validate_json(canonical_json(binding))
    return {
        "supported_comparison_root": canonical_json(checked),
        "supported_comparison_root_hash": checked.identity_hash,
    }


def verify_comparison_runtime(
    runtime: Mapping[str, str | None], task: TaskRecord, profile_hash: str | None
) -> ComparisonRootBinding | None:
    names = ("supported_comparison_root", "supported_comparison_root_hash")
    context = task.execution_context
    expected = (
        context is not None
        and context.evaluation is not None
        and context.evaluation.evaluation_id.startswith("supported-comparison:")
    )
    if not any(key in runtime for key in names):
        if expected:
            raise ValueError("comparison_root_binding_missing")
        return None
    raw = runtime.get(names[0])
    if not isinstance(raw, str):
        raise ValueError("comparison_root_binding_missing")
    binding = ComparisonRootBinding.model_validate_json(raw)
    owner = "local-comparison" if binding.purpose == "comparison" else "local-comparison-check"
    if (
        raw != canonical_json(binding)
        or runtime.get(names[1]) != binding.identity_hash
        or task.configuration_hash != binding.identity_hash
        or task.task_id != binding.root_id
        or task.owner_id != owner
        or context is None
        or binding.request_hash != text_sha256(canonical_json(task.request))
        or context.code_hash != binding.code_hash
        or context.lock_hash != binding.lock_hash
        or context.corpus_hash != binding.corpus_hash
        or context.evaluation != binding.evaluation
        or (profile_hash is not None and binding.profile_hash != profile_hash)
        or context.expected_model_tag != binding.model_identity.model_tag
        or context.expected_model_digest != binding.model_identity.digest
        or task.request.mode != ("fixed" if binding.arm == "matched_fixed_report2048" else "single")
    ):
        raise ValueError("comparison_root_binding_identity")
    return binding


def agent_synthesis_binding_for_calls(
    calls: Sequence[dict[str, Any]],
) -> AgentSynthesisBinding | None:
    declarations = [c.get("conditional_description_binding") for c in calls]
    if not any(d is not None for d in declarations):
        return synthesis_binding_for_calls(calls)
    if any(
        declaration is None
        or any(
            c.get(key) is not None
            for key in (
                "description_variant",
                "finish_binding",
                "synthesis_finish_binding",
            )
        )
        for c, declaration in zip(calls, declarations, strict=True)
    ):
        raise ValueError("mixed_comparison_description_bindings")
    bindings = [
        ConditionalDescriptionBinding.model_validate_json(json.dumps(d)) for d in declarations
    ]
    if any(binding != bindings[0] for binding in bindings):
        raise ValueError("mixed_comparison_description_bindings")
    return bindings[0]


def agent_synthesis_call_view(
    binding: AgentSynthesisBinding, wire: str, synthesis: bool
) -> FinishView:
    if isinstance(binding, SynthesisFinishBinding):
        return synthesis_call_view(binding, wire, synthesis)
    from research_assistant.acquisition import _json_object, _reject_constant
    from research_assistant.agent_tokens import _json, agent_tool_definitions

    checked = ConditionalDescriptionBinding.model_validate_json(canonical_json(binding))
    body = json.loads(wire, object_pairs_hook=_json_object, parse_constant=_reject_constant)
    if not synthesis:
        if body["tools"] != description_tools():
            raise ValueError("comparison_description_wire_identity")
        body["tools"] = agent_tool_definitions()
    return synthesis_call_view(checked.baseline_binding, _json(body), synthesis)


def agent_synthesis_runtime(binding: AgentSynthesisBinding | None) -> dict[str, str]:
    if not isinstance(binding, ConditionalDescriptionBinding):
        return synthesis_runtime(binding)
    checked = ConditionalDescriptionBinding.model_validate_json(canonical_json(binding))
    return {
        "conditional_description_binding": canonical_json(checked),
        "conditional_description_binding_hash": checked.identity_hash,
    }


def agent_synthesis_binding_from_runtime(
    runtime: Mapping[str, str | None],
) -> AgentSynthesisBinding | None:
    keys = ("conditional_description_binding", "conditional_description_binding_hash")
    if not any(key in runtime for key in keys):
        return synthesis_binding_from_runtime(dict(runtime))
    raw = runtime.get(keys[0])
    if not isinstance(raw, str) or any(
        key in runtime
        for key in (
            "synthesis_finish_binding",
            "synthesis_finish_binding_hash",
            "finish_binding",
            "description_variant_hash",
        )
    ):
        raise ValueError("mixed_comparison_description_runtime")
    checked = ConditionalDescriptionBinding.model_validate_json(raw)
    if raw != canonical_json(checked) or runtime.get(keys[1]) != checked.identity_hash:
        raise ValueError("comparison_description_runtime_identity")
    return checked
