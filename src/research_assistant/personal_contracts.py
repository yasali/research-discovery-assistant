"""Independent personal values, sparse drafts and development-only records; no storage IO."""

import re
from typing import Annotated, Any, Literal, Self

from pydantic import AwareDatetime, Field, model_serializer, model_validator

from research_assistant.contracts import (
    Identifier,
    NonBlank,
    Record,
    ResearchInput,
    Sha256,
    SourceType,
    canonical_json,
    text_sha256,
)
from research_assistant.coordinate_contracts import CoordinateSubmission

PositiveVersion = Annotated[int, Field(strict=True, ge=1, le=2_147_483_647)]
PriorVersion = Annotated[int, Field(strict=True, ge=0, le=2_147_483_647)]
Year = Annotated[int, Field(strict=True, ge=1000, le=9999)]
Presentation = Literal["standard", "concise"]
PreferenceKind = Literal["topic", "publication_dates", "full_text_only", "presentation"]
PersonalField = Literal[
    "question", "filters.year_from", "filters.year_to", "filters.full_text_only", "presentation"
]
NativePersonalRequest = ResearchInput | CoordinateSubmission


def exact_text(value: str) -> str:
    if not value.strip() or value != value.strip():
        raise ValueError("personal_exact_nonblank_text")
    return value


def unique(values: tuple[str, ...]) -> None:
    if len(set(values)) != len(values):
        raise ValueError("personal_duplicate_reference")


class PersonalRecord(Record):
    @property
    def identity_hash(self) -> str:
        return text_sha256(canonical_json(self))


class TopicPreference(PersonalRecord):
    kind: Literal["topic"] = "topic"
    value: str = Field(min_length=1, max_length=1600)

    @model_validator(mode="after")
    def exact(self) -> Self:
        exact_text(self.value)
        return self


class PublicationDatesPreference(PersonalRecord):
    kind: Literal["publication_dates"] = "publication_dates"
    year_from: Year | None = None
    year_to: Year | None = None

    @model_validator(mode="after")
    def ordered(self) -> Self:
        if (
            self.year_from is not None
            and self.year_to is not None
            and self.year_from > self.year_to
        ):
            raise ValueError("personal_reversed_dates")
        return self


class FullTextPreference(PersonalRecord):
    kind: Literal["full_text_only"] = "full_text_only"
    value: bool = Field(strict=True)


class PresentationPreference(PersonalRecord):
    kind: Literal["presentation"] = "presentation"
    value: Presentation


PreferenceValue = Annotated[
    TopicPreference | PublicationDatesPreference | FullTextPreference | PresentationPreference,
    Field(discriminator="kind"),
]


class PreferenceSave(PersonalRecord):
    preference: PreferenceValue


class PreferenceEdit(PreferenceSave):
    expected_version: PositiveVersion


class PreferenceDelete(PersonalRecord):
    expected_version: PositiveVersion


class PreferenceRecord(PersonalRecord):
    schema_version: Literal["personal-preference-v1"] = "personal-preference-v1"
    preference_id: Identifier
    owner_id: Identifier
    version: PositiveVersion
    created_at: AwareDatetime
    updated_at: AwareDatetime
    preference: PreferenceValue

    @model_validator(mode="after")
    def timeline(self) -> Self:
        if self.updated_at < self.created_at:
            raise ValueError("personal_preference_time")
        return self


class PreferenceReference(PersonalRecord):
    preference_id: Identifier
    version: PositiveVersion


class ExplicitFilters(PersonalRecord):
    year_from: Year | None = None
    year_to: Year | None = None
    full_text_only: bool | None = Field(default=None, strict=True)

    @model_serializer
    def sparse(self) -> dict[str, Any]:
        return {key: getattr(self, key) for key in self.model_fields_set}

    @model_validator(mode="after")
    def explicit_values(self) -> Self:
        if "full_text_only" in self.model_fields_set and self.full_text_only is None:
            raise ValueError("personal_boolean_required")
        if (
            self.year_from is not None
            and self.year_to is not None
            and self.year_from > self.year_to
        ):
            raise ValueError("personal_reversed_dates")
        return self


