"""Actual LangChain workers with private state and one original authoritative ledger."""

import asyncio
import threading
from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager, contextmanager
from dataclasses import dataclass, field
from typing import Any
from uuid import uuid4

from langchain_core.messages import AnyMessage

from research_assistant.adapters.model import ModelAdapter, ModelError
from research_assistant.agent_evidence import InvestigationResult
from research_assistant.agent_readiness import CounterQualification
from research_assistant.agent_state import history_for_request
from research_assistant.budgets import (
    BudgetError,
    BudgetLedger,
    BudgetUsage,
    CallKind,
    Outcome,
    Reservation,
    _usage,
)
from research_assistant.comparison_runtime import ComparisonReadiness
from research_assistant.contracts import (
    CorpusManifest,
    ModelIdentity,
    Record,
    ResearchRequest,
    TaskRecord,
    text_sha256,
)
from research_assistant.coordinate_contracts import (
    CoordinatePlan,
    WorkerAssignment,
    WorkerSnapshot,
    owns_operation,
)
from research_assistant.coordinate_state import CoordinateState
from research_assistant.investigate import InvestigationRunner, PlanningCapacity, _Session, _Tools
from research_assistant.research_tools import ResearchToolResult, ToolPayload
from research_assistant.single_activation import SingleActivationProof, require_same_activation
from research_assistant.storage import StorageError


class WorkerLedger(BudgetLedger):
    """Local observation/action caps; every real reservation delegates to the root ledger."""

    def __init__(self, root: BudgetLedger, assignment: WorkerAssignment):
        super().__init__(root.store, clock=root.clock, monotonic=root.monotonic)
        self.root, self.assignment = root, assignment
        self.local_lock = threading.RLock()
        self.source_window = threading.local()

    def records(self, task_id: str, owner_id: str) -> tuple[Reservation, ...]:
        if task_id != self.assignment.root_id:
            raise BudgetError("coordinate_wrong_root")
        with self.root.store.transaction() as connection:
            self.root.store._task(connection, task_id, owner_id)
            return tuple(
                r
                for r in self.root._reservations(connection, task_id)
                if owns_operation(self.assignment, r.operation_id)
            )

    def usage(self, task_id: str, owner_id: str) -> BudgetUsage:
        return _usage(self.records(task_id, owner_id))

    def reserve(
        self,
        task_id: str,
        owner_id: str,
        operation_id: str,
        kind: CallKind,
        *,
        input_tokens: int = 0,
        output_tokens: int = 0,
        retry_of: str | None = None,
    ) -> Reservation:
        if not owns_operation(self.assignment, operation_id) or not operation_id.startswith(
            self.assignment.operation_prefix(kind)
        ):
            raise BudgetError("coordinate_wrong_operation")
        if retry_of is not None:
            raise BudgetError("retry_not_permitted")
        with self.local_lock:
            usage = self.usage(task_id, owner_id)
            with self.root.store.transaction() as connection:
                records = self.root._reservations(connection, task_id)
            if any(r.state == "uncertain" for r in records):
                raise BudgetError("coordinate_uncertain_usage")
            if (kind == "model" and usage.model_calls >= self.assignment.max_model_calls) or (
                kind == "tool" and usage.tool_attempts >= self.assignment.max_tool_attempts
            ):
                raise BudgetError("budget_exhausted")
            return self.root.reserve(
                task_id,
                owner_id,
                operation_id,
                kind,
                input_tokens=input_tokens,
                output_tokens=output_tokens,
            )

    def remaining_seconds(self, task_id: str, owner_id: str) -> float:
        identity = getattr(self.source_window, "identity", None)
        if identity is not None:
            if identity != (task_id, owner_id):
                raise BudgetError("coordinate_wrong_root")
            # A source reader may already hold a SQLite read transaction. Opening another
            # connection here can deadlock a sibling writer waiting to commit that reader.
            # Admission and post-tool root checks remain outside this bounded read window.
            remaining = (self.assignment.deadline_at - self.root._now()).total_seconds()
            if remaining <= 0:
                raise BudgetError("deadline_exhausted")
            return remaining
        return self.root.remaining_seconds(task_id, owner_id)

    @contextmanager
    def source_reads(self, task_id: str, owner_id: str) -> Iterator[None]:
        if task_id != self.assignment.root_id:
            raise BudgetError("coordinate_wrong_root")
        self.root.remaining_seconds(task_id, owner_id)
        previous = getattr(self.source_window, "identity", None)
        self.source_window.identity = (task_id, owner_id)
        try:
            yield
        finally:
            self.source_window.identity = previous

    def reconcile(
        self,
        task_id: str,
        owner_id: str,
        operation_id: str,
        *,
        actual_input: int | None = None,
        actual_output: int | None = None,
        outcome: Outcome = "ok",
    ) -> Reservation:
        if not owns_operation(self.assignment, operation_id):
            raise BudgetError("coordinate_wrong_operation")
        return self.root.reconcile(
            task_id,
            owner_id,
            operation_id,
            actual_input=actual_input,
            actual_output=actual_output,
            outcome=outcome,
        )

    def observe_model_identity(
        self, task_id: str, owner_id: str, operation_id: str, identity: ModelIdentity
    ) -> None:
        if not owns_operation(self.assignment, operation_id):
            raise BudgetError("coordinate_wrong_operation")
        self.root.observe_model_identity(task_id, owner_id, operation_id, identity)


