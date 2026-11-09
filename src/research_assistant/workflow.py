"""Fixed frozen-source comparison with one host-owned ledger and hash-anchored publication."""

import asyncio
import fcntl
import hashlib
import json
import os
import stat
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Literal
from uuid import uuid4

from pydantic import Field

from research_assistant import IMPORTED_CODE_HASH, IMPORTED_LOCK_HASH
from research_assistant.acquisition import _write_atomic, read_regular
from research_assistant.adapters.model import (
    ModelAdapter,
    ModelCallResult,
    ModelCounter,
    ModelError,
)
from research_assistant.adapters.sources import SourceError
from research_assistant.adapters.tokenizer import QwenCounter
from research_assistant.budgets import BudgetError, BudgetLedger, Outcome
from research_assistant.code_identity import (
    CodeIdentityError,
    default_model_profile,
    lock_hash,
    package_hash,
)
from research_assistant.config import Settings
from research_assistant.contracts import (
    Citation,
    ComparisonRow,
    CorpusManifest,
    EvaluationBinding,
    EvidenceItem,
    ExecutionContext,
    Identifier,
    PaperSelection,
    Passage,
    Record,
    ResearchReport,
    ResearchRequest,
    RootLimits,
    Sha256,
    SourceSnapshot,
    TaskRecord,
    canonical_json,
    selected_paper_ids,
    text_sha256,
    validate_research_request,
)
from research_assistant.corpus import source_reader
from research_assistant.evidence import (
    SYSTEM_INSTRUCTION,
    EvidenceError,
    ModelComparison,
    PackedEvidence,
    ValidatedComparison,
    pack_evidence,
    validate_comparison,
)
from research_assistant.retention import (
    assert_artifacts_available,
    retained_read,
    retained_status,
    retention_record,
)
from research_assistant.retrieval import PaperHit, Retriever, _checked_index
from research_assistant.storage import ACTIVE, StorageError, Store
from research_assistant.tracing import (
    PortableObject,
    PortableRunBundle,
    RunProvenance,
    StageEvent,
    TaskDiagnostic,
    host_runtime,
    record_schema_hash,
    software_identity,
    verify_bundle,
)


class RunCheckpoint(Record):
    schema_version: Literal["fixed-checkpoint-v1"] = "fixed-checkpoint-v1"
    task_id: Identifier
    request_hash: Sha256
    configuration_hash: Sha256
    code_hash: Sha256
    lock_hash: Sha256 | None
    corpus_hash: Sha256
    next_stage: Literal["search", "retrieve", "pack", "generate", "check", "report"]
    hits: tuple[PaperHit, ...] = Field(default=(), max_length=10)
    retained: tuple[Passage, ...] = Field(default=(), max_length=20)
    next_paper: int = Field(default=0, ge=0, le=5)
    packet: PackedEvidence | None = None
    generated: ModelCallResult | None = None
    events: tuple[StageEvent, ...] = Field(default=(), max_length=100)
    error: Identifier | None = None
    fatal: bool = False
    counter_profile_hash: Sha256 | None = None


