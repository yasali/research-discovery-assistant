"""Host-owned immutable worker slots and serialized parent checkpoint CAS."""

import hashlib
import threading
from collections.abc import Callable
from pathlib import Path
from typing import TypeVar

from research_assistant.acquisition import _write_atomic, read_regular
from research_assistant.agent_evidence import InvestigationResult
from research_assistant.agent_state import reservation_hash
from research_assistant.budgets import BudgetError, BudgetLedger, Reservation, _usage
from research_assistant.code_identity import lock_hash, package_hash
from research_assistant.comparison_manifest import checked_record
from research_assistant.config import Settings
from research_assistant.contracts import Record, TaskRecord, canonical_json, text_sha256
from research_assistant.coordinate_contracts import (
    TERMINAL_WORKERS,
    WORKFLOW,
    CoordinateCheckpoint,
    CoordinatePlan,
    WorkerAssignment,
    WorkerEvidence,
    WorkerSlot,
    WorkerSnapshot,
    WorkerStatus,
    owns_operation,
)
from research_assistant.single_readiness import single_settings_hash
from research_assistant.storage import StorageError, Store, _root

T = TypeVar("T", bound=Record)
EvidenceValidator = Callable[
    [CoordinatePlan, WorkerAssignment, WorkerSnapshot, WorkerEvidence, tuple[Reservation, ...]],
    None,
]


