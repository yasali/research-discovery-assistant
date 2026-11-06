"""Distinct supported comparison freeze and attributed inputs; no automatic execution."""

import hashlib
import json
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal, Self

from pydantic import AwareDatetime, Field, field_validator, model_validator

from research_assistant.acquisition import _json_object, _reject_constant, read_regular
from research_assistant.comparison_qualification import ComparisonQualificationScope
from research_assistant.conditional_description import PROPOSAL_HASH
from research_assistant.contracts import (
    ModelIdentity,
    NonBlank,
    Record,
    Sha256,
    canonical_json,
    text_sha256,
)
from research_assistant.investigate_comparison import PARENT_HASH, TASK_IDS
from research_assistant.single_readiness import public_single_recipe

Arm = Literal["matched_fixed_report2048", "single_required_gaps", "single_variant"]
ARMS: tuple[Arm, ...] = ("matched_fixed_report2048", "single_required_gaps", "single_variant")


class ComparisonAdmissionError(ValueError):
    def __init__(self, code: str):
        self.code = code
        super().__init__(code)


def encoded(value: object) -> str:
    return json.dumps(
        value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False
    )


def decode(raw: bytes) -> Any:
    return json.loads(raw, object_pairs_hook=_json_object, parse_constant=_reject_constant)


def checked_record[T: Record](record: type[T], raw: bytes) -> T:
    body = decode(raw)
    checked = record.model_validate_json(raw)
    if encoded(body) != canonical_json(checked):
        raise ComparisonAdmissionError("comparison_record_coercion")
    return checked


class ComparisonReference(Record):
    path: str = Field(min_length=1, max_length=512)
    sha256: Sha256


def read_bound(root: Path, reference: ComparisonReference, maximum: int = 8_388_608) -> bytes:
    relative = Path(reference.path)
    if relative.is_absolute() or not relative.parts or ".." in relative.parts:
        raise ComparisonAdmissionError("comparison_reference_path")
    path = root.resolve() / relative
    if path.resolve() != path.absolute():
        raise ComparisonAdmissionError("comparison_reference_path")
    raw = read_regular(path, maximum)
    if hashlib.sha256(raw).hexdigest() != reference.sha256:
        raise ComparisonAdmissionError("comparison_reference_changed")
    return raw


@dataclass(frozen=True)
class SupportedComparisonPlan:
    """Authenticated proposal bytes; views cannot edit the frozen protocol."""

    raw: bytes

    @property
    def body(self) -> dict[str, Any]:
        result: dict[str, Any] = decode(self.raw)
        return result

    @property
    def schedule(self) -> tuple[dict[str, Any], ...]:
        return tuple(self.body["planned_slots"])


def load_supported_plan(root: Path, reference: ComparisonReference) -> SupportedComparisonPlan:
    if reference.sha256 != PROPOSAL_HASH:
        raise ComparisonAdmissionError("comparison_proposal_not_adopted")
    raw = read_bound(root, reference, 131_072)
    plan = SupportedComparisonPlan(raw)
    body = plan.body
    recipe = public_single_recipe()
    if (
        body["legacy_parent_hash"] != PARENT_HASH
        or tuple(task["task_id"] for task in body["tasks"]) != TASK_IDS
        or body["reference_public_recipe_hash"] != recipe.identity_hash
        or body["corpus_hash"] != recipe.corpus_hash
        or body["allocation"] != {"action_selection": 512, "report_synthesis": 2048}
        or body["root_limits"] != recipe.root_ceiling.model_dump(mode="json")
        or len(body["planned_slots"]) != 15
    ):
        raise ComparisonAdmissionError("comparison_proposal_protocol")
    return plan


class ComparisonPreparationScope(Record):
    schema_version: Literal["comparison-preparation-scope-v1"]
    proposal_hash: Literal["92e27c4b1c6c62080bae975e3dd8a3b890dc28c2c9aa8eac7ef9fea8cfab05ec"]
    attempt_id: str = Field(pattern=r"^[0-9a-f]{32}$")
    arm: Arm
    code_hash: Sha256
    lock_hash: Sha256
    settings_hash: Sha256
    corpus_hash: Sha256
    index_hash: Sha256
    binding_hash: Sha256
    profile_hash: Sha256
    native_chain_hash: Sha256 | None

    @model_validator(mode="after")
    def phase_identity(self) -> Self:
        if (self.arm == "matched_fixed_report2048") != (self.native_chain_hash is None):
            raise ValueError("comparison_trial_native_linkage")
        return self

    @property
    def identity_hash(self) -> str:
        checked = ComparisonPreparationScope.model_validate_json(canonical_json(self))
        return text_sha256(canonical_json(checked))


class NativeQualificationReferences(Record):
    scope: ComparisonQualificationScope
    counter: Sha256
    research: Sha256
    synthesis: Sha256

    @property
    def identity_hash(self) -> str:
        return text_sha256(canonical_json(NativeQualificationReferences.model_validate(self)))


class ComparisonTrialEvidence(Record):
    schema_version: Literal["comparison-trial-evidence-v1"]
    scope: ComparisonPreparationScope
    bundle: ComparisonReference