@dataclass
class WorkerHost:
    runner: InvestigationRunner
    task: TaskRecord
    plan: CoordinatePlan
    state: CoordinateState
    activation: SingleActivationProof | None = None
    model_lock: asyncio.Lock = field(default_factory=asyncio.Lock)

    @property
    def book(self) -> BudgetLedger:
        return self.state.book

    def check(self, assignment: WorkerAssignment) -> CounterQualification | ComparisonReadiness:
        self.plan.require_assignment(assignment)
        fixture = self.runner.transport is not None
        if fixture != (self.plan.evidence_kind == "fixture"):
            raise ModelError("coordinate_evidence_kind_mismatch")
        if self.runner.synthesis_style != "synthesis-2048-v1":
            raise ModelError("coordinate_worker_policy_mismatch")
        if not fixture:
            if (
                self.activation is None
                or self.activation.identity_hash != self.plan.native_proof_hash
            ):
                raise ModelError("coordinate_native_activation_required")
            if self.runner.readiness_scope != self.activation.scope:
                raise ModelError("coordinate_native_scope_mismatch")
            require_same_activation(self.runner.settings, self.activation)
        current = self.runner.store.get_task(self.task.task_id, self.task.owner_id)
        if current.status == "cancelled":
            raise asyncio.CancelledError
        self.state._require_root(current)
        with self.runner.store.transaction() as connection:
            records = self.book._reservations(connection, self.task.task_id)
        if any(r.state == "uncertain" for r in records):
            raise BudgetError("coordinate_uncertain_usage")
        counting = self.runner.qualify()
        self.book.remaining_seconds(self.task.task_id, self.task.owner_id)
        return counting

    def validate_snapshot(self, assignment: WorkerAssignment, snapshot: WorkerSnapshot) -> None:
        self.plan.require_assignment(assignment)
        if (
            snapshot.terminal
            or snapshot.result.finish is not None
            or snapshot.result.stop_code is not None
        ):
            raise StorageError("coordinate_terminal_worker_reuse")
        with self.runner.store.transaction() as connection:
            records = tuple(
                r
                for r in self.book._reservations(connection, self.task.task_id)
                if owns_operation(assignment, r.operation_id)
            )
        from research_assistant.coordinate_evidence import CoordinateEvidence

        CoordinateEvidence(
            self.runner.settings, self.runner.store, self.task, self.plan
        ).verify_snapshot(assignment, snapshot, records)


