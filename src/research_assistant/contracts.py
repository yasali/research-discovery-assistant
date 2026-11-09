"""Strict research records; schema integrity is separate from source/claim verification."""

import hashlib
import json
import re
from collections.abc import Iterable
from datetime import date, datetime
from typing import Annotated, Literal, Self
from urllib.parse import urlsplit

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    TypeAdapter,
    field_validator,
    model_validator,
)

Identifier = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")]
Sha256 = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]
NonBlank = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)]
ExactText = Annotated[str, StringConstraints(min_length=1, max_length=20_000)]
SourceType = Literal["metadata", "abstract", "full_text"]
EvidenceLevel = Literal["metadata", "abstract", "full_text", "inference"]
TaskStatus = Literal[
    "queued",
    "running",
    "waiting_for_tool",
    "synthesizing",
    "completed",
    "partial",
    "failed",
    "cancelled",
]


def text_sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def canonical_json(record: BaseModel) -> str:
    return json.dumps(
        record.model_dump(mode="json"),
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    )


def _unique(values: Iterable[str]) -> None:
    items = tuple(values)
    if len(set(items)) != len(items):
        raise ValueError("duplicate identity")


def _aware(value: datetime) -> datetime:
    if value.utcoffset() is None:
        raise ValueError("timezone required")
    return value


def _source_url(value: str | None) -> str | None:
    if value is not None:
        parts = urlsplit(value)
        if (
            parts.scheme != "https"
            or not parts.hostname
            or parts.username is not None
            or parts.password is not None
            or parts.query
            or parts.fragment
            or any(ord(char) < 32 for char in value)
        ):
            raise ValueError("credential-free source origin required")
    return value


def normalize_doi(value: str | None) -> str | None:
    if value is None:
        return None
    normalized = value.strip().lower()
    for prefix in ("https://doi.org/", "http://doi.org/", "https://dx.doi.org/", "doi:"):
        if normalized.startswith(prefix):
            normalized = normalized[len(prefix) :].strip()
            break
    return normalized if re.fullmatch(r"10\.\d{4,9}/\S+", normalized) else None


class Record(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        strict=True,
        frozen=True,
        validate_default=True,
        allow_inf_nan=False,
        revalidate_instances="always",
    )


class MetadataLocator(Record):
    kind: Literal["metadata"] = "metadata"
    field: Literal["title", "authors", "publication_date", "article_type", "identifiers"]


class ParagraphLocator(Record):
    kind: Literal["paragraph"] = "paragraph"
    section: NonBlank
    paragraph_id: Identifier


class PageSpanLocator(Record):
    kind: Literal["page_span"] = "page_span"
    page: int = Field(ge=1)
    start: int = Field(ge=0)
    end: int = Field(ge=1)

    @model_validator(mode="after")
    def ordered_span(self) -> Self:
        if self.start >= self.end:
            raise ValueError("empty or reversed source span")
        return self


Locator = Annotated[
    MetadataLocator | ParagraphLocator | PageSpanLocator, Field(discriminator="kind")
]


class ProviderIdentifier(Record):
    provider: Literal["openalex", "doi", "pmc", "local"]
    value: NonBlank


class PaperRecord(Record):
    paper_id: Identifier
    version_id: Identifier
    provider_ids: tuple[ProviderIdentifier, ...] = Field(default=(), max_length=20)
    original_doi: NonBlank | None = None
    doi: NonBlank | None = None
    title: NonBlank
    authors: tuple[NonBlank, ...] = Field(default=(), max_length=1000)
    publication_date: date | None = None
    article_type: NonBlank | None = None
    source_ids: tuple[Identifier, ...] = Field(default=(), max_length=100)
    abstract_available: bool = False
    full_text_status: Literal["unavailable", "stored", "unusable"] = "unavailable"
    version_group_id: Identifier | None = None
    version_relation_evidence: NonBlank | None = None

    @model_validator(mode="after")
    def identities(self) -> Self:
        _unique(self.source_ids)
        _unique(f"{item.provider}:{item.value}" for item in self.provider_ids)
        if self.doi != normalize_doi(self.original_doi):
            raise ValueError("normalized DOI differs from retained original")
        if self.version_group_id is not None and self.version_relation_evidence is None:
            raise ValueError("version grouping requires evidence")
        return self


