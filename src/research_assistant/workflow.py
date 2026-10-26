"""Fixed frozen-source comparison with one host-owned ledger and hash-anchored publication."""

import asyncio
import fcntl
import hashlib
import os
import stat
import subprocess
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, Literal
from uuid import uuid4

from pydantic import Field

from research_assistant.acquisition import _write_atomic, read_regular
from research_assistant.adapters.model import (
    ModelAdapter,
    ModelCallResult,
    ModelCounter,
    ModelError,
)
from research_assistant.adapters.sources import SourceError
from research_assistant.adapters.tokenizer import QwenCounter
from research_assistant.budgets import BudgetError, BudgetLedger, BudgetUsage, Outcome
from research_assistant.config import Settings
from research_assistant.contracts import (
    Citation,
    ComparisonRow,
    CorpusManifest,
    EvidenceItem,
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
    text_sha256,
)
from research_assistant.corpus import source_reader
from research_assistant.evidence import (
    EvidenceError,
    PackedEvidence,
    ValidatedComparison,
    pack_evidence,
    validate_comparison,
)
from research_assistant.retrieval import PaperHit, Retriever, _checked_index
from research_assistant.storage import ACTIVE, StorageError, Store


class StageEvent(Record):
    stage: Identifier
    outcome: Literal["ok", "failed"]
    seconds: float = Field(ge=0)
    code: Identifier | None = None


class RunProvenance(Record):
    schema_version: Literal["fixed-run-v1"] = "fixed-run-v1"
    workflow_version: Literal["fixed-v1"] = "fixed-v1"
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
def _stage(events: list[StageEvent], name: str) -> Iterator[None]:
    start = time.monotonic()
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
            )
        )


def _software() -> tuple[str, str | None, str | None]:
    package = Path(__file__).parent.resolve()
    hashes = []
    for path in sorted(package.rglob("*")):
        if path.suffix not in {".py", ".html", ".css", ".js"} or not path.is_file():
            continue
        if not path.resolve().is_relative_to(package):
            raise StorageError("code_identity_unavailable")
        body = read_regular(path, 2 * 1024 * 1024)
        hashes.append(str(path.relative_to(package)) + hashlib.sha256(body).hexdigest())
    root = package.parent.parent
    revision = None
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
    except (OSError, subprocess.TimeoutExpired):
        pass
    lock = root / "uv.lock"
    lock_hash = (
        hashlib.sha256(read_regular(lock, 4 * 1024 * 1024)).hexdigest() if lock.is_file() else None
    )
    return text_sha256("".join(hashes)), revision, lock_hash