class ExplicitChoices(PersonalRecord):
    question: str | None = Field(default=None, max_length=1600)
    filters: ExplicitFilters = Field(default_factory=ExplicitFilters)
    presentation: Presentation | None = None

    @model_serializer
    def sparse(self) -> dict[str, Any]:
        return {key: getattr(self, key) for key in self.model_fields_set}

    @model_validator(mode="after")
    def explicit_question(self) -> Self:
        if "presentation" in self.model_fields_set and self.presentation is None:
            raise ValueError("personal_presentation_required")
        if "question" in self.model_fields_set:
            if self.question is None:
                raise ValueError("personal_question_required")
            exact_text(self.question)
        return self


class PersonalDraft(PersonalRecord):
    schema_version: Literal["personal-draft-v1"] = "personal-draft-v1"
    mode: Literal["fixed", "single", "coordinate"] = "fixed"
    corpus_id: Identifier
    selected: tuple[PreferenceReference, ...] = Field(default=(), max_length=4)
    explicit: ExplicitChoices = Field(default_factory=ExplicitChoices)
    paper_ids: tuple[Identifier, ...] = Field(default=(), max_length=5)
    worker_count: Annotated[int, Field(strict=True, ge=1, le=3)] | None = None

    @model_validator(mode="after")
    def native_controls(self) -> Self:
        unique(tuple(ref.preference_id for ref in self.selected))
        unique(self.paper_ids)
        if self.paper_ids and self.mode != "fixed":
            raise ValueError("personal_fixed_paper_selection")
        if self.worker_count is not None and self.mode != "coordinate":
            raise ValueError("personal_coordinate_worker_count")
        return self


class AppliedField(PersonalRecord):
    field: PersonalField
    preference_id: Identifier
    version: PositiveVersion
    value: str | int | bool | None


class ExplicitOverride(PersonalRecord):
    field: PersonalField
    value: str | int | bool | None


class PreferencePreview(PersonalRecord):
    schema_version: Literal["personal-preview-v1"] = "personal-preview-v1"
    request: NativePersonalRequest
    presentation: Presentation
    applied: tuple[AppliedField, ...] = Field(max_length=5)
    explicit: tuple[ExplicitOverride, ...] = Field(max_length=5)
    preview_hash: Sha256

    @model_validator(mode="after")
    def fields(self) -> Self:
        unique(tuple(a.field for a in self.applied))
        unique(tuple(a.field for a in self.explicit))
        if {a.field for a in self.applied} & {a.field for a in self.explicit}:
            raise ValueError("personal_ambiguous_origin")
        return self


class PersonalSubmission(PersonalRecord):
    draft: PersonalDraft
    preview_hash: Sha256


class AppliedReference(PersonalRecord):
    field: PersonalField
    preference_id: Identifier
    version: PositiveVersion
    value_hash: Sha256


class AppliedContext(PersonalRecord):
    schema_version: Literal["personal-applied-context-v1"] = "personal-applied-context-v1"
    task_id: Identifier
    owner_id: Identifier
    request_hash: Sha256
    created_at: AwareDatetime
    selected: tuple[PreferenceReference, ...] = Field(max_length=4)
    applied: tuple[AppliedReference, ...] = Field(max_length=5)
    presentation: Presentation


class FeedbackInput(PersonalRecord):
    task_id: Identifier
    report_hash: Sha256
    claim_id: Identifier
    source_passage_ids: tuple[Identifier, ...] = Field(min_length=1, max_length=100)
    note: str = Field(min_length=1, max_length=4000)
    idempotency_key: Identifier

    @model_validator(mode="after")
    def reference(self) -> Self:
        unique(self.source_passage_ids)
        exact_text(self.note)
        return self