class SourceSnapshot(Record):
    source_id: Identifier
    paper_id: Identifier
    version_id: Identifier
    source_type: SourceType
    origin_url: str | None = Field(default=None, max_length=4000)
    acquired_at: datetime
    status: Literal["stored", "unavailable", "unusable"]
    content_hash: Sha256 | None = None
    byte_count: int | None = Field(default=None, ge=0)
    licence: NonBlank | None = None
    permission_evidence: NonBlank | None = None
    parser_version: NonBlank | None = None
    section_coverage: tuple[NonBlank, ...] = Field(default=(), max_length=1000)

    @field_validator("origin_url")
    @classmethod
    def clean_origin(cls, value: str | None) -> str | None:
        return _source_url(value)

    @field_validator("acquired_at")
    @classmethod
    def aware_acquisition(cls, value: datetime) -> datetime:
        return _aware(value)

    @model_validator(mode="after")
    def availability(self) -> Self:
        if (self.content_hash is None) != (self.byte_count is None):
            raise ValueError("hash and byte count must be recorded together")
        if self.status == "stored" and self.content_hash is None:
            raise ValueError("stored bytes require identity")
        if self.status == "unavailable" and self.content_hash is not None:
            raise ValueError("unavailable source cannot imply stored bytes")
        if self.source_type == "full_text" and self.status == "stored":
            if self.licence is None or self.permission_evidence is None:
                raise ValueError("stored full text requires permission evidence")
        _unique(self.section_coverage)
        return self


class Passage(Record):
    passage_id: Identifier
    corpus_id: Identifier
    paper_id: Identifier
    version_id: Identifier
    source_id: Identifier
    source_type: SourceType
    locator: Locator
    text: ExactText
    text_hash: Sha256
    parser_version: NonBlank

    @model_validator(mode="after")
    def exact_text_and_locator(self) -> Self:
        if not self.text.strip() or text_sha256(self.text) != self.text_hash:
            raise ValueError("passage text/hash mismatch")
        if (self.source_type == "metadata") != isinstance(self.locator, MetadataLocator):
            raise ValueError("source type and locator differ")
        return self


class CorpusManifest(Record):
    schema_version: Literal["corpus-v1"] = "corpus-v1"
    corpus_id: Identifier
    created_at: datetime
    topic: NonBlank
    cutoff_date: date
    papers: tuple[PaperRecord, ...] = Field(max_length=1000)
    sources: tuple[SourceSnapshot, ...] = Field(max_length=5000)
    parser_versions: tuple[NonBlank, ...] = Field(default=(), max_length=100)
    configuration_hash: Sha256

    @field_validator("created_at")
    @classmethod
    def aware_creation(cls, value: datetime) -> datetime:
        return _aware(value)

    @model_validator(mode="after")
    def membership(self) -> Self:
        _unique(item.paper_id for item in self.papers)
        _unique(item.source_id for item in self.sources)
        _unique(self.parser_versions)
        papers = {item.paper_id: item for item in self.papers}
        sources = {item.source_id: item for item in self.sources}
        for source in self.sources:
            paper = papers.get(source.paper_id)
            if paper is None or paper.version_id != source.version_id:
                raise ValueError("source outside registered paper/version")
            if source.source_id not in paper.source_ids:
                raise ValueError("source absent from paper registry")
            if (
                source.parser_version is not None
                and source.parser_version not in self.parser_versions
            ):
                raise ValueError("parser version absent from manifest")
        for paper in self.papers:
            selected = tuple(sources.get(key) for key in paper.source_ids)
            if any(item is None or item.paper_id != paper.paper_id for item in selected):
                raise ValueError("paper source reference is missing or inconsistent")
            states = {
                item.status
                for item in selected
                if item is not None and item.source_type == "full_text"
            }
            actual = (
                "stored"
                if "stored" in states
                else "unusable"
                if "unusable" in states
                else "unavailable"
            )
            if paper.full_text_status != actual:
                raise ValueError("full-text badge differs from registered source state")
            available_abstract = any(
                item is not None and item.source_type == "abstract" and item.status == "stored"
                for item in selected
            )
            if paper.abstract_available != available_abstract:
                raise ValueError("abstract badge differs from registered source state")
            if paper.publication_date is not None and paper.publication_date > self.cutoff_date:
                raise ValueError("publication date exceeds corpus cutoff")
        return self


