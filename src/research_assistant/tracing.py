"""Bounded provenance and portable inspection; no source acquisition or inference."""

import json
import platform
import sqlite3
import subprocess
from datetime import UTC, datetime
from importlib import metadata
from pathlib import Path
from typing import Any, Literal, Self

from pydantic import AwareDatetime, Field, model_validator

from research_assistant.budgets import BudgetUsage, Reservation, _usage
from research_assistant.code_identity import lock_hash, package_hash
from research_assistant.contracts import (
    CorpusManifest,
    ExecutionContext,
    Identifier,
    Passage,
    Record,
    ResearchReport,
    Sha256,
    TaskRecord,
    TaskStatus,
    canonical_json,
    text_sha256,
)
from research_assistant.evidence import ModelComparison, PackedEvidence, validate_comparison
from research_assistant.storage import StorageError


def software_identity() -> tuple[str, str | None, str | None, bool | None]:
    root = Path(__file__).resolve().parent.parent.parent
    revision, dirty = None, None
    try:
        top = subprocess.run(
            ["git", "rev-parse", "--show-toplevel"],
            cwd=root,
            capture_output=True,
            text=True,
            timeout=2,
            check=False,
        )
        if top.returncode == 0 and Path(top.stdout.strip()).resolve() == root:
            head = subprocess.run(
                ["git", "rev-parse", "HEAD"],
                cwd=root,
                capture_output=True,
                text=True,
                timeout=2,
                check=False,
            )
            if head.returncode == 0:
                revision = head.stdout.strip()
            state = subprocess.run(
                [
                    "git",
                    "status",
                    "--porcelain=v1",
                    "--untracked-files=normal",
                    "--",
                    "src/research_assistant",
                    "uv.lock",
                ],
                cwd=root,
                capture_output=True,
                text=True,
                timeout=2,
                check=False,
            )
            if state.returncode == 0:
                dirty = bool(state.stdout.strip())
    except (OSError, subprocess.TimeoutExpired):
        pass
    return package_hash(), revision, lock_hash(), dirty


def record_schema_hash(record: type[Record]) -> str:
    return text_sha256(json.dumps(record.model_json_schema(), sort_keys=True))


def host_runtime() -> dict[str, str | None]:
    versions: dict[str, str | None] = {
        "python": platform.python_version(),
        "sqlite": sqlite3.sqlite_version,
    }
    for name in (
        "alembic",
        "defusedxml",
        "fastapi",
        "httpx",
        "jinja2",
        "pydantic",
        "sqlalchemy",
        "tokenizers",
        "uvicorn",
    ):
        try:
            versions[name] = metadata.version(name)
        except metadata.PackageNotFoundError:
            versions[name] = None
    return versions


class StageEvent(Record):
    stage: Identifier
    outcome: Literal["ok", "failed"]
    seconds: float = Field(ge=0)
    code: Identifier | None = None
    started_at: AwareDatetime | None = None  # Earlier fixed-run-v1 records did not capture this.
    operation_id: Identifier | None = None