class FeedbackSourceBinding(PersonalRecord):
    passage_id: Identifier
    corpus_id: Identifier
    paper_id: Identifier
    version_id: Identifier
    source_id: Identifier
    source_type: SourceType
    text_hash: Sha256


class FeedbackSubmission(PersonalRecord):
    schema_version: Literal["personal-feedback-v1"] = "personal-feedback-v1"
    feedback_id: Identifier
    owner_id: Identifier
    created_at: AwareDatetime
    request: FeedbackInput
    payload_hash: Sha256
    workflow_version: Identifier
    manifest_hash: Sha256
    corpus_id: Identifier
    claim_location: NonBlank
    sources: tuple[FeedbackSourceBinding, ...] = Field(min_length=1, max_length=100)
    verification_status: Literal["unverified"] = "unverified"
    review_status: Literal["unreviewed"] = "unreviewed"

    @model_validator(mode="after")
    def original(self) -> Self:
        if self.payload_hash != self.request.identity_hash:
            raise ValueError("personal_feedback_payload_hash")
        unique(tuple(s.passage_id for s in self.sources))
        if set(self.request.source_passage_ids) != {s.passage_id for s in self.sources} or any(
            s.corpus_id != self.corpus_id for s in self.sources
        ):
            raise ValueError("personal_feedback_source_binding")
        return self


ReviewOutcome = Literal["needs_more_evidence", "rejected", "accepted_for_development"]


class FeedbackReviewInput(PersonalRecord):
    expected_version: PriorVersion
    outcome: ReviewOutcome
    source_passage_ids: tuple[Identifier, ...] = Field(min_length=1, max_length=100)
    note: str = Field(min_length=1, max_length=4000)

    @model_validator(mode="after")
    def reference(self) -> Self:
        unique(self.source_passage_ids)
        exact_text(self.note)
        return self


class FeedbackReview(PersonalRecord):
    schema_version: Literal["personal-feedback-review-v1"] = "personal-feedback-review-v1"
    review_id: Identifier
    feedback_id: Identifier
    feedback_hash: Sha256
    owner_id: Identifier
    reviewer_id: Identifier
    created_at: AwareDatetime
    version: PositiveVersion
    previous_hash: Sha256 | None
    request: FeedbackReviewInput
    verification_status: Literal["unverified"] = "unverified"
    attribution: Literal["trusted_local_operator", "software_fixture"] = "trusted_local_operator"

    @model_validator(mode="after")
    def lineage(self) -> Self:
        if (
            (self.version == 1) != (self.previous_hash is None)
            or self.request.expected_version != self.version - 1
            or self.reviewer_id != self.owner_id
        ):
            raise ValueError("personal_review_lineage")
        return self


class RegressionDraftInput(PersonalRecord):
    expected_review_version: PositiveVersion
    expected_version: PriorVersion
    expected_behavior: str = Field(min_length=1, max_length=4000)

    @model_validator(mode="after")
    def exact(self) -> Self:
        exact_text(self.expected_behavior)
        return self


class RegressionDraft(PersonalRecord):
    schema_version: Literal["personal-development-regression-v1"] = (
        "personal-development-regression-v1"
    )
    draft_id: Identifier
    owner_id: Identifier
    feedback_id: Identifier
    feedback_hash: Sha256
    review_id: Identifier
    review_hash: Sha256
    review_version: PositiveVersion
    created_at: AwareDatetime
    version: PositiveVersion
    previous_hash: Sha256 | None
    request: RegressionDraftInput
    purpose: Literal["development_only"] = "development_only"
    approval: Literal["draft_unapproved"] = "draft_unapproved"

    @model_validator(mode="after")
    def lineage(self) -> Self:
        if (
            (self.version == 1) != (self.previous_hash is None)
            or self.request.expected_version != self.version - 1
            or self.request.expected_review_version != self.review_version
        ):
            raise ValueError("personal_draft_lineage")
        return self