class ResearchFilters(Record):
    year_from: int | None = Field(default=None, ge=1000, le=9999)
    year_to: int | None = Field(default=None, ge=1000, le=9999)
    article_types: tuple[NonBlank, ...] = Field(default=(), max_length=20)
    full_text_only: bool = False

    @model_validator(mode="after")
    def ordered_years(self) -> Self:
        if (
            self.year_from is not None
            and self.year_to is not None
            and self.year_from > self.year_to
        ):
            raise ValueError("reversed year filter")
        _unique(self.article_types)
        return self


class ResearchRequest(Record):
    """Public input; task, owner, permissions and ledger identity are host supplied."""

    question: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)
    ]
    corpus_id: Identifier
    mode: Literal["fixed", "single"] = "fixed"
    filters: ResearchFilters = Field(default_factory=ResearchFilters)


class FixedPaperRequest(ResearchRequest):
    """Opt-in Fixed selection; the original request/Single schema stays unchanged."""

    paper_ids: tuple[Identifier, ...] = Field(min_length=1, max_length=5)

    @model_validator(mode="after")
    def explicit_selection(self) -> Self:
        _unique(self.paper_ids)
        if self.paper_ids and self.mode != "fixed":
            raise ValueError("paper_selection_fixed_only")
        return self


ResearchInput = ResearchRequest | FixedPaperRequest
_REQUEST_INPUT = TypeAdapter(ResearchInput)


def validate_research_request(value: object) -> ResearchInput:
    return _REQUEST_INPUT.validate_python(value)


def read_research_request(value: bytes | str) -> ResearchInput:
    return _REQUEST_INPUT.validate_json(value)


def selected_paper_ids(request: ResearchRequest) -> tuple[str, ...]:
    return request.paper_ids if isinstance(request, FixedPaperRequest) else ()


class RootLimits(Record):
    max_tool_attempts: int = Field(default=12, ge=0, le=1000)
    max_model_calls: int = Field(default=10, ge=0, le=1000)
    max_input_tokens: int = Field(default=20_000, ge=0, le=1_000_000)
    max_output_tokens: int = Field(default=4000, ge=0, le=1_000_000)
    deadline_seconds: float = Field(default=120.0, gt=0, le=3600)
    tool_timeout_seconds: float = Field(default=10.0, gt=0, le=3600)
    max_retries_per_operation: int = Field(default=1, ge=0, le=1)

    @model_validator(mode="after")
    def timeout_within_deadline(self) -> Self:
        if self.tool_timeout_seconds > self.deadline_seconds:
            raise ValueError("tool timeout exceeds root deadline")
        return self


class ModelIdentity(Record):
    model_tag: NonBlank
    digest: Sha256
    runtime_version: NonBlank
    template_hash: Sha256
    template_source: NonBlank
    context_tokens: int = Field(ge=24000)
    tokenizer_model: NonBlank


class EvaluationBinding(Record):
    evaluation_id: Identifier
    development_task_id: Identifier
    repetition: int = Field(ge=1, le=3)
    split: Literal["dev"] = "dev"
    taskset_hash: Sha256
    source_task_file_hash: Sha256
    review_basis: Literal["human_source_review", "software_fixture"]


class ExecutionContext(Record):
    schema_version: Literal["root-context-v1"] = "root-context-v1"
    trace_id: Identifier
    request_hash: Sha256
    configuration_hash: Sha256
    code_hash: Sha256
    lock_hash: Sha256 | None
    corpus_hash: Sha256
    expected_model_tag: NonBlank
    expected_model_digest: Sha256
    evaluation: EvaluationBinding | None = None