class RunProvenance(Record):
    schema_version: Literal["fixed-run-v1", "fixed-run-v2", "single-run-v1"] = "fixed-run-v2"
    workflow_version: Literal["fixed-v1", "single-v1", "single-scoped-v1"] = "fixed-v1"
    task_id: Identifier
    trace_id: Identifier
    request_hash: Sha256
    corpus_id: Identifier
    corpus_hash: Sha256
    index_hash: Sha256 | None
    code_hash: Sha256
    code_revision: str | None
    lock_hash: Sha256 | None
    configuration_hash: Sha256
    prompt_hash: Sha256 | None
    packet_object_hash: Sha256 | None
    model_response_hash: Sha256 | None
    model_identity: dict[str, Any] | None
    producer_id: Identifier
    supplied_evidence_ids: tuple[Identifier, ...] = Field(max_length=100)
    status: Literal["completed", "partial", "failed"]
    usage: BudgetUsage
    events: tuple[StageEvent, ...] = Field(max_length=100)
    errors: tuple[Identifier, ...] = Field(max_length=100)
    semantic_review: Literal["unreviewed"] = "unreviewed"
    code_capture: Literal["package_import_source_snapshot"] | None = None
    code_dirty: bool | None = None
    request_schema_hash: Sha256 | None = None
    report_schema_hash: Sha256 | None = None
    model_schema_hash: Sha256 | None = None
    checkpoint_schema_hash: Sha256 | None = None
    system_hash: Sha256 | None = None
    tools_version: Literal["frozen-search-v1"] | None = None
    parser_versions: tuple[str, ...] = ()
    expected_model_tag: str | None = None
    expected_model_digest: Sha256 | None = None
    counter_profile_hash: Sha256 | None = None
    counter_method: str | None = None
    counter_exact: bool | None = None
    response_object_hash: Sha256 | None = None
    agent_trace_hash: Sha256 | None = None
    model_options: dict[str, Any] | None = None
    published_at: AwareDatetime | None = None
    host_runtime: dict[str, str | None] = Field(default_factory=dict)
    execution_context: ExecutionContext | None = None

    @model_validator(mode="after")
    def workflow_schema(self) -> "RunProvenance":
        if (self.schema_version == "single-run-v1") != (
            self.workflow_version in {"single-v1", "single-scoped-v1"}
        ):
            raise ValueError("provenance schema and workflow differ")
        if self.workflow_version == "fixed-v1" and self.agent_trace_hash is not None:
            raise ValueError("fixed provenance cannot carry agent trace")
        return self


class TaskDiagnostic(Record):
    schema_version: Literal["task-diagnostic-v1"] = "task-diagnostic-v1"
    task_id: Identifier
    status: TaskStatus
    context: ExecutionContext | None
    context_status: Literal["captured", "legacy_not_recorded"]
    created_at: AwareDatetime
    deadline_at: AwareDatetime
    recorded_at: AwareDatetime = Field(default_factory=lambda: datetime.now(UTC))
    configuration_hash: Sha256
    error_code: Identifier | None
    checkpoint_hash: Sha256 | None
    checkpoint_stage: str | None
    checkpoint_inspection_error: Identifier | None
    counter_profile_hash: Sha256 | None
    events: tuple[StageEvent, ...] = Field(max_length=100)
    reservations: tuple[Reservation, ...] = Field(max_length=2000)
    usage: BudgetUsage
    source_verification: Literal["not_rechecked_diagnostic_only"] = "not_rechecked_diagnostic_only"
    semantic_review: Literal["unreviewed"] = "unreviewed"


class PortableObject(Record):
    digest: Sha256
    text: str = Field(max_length=8 * 1024 * 1024)

    @model_validator(mode="after")
    def content_hash(self) -> Self:
        if text_sha256(self.text) != self.digest:
            raise ValueError("bundle object hash mismatch")
        return self


class PortableRunBundle(Record):
    schema_version: Literal["portable-run-v1"] = "portable-run-v1"
    captured_at: AwareDatetime = Field(default_factory=lambda: datetime.now(UTC))
    task: TaskRecord
    corpus: CorpusManifest
    passages: tuple[Passage, ...] = Field(max_length=200)
    reservations: tuple[Reservation, ...] = Field(max_length=2000)
    journal_usage: BudgetUsage
    objects: tuple[PortableObject, ...] = Field(max_length=8)
    source_verification: Literal["original_assets_required_for_raw_source_recheck"] = (
        "original_assets_required_for_raw_source_recheck"
    )