class RegressionExport(PersonalRecord):
    schema_version: Literal["personal-development-export-v1"] = "personal-development-export-v1"
    export_id: Identifier
    owner_id: Identifier
    created_at: AwareDatetime
    draft: RegressionDraft
    feedback: FeedbackSubmission
    review: FeedbackReview
    content_hash: Sha256
    purpose: Literal["development_only"] = "development_only"

    @model_validator(mode="after")
    def original(self) -> Self:
        if (
            self.owner_id != self.draft.owner_id
            or self.owner_id != self.feedback.owner_id
            or self.owner_id != self.review.owner_id
            or self.content_hash != self.draft.identity_hash
            or (self.draft.feedback_id, self.draft.feedback_hash)
            != (self.feedback.feedback_id, self.feedback.identity_hash)
            or (self.draft.review_id, self.draft.review_hash, self.draft.review_version)
            != (self.review.review_id, self.review.identity_hash, self.review.version)
            or (self.review.feedback_id, self.review.feedback_hash)
            != (self.feedback.feedback_id, self.feedback.identity_hash)
            or self.review.request.outcome != "accepted_for_development"
        ):
            raise ValueError("personal_export_identity")
        return self


RETAINED_DATA = (
    "The historical request, task identity, original times/status, hashes, reservations and task "
    "events remain. Source/model files, feedback, earlier exports, backups and open responses are "
    "not erased by report-artifact deletion."
)


class RetentionPin(PersonalRecord):
    kind: Literal["feedback", "development_regression", "qualification", "evaluation", "release"]
    record_id: Identifier
    record_hash: Sha256
    created_at: AwareDatetime


class ReportRetention(PersonalRecord):
    schema_version: Literal["personal-report-retention-v1"] = "personal-report-retention-v1"
    purpose: Literal["public_user_report"] = "public_user_report"
    task_id: Identifier
    owner_id: Identifier
    root_hash: Sha256
    created_at: AwareDatetime
    status: Literal["retained", "deletion_pending", "deleted"] = "retained"
    pending_at: AwareDatetime | None = None
    deleted_at: AwareDatetime | None = None
    payloads: tuple[NonBlank, ...] = Field(default=(), max_length=1024)
    protections: tuple[RetentionPin, ...] = Field(default=(), max_length=1000)
    retained_data: str = RETAINED_DATA

    @model_validator(mode="after")
    def phase(self) -> Self:
        if self.retained_data != RETAINED_DATA:
            raise ValueError("personal_retained_data_notice")
        unique(self.payloads)
        unique(tuple(p.kind + ":" + p.record_id for p in self.protections))
        if any(
            re.fullmatch(
                r"(?:objects/[0-9a-f]{64}\.json|readiness\.json|"
                r"coordinate/objects/[0-9a-f]{64}\.json|coordinate/plan\.json)",
                p,
            )
            is None
            for p in self.payloads
        ):
            raise ValueError("personal_retention_payload_path")
        if self.status == "retained" and (
            self.pending_at is not None or self.deleted_at is not None or self.payloads
        ):
            raise ValueError("personal_retention_phase")
        if self.status != "retained" and (self.pending_at is None or self.protections):
            raise ValueError("personal_retention_phase")
        if (self.status == "deleted") != (self.deleted_at is not None):
            raise ValueError("personal_retention_phase")
        if self.pending_at is not None and self.pending_at < self.created_at:
            raise ValueError("personal_retention_time")
        if (
            self.deleted_at is not None
            and self.pending_at is not None
            and self.deleted_at < self.pending_at
        ):
            raise ValueError("personal_retention_time")
        return self


class ReportDeletionInput(PersonalRecord):
    expected_root_hash: Sha256


class PersonalEmptyAction(PersonalRecord):
    pass


class DraftExportInput(PersonalRecord):
    version: PositiveVersion