class TaskRecord(Record):
    task_id: Identifier
    owner_id: Identifier
    request: ResearchInput
    limits: RootLimits = Field(default_factory=RootLimits)
    created_at: datetime
    deadline_at: datetime
    configuration_hash: Sha256
    workflow_version: NonBlank = "fixed-v1"
    status: TaskStatus = "queued"
    step: int = Field(default=0, ge=0)
    evidence_ids: tuple[Identifier, ...] = Field(default=(), max_length=1000)
    last_error_code: Identifier | None = None
    report_hash: Sha256 | None = None
    manifest_hash: Sha256 | None = None
    checkpoint_hash: Sha256 | None = None
    execution_context: ExecutionContext | None = None

    @property
    def workflow_supported(self) -> bool:
        return (self.request.mode, self.workflow_version) in {
            ("fixed", "fixed-v1"),
            ("single", "single-v1"),
            ("single", "single-scoped-v1"),
            ("single", "coordinate-v1"),
        }

    @field_validator("created_at", "deadline_at")
    @classmethod
    def aware_task_time(cls, value: datetime) -> datetime:
        return _aware(value)

    @model_validator(mode="after")
    def original_deadline(self) -> Self:
        if (
            self.request.mode == "single"
            or self.workflow_version in {"single-v1", "single-scoped-v1"}
        ) and not self.workflow_supported:
            raise ValueError("request mode and workflow differ")
        duration = (self.deadline_at - self.created_at).total_seconds()
        if not 0 < duration <= self.limits.deadline_seconds + 0.000001:
            raise ValueError("deadline differs from root allowance")
        if self.status == "failed" and self.last_error_code is None:
            raise ValueError("failed task requires a reason")
        _unique(self.evidence_ids)
        if (self.report_hash is None) != (self.manifest_hash is None):
            raise ValueError("report and manifest identities must be recorded together")
        if self.execution_context is not None and (
            self.execution_context.trace_id != "trace:" + text_sha256(self.task_id)[:32]
            or self.execution_context.request_hash != text_sha256(canonical_json(self.request))
            or self.execution_context.configuration_hash != self.configuration_hash
        ):
            raise ValueError("root context differs from task")
        return self


class ToolResult[T](Record):
    operation_id: Identifier
    corpus_id: Identifier
    status: Literal[
        "ok", "empty", "unavailable", "retryable_error", "fatal_error", "budget_exhausted"
    ]
    payload: T | None = None
    code: Identifier | None = None
    provenance: tuple[Identifier, ...] = Field(default=(), max_length=1000)
    duration_seconds: float = Field(default=0.0, ge=0)

    @model_validator(mode="after")
    def typed_outcome(self) -> Self:
        if self.status == "ok":
            if self.payload is None or self.code is not None:
                raise ValueError("ok result requires payload and no error")
        elif self.payload is not None:
            raise ValueError("non-ok outcome cannot carry a success payload")
        if self.status not in {"ok", "empty"} and self.code is None:
            raise ValueError("non-ok outcome requires a reason code")
        _unique(self.provenance)
        return self


class EvidenceItem(Record):
    claim: NonBlank
    evidence_ids: tuple[Identifier, ...] = Field(min_length=1, max_length=100)
    level: EvidenceLevel
    qualifiers: tuple[NonBlank, ...] = Field(default=(), max_length=50)
    uncertainty: NonBlank | None = None

    @model_validator(mode="after")
    def unique_evidence(self) -> Self:
        _unique(self.evidence_ids)
        return self


class ComparisonRow(Record):
    paper_id: Identifier
    version_id: Identifier
    method: EvidenceItem | None = None
    dataset_population: EvidenceItem | None = None
    evaluation_split: EvidenceItem | None = None
    metric: EvidenceItem | None = None
    reported_result: EvidenceItem | None = None
    uncertainty: EvidenceItem | None = None
    limitations: tuple[EvidenceItem, ...] = Field(default=(), max_length=50)
    units: NonBlank | None = None
    denominator: NonBlank | None = None

    def evidence_items(self) -> tuple[EvidenceItem, ...]:
        cells = (
            self.method,
            self.dataset_population,
            self.evaluation_split,
            self.metric,
            self.reported_result,
            self.uncertainty,
        )
        return tuple(item for item in cells if item is not None) + self.limitations

    @model_validator(mode="after")
    def nonempty_row(self) -> Self:
        if not self.evidence_items():
            raise ValueError("empty comparison row")
        if self.reported_result is None and (
            self.units is not None or self.denominator is not None
        ):
            raise ValueError("result qualifiers require a reported result")
        return self


