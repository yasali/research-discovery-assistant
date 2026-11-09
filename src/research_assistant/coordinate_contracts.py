"""Independent Coordinate companions; legacy request/artifact field schemas stay intact."""

import json
from datetime import timedelta
from typing import Literal, Self

from pydantic import AwareDatetime, Field, model_validator

from research_assistant.agent_evidence import InvestigationResult
from research_assistant.budgets import BudgetUsage, Reservation
from research_assistant.contracts import (
    Citation,
    CorpusManifest,
    Identifier,
    NonBlank,
    Passage,
    Record,
    ResearchFilters,
    ResearchReport,
    ResearchRequest,
    RootLimits,
    Sha256,
    TaskRecord,
    canonical_json,
    text_sha256,
)
from research_assistant.evidence import ModelComparison

WORKFLOW = "coordinate-v1"
Role = Literal["overview", "methods", "results", "limitations"]
WorkerStatus = Literal[
    "unstarted", "running", "completed", "partial", "failed", "cancelled", "budget_exhausted"
]
TERMINAL_WORKERS = {"completed", "partial", "failed", "cancelled", "budget_exhausted"}
FOCUS: dict[str, str] = {
    "overview": "Answer the question with a narrow source-supported finding.",
    "methods": "Focus on study design, dataset/population and evaluation splits.",
    "results": "Focus on metrics, observed results, units, denominators and uncertainty.",
    "limitations": "Focus on limitations, conflicting evidence and missing context.",
}
EXCLUSIONS: dict[str, tuple[str, ...]] = {
    "overview": ("recursive delegation", "claims beyond supplied evidence"),
    "methods": ("result-performance conclusions", "literature-wide agreement"),
    "results": ("unstated experimental conditions", "literature-wide agreement"),
    "limitations": ("absence-as-agreement", "unstated performance conclusions"),
}


class CoordinateRecord(Record):
    @property
    def identity_hash(self) -> str:
        return text_sha256(canonical_json(self))


class CoordinateSubmission(CoordinateRecord):
    """New public envelope; ownership, authority and original limits are host-owned."""

    schema_version: Literal["coordinate-submission-v1"] = "coordinate-submission-v1"
    mode: Literal["coordinate"] = "coordinate"
    question: str = Field(min_length=1, max_length=1600)
    corpus_id: Identifier
    filters: ResearchFilters = Field(default_factory=ResearchFilters)
    worker_count: int = Field(default=2, strict=True, ge=1, le=3)

    @model_validator(mode="after")
    def nonblank(self) -> Self:
        if not self.question.strip() or self.question != self.question.strip():
            raise ValueError("coordinate_question_whitespace")
        return self


class WorkerAssignment(CoordinateRecord):
    schema_version: Literal["coordinate-assignment-v1"] = "coordinate-assignment-v1"
    root_id: Identifier
    worker_id: Role
    role: Role
    root_request_hash: Sha256
    configuration_hash: Sha256
    corpus_hash: Sha256
    request: ResearchRequest
    exclusions: tuple[NonBlank, ...] = Field(min_length=1, max_length=10)
    max_model_calls: int = Field(strict=True, ge=1, le=10)
    max_tool_attempts: int = Field(strict=True, ge=1, le=12)
    deadline_at: AwareDatetime

    @model_validator(mode="after")
    def delegated(self) -> Self:
        if self.worker_id != self.role or self.request.mode != "single":
            raise ValueError("coordinate_assignment_identity")
        return self

    def operation_prefix(self, kind: Literal["model", "tool"]) -> str:
        root = text_sha256(self.root_id)[:24]
        if kind == "model":
            # Existing bind_agent_evidence adds the model: producer prefix itself.
            return f"coordinate:{root}:{self.worker_id}:model:"
        return f"tool:coordinate:{root}:{self.worker_id}:"


def owns_operation(assignment: WorkerAssignment, operation: str) -> bool:
    return any(
        operation.startswith(prefix) and len(operation) > len(prefix)
        for prefix in (assignment.operation_prefix("model"), assignment.operation_prefix("tool"))
    )


