"""Development-only evaluation controls. Semantic judgements must be supplied by reviewers."""

import asyncio
import hashlib
import json
import math
import re
import stat
import statistics
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal
from uuid import uuid4

from pydantic import AwareDatetime, Field, field_validator, model_validator

from research_assistant.acquisition import _write_atomic, read_regular
from research_assistant.adapters.model import ModelError
from research_assistant.adapters.sources import SourceError
from research_assistant.budgets import BudgetError, BudgetUsage
from research_assistant.contracts import (
    EvaluationBinding,
    EvidenceItem,
    Identifier,
    NonBlank,
    Record,
    ResearchReport,
    ResearchRequest,
    RootLimits,
    Sha256,
    canonical_json,
    text_sha256,
)
from research_assistant.evidence import PackedEvidence
from research_assistant.storage import StorageError
from research_assistant.workflow import FixedWorkflow


class EvaluationError(RuntimeError):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


class RelevanceJudgement(Record):
    paper_id: Identifier
    grade: int = Field(ge=0, le=2)
    basis: NonBlank
    reviewer: NonBlank | None = None
    reviewed_at: AwareDatetime | None = None


class DevelopmentTask(Record):
    task_id: Identifier
    split: Literal["dev"]
    corpus_id: Identifier
    category: NonBlank
    question: str = Field(min_length=1, max_length=2000)
    label_status: Literal[
        "agent_proposed_pending_human_review", "human_reviewed", "software_fixture"
    ]
    proposed_relevance_pool: tuple[RelevanceJudgement, ...] = Field(default=(), max_length=500)
    reviewed_relevance_pool: tuple[RelevanceJudgement, ...] = Field(default=(), max_length=500)
    unjudged_policy: Literal["unjudged_is_not_irrelevant"] = "unjudged_is_not_irrelevant"
    reviewer: NonBlank | None = None
    reviewed_at: AwareDatetime | None = None
    review_purpose: Literal["agent_proposal", "human_source_review", "software_fixture"] = (
        "agent_proposal"
    )
    completion_criteria: NonBlank | None = None
    pool_status: Literal["not_reviewed", "reviewed_partial", "reviewed_frozen_adequate"] = (
        "not_reviewed"
    )
    pool_frozen_at: AwareDatetime | None = None

    @field_validator("question")
    @classmethod
    def valid_question(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("empty development question")
        return value.strip()

    @model_validator(mode="after")
    def coherent_pool(self) -> "DevelopmentTask":
        if not self.task_id.startswith("dev-"):
            raise ValueError("development identifier required")
        for pool in (self.proposed_relevance_pool, self.reviewed_relevance_pool):
            if len({item.paper_id for item in pool}) != len(pool):
                raise ValueError("duplicate relevance judgement")
        return self


def _reviewed(task: DevelopmentTask, *, allow_fixture: bool) -> bool:
    purpose_valid = (
        task.label_status == "human_reviewed" and task.review_purpose == "human_source_review"
    ) or (
        allow_fixture
        and task.label_status == "software_fixture"
        and task.review_purpose == "software_fixture"
    )
    return bool(
        purpose_valid
        and task.reviewer
        and task.reviewed_at
        and task.reviewed_at <= datetime.now(UTC)
        and task.completion_criteria
        and task.reviewed_relevance_pool
        and all(
            item.reviewer and item.reviewed_at and item.reviewed_at <= datetime.now(UTC)
            for item in task.reviewed_relevance_pool
        )
    )


class RankingScore(Record):
    returned: int
    judged_returned: int
    judged_pool: int
    relevant_pool: int
    relevant_returned: int
    recall_at_10: float | None
    ndcg_at_10: float | None
    unavailable_reason: str | None
    definition: Literal["graded_declared_pool_at_10_gain_2powgrade_minus_1"] = (
        "graded_declared_pool_at_10_gain_2powgrade_minus_1"
    )


def score_ranking(task: DevelopmentTask, ranked_ids: tuple[str, ...]) -> RankingScore:
    ranked = ranked_ids[:10]
    if len(set(ranked)) != len(ranked):
        raise EvaluationError("invalid_ranking")
    grades = {item.paper_id: item.grade for item in task.reviewed_relevance_pool}
    judged = sum(key in grades for key in ranked)
    relevant = sum(grade > 0 for grade in grades.values())
    retrieved = sum(grades.get(key, 0) > 0 for key in ranked)
    reason = None
    if not _reviewed(task, allow_fixture=True):
        reason = "labels_unreviewed"
    elif (
        task.pool_status != "reviewed_frozen_adequate"
        or task.pool_frozen_at is None
        or (task.pool_frozen_at > datetime.now(UTC))
    ):
        reason = "inadequate_declared_pool"
    elif judged != len(ranked):
        reason = "unjudged_returned_papers"
    elif relevant == 0:
        reason = "no_labelled_relevant_papers"
    recall, ndcg = None, None
    if reason is None:
        recall = retrieved / relevant
        gains = [(2 ** grades[key] - 1) / math.log2(index + 2) for index, key in enumerate(ranked)]
        ideal = sum(
            (2**grade - 1) / math.log2(index + 2)
            for index, grade in enumerate(sorted(grades.values(), reverse=True)[:10])
        )
        ndcg = sum(gains) / ideal
    return RankingScore(
        returned=len(ranked),
        judged_returned=judged,
        judged_pool=len(grades),
        relevant_pool=relevant,
        relevant_returned=retrieved,
        recall_at_10=recall,
        ndcg_at_10=ndcg,
        unavailable_reason=reason,
    )


class MaterialClaim(Record):
    claim_id: Identifier
    report_hash: Sha256
    location: NonBlank
    item: EvidenceItem
    paper_id: Identifier | None = None
    version_id: Identifier | None = None
    units: str | None = None
    denominator: str | None = None


def material_claims(report: ResearchReport) -> tuple[MaterialClaim, ...]:
    digest = text_sha256(canonical_json(report))
    claims = []

    def add(
        location: str,
        item: EvidenceItem,
        *,
        paper: str | None = None,
        version: str | None = None,
        units: str | None = None,
        denominator: str | None = None,
    ) -> None:
        claims.append(
            MaterialClaim(
                claim_id="claim:" + text_sha256(digest + location),
                report_hash=digest,
                location=location,
                item=item,
                paper_id=paper,
                version_id=version,
                units=units,
                denominator=denominator,
            )
        )

    for group, items in (("findings", report.findings), ("disagreements", report.disagreements)):
        for index, item in enumerate(items):
            add(f"{group}/{index}", item)
    for index, row in enumerate(report.comparison_rows):
        for name in (
            "method",
            "dataset_population",
            "evaluation_split",
            "metric",
            "reported_result",
            "uncertainty",
        ):
            item = getattr(row, name)
            if item is not None:
                add(
                    f"rows/{index}/{name}",
                    item,
                    paper=row.paper_id,
                    version=row.version_id,
                    units=row.units if name == "reported_result" else None,
                    denominator=row.denominator if name == "reported_result" else None,
                )
        for number, item in enumerate(row.limitations):
            add(
                f"rows/{index}/limitations/{number}",
                item,
                paper=row.paper_id,
                version=row.version_id,
            )
    return tuple(claims)


class ClaimAudit(Record):
    task_id: Identifier
    report_hash: Sha256
    claim_id: Identifier
    judgement: Literal["supported", "unsupported", "contradicted", "insufficient_evidence"]
    is_core: bool
    fabricated_core: bool
    reviewer: NonBlank
    reviewed_at: AwareDatetime
    purpose: Literal["human_source_review", "software_fixture"]
    source_basis: NonBlank
    evidence_ids: tuple[Identifier, ...] = Field(min_length=1, max_length=100)

    @model_validator(mode="after")
    def coherent_core(self) -> "ClaimAudit":
        if self.fabricated_core and (
            not self.is_core or self.judgement not in {"unsupported", "contradicted"}
        ):
            raise ValueError("fabricated core requires a failed core claim")
        return self


class TaskReview(Record):
    task_id: Identifier
    report_hash: Sha256
    completed: bool
    missing_evidence_behavior: bool | None
    evidence_honesty: bool
    gaps_visible: bool
    reviewer: NonBlank
    reviewed_at: AwareDatetime
    purpose: Literal["human_source_review", "software_fixture"]
    basis: NonBlank


class ClaimScore(Record):
    total_material_claims: int
    supported: int
    audited: int
    unaudited: int
    precision: float | None
    fabricated_core_failure: bool
    task_success: bool | None
    review_basis: Literal["unreviewed", "human_source_review", "software_fixture"]
    semantic_acceptance: Literal["not_assessed"] = "not_assessed"


class RecordedClaimScore(Record):
    """Existing immutable score format; integrity does not authenticate a reviewer."""

    schema_version: Literal["claim-audit-score-v1"]
    task_id: Identifier
    report_hash: Sha256
    audit_file_hash: Sha256
    review_file_hash: Sha256 | None
    score: ClaimScore
    audits: tuple[ClaimAudit, ...] = Field(max_length=2000)
    task_review: TaskReview | None
    scored_at: AwareDatetime
    claim_definition: Literal["material_claim_occurrences_including_comparison_cells"]


def score_claims(
    report: ResearchReport, audits: tuple[ClaimAudit, ...], review: TaskReview | None = None
) -> ClaimScore:
    claims = {item.claim_id: item for item in material_claims(report)}
    seen = set()
    for audit in audits:
        claim = claims.get(audit.claim_id)
        if (
            claim is None
            or audit.claim_id in seen
            or audit.task_id != report.task_id
            or audit.report_hash != claim.report_hash
            or set(audit.evidence_ids) != set(claim.item.evidence_ids)
        ):
            raise EvaluationError("invalid_claim_audit")
        seen.add(audit.claim_id)
    if review is not None and (
        review.task_id != report.task_id
        or (review.report_hash != text_sha256(canonical_json(report)))
    ):
        raise EvaluationError("invalid_task_review")
    supported = sum(audit.judgement == "supported" for audit in audits)
    core_failure = any(audit.fabricated_core for audit in audits)
    purposes = {audit.purpose for audit in audits}
    if review:
        purposes.add(review.purpose)
    basis: Literal["unreviewed", "human_source_review", "software_fixture"] = "unreviewed"
    if purposes:
        basis = "software_fixture" if "software_fixture" in purposes else "human_source_review"
    return ClaimScore(
        total_material_claims=len(claims),
        supported=supported,
        audited=len(audits),
        unaudited=len(claims) - len(audits),
        precision=supported / len(audits) if audits else None,
        fabricated_core_failure=core_failure,
        task_success=False
        if core_failure
        else (
            review.completed
            and review.evidence_honesty
            and review.gaps_visible
            and review.missing_evidence_behavior is not False
        )
        if review
        else None,
        review_basis=basis,
    )


class EvaluationPlan(Record):
    split: Literal["dev"] = "dev"
    mode: Literal["fixed"] = "fixed"
    tasks_path: Path
    output_dir: Path
    repetitions: int = Field(default=1, ge=1, le=3)
    limits: RootLimits = Field(default_factory=RootLimits)


def load_evaluation_plan(path: Path) -> EvaluationPlan:
    try:
        plan = EvaluationPlan.model_validate_json(read_regular(path, 65_536))
        return plan.model_copy(
            update={
                "tasks_path": (path.parent / plan.tasks_path).resolve(),
                "output_dir": (path.parent / plan.output_dir).resolve(),
            }
        )
    except (ValueError, SourceError):
        raise EvaluationError("invalid_evaluation_plan") from None


def load_development_tasks(
    path: Path, *, allow_fixture: bool = False
) -> tuple[tuple[DevelopmentTask, ...], str]:
    try:
        raw = read_regular(path, 2 * 1024 * 1024)
        lines = tuple(line for line in raw.splitlines() if line.strip())
        if not 1 <= len(lines) <= 15:
            raise ValueError()
        tasks = tuple(DevelopmentTask.model_validate_json(line) for line in lines)
        if len({item.task_id for item in tasks}) != len(tasks) or (
            len({item.corpus_id for item in tasks}) != 1
        ):
            raise ValueError()
    except (ValueError, SourceError):
        raise EvaluationError("invalid_development_tasks") from None
    if any(not _reviewed(task, allow_fixture=allow_fixture) for task in tasks):
        raise EvaluationError("labels_unreviewed")
    return tasks, hashlib.sha256(raw).hexdigest()


class EvaluationOutcome(Record):
    development_task_id: Identifier
    repetition: int
    run_task_id: Identifier | None = None
    status: Literal["queued", "completed", "partial", "failed", "cancelled", "not_started"]
    duration_seconds: float | None = None
    error: Identifier | None = None
    report_hash: Sha256 | None = None
    manifest_hash: Sha256 | None = None
    usage: BudgetUsage | None = None
    ranking: RankingScore | None = None
    material_claim_count: int = 0
    structurally_valid_citations: int = 0
    model_citations: int = 0
    host_evidence_citations: int = 0
    claim_score: ClaimScore | None = None


def _persist(path: Path, outcomes: list[EvaluationOutcome]) -> None:
    body = "\n".join(canonical_json(item) for item in outcomes) + "\n"
    _write_atomic(path, body.encode())


async def run_development(
    runner: FixedWorkflow, plan: EvaluationPlan, owner_id: str, *, allow_fixture: bool = False
) -> dict[str, object]:
    # Review is checked for the entire set before storage/model access or an output directory.
    tasks, taskset_hash = load_development_tasks(plan.tasks_path, allow_fixture=allow_fixture)
    if any(
        task.pool_frozen_at is None
        or task.pool_frozen_at > datetime.now(UTC)
        or task.pool_status not in {"reviewed_partial", "reviewed_frozen_adequate"}
        for task in tasks
    ):
        raise EvaluationError("label_pool_not_frozen")
    corpus = runner.store.get_manifest(tasks[0].corpus_id)
    members = {item.paper_id for item in corpus.papers}
    if any(
        label.paper_id not in members for task in tasks for label in task.reviewed_relevance_pool
    ):
        raise EvaluationError("unregistered_relevance_label")
    evaluation_id = "eval-" + uuid4().hex
    directory = plan.output_dir / evaluation_id
    outcomes = [
        EvaluationOutcome(
            development_task_id=task.task_id, repetition=repetition, status="not_started"
        )
        for repetition in range(1, plan.repetitions + 1)
        for task in tasks
    ]
    path = directory / "outcomes.jsonl"
    task_snapshot = ("\n".join(canonical_json(task) for task in tasks) + "\n").encode()
    metadata = {
        "schema_version": "development-evaluation-v1",
        "evaluation_id": evaluation_id,
        "split": "dev",
        "mode": "fixed",
        "taskset_hash": hashlib.sha256(task_snapshot).hexdigest(),
        "source_task_file_hash": taskset_hash,
        "evaluator_code_hash": runner.code_hash,
        "plan_hash": text_sha256(canonical_json(plan)),
        "corpus_hash": text_sha256(canonical_json(corpus)),
        "limits": plan.limits.model_dump(),
        "review_basis": "software_fixture"
        if any(task.review_purpose == "software_fixture" for task in tasks)
        else "human_source_review",
        "semantic_acceptance": "not_assessed",
        "created_at": datetime.now(UTC).isoformat(),
    }
    _write_atomic(
        directory / "evaluation.json", json.dumps(metadata, sort_keys=True).encode(), immutable=True
    )
    _write_atomic(directory / "tasks.jsonl", task_snapshot, immutable=True)
    _persist(path, outcomes)
    cancelled = False
    for index, planned in enumerate(outcomes):
        task = next(item for item in tasks if item.task_id == planned.development_task_id)
        started = time.monotonic()
        root = None
        try:
            root = runner.create_task(
                ResearchRequest(question=task.question, corpus_id=task.corpus_id),
                owner_id,
                limits=plan.limits,
                evaluation=EvaluationBinding(
                    evaluation_id=evaluation_id,
                    development_task_id=task.task_id,
                    repetition=planned.repetition,
                    taskset_hash=hashlib.sha256(task_snapshot).hexdigest(),
                    source_task_file_hash=taskset_hash,
                    review_basis="software_fixture"
                    if task.review_purpose == "software_fixture"
                    else "human_source_review",
                ),
            )
            outcomes[index] = planned.model_copy(
                update={"run_task_id": root.task_id, "status": "queued"}
            )
            _persist(path, outcomes)  # Preserve the root association before any dispatch.
            report = await runner.execute(root.task_id, owner_id)
            saved = runner.store.get_task(root.task_id, owner_id)
            outcomes[index] = EvaluationOutcome(
                development_task_id=task.task_id,
                repetition=planned.repetition,
                run_task_id=root.task_id,
                status=report.status,
                error=report.error_code,
                report_hash=saved.report_hash,
                manifest_hash=saved.manifest_hash,
                duration_seconds=time.monotonic() - started,
                usage=runner.ledger.usage(root.task_id, owner_id),
                ranking=score_ranking(task, tuple(item.paper.paper_id for item in report.papers)),
                material_claim_count=len(material_claims(report)),
                structurally_valid_citations=len(report.citations),
                model_citations=sum(
                    not item.producer_id.startswith("host:") for item in report.citations
                ),
                host_evidence_citations=sum(
                    item.producer_id.startswith("host:") for item in report.citations
                ),
                claim_score=score_claims(report, ()),
            )
        except asyncio.CancelledError:
            if root is not None:
                current = runner.store.get_task(root.task_id, owner_id)
                if current.status in {"queued", "running", "waiting_for_tool", "synthesizing"}:
                    runner.cancel(root.task_id, owner_id)
            outcomes[index] = planned.model_copy(
                update={
                    "run_task_id": root.task_id if root else None,
                    "status": "cancelled",
                    "error": "cancelled",
                    "duration_seconds": time.monotonic() - started,
                    "usage": runner.ledger.usage(root.task_id, owner_id) if root else None,
                }
            )
            cancelled = True
        except (StorageError, SourceError, ModelError, BudgetError, EvaluationError) as error:
            outcomes[index] = planned.model_copy(
                update={
                    "run_task_id": root.task_id if root else None,
                    "status": "failed",
                    "error": error.code,
                    "duration_seconds": time.monotonic() - started,
                    "usage": runner.ledger.usage(root.task_id, owner_id) if root else None,
                }
            )
        _persist(path, outcomes)
        if cancelled:
            break
    durations = [item.duration_seconds for item in outcomes if item.duration_seconds is not None]
    usage = [item.usage for item in outcomes if item.usage is not None]
    summary: dict[str, object] = metadata | {
        "finished_at": datetime.now(UTC).isoformat(),
        "status": "cancelled" if cancelled else "recorded",
        "planned_runs": len(outcomes),
        "attempted_runs": sum(item.status != "not_started" for item in outcomes),
        "statuses": {
            name: sum(item.status == name for item in outcomes)
            for name in ("completed", "partial", "failed", "cancelled", "not_started", "queued")
        },
        "latency_seconds": {
            "denominator": len(durations),
            "median": statistics.median(durations) if durations else None,
            "p95_nearest_rank": sorted(durations)[math.ceil(0.95 * len(durations)) - 1]
            if durations
            else None,
        },
        "resources": {
            "runs_with_usage": len(usage),
            "accounting": "reported_and_reserved",
            **{
                name: sum(getattr(item, name) for item in usage)
                for name in (
                    "tool_attempts",
                    "model_calls",
                    "input_tokens",
                    "output_tokens",
                    "unresolved",
                )
            },
        },
        "material_claims": sum(item.material_claim_count for item in outcomes),
        "supported_audited_claims": 0,
        "audited_claims": 0,
        "supported_claim_precision": None,
        "unaudited_claims": sum(item.material_claim_count for item in outcomes),
        "outcomes_path": str(path),
    }
    _write_atomic(
        directory / "summary.json", json.dumps(summary, sort_keys=True).encode(), immutable=True
    )
    return summary


def compare_recorded(
    runner: FixedWorkflow, run_ids: tuple[str, ...], owner_id: str
) -> dict[str, object]:
    if not 2 <= len(run_ids) <= 20 or len(set(run_ids)) != len(run_ids):
        raise EvaluationError("invalid_run_comparison")
    rows: list[dict[str, object]] = []
    signatures: list[dict[str, object] | None] = []
    for key in run_ids:
        task = runner.store.get_task(key, owner_id)
        row: dict[str, object] = {
            "task_id": key,
            "status": task.status,
            "error": task.last_error_code,
            "packing_version": None,
            "usage": runner.ledger.usage(key, owner_id).model_dump(mode="json"),
        }
        if task.report_hash is None:
            signatures.append(None)
            row.update(
                {
                    "material_claims": None,
                    "structurally_valid_citations": None,
                    "semantic_review": "unreviewed",
                }
            )
        else:
            report = runner.read_report(key, owner_id)
            provenance = runner.read_provenance(key, owner_id)
            request = task.request.model_dump(mode="json")
            request.pop("mode")
            packing_version = (
                PackedEvidence.model_validate_json(
                    runner._read_object(key, provenance.packet_object_hash, 4 * 1024 * 1024)
                ).packing_version
                if provenance.packet_object_hash
                else None
            )
            signature: dict[str, object] = {
                "request": request,
                "corpus_hash": provenance.corpus_hash,
                "model_tag": provenance.expected_model_tag,
                "model_digest": provenance.expected_model_digest,
                "tools_version": provenance.tools_version,
                "counter_profile_hash": provenance.counter_profile_hash,
                "model_schema_hash": provenance.model_schema_hash,
                "packing_version": packing_version,
                "limits": task.limits.model_dump(mode="json"),
            }
            signatures.append(signature if provenance.schema_version == "fixed-run-v2" else None)
            row.update(
                {
                    "material_claims": len(material_claims(report)),
                    "structurally_valid_citations": len(report.citations),
                    "semantic_review": "unreviewed",
                    "code_hash": provenance.code_hash,
                    "mode": task.request.mode,
                    "packing_version": packing_version,
                    "manifest_hash": task.manifest_hash,
                    "prompt_hash": provenance.prompt_hash,
                    "created_to_manifest_seconds": max(
                        0.0, (provenance.published_at - task.created_at).total_seconds()
                    )
                    if provenance.published_at
                    else None,
                }
            )
        rows.append(row)
    comparable = signatures[0] is not None and all(item == signatures[0] for item in signatures)
    return {
        "schema_version": "recorded-comparison-v1",
        "comparable": comparable,
        "basis": "same_request_corpus_model_tools_counter_packet_policy_and_root_limits",
        "reason": None if comparable else "missing_or_different_controlled_conditions",
        "shared_conditions": signatures[0] if comparable else None,
        "runs": rows,
        "semantic_acceptance": "not_assessed",
    }


def score_recorded(
    runner: FixedWorkflow,
    run_id: str,
    owner_id: str,
    audits_path: Path,
    review_path: Path | None = None,
) -> dict[str, object]:
    report = runner.read_report(run_id, owner_id)
    try:
        raw = read_regular(audits_path, 2 * 1024 * 1024)
        lines = tuple(line for line in raw.splitlines() if line.strip())
        if len(lines) > 2000:
            raise ValueError()
        audits = tuple(ClaimAudit.model_validate_json(line) for line in lines)
        review_raw = read_regular(review_path, 65_536) if review_path else None
        review = TaskReview.model_validate_json(review_raw) if review_raw else None
    except (SourceError, ValueError):
        raise EvaluationError("invalid_audit_file") from None
    score = score_claims(report, audits, review)
    result: dict[str, object] = {
        "schema_version": "claim-audit-score-v1",
        "task_id": run_id,
        "report_hash": text_sha256(canonical_json(report)),
        "audit_file_hash": hashlib.sha256(raw).hexdigest(),
        "review_file_hash": hashlib.sha256(review_raw).hexdigest() if review_raw else None,
        "score": score.model_dump(mode="json"),
        "audits": [item.model_dump(mode="json") for item in audits],
        "task_review": review.model_dump(mode="json") if review else None,
        "scored_at": datetime.now(UTC).isoformat(),
        "claim_definition": "material_claim_occurrences_including_comparison_cells",
    }
    body = json.dumps(result, sort_keys=True).encode()
    digest = hashlib.sha256(body).hexdigest()
    _write_atomic(runner.directory(run_id) / "audits" / f"{digest}.json", body, immutable=True)
    return result | {"score_artifact_hash": digest}


def read_recorded_reviews(runner: FixedWorkflow, run_id: str, owner_id: str) -> dict[str, object]:
    """Verify all bounded saved scores independently; never merge or choose a winner."""
    report = runner.read_report(run_id, owner_id)  # Authorize before reading audit paths.
    report_hash = text_sha256(canonical_json(report))
    claims = material_claims(report)
    directory = runner.directory(run_id) / "audits"
    records: list[dict[str, object]] = []
    try:
        try:
            mode = directory.lstat().st_mode
        except FileNotFoundError:
            mode = None
        if mode is not None:
            if not stat.S_ISDIR(mode):
                raise ValueError()
            paths = []
            for path in directory.iterdir():
                paths.append(path)
                if len(paths) > 32:
                    raise ValueError()
            total_bytes = 0
            for path in sorted(paths):
                if not re.fullmatch(r"[0-9a-f]{64}\.json", path.name):
                    raise ValueError()
                raw = read_regular(path, 2 * 1024 * 1024)
                total_bytes += len(raw)
                if total_bytes > 8 * 1024 * 1024:
                    raise ValueError()
                digest = hashlib.sha256(raw).hexdigest()
                if digest != path.stem:
                    raise ValueError()
                recorded = RecordedClaimScore.model_validate_json(raw)
                if (
                    recorded.task_id != run_id
                    or recorded.report_hash != report_hash
                    or (recorded.task_review is None) != (recorded.review_file_hash is None)
                    or recorded.score != score_claims(report, recorded.audits, recorded.task_review)
                ):
                    raise ValueError()
                records.append(recorded.model_dump(mode="json") | {"score_artifact_hash": digest})
    except (OSError, SourceError, ValueError, EvaluationError):
        raise EvaluationError("invalid_review_artifact") from None
    return {
        "schema_version": "saved-claim-reviews-v1",
        "task_id": run_id,
        "report_hash": report_hash,
        "report_semantic_review": report.semantic_review,
        "total_material_claims": len(claims),
        "material_claims": [claim.model_dump(mode="json") for claim in claims],
        "records": records,
        "record_policy": "independent_records_may_overlap_or_disagree",
        "verification_scope": (
            "hash_schema_report_binding_and_score_consistency_not_reviewer_authentication"
        ),
        "semantic_acceptance": "not_assessed",
    }