class ComparisonArmQualifications(Record):
    arm: Arm
    native: NativeQualificationReferences | None
    trial: ComparisonReference

    @model_validator(mode="after")
    def arm_identity(self) -> Self:
        if (self.arm == "matched_fixed_report2048") != (self.native is None) or (
            self.native is not None and self.native.scope.arm != self.arm
        ):
            raise ValueError("comparison_qualification_arm")
        return self


class ComparisonExecutionManifest(Record):
    schema_version: Literal["supported-comparison-execution-v1"]
    proposal: ComparisonReference
    attempt_id: str = Field(pattern=r"^[0-9a-f]{32}$")
    frozen_at: AwareDatetime
    code_hash: Sha256
    lock_hash: Sha256
    settings_hash: Sha256
    corpus_hash: Sha256
    index_hash: Sha256
    model_identity: ModelIdentity
    prediction: ComparisonReference
    source_review: ComparisonReference
    cache_backend: ComparisonReference
    qualifications: tuple[ComparisonArmQualifications, ...] = Field(min_length=3, max_length=3)

    @model_validator(mode="after")
    def complete_inventory(self) -> Self:
        if (
            tuple(q.arm for q in self.qualifications) != ARMS
            or self.proposal.sha256 != PROPOSAL_HASH
        ):
            raise ValueError("comparison_manifest_inventory")
        return self

    @property
    def identity_hash(self) -> str:
        return text_sha256(canonical_json(ComparisonExecutionManifest.model_validate(self)))


class AttributedComparisonInput(Record):
    proposal_hash: Literal["92e27c4b1c6c62080bae975e3dd8a3b890dc28c2c9aa8eac7ef9fea8cfab05ec"]
    attributed_to: NonBlank
    recorded_at: AwareDatetime


class ComparisonPrediction(AttributedComparisonInput):
    kind: Literal["prediction"]
    tool_use: str = Field(min_length=20, max_length=4000)
    cited_evidence: str = Field(min_length=20, max_length=4000)
    latency: str = Field(min_length=20, max_length=4000)
    retrospective: Literal[False]

    @field_validator("retrospective", mode="before")
    @classmethod
    def exact_false(cls, value: Any) -> Any:
        if value is not False:
            raise ValueError("comparison_prediction_prospective")
        return value


class ComparisonSourceReview(AttributedComparisonInput):
    kind: Literal["source_readiness"]
    corpus_hash: Sha256
    task_ids: tuple[str, ...]
    scope_and_limitations: str = Field(min_length=40, max_length=8000)
    ready_for_development_exercise: Literal[True]

    @field_validator("ready_for_development_exercise", mode="before")
    @classmethod
    def exact_true(cls, value: Any) -> Any:
        if value is not True:
            raise ValueError("comparison_source_review_required")
        return value


class ComparisonCacheBackend(AttributedComparisonInput):
    kind: Literal["cache_backend_conditions"]
    corpus_hash: Sha256
    conditions: str = Field(min_length=40, max_length=8000)
    same_resident_model: Literal[True]
    frozen_source_cache: Literal[True]
    concurrent_requests: Literal[1]
    implicit_warmup: Literal[False]

    @field_validator("same_resident_model", "frozen_source_cache", mode="before")
    @classmethod
    def exact_true(cls, value: Any) -> Any:
        if value is not True:
            raise ValueError("comparison_cache_conditions_required")
        return value

    @field_validator("implicit_warmup", mode="before")
    @classmethod
    def exact_false(cls, value: Any) -> Any:
        if value is not False:
            raise ValueError("comparison_cache_conditions_required")
        return value

    @field_validator("concurrent_requests", mode="before")
    @classmethod
    def exact_integer(cls, value: Any) -> Any:
        if type(value) is not int:
            raise ValueError("comparison_cache_conditions_required")
        return value


def verify_attributed_inputs(root: Path, manifest: ComparisonExecutionManifest) -> None:
    records = [
        checked_record(ComparisonPrediction, read_bound(root, manifest.prediction)),
        checked_record(ComparisonSourceReview, read_bound(root, manifest.source_review)),
        checked_record(ComparisonCacheBackend, read_bound(root, manifest.cache_backend)),
    ]
    if manifest.frozen_at > datetime.now(UTC):
        raise ComparisonAdmissionError("comparison_future_freeze")
    for record in records:
        if not datetime(2026, 11, 5, tzinfo=UTC) <= record.recorded_at <= manifest.frozen_at:
            raise ComparisonAdmissionError("comparison_attribution_time")
    source, cache = records[1], records[2]
    assert isinstance(source, ComparisonSourceReview) and isinstance(cache, ComparisonCacheBackend)
    if (source.corpus_hash, cache.corpus_hash) != (
        manifest.corpus_hash,
        manifest.corpus_hash,
    ) or source.task_ids != TASK_IDS:
        raise ComparisonAdmissionError("comparison_attribution_scope")
    for text in (
        records[0].model_dump().get("tool_use"),
        records[0].model_dump().get("cited_evidence"),
        records[0].model_dump().get("latency"),
    ):
        if not isinstance(text, str) or len(text.strip()) < 20:
            raise ComparisonAdmissionError("comparison_prediction_required")
    if len(source.scope_and_limitations.strip()) < 40 or len(cache.conditions.strip()) < 40:
        raise ComparisonAdmissionError("comparison_scope_conditions_required")