class CoordinatePlan(CoordinateRecord):
    schema_version: Literal["coordinate-plan-v1"] = "coordinate-plan-v1"
    task_id: Identifier
    owner_id: Identifier
    submission: CoordinateSubmission
    created_at: AwareDatetime
    deadline_at: AwareDatetime
    corpus_hash: Sha256
    code_hash: Sha256
    lock_hash: Sha256
    settings_hash: Sha256
    native_proof_hash: Sha256
    evidence_kind: Literal["fixture", "actual_local_model"]
    limits: RootLimits

    @model_validator(mode="after")
    def original_limits(self) -> Self:
        if self.limits != RootLimits() or self.deadline_at != self.created_at + timedelta(
            seconds=120
        ):
            raise ValueError("coordinate_original_limits")
        # Validate derived questions at construction, before any task or dispatch.
        for role in self.roles:
            self.delegated_request(role)
        return self

    @property
    def root_request(self) -> ResearchRequest:
        return ResearchRequest(
            question=self.submission.question,
            corpus_id=self.submission.corpus_id,
            mode="single",
            filters=self.submission.filters,
        )

    @property
    def root_request_hash(self) -> str:
        return text_sha256(canonical_json(self.root_request))

    @property
    def roles(self) -> tuple[Role, ...]:
        if self.submission.worker_count == 1:
            return ("overview",)
        if self.submission.worker_count == 2:
            return ("methods", "results")
        return ("methods", "results", "limitations")

    @property
    def configuration_hash(self) -> str:
        body = {
            "schema_version": self.schema_version,
            "submission": self.submission.model_dump(mode="json"),
            "corpus_hash": self.corpus_hash,
            "code_hash": self.code_hash,
            "lock_hash": self.lock_hash,
            "settings_hash": self.settings_hash,
            "native_proof_hash": self.native_proof_hash,
            "evidence_kind": self.evidence_kind,
            "limits": self.limits.model_dump(mode="json"),
            "allocation": "fixed-action-caps-shared-tokens-v1",
            "aggregation": "verbatim-validated-workers-v1",
        }
        return text_sha256(json.dumps(body, sort_keys=True, separators=(",", ":"), allow_nan=False))

    def delegated_request(self, role: Role) -> ResearchRequest:
        question = (
            f"{self.submission.question}\n\nWorker assignment: {role}. {FOCUS[role]} "
            f"Exclude {', '.join(EXCLUSIONS[role])}. "
            "Use only registered supplied evidence. Do not delegate. "
            "Finish with a partial comparison and explicit missing-context gaps."
        )
        return ResearchRequest(
            question=question,
            corpus_id=self.submission.corpus_id,
            mode="single",
            filters=self.submission.filters,
        )

    @property
    def assignments(self) -> tuple[WorkerAssignment, ...]:
        count = self.submission.worker_count
        return tuple(
            WorkerAssignment(
                root_id=self.task_id,
                worker_id=role,
                role=role,
                root_request_hash=self.root_request_hash,
                configuration_hash=self.configuration_hash,
                corpus_hash=self.corpus_hash,
                request=self.delegated_request(role),
                exclusions=EXCLUSIONS[role],
                max_model_calls=10 // count,
                max_tool_attempts=12 // count,
                deadline_at=self.deadline_at,
            )
            for role in self.roles
        )

    def require_assignment(self, assignment: WorkerAssignment) -> None:
        if assignment not in self.assignments:
            raise ValueError("coordinate_unregistered_assignment")


class WorkerSnapshot(CoordinateRecord):
    schema_version: Literal["coordinate-worker-snapshot-v1"] = "coordinate-worker-snapshot-v1"
    task_id: Identifier
    owner_id: Identifier
    worker_id: Role
    assignment_hash: Sha256
    root_hash: Sha256
    result: InvestigationResult
    operation_ids: tuple[Identifier, ...] = Field(max_length=22)
    terminal: bool = Field(strict=True)

    @model_validator(mode="after")
    def rooted(self) -> Self:
        if self.result.task_id != self.task_id or len(set(self.operation_ids)) != len(
            self.operation_ids
        ):
            raise ValueError("coordinate_snapshot_identity")
        return self


class WorkerEvidence(CoordinateRecord):
    schema_version: Literal["coordinate-worker-evidence-v1"] = "coordinate-worker-evidence-v1"
    task_id: Identifier
    worker_id: Role
    assignment_hash: Sha256
    snapshot_hash: Sha256
    status: Literal["completed", "partial", "failed", "cancelled", "budget_exhausted"]
    evidence_kind: Literal["fixture", "actual_local_model"]
    failure_code: Identifier | None = None
    comparison: ModelComparison | None
    passages: tuple[Passage, ...] = Field(max_length=100)
    citations: tuple[Citation, ...] = Field(max_length=100)
    gaps: tuple[NonBlank, ...] = Field(min_length=1, max_length=100)
    usage: BudgetUsage

    @model_validator(mode="after")
    def source_inventory(self) -> Self:
        passages = {p.passage_id: p for p in self.passages}
        if len(passages) != len(self.passages) or len(
            {c.passage_id for c in self.citations}
        ) != len(self.citations):
            raise ValueError("coordinate_duplicate_source_identity")
        for citation in self.citations:
            passage = passages.get(citation.passage_id)
            if passage is None or (
                citation.corpus_id,
                citation.paper_id,
                citation.version_id,
                citation.source_id,
                citation.source_type,
                citation.locator,
                citation.text_hash,
                citation.excerpt,
            ) != (
                passage.corpus_id,
                passage.paper_id,
                passage.version_id,
                passage.source_id,
                passage.source_type,
                passage.locator,
                passage.text_hash,
                passage.text,
            ):
                raise ValueError("coordinate_unsupplied_citation")
        if self.comparison is None and self.citations:
            raise ValueError("coordinate_unclaimed_citations")
        if self.status != "completed" and self.comparison is not None:
            raise ValueError("coordinate_unfinished_claims")
        if self.comparison is not None:
            if self.usage.unresolved:
                raise ValueError("coordinate_unsettled_claims")
            claims = list(self.comparison.findings + self.comparison.disagreements)
            for row in self.comparison.comparison_rows:
                claims.extend(row.evidence_items())
            cited = {c.passage_id for c in self.citations}
            if any(key not in cited for claim in claims for key in claim.evidence_ids):
                raise ValueError("coordinate_claim_citation_missing")
        return self