def verify_bundle(bundle: PortableRunBundle) -> ResearchReport:
    """Hash consistency only. Original journal/source assets remain the authenticity anchors."""
    bundle = PortableRunBundle.model_validate(bundle)
    task = bundle.task
    objects = {item.digest: item.text for item in bundle.objects}
    try:
        if len(objects) != len(bundle.objects) or not task.report_hash or not task.manifest_hash:
            raise ValueError()
        report = ResearchReport.model_validate_json(objects[task.report_hash])
        provenance = RunProvenance.model_validate_json(objects[task.manifest_hash])
        if (
            report.task_id != task.task_id
            or provenance.workflow_version != task.workflow_version
            or report.status != task.status
            or report.run_manifest_hash != task.manifest_hash
            or report.corpus_id != task.request.corpus_id
            or bundle.corpus.corpus_id != report.corpus_id
            or provenance.task_id != task.task_id
            or provenance.status != task.status
            or provenance.trace_id != report.trace_id
            or provenance.corpus_id != report.corpus_id
            or provenance.request_hash != text_sha256(canonical_json(task.request))
            or provenance.configuration_hash != task.configuration_hash
            or provenance.execution_context != task.execution_context
            or provenance.corpus_hash != text_sha256(canonical_json(bundle.corpus))
            or any(item.task_id != task.task_id for item in bundle.reservations)
            or len({item.operation_id for item in bundle.reservations}) != len(bundle.reservations)
            or _usage(bundle.reservations) != bundle.journal_usage
        ):
            raise ValueError()
        if task.execution_context is not None and (
            task.execution_context.corpus_hash != provenance.corpus_hash
            or task.execution_context.code_hash != provenance.code_hash
            or task.execution_context.lock_hash != provenance.lock_hash
            or task.execution_context.expected_model_tag != provenance.expected_model_tag
            or task.execution_context.expected_model_digest != provenance.expected_model_digest
        ):
            raise ValueError()
        from research_assistant.comparison_runtime import verify_comparison_runtime

        verify_comparison_runtime(provenance.host_runtime, task, provenance.counter_profile_hash)
        if task.workflow_version in {"single-v1", "single-scoped-v1"}:
            from research_assistant.agent_evidence import verify_agent_bundle

            return verify_agent_bundle(bundle, report, provenance, objects)
        required = {task.report_hash, task.manifest_hash}
        if task.checkpoint_hash:
            required.add(task.checkpoint_hash)
            checkpoint = json.loads(objects[task.checkpoint_hash])
            if checkpoint.get("task_id") != task.task_id:
                raise ValueError()
        packet = None
        if provenance.packet_object_hash:
            required.add(provenance.packet_object_hash)
            packet = PackedEvidence.model_validate_json(objects[provenance.packet_object_hash])
            if (
                packet.request != task.request
                or packet.prompt_hash != provenance.prompt_hash
                or (packet.corpus_hash != provenance.corpus_hash)
            ):
                raise ValueError()
        elif provenance.prompt_hash:
            raise ValueError()
        if provenance.response_object_hash:
            required.add(provenance.response_object_hash)
            if provenance.response_object_hash != provenance.model_response_hash:
                raise ValueError()
            comparison = ModelComparison.model_validate_json(
                objects[provenance.response_object_hash]
            )
            if not provenance.producer_id.startswith("host:"):
                if packet is None:
                    raise ValueError()
                checked = validate_comparison(comparison, packet, bundle.corpus)
                if (
                    checked.comparison.findings != report.findings
                    or checked.comparison.comparison_rows != report.comparison_rows
                    or checked.comparison.disagreements != report.disagreements
                    or checked.citations != report.citations
                ):
                    raise ValueError()
        if set(objects) != required:
            raise ValueError()
        passages = {item.passage_id: item for item in bundle.passages}
        if len(passages) != len(bundle.passages) or set(passages) != {
            item.passage_id for item in report.citations
        }:
            raise ValueError()
        sources = {item.source_id: item for item in bundle.corpus.sources}
        for citation in report.citations:
            passage = passages[citation.passage_id]
            source = sources[citation.source_id]
            if (
                passage.corpus_id != report.corpus_id
                or (
                    passage.text,
                    passage.text_hash,
                    passage.locator,
                    passage.paper_id,
                    passage.version_id,
                    passage.source_id,
                    passage.source_type,
                )
                != (
                    citation.excerpt,
                    citation.text_hash,
                    citation.locator,
                    citation.paper_id,
                    citation.version_id,
                    citation.source_id,
                    citation.source_type,
                )
                or (source.paper_id, source.version_id, source.source_type, source.parser_version)
                != (
                    passage.paper_id,
                    passage.version_id,
                    passage.source_type,
                    passage.parser_version,
                )
                or source.status != "stored"
                or citation.source_url != source.origin_url
                or citation.producer_id != provenance.producer_id
                or citation.passage_id not in provenance.supplied_evidence_ids
            ):
                raise ValueError()
        return report
    except (ValueError, KeyError, TypeError, RuntimeError, AttributeError):
        raise StorageError("bundle_integrity") from None