class Citation(Record):
    passage_id: Identifier
    corpus_id: Identifier
    paper_id: Identifier
    version_id: Identifier
    source_id: Identifier
    source_type: SourceType
    locator: Locator
    text_hash: Sha256
    excerpt: ExactText
    producer_id: Identifier
    source_url: str | None = Field(default=None, max_length=4000)

    @field_validator("source_url")
    @classmethod
    def clean_source(cls, value: str | None) -> str | None:
        return _source_url(value)

    @model_validator(mode="after")
    def exact_excerpt(self) -> Self:
        if not self.excerpt.strip() or text_sha256(self.excerpt) != self.text_hash:
            raise ValueError("citation excerpt/hash mismatch")
        if (self.source_type == "metadata") != isinstance(self.locator, MetadataLocator):
            raise ValueError("citation source type and locator differ")
        return self


class PaperSelection(Record):
    paper: PaperRecord
    rank: int = Field(ge=1, le=10)
    reason: NonBlank
    used_passage_ids: tuple[Identifier, ...] = Field(default=(), max_length=100)


class ResearchReport(Record):
    task_id: Identifier
    corpus_id: Identifier
    trace_id: Identifier
    status: Literal["completed", "partial", "failed", "cancelled"]
    completeness: Literal["complete", "partial", "insufficient"]
    papers: tuple[PaperSelection, ...] = Field(default=(), max_length=10)
    comparison_rows: tuple[ComparisonRow, ...] = Field(default=(), max_length=5)
    findings: tuple[EvidenceItem, ...] = Field(default=(), max_length=100)
    disagreements: tuple[EvidenceItem, ...] = Field(default=(), max_length=50)
    gaps: tuple[NonBlank, ...] = Field(default=(), max_length=200)
    citations: tuple[Citation, ...] = Field(default=(), max_length=200)
    error_code: Identifier | None = None
    corpus_date: date
    run_manifest_hash: Sha256
    semantic_review: Literal["unreviewed"] = "unreviewed"

    @model_validator(mode="after")
    def report_integrity(self) -> Self:
        _unique(item.passage_id for item in self.citations)
        _unique(item.paper.paper_id for item in self.papers)
        citations = {item.passage_id: item for item in self.citations}
        if any(item.corpus_id != self.corpus_id for item in self.citations):
            raise ValueError("citation belongs to another corpus")
        claims = self.findings + self.disagreements
        for row in self.comparison_rows:
            claims += row.evidence_items()
            for claim in row.evidence_items():
                for key in claim.evidence_ids:
                    item = citations.get(key)
                    if item is None or (item.paper_id, item.version_id) != (
                        row.paper_id,
                        row.version_id,
                    ):
                        raise ValueError("comparison row cites another paper/version")
        for claim in claims:
            for key in claim.evidence_ids:
                item = citations.get(key)
                if item is None:
                    raise ValueError("claim citation missing")
                conservative_abstract = (
                    claim.level == "abstract"
                    and item.source_type == "full_text"
                    and isinstance(item.locator, ParagraphLocator)
                    and item.locator.section.casefold() == "abstract"
                )
                if (
                    claim.level != "inference"
                    and claim.level != item.source_type
                    and not conservative_abstract
                ):
                    raise ValueError("evidence level differs from cited source type")
        if self.status == "completed":
            if self.completeness != "complete" or not claims or self.error_code is not None:
                raise ValueError("empty or incomplete comparison is not completed")
        if self.status == "partial" and (not self.gaps or self.completeness == "complete"):
            raise ValueError("partial report requires explicit gaps")
        if self.status == "failed" and self.error_code is None:
            raise ValueError("failed report requires reason")
        return self