class WorkerSlot(CoordinateRecord):
    worker_id: Role
    status: WorkerStatus
    snapshot_hash: Sha256 | None
    evidence_hash: Sha256 | None

    @model_validator(mode="after")
    def phase(self) -> Self:
        if self.status == "unstarted" and (
            self.snapshot_hash is not None or self.evidence_hash is not None
        ):
            raise ValueError("coordinate_unstarted_slot")
        if self.status == "running" and self.evidence_hash is not None:
            raise ValueError("coordinate_unfinished_slot")
        if self.status in TERMINAL_WORKERS and (
            self.snapshot_hash is None or self.evidence_hash is None
        ):
            raise ValueError("coordinate_terminal_slot")
        return self


class CoordinateCheckpoint(CoordinateRecord):
    schema_version: Literal["coordinate-checkpoint-v1"] = "coordinate-checkpoint-v1"
    task_id: Identifier
    owner_id: Identifier
    root_hash: Sha256
    plan_hash: Sha256
    reservations_hash: Sha256
    phase: Literal["workers", "aggregate", "terminal"]
    slots: tuple[WorkerSlot, ...] = Field(min_length=1, max_length=3)

    @model_validator(mode="after")
    def inventory(self) -> Self:
        if len({slot.worker_id for slot in self.slots}) != len(self.slots):
            raise ValueError("coordinate_duplicate_worker_slot")
        return self


class ClaimOrigin(CoordinateRecord):
    claim_hash: Sha256
    worker_ids: tuple[Role, ...] = Field(min_length=1, max_length=3)
    producer_ids: tuple[Identifier, ...] = Field(min_length=1, max_length=3)


class CoordinateProvenance(CoordinateRecord):
    schema_version: Literal["coordinate-provenance-v1"] = "coordinate-provenance-v1"
    task_id: Identifier
    plan_hash: Sha256
    checkpoint_hash: Sha256
    corpus_hash: Sha256
    code_hash: Sha256
    lock_hash: Sha256
    native_proof_hash: Sha256
    worker_evidence: tuple[Sha256, ...] = Field(max_length=3)
    origins: tuple[ClaimOrigin, ...] = Field(max_length=200)
    usage: BudgetUsage
    repeated_tool_actions: int = Field(strict=True, ge=0)
    overlapping_passages: int = Field(strict=True, ge=0)
    overlapping_paper_versions: int = Field(strict=True, ge=0)
    aggregation: Literal["verbatim-validated-workers-v1"] = "verbatim-validated-workers-v1"
    semantic_review: Literal["unreviewed"] = "unreviewed"


class CoordinateObject(CoordinateRecord):
    sha256: Sha256
    body: str = Field(max_length=8 * 1024 * 1024)

    @model_validator(mode="after")
    def digest(self) -> Self:
        if text_sha256(self.body) != self.sha256:
            raise ValueError("coordinate_object_integrity")
        return self


class CoordinateBundle(CoordinateRecord):
    schema_version: Literal["coordinate-portable-bundle-v1"] = "coordinate-portable-bundle-v1"
    captured_at: AwareDatetime
    task: TaskRecord
    corpus: CorpusManifest
    plan: CoordinatePlan
    report: ResearchReport
    provenance: CoordinateProvenance
    reservations: tuple[Reservation, ...] = Field(max_length=22)
    objects: tuple[CoordinateObject, ...] = Field(max_length=16)

    @model_validator(mode="after")
    def identity(self) -> Self:
        if len({o.sha256 for o in self.objects}) != len(self.objects):
            raise ValueError("coordinate_duplicate_bundle_object")
        if self.task.task_id != self.plan.task_id or self.report.task_id != self.task.task_id:
            raise ValueError("coordinate_bundle_identity")
        return self