class FixedWorkflow:
    def __init__(
        self,
        settings: Settings,
        *,
        counter: ModelCounter | None = None,
        model: ModelAdapter | None = None,
        profile: Path = Path("configs/model-profile.json"),
    ) -> None:
        self.settings = settings
        self.store = Store(settings.data_dir / "state.sqlite3")
        self.ledger = BudgetLedger(self.store)
        self.retriever = Retriever(settings.data_dir)
        self.counter = counter
        self.model = model
        self.profile = profile

    def create_task(
        self,
        request: ResearchRequest,
        owner_id: str,
        *,
        limits: RootLimits | None = None,
    ) -> TaskRecord:
        request = ResearchRequest.model_validate(request)
        now = datetime.now(UTC)
        ceilings = limits or RootLimits()
        task = TaskRecord(
            task_id=f"task:{uuid4().hex}",
            owner_id=owner_id,
            request=request,
            limits=ceilings,
            created_at=now,
            deadline_at=now + timedelta(seconds=ceilings.deadline_seconds),
            configuration_hash=text_sha256(
                self.settings.model_dump_json() + canonical_json(ceilings)
            ),
        )
        return self.store.create_task(task)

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
        if task.checkpoint_hash is None:
            raise StorageError("checkpoint_unavailable")
        body = self._read_object(task.task_id, task.checkpoint_hash, 8 * 1024 * 1024)
        try:
            checkpoint = RunCheckpoint.model_validate_json(body)
        except ValueError:
            raise StorageError("checkpoint_incompatible") from None
        code_hash, _, lock_hash = _software()
        configuration = text_sha256(self.settings.model_dump_json() + canonical_json(task.limits))
        if (
            checkpoint.task_id != task.task_id
            or checkpoint.request_hash != text_sha256(canonical_json(task.request))
            or checkpoint.configuration_hash != task.configuration_hash
            or checkpoint.configuration_hash != configuration
            or checkpoint.code_hash != code_hash
            or checkpoint.lock_hash != lock_hash
        ):
            raise StorageError("checkpoint_incompatible")
        return checkpoint

    def _resume_context(self, task_id: str, owner_id: str) -> tuple[TaskRecord, RunCheckpoint]:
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

    def inspect(self, task_id: str, owner_id: str) -> dict[str, object]:
        task = self.store.get_task(task_id, owner_id)
        report = self.read_report(task_id, owner_id) if task.report_hash else None
        return {
            "task_id": task.task_id,
            "status": task.status,
            "request": task.request.model_dump(mode="json"),
            "created_at": task.created_at.isoformat(),
            "deadline_at": task.deadline_at.isoformat(),
            "usage": self.ledger.usage(task_id, owner_id).model_dump(mode="json"),
            "limits": task.limits.model_dump(mode="json"),
            "error": task.last_error_code,
            "execution_active": self.execution_active(task_id, owner_id),
            "checkpoint_available": task.checkpoint_hash is not None,
            "report": report.model_dump(mode="json") if report else None,
        }

    def _fail_active(self, task_id: str, owner_id: str, code: str) -> None:
        try:
            if self.store.get_task(task_id, owner_id).status in ACTIVE:
                self.store.transition_task(task_id, owner_id, "failed", code=code)
        except StorageError:
            pass

    async def execute(self, task_id: str, owner_id: str) -> ResearchReport:
        self.store.get_task(task_id, owner_id)
        with _exclusive_task(self.directory(task_id) / "execution.lock"):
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
        operation = f"{task.task_id}:{stage}"
        self.ledger.reserve(task.task_id, task.owner_id, operation, "tool")
        self.store.transition_task(task.task_id, task.owner_id, "waiting_for_tool")
        start = time.monotonic()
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
                )
            )
            current = self.store.get_task(task.task_id, task.owner_id)
            if current.status == "waiting_for_tool":
                self.store.transition_task(task.task_id, task.owner_id, "running")

    async def _execute(self, task: TaskRecord, checkpoint: RunCheckpoint | None) -> ResearchReport:
        task_id, owner_id = task.task_id, task.owner_id
        manifest = self.store.get_manifest(task.request.corpus_id)
        code_hash, _, lock_hash = _software()
        events = list(checkpoint.events) if checkpoint else []
        hits = checkpoint.hits if checkpoint else ()
        retained = checkpoint.retained if checkpoint else ()
        packet = checkpoint.packet if checkpoint else None
        generated = checkpoint.generated if checkpoint else None
        checked = None
        error = checkpoint.error if checkpoint else None
        fatal = checkpoint.fatal if checkpoint else False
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
                    lock_hash=lock_hash,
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
                no_repeat(f"{task_id}:paper-search")
                hits = await self._tool(
                    task,
                    "paper-search",
                    lambda: self.retriever.search_papers(
                        manifest.corpus_id, task.request.question, filters=task.request.filters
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
                usage = self.ledger.usage(task_id, owner_id)
                if usage.model_calls >= task.limits.max_model_calls or (
                    usage.input_tokens >= task.limits.max_input_tokens
                    or usage.output_tokens >= task.limits.max_output_tokens
                ):
                    raise BudgetError("budget_exhausted")
                counter = self.counter or QwenCounter(self.settings.data_dir, self.profile)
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
                        output_limit=min(4000, task.limits.max_output_tokens - usage.output_tokens),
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
                no_repeat(f"{task_id}:synthesis")
                if packet is None:
                    raise StorageError("checkpoint_integrity")
                counter = self.counter or QwenCounter(self.settings.data_dir, self.profile)
                model = self.model or ModelAdapter(self.settings, counter=counter)
                self.store.transition_task(task_id, owner_id, "synthesizing")
                with _stage(events, "generate"):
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
                task, manifest, hits, retained, packet, generated, checked, events, error, fatal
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
                )
            if failure.code in {"source_unavailable", "source_integrity", "evidence_integrity"}:
                return self._publish(
                    task, manifest, (), (), packet, generated, None, events, failure.code, True
                )
            raise
        except SourceError as failure:
            # Changed source bytes invalidate candidate evidence, not just the model's prose.
            return self._publish(
                task, manifest, (), (), packet, generated, None, events, failure.code, True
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
    ) -> ResearchReport:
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
        code_hash, revision, lock_hash = _software()
        try:
            index_hash = _checked_index(self.settings.data_dir, manifest.corpus_id).index_hash
        except (SourceError, StorageError):
            index_hash = None
        packet_body = canonical_json(packet).encode() if packet is not None else None
        packet_hash = hashlib.sha256(packet_body).hexdigest() if packet_body is not None else None
        provenance = RunProvenance(
            task_id=task.task_id,
            trace_id=trace_id,
            request_hash=text_sha256(canonical_json(task.request)),
            corpus_id=manifest.corpus_id,
            corpus_hash=text_sha256(canonical_json(manifest)),
            index_hash=index_hash,
            code_hash=code_hash,
            code_revision=revision,
            lock_hash=lock_hash,
            configuration_hash=task.configuration_hash,
            prompt_hash=packet.prompt_hash if packet else None,
            packet_object_hash=packet_hash,
            model_response_hash=generated.response_hash if generated else None,
            model_identity=generated.identity.model_dump(mode="json") if generated else None,
            producer_id=producer,
            supplied_evidence_ids=tuple(p.passage_id for p in supplied),
            status=status,
            usage=self.ledger.usage(task.task_id, task.owner_id),
            events=tuple(events),
            errors=(error,) if error else (),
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
            if packet_body is not None and packet_hash is not None:
                _write_atomic(self._object(task.task_id, packet_hash), packet_body, immutable=True)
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
            or provenance.corpus_id != report.corpus_id
            or provenance.status != task.status
            or report.trace_id != provenance.trace_id
        ):
            raise StorageError("artifact_integrity")
        corpus = self.store.get_manifest(report.corpus_id)
        if text_sha256(canonical_json(corpus)) != provenance.corpus_hash:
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