class _WorkerTools(_Tools):
    def __init__(self, host: WorkerHost, assignment: WorkerAssignment, **kwargs: Any):
        super().__init__(host.runner.settings.data_dir, **kwargs)
        self.host, self.assignment = host, assignment

    def _run(
        self, name: str, args: Record, manifest: CorpusManifest, stopped: threading.Event
    ) -> tuple[ToolPayload | None, tuple[str, ...]]:
        # The inherited service checks original root authority before reservation and after
        # this thread returns; in-flight source reads poll the same deadline and stop event.
        if not isinstance(self.ledger, WorkerLedger):
            raise BudgetError("coordinate_worker_ledger_required")
        with self.ledger.source_reads(self.context.task_id, self.context.owner_id):
            return super()._run(name, args, manifest, stopped)

    async def execute(
        self, name: str, arguments: object, *, operation_id: str, retry_of: str | None = None
    ) -> ResearchToolResult:
        self.host.check(self.assignment)
        operation = self.assignment.operation_prefix("tool") + text_sha256(operation_id)[:32]
        return await super().execute(name, arguments, operation_id=operation, retry_of=retry_of)


class _WorkerState:
    def __init__(self, host: WorkerHost, assignment: WorkerAssignment):
        self.host, self.assignment = host, assignment
        self.latest: WorkerSnapshot | None = None

    def save(
        self, task: TaskRecord, result: InvestigationResult, *, terminal: bool = False
    ) -> None:
        if task.task_id != self.host.task.task_id or task.owner_id != self.host.task.owner_id:
            raise StorageError("coordinate_snapshot_root")
        self.latest = self.host.state.save_snapshot(self.assignment, result, terminal=terminal)


class _WorkerModel(ModelAdapter):
    def __init__(self, host: WorkerHost, assignment: WorkerAssignment):
        super().__init__(
            host.runner.settings,
            counter=host.runner.counter,
            transport=host.runner.transport,
            qualification_mode=True,
        )
        self.host, self.assignment = host, assignment

    async def _json(self, *args: Any, **kwargs: Any) -> dict[str, Any]:
        self.host.check(self.assignment)
        return await super()._json(*args, **kwargs)


class CoordinateSession(_Session):
    def __init__(
        self,
        host: WorkerHost,
        assignment: WorkerAssignment,
        *,
        snapshot: WorkerSnapshot | None = None,
    ):
        counting = host.check(assignment)
        self.host, self.assignment = host, assignment
        if snapshot is not None:
            host.validate_snapshot(assignment, snapshot)
        if snapshot is not None and (
            snapshot.assignment_hash != assignment.identity_hash
            or snapshot.worker_id != assignment.worker_id
        ):
            raise StorageError("coordinate_snapshot_assignment")
        super().__init__(
            host.runner,
            host.task,
            counting,
            restored_result=snapshot.result if snapshot is not None else None,
        )
        self.book = WorkerLedger(host.book, assignment)
        self.service = _WorkerTools(host, assignment, context=self.context, ledger=self.book)
        self.worker_state = _WorkerState(host, assignment)
        self.state = self.worker_state
        self.adapter = _WorkerModel(host, assignment)

    @property
    def model_request(self) -> ResearchRequest:
        return self.assignment.request

    def model_operation_id(self) -> str:
        return self.assignment.operation_prefix("model") + uuid4().hex

    @asynccontextmanager
    async def model_turn(self) -> AsyncIterator[None]:
        async with self.host.model_lock:
            self.check()
            yield

    def capacity(self) -> PlanningCapacity:
        global_usage = self.host.book.usage(self.task.task_id, self.task.owner_id)
        own = self.book.usage(self.task.task_id, self.task.owner_id)
        return PlanningCapacity(
            models=min(
                self.task.limits.max_model_calls - global_usage.model_calls,
                self.assignment.max_model_calls - own.model_calls,
            ),
            input_tokens=self.task.limits.max_input_tokens - global_usage.input_tokens,
            output_tokens=self.task.limits.max_output_tokens - global_usage.output_tokens,
        )

    def history_messages(self) -> tuple[list[AnyMessage], list[dict[str, Any]]]:
        return history_for_request(self.observation(), self.assignment.request)

    async def run(self) -> InvestigationResult:
        # Recheck queued workers after they were constructed, before even a snapshot write.
        self.check()
        return await super().run()

    def check(self) -> None:
        if self.cancelled:
            raise asyncio.CancelledError
        if self.closed or self.stop_code:
            raise ModelError(self.stop_code or "agent_closed")
        self.host.check(self.assignment)

    def cancel(self) -> None:
        # The parent alone owns root cancellation; a local worker stop is not a sibling stop.
        self.cancelled = True