@contextmanager
def _exclusive_task(path: Path) -> Iterator[None]:
    descriptor = None
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        descriptor = os.open(path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
        if not stat.S_ISREG(os.fstat(descriptor).st_mode):
            raise StorageError("task_lock_unavailable")
        try:
            fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise StorageError("task_busy") from None
        yield
    except OSError:
        raise StorageError("task_lock_unavailable") from None
    finally:
        if descriptor is not None:
            os.close(descriptor)


@contextmanager
def _stage(events: list[StageEvent], name: str, operation_id: str | None = None) -> Iterator[None]:
    start = time.monotonic()
    started_at = datetime.now(UTC)
    code = None
    try:
        yield
    except (SourceError, StorageError, ModelError, EvidenceError, BudgetError) as error:
        code = error.code
        raise
    finally:
        events.append(
            StageEvent(
                stage=name,
                outcome="failed" if code else "ok",
                seconds=time.monotonic() - start,
                code=code,
                started_at=started_at,
                operation_id=operation_id,
            )
        )


class FixedWorkflow:
    def __init__(
        self,
        settings: Settings,
        *,
        counter: ModelCounter | None = None,
        model: ModelAdapter | None = None,
        profile: Path | None = None,
        comparison_output_limit: int | None = None,
    ) -> None:
        if comparison_output_limit is not None and (
            type(comparison_output_limit) is not int or comparison_output_limit != 512
        ):
            raise ValueError("invalid_comparison_output_limit")
        self._comparison_output_limit = comparison_output_limit
        self.settings = settings
        self.store = Store(settings.data_dir / "state.sqlite3")
        self.ledger = BudgetLedger(self.store)
        self.retriever = Retriever(settings.data_dir)
        self.counter = counter
        self.model = model
        if model is not None:
            if counter is None:
                self.counter = model.counter
            elif (counter.profile_hash, counter.name) != (
                model.counter.profile_hash,
                model.counter.name,
            ):
                raise ModelError("model_profile_mismatch")
        self.profile = profile if profile is not None else default_model_profile()
        # Capture package/lock bytes with this running workflow instance. No Git subprocess,
        # provider request, database connection or directory creation occurs here.
        self.code_hash = IMPORTED_CODE_HASH
        self.lock_hash = IMPORTED_LOCK_HASH

    def _assert_code(self) -> None:
        try:
            changed = package_hash() != self.code_hash or lock_hash() != self.lock_hash
        except CodeIdentityError:
            raise StorageError("code_identity_unavailable") from None
        if changed:
            raise StorageError("code_changed_restart_required")

    @property
    def model_output_limit(self) -> int:
        return self._comparison_output_limit if self._comparison_output_limit is not None else 4000

    def task_runtime(self, task: TaskRecord) -> dict[str, str | None]:
        return {}

    def before_publish(self, task: TaskRecord) -> None:
        pass

    def configuration_hash(self, limits: RootLimits) -> str:
        body = self.settings.model_dump_json() + canonical_json(limits)
        if self._comparison_output_limit is not None:
            body += f":comparison_output_limit:{self._comparison_output_limit}"
        return text_sha256(body)

    def _assert_configuration(self, task: TaskRecord) -> None:
        if task.configuration_hash != self.configuration_hash(task.limits):
            raise StorageError("checkpoint_incompatible")

    def create_task(
        self,
        request: ResearchRequest,
        owner_id: str,
        *,
        limits: RootLimits | None = None,
        evaluation: EvaluationBinding | None = None,
        on_admit: Callable[[TaskRecord], None] | None = None,
    ) -> TaskRecord:
        self._assert_code()
        request = validate_research_request(request)
        if request.mode != "fixed":
            raise StorageError("mode_not_available")
        now = datetime.now(UTC)
        ceilings = limits or RootLimits()
        manifest = self.store.get_manifest(request.corpus_id)
        task_id = f"task:{uuid4().hex}"
        configuration_hash = self.configuration_hash(ceilings)
        task = TaskRecord(
            task_id=task_id,
            owner_id=owner_id,
            request=request,
            limits=ceilings,
            created_at=now,
            deadline_at=now + timedelta(seconds=ceilings.deadline_seconds),
            configuration_hash=configuration_hash,
            execution_context=ExecutionContext(
                trace_id="trace:" + text_sha256(task_id)[:32],
                request_hash=text_sha256(canonical_json(request)),
                configuration_hash=configuration_hash,
                code_hash=self.code_hash,
                lock_hash=self.lock_hash,
                corpus_hash=text_sha256(canonical_json(manifest)),
                expected_model_tag=self.settings.model_tag,
                expected_model_digest=self.settings.expected_model_digest,
                evaluation=evaluation,
            ),
        )
        return self.store.create_task(
            task, publish=(lambda: on_admit(task)) if on_admit is not None else None
        )

    def directory(self, task_id: str) -> Path:
        return self.settings.data_dir / "runs" / text_sha256(task_id)

    def _object(self, task_id: str, digest: str) -> Path:
        if len(digest) != 64 or any(char not in "0123456789abcdef" for char in digest):
            raise StorageError("artifact_integrity")
        return self.directory(task_id) / "objects" / f"{digest}.json"

    def _read_object(self, task_id: str, digest: str, limit: int) -> bytes:
        try:
            body = read_regular(self._object(task_id, digest), limit)
        except SourceError:
            raise StorageError("artifact_integrity") from None
        if hashlib.sha256(body).hexdigest() != digest:
            raise StorageError("artifact_integrity")
        return body

    def _save_checkpoint(self, checkpoint: RunCheckpoint, owner_id: str) -> None:
        body = canonical_json(checkpoint).encode()
        digest = hashlib.sha256(body).hexdigest()
        self.store.save_checkpoint(
            checkpoint.task_id,
            owner_id,
            digest,
            lambda: _write_atomic(self._object(checkpoint.task_id, digest), body, immutable=True),
        )

    def _load_checkpoint(self, task: TaskRecord) -> RunCheckpoint:
        assert_artifacts_available(self.settings.data_dir, task)
        if task.checkpoint_hash is None:
            raise StorageError("checkpoint_unavailable")
        body = self._read_object(task.task_id, task.checkpoint_hash, 8 * 1024 * 1024)
        try:
            checkpoint = RunCheckpoint.model_validate_json(body)
        except ValueError:
            raise StorageError("checkpoint_incompatible") from None
        code_hash, _, saved_lock_hash, _ = software_identity()
        configuration = self.configuration_hash(task.limits)
        if (
            checkpoint.task_id != task.task_id
            or checkpoint.request_hash != text_sha256(canonical_json(task.request))
            or checkpoint.configuration_hash != task.configuration_hash
            or checkpoint.configuration_hash != configuration
            or checkpoint.code_hash != code_hash
            or checkpoint.lock_hash != saved_lock_hash
            or (
                checkpoint.packet is not None
                and checkpoint.packet.output_limit > self.model_output_limit
            )
        ):
            raise StorageError("checkpoint_incompatible")
        return checkpoint

    def _resume_context(self, task_id: str, owner_id: str) -> tuple[TaskRecord, RunCheckpoint]:
        self._assert_code()
        task = self.store.get_task(task_id, owner_id)
        if task.status not in ACTIVE or task.status == "queued":
            raise StorageError("task_inactive")
        if task.workflow_version != "fixed-v1":
            raise StorageError("checkpoint_incompatible")
        self.ledger.remaining_seconds(task_id, owner_id)
        return task, self._load_checkpoint(task)

    def validate_resume(self, task_id: str, owner_id: str) -> None:
        self.store.get_task(task_id, owner_id)  # No foreign-owner lock/directory side effect.
        with _exclusive_task(self.directory(task_id) / "execution.lock"):
            self._resume_context(task_id, owner_id)

    def cancel(self, task_id: str, owner_id: str) -> TaskRecord:
        return self.store.transition_task(task_id, owner_id, "cancelled")

    def execution_active(self, task_id: str, owner_id: str) -> bool:
        self.store.get_task(task_id, owner_id)
        descriptor = None
        try:
            descriptor = os.open(
                self.directory(task_id) / "execution.lock",
                os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
            )
            if not stat.S_ISREG(os.fstat(descriptor).st_mode):
                raise StorageError("task_lock_unavailable")
            try:
                fcntl.flock(descriptor, fcntl.LOCK_SH | fcntl.LOCK_NB)
            except BlockingIOError:
                return True
            return False
        except FileNotFoundError:
            return False
        except OSError:
            raise StorageError("task_lock_unavailable") from None
        finally:
            if descriptor is not None:
                os.close(descriptor)

    @retained_status
    def inspect(self, task_id: str, owner_id: str) -> dict[str, object]:
        task = self.store.get_task(task_id, owner_id)
        retention = retention_record(self.settings.data_dir, task)
        deleted = retention is not None and retention.status != "retained"
        report = self.read_report(task_id, owner_id) if task.report_hash and not deleted else None
        result: dict[str, object] = {
            "task_id": task.task_id,
            "status": task.status,
            "request": task.request.model_dump(mode="json"),
            "created_at": task.created_at.isoformat(),
            "deadline_at": task.deadline_at.isoformat(),
            "usage": self.ledger.usage(task_id, owner_id).model_dump(mode="json"),
            "limits": task.limits.model_dump(mode="json"),
            "error": task.last_error_code,
            "execution_active": self.execution_active(task_id, owner_id),
            "checkpoint_available": task.checkpoint_hash is not None and not deleted,
            "trace_id": task.execution_context.trace_id if task.execution_context else None,
            "report": report.model_dump(mode="json") if report else None,
        }
        if retention is not None:
            result["retention"] = retention.model_dump(mode="json")
        return result

    def _fail_active(self, task_id: str, owner_id: str, code: str) -> None:
        try:
            if self.store.get_task(task_id, owner_id).status in ACTIVE:
                self.store.transition_task(task_id, owner_id, "failed", code=code)
        except StorageError:
            pass

    async def execute(self, task_id: str, owner_id: str) -> ResearchReport:
        self._assert_code()
        task = self.store.get_task(task_id, owner_id)
        if task.request.mode != "fixed":
            raise StorageError("mode_not_available")
        self._assert_configuration(task)
        with _exclusive_task(self.directory(task_id) / "execution.lock"):
            self._assert_configuration(task)
            task = self.store.claim_task(task_id, owner_id)
            return await self._guarded_execute(task, None)

    async def resume(self, task_id: str, owner_id: str) -> ResearchReport:
        self.store.get_task(task_id, owner_id)
        with _exclusive_task(self.directory(task_id) / "execution.lock"):
            task, checkpoint = self._resume_context(task_id, owner_id)
            task = self.store.recover_task(task_id, owner_id)
            return await self._guarded_execute(task, checkpoint)

    async def _guarded_execute(
        self, task: TaskRecord, checkpoint: RunCheckpoint | None
    ) -> ResearchReport:
        try:
            self._assert_configuration(task)
            return await self._execute(task, checkpoint)
        except asyncio.CancelledError:
            if self.store.get_task(task.task_id, task.owner_id).status in ACTIVE:
                self.cancel(task.task_id, task.owner_id)
            raise
        except Exception as error:
            code = (
                error.code
                if isinstance(
                    error, (SourceError, StorageError, ModelError, EvidenceError, BudgetError)
                )
                else "workflow_failed"
            )
            self._fail_active(task.task_id, task.owner_id, code)
            if isinstance(
                error, (SourceError, StorageError, ModelError, EvidenceError, BudgetError)
            ):
                raise
            raise StorageError(code) from None

    async def _tool[T](
        self,
        task: TaskRecord,
        stage: str,
        action: Callable[[], T],
        events: list[StageEvent],
    ) -> T:
        self._assert_code()
        operation = f"{task.task_id}:{stage}"
        self.ledger.reserve(task.task_id, task.owner_id, operation, "tool")
        self.store.transition_task(task.task_id, task.owner_id, "waiting_for_tool")
        start = time.monotonic()
        started_at = datetime.now(UTC)
        outcome: Outcome = "fatal_error"
        code = None
        try:
            result = await asyncio.wait_for(
                asyncio.to_thread(action),
                timeout=min(
                    task.limits.tool_timeout_seconds,
                    self.ledger.remaining_seconds(task.task_id, task.owner_id),
                ),
            )
            self.ledger.remaining_seconds(task.task_id, task.owner_id)
            outcome = "ok"
            return result
        except TimeoutError:
            code = "tool_timeout"
            outcome = "retryable_error"
            raise SourceError(code, retryable=True) from None
        except (SourceError, StorageError, BudgetError) as error:
            code = error.code
            raise
        finally:
            self.ledger.reconcile(task.task_id, task.owner_id, operation, outcome=outcome)
            events.append(
                StageEvent(
                    stage=stage,
                    outcome="ok" if outcome == "ok" else "failed",
                    seconds=time.monotonic() - start,
                    code=code,
                    started_at=started_at,
                    operation_id=operation,
                )
            )
            current = self.store.get_task(task.task_id, task.owner_id)
            if current.status == "waiting_for_tool":
                self.store.transition_task(task.task_id, task.owner_id, "running")

    async def _execute(self, task: TaskRecord, checkpoint: RunCheckpoint | None) -> ResearchReport:
        task_id, owner_id = task.task_id, task.owner_id
        manifest = self.store.get_manifest(task.request.corpus_id)
        code_hash, _, saved_lock_hash, _ = software_identity()
        events = list(checkpoint.events) if checkpoint else []
        hits = checkpoint.hits if checkpoint else ()
        retained = checkpoint.retained if checkpoint else ()
        packet = checkpoint.packet if checkpoint else None
        generated = checkpoint.generated if checkpoint else None
        checked = None
        error = checkpoint.error if checkpoint else None
        fatal = checkpoint.fatal if checkpoint else False
        counter_profile_hash = checkpoint.counter_profile_hash if checkpoint else None
        stage = checkpoint.next_stage if checkpoint else "search"
        next_paper = checkpoint.next_paper if checkpoint else 0

        def save(
            next_stage: Literal["search", "retrieve", "pack", "generate", "check", "report"],
            paper_index: int = next_paper,
        ) -> None:
            self._save_checkpoint(
                RunCheckpoint(
                    task_id=task_id,
                    request_hash=text_sha256(canonical_json(task.request)),
                    configuration_hash=task.configuration_hash,
                    code_hash=code_hash,
                    lock_hash=saved_lock_hash,
                    corpus_hash=text_sha256(canonical_json(manifest)),
                    next_stage=next_stage,
                    hits=hits,
                    retained=retained,
                    next_paper=paper_index,
                    packet=packet,
                    generated=generated,
                    events=tuple(events),
                    error=error,
                    fatal=fatal,
                    counter_profile_hash=counter_profile_hash,
                ),
                owner_id,
            )

        def no_repeat(operation: str) -> None:
            with self.store.transaction() as connection:
                if any(
                    item.operation_id == operation
                    for item in self.ledger._reservations(connection, task_id)
                ):
                    raise EvidenceError("interrupted_operation")

        if checkpoint is None:
            save("search")
        try:
            if error is not None:
                raise EvidenceError(error)
            if checkpoint is not None:
                if checkpoint.corpus_hash != text_sha256(canonical_json(manifest)):
                    raise StorageError("checkpoint_integrity")
                reader = source_reader(self.settings.data_dir, manifest)
                for passage in retained:
                    if (
                        self.store.get_passage(manifest.corpus_id, passage.passage_id, reader)
                        != passage
                    ):
                        raise StorageError("checkpoint_integrity")
                if packet is not None and (
                    packet.request != task.request
                    or packet.corpus_hash != checkpoint.corpus_hash
                    or packet.producer_id != f"{task_id}:synthesis"
                ):
                    raise StorageError("checkpoint_integrity")
            if stage == "search":
                paper_ids = selected_paper_ids(task.request)
                selection = bool(paper_ids)
                operation = "paper-selection" if selection else "paper-search"
                no_repeat(f"{task_id}:{operation}")
                hits = await self._tool(
                    task,
                    operation,
                    lambda: (
                        self.retriever.select_papers(
                            manifest.corpus_id, paper_ids, filters=task.request.filters
                        )
                        if selection
                        else self.retriever.search_papers(
                            manifest.corpus_id, task.request.question, filters=task.request.filters
                        )
                    ),
                    events,
                )
                save("retrieve", 0)
                stage = "retrieve"
            if not hits:
                raise EvidenceError("no_matching_papers")
            selected = tuple(hit.paper.paper_id for hit in hits[:5])
            collected = list(retained)
            if stage == "retrieve":
                for index, paper_id in enumerate(selected):
                    if index < next_paper:
                        continue

                    def retrieve(key: str = paper_id) -> tuple[Passage, ...]:
                        return self.retriever.search_passages(
                            manifest.corpus_id, (key,), task.request.question, limit=4
                        )

                    no_repeat(f"{task_id}:passage-search-{index}")
                    collected.extend(
                        await self._tool(task, f"passage-search-{index}", retrieve, events)
                    )
                    retained = tuple(collected)
                    save("retrieve", index + 1)
                save("pack", len(selected))
                stage = "pack"
            if not retained:
                raise EvidenceError("no_matching_passages")
            if stage == "pack":
                self._assert_configuration(task)
                usage = self.ledger.usage(task_id, owner_id)
                if usage.model_calls >= task.limits.max_model_calls or (
                    usage.input_tokens >= task.limits.max_input_tokens
                    or usage.output_tokens >= task.limits.max_output_tokens
                ):
                    raise BudgetError("budget_exhausted")
                counter = self.counter or QwenCounter(self.settings.data_dir, self.profile)
                counter_profile_hash = counter.profile_hash
                reader = source_reader(self.settings.data_dir, manifest)

                def pack() -> PackedEvidence:
                    return pack_evidence(
                        task.request,
                        manifest,
                        producer_id=f"{task_id}:synthesis",
                        paper_ids=selected,
                        candidate_ids=tuple(p.passage_id for p in retained),
                        read_passage=lambda key: self.store.get_passage(
                            manifest.corpus_id, key, reader
                        ),
                        model_tag=self.settings.model_tag,
                        input_limit=min(20000, task.limits.max_input_tokens - usage.input_tokens),
                        output_limit=min(
                            self.model_output_limit,
                            task.limits.max_output_tokens - usage.output_tokens,
                        ),
                        counter=counter,
                    )

                with _stage(events, "pack"):
                    try:
                        packet = await asyncio.wait_for(
                            asyncio.to_thread(pack),
                            timeout=self.ledger.remaining_seconds(task_id, owner_id),
                        )
                    except TimeoutError:
                        raise BudgetError("deadline_exhausted") from None
                save("generate", len(selected))
                stage = "generate"
            if stage == "generate":
                self._assert_code()
                self._assert_configuration(task)
                no_repeat(f"{task_id}:synthesis")
                if packet is None or packet.output_limit > self.model_output_limit:
                    raise StorageError("checkpoint_integrity")
                counter = self.counter or QwenCounter(self.settings.data_dir, self.profile)
                if counter.profile_hash != counter_profile_hash:
                    raise ModelError("model_profile_changed")
                model = self.model or ModelAdapter(self.settings, counter=counter)
                self.store.transition_task(task_id, owner_id, "synthesizing")
                with _stage(events, "generate", packet.producer_id):
                    generated = await model.generate(packet, self.ledger, task_id, owner_id)
                save("check", len(selected))
                stage = "check"
            if stage in {"check", "report"} and error is None:
                if (
                    packet is None
                    or generated is None
                    or generated.prompt_hash != packet.prompt_hash
                ):
                    raise StorageError("checkpoint_integrity")
                self.store.transition_task(task_id, owner_id, "synthesizing")
                with _stage(events, "check"):
                    checked = validate_comparison(generated.comparison, packet, manifest)
                self.ledger.remaining_seconds(task_id, owner_id)
        except asyncio.CancelledError:
            if self.store.get_task(task_id, owner_id).status in ACTIVE:
                self.store.transition_task(task_id, owner_id, "cancelled")
            raise
        except (SourceError, StorageError, ModelError, EvidenceError, BudgetError) as failure:
            checked = None
            error = failure.code
            fatal = fatal or (
                isinstance(failure, StorageError)
                or (isinstance(failure, SourceError) and error != "tool_timeout")
                or error == "usage_overrun"
            )
        current = self.store.get_task(task_id, owner_id)
        if current.status == "cancelled":
            raise BudgetError("task_inactive")
        if checked is not None and current.status == "failed":
            checked = None
            fatal = True
        if current.status in ACTIVE:
            save("report", len(hits[:5]))
        try:
            return self._publish(
                task,
                manifest,
                hits,
                retained,
                packet,
                generated,
                checked,
                events,
                error,
                fatal,
                counter_profile_hash,
            )
        except StorageError as failure:
            if failure.code == "deadline_exhausted":
                return self._publish(
                    task,
                    manifest,
                    hits,
                    retained,
                    packet,
                    generated,
                    None,
                    events,
                    failure.code,
                    False,
                    counter_profile_hash,
                )
            if failure.code in {"source_unavailable", "source_integrity", "evidence_integrity"}:
                return self._publish(
                    task,
                    manifest,
                    (),
                    (),
                    packet,
                    generated,
                    None,
                    events,
                    failure.code,
                    True,
                    counter_profile_hash,
                )
            raise
        except SourceError as failure:
            # Changed source bytes invalidate candidate evidence, not just the model's prose.
            return self._publish(
                task,
                manifest,
                (),
                (),
                packet,
                generated,
                None,
                events,
                failure.code,
                True,
                counter_profile_hash,
            )

    def _publish(
        self,
        task: TaskRecord,
        manifest: CorpusManifest,
        hits: tuple[PaperHit, ...],
        retained: tuple[Passage, ...],
        packet: PackedEvidence | None,
        generated: ModelCallResult | None,
        checked: ValidatedComparison | None,
        events: list[StageEvent],
        error: str | None,
        fatal: bool,
        counter_profile_hash: str | None = None,
    ) -> ResearchReport:
        self._assert_code()
        self._assert_configuration(task)
        trace_id = "trace:" + text_sha256(task.task_id)[:32]
        status: Literal["completed", "partial", "failed"]
        completeness: Literal["complete", "partial", "insufficient"]
        rows: tuple[ComparisonRow, ...]
        findings: tuple[EvidenceItem, ...]
        disagreements: tuple[EvidenceItem, ...]
        if checked is not None and not fatal:
            if packet is None:
                raise StorageError("evidence_context_unavailable")
            comparison = checked.comparison
            citations = checked.citations
            gaps = checked.gaps
            producer = packet.producer_id
            supplied = packet.passages
            status = "completed" if comparison.completeness == "complete" else "partial"
            completeness = comparison.completeness
            rows, findings, disagreements = (
                comparison.comparison_rows,
                comparison.findings,
                comparison.disagreements,
            )
        else:
            rows, findings, disagreements = (), (), ()
            producer = "host:" + task.task_id
            supplied = () if fatal else retained
            sources = {item.source_id: item for item in manifest.sources}
            citations = tuple(
                Citation(
                    passage_id=item.passage_id,
                    corpus_id=item.corpus_id,
                    paper_id=item.paper_id,
                    version_id=item.version_id,
                    source_id=item.source_id,
                    source_type=item.source_type,
                    locator=item.locator,
                    text_hash=item.text_hash,
                    excerpt=item.text,
                    producer_id=producer,
                    source_url=sources[item.source_id].origin_url,
                )
                for item in supplied
            )
            gaps = (
                f"Synthesis unavailable: {error or 'insufficient_context'}. "
                "Retained evidence is not a generated comparison.",
            )
            if packet is not None and not fatal:
                gaps += packet.gaps
            status = "failed" if fatal else "partial"
            completeness = "insufficient"
        if packet is not None and packet.omitted_ids:
            gaps += (
                f"Input capacity excluded {len(packet.omitted_ids)} candidate passages; "
                "the producing model did not receive them.",
            )
        if fatal:
            hits = ()

        def reader(source: SourceSnapshot) -> bytes:
            return source_reader(self.settings.data_dir, manifest)(source)

        for citation in citations:
            original = self.store.get_passage(manifest.corpus_id, citation.passage_id, reader)
            if (
                original.text,
                original.text_hash,
                original.locator,
                original.paper_id,
                original.version_id,
                original.source_id,
            ) != (
                citation.excerpt,
                citation.text_hash,
                citation.locator,
                citation.paper_id,
                citation.version_id,
                citation.source_id,
            ):
                raise SourceError("evidence_integrity")
        code_hash, revision, saved_lock_hash, code_dirty = software_identity()
        try:
            index_hash = _checked_index(self.settings.data_dir, manifest.corpus_id).index_hash
        except (SourceError, StorageError):
            index_hash = None
        packet_body = canonical_json(packet).encode() if packet is not None else None
        packet_hash = hashlib.sha256(packet_body).hexdigest() if packet_body is not None else None
        response_body = generated.response_json.encode() if generated else None
        response_hash = hashlib.sha256(response_body).hexdigest() if response_body else None
        with self.store.transaction() as connection:
            observations = tuple(
                item.model_identity
                for item in self.ledger._reservations(connection, task.task_id)
                if item.model_identity is not None
            )
        observed_identity = (
            generated.identity if generated else observations[-1] if observations else None
        )
        provenance = RunProvenance(
            task_id=task.task_id,
            trace_id=trace_id,
            request_hash=text_sha256(canonical_json(task.request)),
            corpus_id=manifest.corpus_id,
            corpus_hash=text_sha256(canonical_json(manifest)),
            index_hash=index_hash,
            code_hash=code_hash,
            code_revision=revision,
            lock_hash=saved_lock_hash,
            configuration_hash=task.configuration_hash,
            prompt_hash=packet.prompt_hash if packet else None,
            packet_object_hash=packet_hash,
            model_response_hash=generated.response_hash if generated else None,
            model_identity=observed_identity.model_dump(mode="json") if observed_identity else None,
            producer_id=producer,
            supplied_evidence_ids=tuple(p.passage_id for p in supplied),
            status=status,
            usage=self.ledger.usage(task.task_id, task.owner_id),
            events=tuple(events),
            errors=(error,) if error else (),
            code_capture="package_import_source_snapshot",
            code_dirty=code_dirty,
            request_schema_hash=record_schema_hash(ResearchRequest),
            report_schema_hash=record_schema_hash(ResearchReport),
            model_schema_hash=record_schema_hash(ModelComparison),
            checkpoint_schema_hash=record_schema_hash(RunCheckpoint),
            system_hash=text_sha256(SYSTEM_INSTRUCTION),
            tools_version="frozen-search-v1",
            parser_versions=manifest.parser_versions,
            expected_model_tag=self.settings.model_tag,
            expected_model_digest=self.settings.expected_model_digest,
            counter_profile_hash=counter_profile_hash,
            counter_method=packet.count_method if packet else None,
            counter_exact=packet.counting_exact if packet else None,
            response_object_hash=response_hash,
            model_options=json.loads(packet.wire_json)["options"] if packet else None,
            published_at=datetime.now(UTC),
            host_runtime=host_runtime() | self.task_runtime(task),
            execution_context=task.execution_context,
        )
        provenance_body = canonical_json(provenance).encode()
        manifest_hash = hashlib.sha256(provenance_body).hexdigest()
        papers = tuple(
            PaperSelection(
                paper=hit.paper,
                rank=index + 1,
                reason=hit.reason,
                used_passage_ids=tuple(
                    c.passage_id for c in citations if c.paper_id == hit.paper.paper_id
                ),
            )
            for index, hit in enumerate(hits)
        )
        report = ResearchReport(
            task_id=task.task_id,
            corpus_id=manifest.corpus_id,
            trace_id=trace_id,
            status=status,
            completeness=completeness,
            papers=papers,
            comparison_rows=rows,
            findings=findings,
            disagreements=disagreements,
            gaps=gaps,
            citations=citations,
            error_code=error,
            corpus_date=manifest.created_at.date(),
            run_manifest_hash=manifest_hash,
        )
        report_body = canonical_json(report).encode()
        report_hash = hashlib.sha256(report_body).hexdigest()

        def publish() -> None:
            self.before_publish(task)
            self._assert_code()
            if packet_body is not None and packet_hash is not None:
                _write_atomic(self._object(task.task_id, packet_hash), packet_body, immutable=True)
            if response_body is not None and response_hash is not None:
                _write_atomic(
                    self._object(task.task_id, response_hash), response_body, immutable=True
                )
            _write_atomic(
                self._object(task.task_id, manifest_hash), provenance_body, immutable=True
            )
            _write_atomic(self._object(task.task_id, report_hash), report_body, immutable=True)

        self.store.publish_task_result(
            task.task_id,
            task.owner_id,
            status=status,
            report_hash=report_hash,
            manifest_hash=manifest_hash,
            evidence_ids=tuple(c.passage_id for c in citations),
            publish=publish,
            code=error,
            requires_active_deadline=checked is not None,
        )
        return report

    @retained_read
    def read_report(self, task_id: str, owner_id: str) -> ResearchReport:
        task = self.store.get_task(task_id, owner_id)
        if (
            task.report_hash is None
            or task.manifest_hash is None
            or task.status in ACTIVE
            or task.status == "cancelled"
        ):
            raise StorageError("report_unavailable")
        raw = self._read_object(task_id, task.report_hash, 8 * 1024 * 1024)
        manifest_raw = self._read_object(task_id, task.manifest_hash, 4 * 1024 * 1024)
        try:
            report = ResearchReport.model_validate_json(raw)
            provenance = RunProvenance.model_validate_json(manifest_raw)
        except ValueError:
            raise StorageError("artifact_integrity") from None
        if (
            report.task_id != task_id
            or report.status != task.status
            or report.corpus_id != task.request.corpus_id
            or report.run_manifest_hash != task.manifest_hash
            or provenance.task_id != task_id
            or provenance.request_hash != text_sha256(canonical_json(task.request))
            or provenance.configuration_hash != task.configuration_hash
            or provenance.execution_context != task.execution_context
            or provenance.corpus_id != report.corpus_id
            or provenance.status != task.status
            or report.trace_id != provenance.trace_id
        ):
            raise StorageError("artifact_integrity")
        corpus = self.store.get_manifest(report.corpus_id)
        if text_sha256(canonical_json(corpus)) != provenance.corpus_hash:
            raise StorageError("artifact_integrity")
        context = task.execution_context
        if context is not None and (
            context.corpus_hash != provenance.corpus_hash
            or context.code_hash != provenance.code_hash
            or context.lock_hash != provenance.lock_hash
            or context.expected_model_tag != provenance.expected_model_tag
            or context.expected_model_digest != provenance.expected_model_digest
        ):
            raise StorageError("artifact_integrity")
        if provenance.packet_object_hash is not None:
            packet_raw = self._read_object(task_id, provenance.packet_object_hash, 4 * 1024 * 1024)
            try:
                packet = PackedEvidence.model_validate_json(packet_raw)
            except ValueError:
                raise StorageError("artifact_integrity") from None
            if (
                packet.prompt_hash != provenance.prompt_hash
                or packet.request != task.request
                or packet.corpus_hash != provenance.corpus_hash
                or (
                    not provenance.producer_id.startswith("host:")
                    and (
                        packet.producer_id != provenance.producer_id
                        or tuple(p.passage_id for p in packet.passages)
                        != provenance.supplied_evidence_ids
                    )
                )
            ):
                raise StorageError("artifact_integrity")
        elif provenance.prompt_hash is not None:
            raise StorageError("artifact_integrity")
        if provenance.response_object_hash is not None:
            response = self._read_object(task_id, provenance.response_object_hash, 262_144)
            if provenance.response_object_hash != provenance.model_response_hash:
                raise StorageError("artifact_integrity")
            try:
                ModelComparison.model_validate_json(response)
            except ValueError:
                raise StorageError("artifact_integrity") from None

        def reader(source: SourceSnapshot) -> bytes:
            return source_reader(self.settings.data_dir, corpus)(source)

        for citation in report.citations:
            item = self.store.get_passage(report.corpus_id, citation.passage_id, reader)
            if (
                (
                    item.text,
                    item.text_hash,
                    item.locator,
                    item.paper_id,
                    item.version_id,
                    item.source_id,
                )
                != (
                    citation.excerpt,
                    citation.text_hash,
                    citation.locator,
                    citation.paper_id,
                    citation.version_id,
                    citation.source_id,
                )
                or citation.producer_id != provenance.producer_id
                or citation.passage_id not in provenance.supplied_evidence_ids
            ):
                raise StorageError("artifact_integrity")
        return report

    def diagnostic_trace(self, task_id: str, owner_id: str) -> TaskDiagnostic:
        from research_assistant.budgets import _usage

        with self.store.transaction() as connection:
            task = self.store._task(connection, task_id, owner_id)
            reservations = self.ledger._reservations(connection, task_id)
        checkpoint_stage = None
        inspection_error = None
        counter_hash = None
        events: tuple[StageEvent, ...] = ()
        retention = retention_record(self.settings.data_dir, task)
        if task.checkpoint_hash is not None and (
            retention is None or retention.status == "retained"
        ):
            try:
                checkpoint = RunCheckpoint.model_validate_json(
                    self._read_object(task_id, task.checkpoint_hash, 8 * 1024 * 1024)
                )
                if checkpoint.task_id != task_id:
                    raise StorageError("checkpoint_integrity")
                checkpoint_stage = checkpoint.next_stage
                counter_hash = checkpoint.counter_profile_hash
                events = checkpoint.events
            except (StorageError, ValueError) as error:
                inspection_error = (
                    error.code
                    if isinstance(error, StorageError)
                    else "checkpoint_schema_unavailable"
                )
        return TaskDiagnostic(
            task_id=task_id,
            status=task.status,
            context=task.execution_context,
            context_status="captured" if task.execution_context else "legacy_not_recorded",
            created_at=task.created_at,
            deadline_at=task.deadline_at,
            configuration_hash=task.configuration_hash,
            error_code=task.last_error_code,
            checkpoint_hash=task.checkpoint_hash,
            checkpoint_stage=checkpoint_stage,
            checkpoint_inspection_error=inspection_error,
            counter_profile_hash=counter_hash,
            events=events,
            reservations=reservations,
            usage=_usage(reservations),
        )

    @retained_read
    def export_bundle(self, task_id: str, owner_id: str) -> PortableRunBundle:
        task = self.store.get_task(task_id, owner_id)
        report = self.read_report(task_id, owner_id)
        if task.report_hash is None or task.manifest_hash is None:
            raise StorageError("report_unavailable")
        provenance = RunProvenance.model_validate_json(
            self._read_object(task_id, task.manifest_hash, 4 * 1024 * 1024)
        )
        references = {task.report_hash, task.manifest_hash}
        references.update(
            digest
            for digest in (
                task.checkpoint_hash,
                provenance.packet_object_hash,
                provenance.response_object_hash,
            )
            if digest is not None
        )
        corpus = self.store.get_manifest(report.corpus_id)
        reader = source_reader(self.settings.data_dir, corpus)
        passages = tuple(
            self.store.get_passage(report.corpus_id, item.passage_id, reader)
            for item in report.citations
        )
        with self.store.transaction() as connection:
            # A single journal snapshot includes all counters, including unresolved attempts.
            self.store._task(connection, task_id, owner_id)
            reservations = self.ledger._reservations(connection, task_id)
        from research_assistant.budgets import _usage

        bundle = PortableRunBundle(
            task=task,
            corpus=corpus,
            passages=passages,
            reservations=reservations,
            journal_usage=_usage(reservations),
            objects=tuple(
                PortableObject(
                    digest=digest, text=self._read_object(task_id, digest, 8 * 1024 * 1024).decode()
                )
                for digest in sorted(references)
            ),
        )
        verify_bundle(bundle)
        if len(bundle.model_dump_json().encode()) > 16 * 1024 * 1024:
            raise StorageError("artifact_too_large")
        return bundle

    @retained_read
    def read_provenance(self, task_id: str, owner_id: str) -> RunProvenance:
        if self.store.get_task(task_id, owner_id).manifest_hash is None:
            raise StorageError("report_unavailable")
        _, body = self.read_trace_document(task_id, owner_id)
        return RunProvenance.model_validate_json(body)

    @retained_read
    def read_trace_document(self, task_id: str, owner_id: str) -> tuple[str, bytes]:
        task = self.store.get_task(task_id, owner_id)
        if task.manifest_hash is None:
            body = canonical_json(self.diagnostic_trace(task_id, owner_id)).encode()
            return hashlib.sha256(body).hexdigest(), body
        self.read_report(task_id, owner_id)
        return task.manifest_hash, self._read_object(task_id, task.manifest_hash, 4 * 1024 * 1024)