class CoordinateState:
    def __init__(
        self,
        settings: Settings,
        store: Store,
        task: TaskRecord,
        plan: CoordinatePlan,
        *,
        validate_evidence: EvidenceValidator,
    ) -> None:
        # No file, engine connection, directory or task is created by construction.
        self.settings, self.store, self.task = settings, store, task
        self.plan = checked_record(CoordinatePlan, canonical_json(plan).encode())
        self.validate_evidence = validate_evidence
        self.book = BudgetLedger(store)
        self.base = settings.data_dir.resolve() / "runs" / text_sha256(task.task_id) / "coordinate"
        self.expected = task.checkpoint_hash
        self.writer = threading.RLock()

    def object_path(self, digest: str) -> Path:
        if len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):
            raise StorageError("coordinate_object_identity")
        path = self.base / "objects" / (digest + ".json")
        if path.resolve() != path.absolute():
            raise StorageError("coordinate_object_path")
        return path

    def put(self, value: Record) -> str:
        from research_assistant.retention import assert_artifacts_available

        assert_artifacts_available(self.settings.data_dir, self.task)
        body = canonical_json(value).encode()
        if len(body) > 8 * 1024 * 1024:
            raise StorageError("coordinate_object_capacity")
        digest = hashlib.sha256(body).hexdigest()
        _write_atomic(self.object_path(digest), body, immutable=True)
        return digest

    def read(self, kind: type[T], digest: str) -> T:
        from research_assistant.retention import assert_artifacts_available

        assert_artifacts_available(self.settings.data_dir, self.task)
        try:
            raw = read_regular(self.object_path(digest), 8 * 1024 * 1024)
            if hashlib.sha256(raw).hexdigest() != digest:
                raise ValueError("digest")
            return checked_record(kind, raw)
        except (ValueError, RuntimeError):
            raise StorageError("coordinate_object_integrity") from None

    def _require_root(self, task: TaskRecord, *, active: bool = True) -> None:
        p = self.plan
        context = task.execution_context
        if (
            task.task_id != p.task_id
            or task.owner_id != p.owner_id
            or task.workflow_version != WORKFLOW
            or task.request != p.root_request
            or task.configuration_hash != p.configuration_hash
            or task.created_at != p.created_at
            or task.deadline_at != p.deadline_at
            or task.limits != p.limits
            or text_sha256(_root(task)) != text_sha256(_root(self.task))
            or context is None
            or (context.code_hash, context.lock_hash, context.corpus_hash)
            != (p.code_hash, p.lock_hash, p.corpus_hash)
            or p.settings_hash != single_settings_hash(self.settings)
        ):
            raise StorageError("coordinate_original_root_changed")
        if active:
            if (p.code_hash, p.lock_hash) != (package_hash(), lock_hash()):
                raise StorageError("coordinate_source_changed")
            try:
                self.book._active(task)
            except BudgetError as error:
                raise StorageError(error.code) from None

    def _manifest(self, digest: str, records: tuple[Reservation, ...]) -> CoordinateCheckpoint:
        saved = self.read(CoordinateCheckpoint, digest)
        if (
            saved.task_id != self.plan.task_id
            or saved.owner_id != self.plan.owner_id
            or saved.plan_hash != self.plan.identity_hash
            or saved.root_hash != text_sha256(_root(self.task))
            or [slot.worker_id for slot in saved.slots] != list(self.plan.roles)
        ):
            raise StorageError("coordinate_checkpoint_binding")
        return saved

    def _fresh(self, records: tuple[Reservation, ...]) -> CoordinateCheckpoint:
        return CoordinateCheckpoint(
            task_id=self.task.task_id,
            owner_id=self.task.owner_id,
            root_hash=text_sha256(_root(self.task)),
            plan_hash=self.plan.identity_hash,
            reservations_hash=reservation_hash(records),
            phase="workers",
            slots=tuple(
                WorkerSlot(
                    worker_id=a.worker_id,
                    status="unstarted",
                    snapshot_hash=None,
                    evidence_hash=None,
                )
                for a in self.plan.assignments
            ),
        )

    def read_plan(self) -> CoordinatePlan:
        try:
            path = self.base / "plan.json"
            if path.resolve() != path.absolute():
                raise ValueError("path")
            plan = checked_record(CoordinatePlan, read_regular(path, 65536))
            if plan != self.plan:
                raise ValueError("plan")
            return plan
        except (ValueError, RuntimeError):
            raise StorageError("coordinate_plan_integrity") from None

    def initialize(self) -> CoordinateCheckpoint:
        with self.writer:
            with self.store.transaction(write=True) as connection:
                task = self.store._task(connection, self.task.task_id, self.task.owner_id)
                self._require_root(task)
                if task.checkpoint_hash is not None or self.expected is not None:
                    raise StorageError("coordinate_already_initialized")
                records = self.book._reservations(connection, task.task_id)
                if records:
                    raise StorageError("coordinate_unmatched_dispatch")
                _write_atomic(
                    self.base / "plan.json", canonical_json(self.plan).encode(), immutable=True
                )
                saved = self._fresh(records)
                digest = self.put(saved)
                changed = TaskRecord.model_validate(
                    task.model_dump() | {"checkpoint_hash": digest, "step": task.step + 1}
                )
                self._require_root(task)
                self.store._save_task(connection, changed)
                self.store._event(connection, task.task_id, "coordinate_checkpoint_saved")
            self.expected = digest
            return saved

    def _snapshot(
        self,
        assignment: WorkerAssignment,
        snapshot: WorkerSnapshot,
        records: tuple[Reservation, ...],
    ) -> None:
        if (
            snapshot.task_id != self.plan.task_id
            or snapshot.owner_id != self.plan.owner_id
            or snapshot.worker_id != assignment.worker_id
            or snapshot.assignment_hash != assignment.identity_hash
            or snapshot.root_hash != text_sha256(_root(self.task))
            or snapshot.result.evidence_kind != self.plan.evidence_kind
            or set(snapshot.operation_ids) != {r.operation_id for r in records}
            or snapshot.result.usage != _usage(records)
        ):
            raise StorageError("coordinate_worker_snapshot_binding")
        for packet in snapshot.result.evidence_packets:
            if packet.request != assignment.request or not owns_operation(
                assignment, packet.operation_id
            ):
                raise StorageError("coordinate_worker_history_binding")
        for call in snapshot.result.calls:
            operation = call.get("operation_id")
            if operation is not None and (
                not isinstance(operation, str) or not owns_operation(assignment, operation)
            ):
                raise StorageError("coordinate_worker_history_binding")
        for tool in snapshot.result.tools:
            operation = tool.get("result", {}).get("operation_id")
            if not isinstance(operation, str) or not owns_operation(assignment, operation):
                raise StorageError("coordinate_worker_history_binding")

    def load(self, *, active: bool = True) -> CoordinateCheckpoint:
        with self.writer, self.store.transaction() as connection:
            task = self.store._task(connection, self.task.task_id, self.task.owner_id)
            self._require_root(task, active=active)
            if task.checkpoint_hash is None:
                raise StorageError("coordinate_state_uninitialized")
            self.read_plan()
            records = self.book._reservations(connection, task.task_id)
            saved = self._manifest(task.checkpoint_hash, records)
            if saved.reservations_hash != reservation_hash(records):
                raise StorageError("coordinate_unmatched_dispatch")
            assigned = {a.worker_id: a for a in self.plan.assignments}
            claimed: set[str] = set()
            for slot in saved.slots:
                a = assigned[slot.worker_id]
                owned = tuple(r for r in records if owns_operation(a, r.operation_id))
                if owned and slot.snapshot_hash is None:
                    raise StorageError("coordinate_unmatched_dispatch")
                if slot.snapshot_hash is None:
                    continue
                snapshot = self.read(WorkerSnapshot, slot.snapshot_hash)
                self._snapshot(a, snapshot, owned)
                if active and any(r.state != "settled" for r in owned):
                    raise StorageError("coordinate_uncertain_dispatch")
                claimed.update(snapshot.operation_ids)
                if slot.evidence_hash is not None:
                    evidence = self.read(WorkerEvidence, slot.evidence_hash)
                    self._evidence(a, snapshot, evidence, owned)
            if claimed != {r.operation_id for r in records}:
                raise StorageError("coordinate_unmatched_dispatch")
            self.expected = task.checkpoint_hash
            return saved

    def _evidence(
        self,
        assignment: WorkerAssignment,
        snapshot: WorkerSnapshot,
        evidence: WorkerEvidence,
        records: tuple[Reservation, ...],
    ) -> None:
        if (
            not snapshot.terminal
            or evidence.task_id != self.plan.task_id
            or evidence.worker_id != assignment.worker_id
            or evidence.assignment_hash != assignment.identity_hash
            or evidence.snapshot_hash != snapshot.identity_hash
            or evidence.usage != snapshot.result.usage
            or evidence.evidence_kind != self.plan.evidence_kind
        ):
            raise StorageError("coordinate_worker_evidence_binding")
        try:
            self.validate_evidence(self.plan, assignment, snapshot, evidence, records)
        except (ValueError, RuntimeError, AssertionError):
            raise StorageError("coordinate_worker_evidence_invalid") from None

    def _commit(
        self,
        assignment: WorkerAssignment,
        *,
        snapshot: WorkerSnapshot | None = None,
        evidence: WorkerEvidence | None = None,
    ) -> CoordinateCheckpoint:
        self.plan.require_assignment(assignment)
        with self.writer:
            with self.store.transaction(write=True) as connection:
                task = self.store._task(connection, self.task.task_id, self.task.owner_id)
                self._require_root(task)
                if self.expected is None:
                    raise StorageError("coordinate_state_uninitialized")
                if task.checkpoint_hash != self.expected:
                    raise StorageError("coordinate_checkpoint_conflict")
                records = self.book._reservations(connection, task.task_id)
                saved = self._manifest(self.expected, records)
                slots = {slot.worker_id: slot for slot in saved.slots}
                old = slots[assignment.worker_id]
                if old.status in TERMINAL_WORKERS:
                    if evidence is not None and old.evidence_hash == evidence.identity_hash:
                        return saved
                    raise StorageError("coordinate_worker_already_terminal")
                owned = tuple(r for r in records if owns_operation(assignment, r.operation_id))
                snapshot_hash = old.snapshot_hash
                if snapshot is not None:
                    self._snapshot(assignment, snapshot, owned)
                    snapshot_hash = self.put(snapshot)
                if snapshot_hash is None:
                    raise StorageError("coordinate_worker_snapshot_missing")
                evidence_hash = None
                status: WorkerStatus = "running"
                if evidence is not None:
                    current = self.read(WorkerSnapshot, snapshot_hash)
                    self._snapshot(assignment, current, owned)
                    self._evidence(assignment, current, evidence, owned)
                    evidence_hash = self.put(evidence)
                    status = evidence.status
                slots[assignment.worker_id] = WorkerSlot(
                    worker_id=assignment.worker_id,
                    status=status,
                    snapshot_hash=snapshot_hash,
                    evidence_hash=evidence_hash,
                )
                saved = CoordinateCheckpoint.model_validate(
                    saved.model_dump()
                    | {
                        "reservations_hash": reservation_hash(records),
                        "slots": tuple(slots[a.worker_id] for a in self.plan.assignments),
                    }
                )
                digest = self.put(saved)
                changed = TaskRecord.model_validate(
                    task.model_dump() | {"checkpoint_hash": digest, "step": task.step + 1}
                )
                self._require_root(task)
                self.store._save_task(connection, changed)
                self.store._event(connection, task.task_id, "coordinate_checkpoint_saved")
            self.expected = digest
            return saved

    def save_snapshot(
        self, assignment: WorkerAssignment, result: InvestigationResult, *, terminal: bool
    ) -> WorkerSnapshot:
        self.plan.require_assignment(assignment)
        with self.writer:
            with self.store.transaction() as connection:
                self.store._task(connection, self.task.task_id, self.task.owner_id)
                records = tuple(
                    r
                    for r in self.book._reservations(connection, self.task.task_id)
                    if owns_operation(assignment, r.operation_id)
                )
            snapshot = WorkerSnapshot(
                task_id=self.task.task_id,
                owner_id=self.task.owner_id,
                worker_id=assignment.worker_id,
                assignment_hash=assignment.identity_hash,
                root_hash=text_sha256(_root(self.task)),
                result=result,
                operation_ids=tuple(sorted(r.operation_id for r in records)),
                terminal=terminal,
            )
            self._commit(assignment, snapshot=snapshot)
            return snapshot

    def complete(
        self, assignment: WorkerAssignment, evidence: WorkerEvidence
    ) -> CoordinateCheckpoint:
        return self._commit(assignment, evidence=evidence)

    def completed(self, checkpoint: CoordinateCheckpoint) -> dict[str, WorkerEvidence]:
        return {
            slot.worker_id: self.read(WorkerEvidence, slot.evidence_hash)
            for slot in checkpoint.slots
            if slot.evidence_hash is not None
        }

    def pending(self, checkpoint: CoordinateCheckpoint) -> list[WorkerAssignment]:
        terminal = {s.worker_id for s in checkpoint.slots if s.status in TERMINAL_WORKERS}
        return [a for a in self.plan.assignments if a.worker_id not in terminal]

    def advance(self, phase: str) -> CoordinateCheckpoint:
        if phase not in {"aggregate", "terminal"}:
            raise StorageError("coordinate_parent_phase")
        with self.writer:
            with self.store.transaction(write=True) as connection:
                task = self.store._task(connection, self.task.task_id, self.task.owner_id)
                self._require_root(task)
                if self.expected is None or task.checkpoint_hash != self.expected:
                    raise StorageError("coordinate_checkpoint_conflict")
                records = self.book._reservations(connection, task.task_id)
                saved = self._manifest(self.expected, records)
                if any(slot.status not in TERMINAL_WORKERS for slot in saved.slots):
                    raise StorageError("coordinate_workers_unfinished")
                if saved.phase == "terminal" and phase != "terminal":
                    raise StorageError("coordinate_parent_phase")
                changed_manifest = CoordinateCheckpoint.model_validate(
                    saved.model_dump()
                    | {"phase": phase, "reservations_hash": reservation_hash(records)}
                )
                digest = self.put(changed_manifest)
                changed = TaskRecord.model_validate(
                    task.model_dump() | {"checkpoint_hash": digest, "step": task.step + 1}
                )
                self._require_root(task)
                self.store._save_task(connection, changed)
                self.store._event(connection, task.task_id, "coordinate_checkpoint_saved")
            self.expected = digest
            return changed_manifest

    def worker_snapshot(
        self, checkpoint: CoordinateCheckpoint, assignment: WorkerAssignment
    ) -> WorkerSnapshot | None:
        self.plan.require_assignment(assignment)
        slot = next(s for s in checkpoint.slots if s.worker_id == assignment.worker_id)
        return self.read(WorkerSnapshot, slot.snapshot_hash) if slot.snapshot_hash else None
