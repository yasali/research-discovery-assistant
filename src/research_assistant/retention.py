"""Explicit report-artifact deletion; original journals and protected assets are retained."""

import fcntl
import os
import re
import stat
import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager, nullcontext
from datetime import UTC, datetime
from functools import wraps
from pathlib import Path
from typing import Protocol
from uuid import uuid4

from research_assistant.acquisition import read_regular
from research_assistant.adapters.sources import SourceError
from research_assistant.config import Settings
from research_assistant.contracts import TaskRecord, canonical_json, text_sha256
from research_assistant.personal_contracts import ReportDeletionInput, ReportRetention, RetentionPin
from research_assistant.personal_storage import PersonalError, safe_path
from research_assistant.storage import ACTIVE, StorageError, Store, _root

_HELD = threading.local()
_CAS = re.compile(r"[0-9a-f]{64}\.json")


def root_hash(task: TaskRecord) -> str:
    return text_sha256(_root(task))


def _directory(data_dir: Path, task: TaskRecord) -> Path:
    return data_dir.absolute() / "runs" / text_sha256(task.task_id)


def _regular(info: os.stat_result) -> None:
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise StorageError("report_retention_unsafe_path")


def retention_record(data_dir: Path, task: TaskRecord) -> ReportRetention | None:
    path = _directory(data_dir, task) / "personal/retention.json"
    try:
        if not safe_path(path):
            return None
        _regular(path.lstat())
        body = read_regular(path, 512 * 1024)
        result = ReportRetention.model_validate_json(body)
        if canonical_json(result).encode() != body or (
            result.task_id,
            result.owner_id,
            result.root_hash,
            result.created_at,
        ) != (task.task_id, task.owner_id, root_hash(task), task.created_at):
            raise ValueError("binding")
        return result
    except (OSError, SourceError, PersonalError, ValueError):
        raise StorageError("report_retention_integrity") from None


def assert_artifacts_available(data_dir: Path, task: TaskRecord) -> None:
    record = retention_record(data_dir, task)
    if record is not None and record.status != "retained":
        raise StorageError("report_artifacts_deleted")


@contextmanager
def _lease(
    data_dir: Path, task: TaskRecord, *, exclusive: bool, wait_seconds: float = 0
) -> Iterator[None]:
    path = _directory(data_dir, task) / "execution.lock"
    key = str(path)
    held: dict[str, tuple[bool, int, int]] = getattr(_HELD, "leases", {})
    if key in held:
        if exclusive and not held[key][0]:
            raise StorageError("task_busy")
        yield
        return
    descriptor = None
    try:
        try:
            safe_path(path)
            descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
            info = os.fstat(descriptor)
            _regular(info)
            deadline = time.monotonic() + wait_seconds
            while True:
                try:
                    fcntl.flock(
                        descriptor, (fcntl.LOCK_EX if exclusive else fcntl.LOCK_SH) | fcntl.LOCK_NB
                    )
                    break
                except BlockingIOError:
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        raise StorageError("task_busy") from None
                    time.sleep(min(0.02, remaining))
        except (OSError, PersonalError):
            raise StorageError("task_lock_unavailable") from None
        held[key] = (exclusive, info.st_dev, info.st_ino)
        _HELD.leases = held
        try:
            yield
        finally:
            del held[key]
    finally:
        if descriptor is not None:
            os.close(descriptor)


@contextmanager
def artifact_snapshot(
    data_dir: Path, task: TaskRecord, *, allow_deleted: bool = False
) -> Iterator[ReportRetention | None]:
    record = retention_record(data_dir, task)
    if record is None:
        # Legacy/internal tasks have no deletion eligibility. No lock file is created by reads.
        yield None
        return
    with _lease(data_dir, task, exclusive=False):
        record = retention_record(data_dir, task)
        if record is None:
            raise StorageError("report_retention_integrity")
        if not allow_deleted and record.status != "retained":
            raise StorageError("report_artifacts_deleted")
        yield record


class ArtifactHost(Protocol):
    settings: Settings
    store: Store


def _guard[H: ArtifactHost, T](
    method: Callable[[H, str, str], T], *, allow_deleted: bool
) -> Callable[[H, str, str], T]:
    @wraps(method)
    def wrapped(self: H, task_id: str, owner_id: str) -> T:
        task = self.store.get_task(task_id, owner_id)  # Ownership precedes every filesystem effect.
        with artifact_snapshot(self.settings.data_dir, task, allow_deleted=allow_deleted):
            return method(self, task_id, owner_id)

    return wrapped


def retained_read[H: ArtifactHost, T](
    method: Callable[[H, str, str], T],
) -> Callable[[H, str, str], T]:
    return _guard(method, allow_deleted=False)


def retained_status[H: ArtifactHost](
    method: Callable[[H, str, str], dict[str, object]],
) -> Callable[[H, str, str], dict[str, object]]:
    guarded = _guard(method, allow_deleted=True)

    @wraps(method)
    def wrapped(self: H, task_id: str, owner_id: str) -> dict[str, object]:
        try:
            return guarded(self, task_id, owner_id)
        except StorageError as error:
            if error.code != "task_busy":
                raise
            task = self.store.get_task(task_id, owner_id)
            notice = retention_record(self.settings.data_dir, task)
            if notice is None:
                raise
            from research_assistant.budgets import BudgetLedger

            result: dict[str, object] = {
                "task_id": task_id,
                "status": task.status,
                "request": task.request.model_dump(mode="json"),
                "created_at": task.created_at.isoformat(),
                "deadline_at": task.deadline_at.isoformat(),
                "limits": task.limits.model_dump(mode="json"),
                "usage": BudgetLedger(self.store).usage(task_id, owner_id).model_dump(mode="json"),
                "error": task.last_error_code,
                "execution_active": True,
                "checkpoint_available": False,
                "report": None,
                "artifact_snapshot_busy": True,
                "trace_id": task.execution_context.trace_id if task.execution_context else None,
                "retention": notice.model_dump(mode="json"),
            }
            if task.workflow_version == "coordinate-v1":
                result.update(
                    worker_count=None,
                    workers=[],
                    provenance=None,
                    claim_workers=[],
                    run_mode="coordinate",
                    request_origin="retained_native_root",
                )
            return result

    return wrapped


@contextmanager
def _run_fd(data_dir: Path, task: TaskRecord) -> Iterator[int]:
    descriptor = None
    try:
        directory = _directory(data_dir, task)
        safe_path(directory, file=False)
        descriptor = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        lease = getattr(_HELD, "leases", {}).get(str(directory / "execution.lock"))
        if lease is not None:
            lock = os.stat("execution.lock", dir_fd=descriptor, follow_symlinks=False)
            if (lock.st_dev, lock.st_ino) != lease[1:]:
                raise StorageError("report_retention_unsafe_path")
        yield descriptor
    finally:
        if descriptor is not None:
            os.close(descriptor)


def _save_notice(
    data_dir: Path,
    task: TaskRecord,
    notice: ReportRetention,
    *,
    immutable: bool = False,
    root_fd: int | None = None,
) -> None:
    body = canonical_json(notice).encode()
    ReportRetention.model_validate_json(body)
    with _run_fd(data_dir, task) if root_fd is None else nullcontext(root_fd) as root:
        parent = os.open("personal", os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=root)
        temporary = ".retention-" + uuid4().hex
        try:
            descriptor = os.open(
                temporary,
                os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                0o600,
                dir_fd=parent,
            )
            with os.fdopen(descriptor, "wb") as stream:
                stream.write(body)
                stream.flush()
                os.fsync(stream.fileno())
            if immutable:
                os.link(
                    temporary,
                    "retention.json",
                    src_dir_fd=parent,
                    dst_dir_fd=parent,
                    follow_symlinks=False,
                )
            else:
                _regular(os.stat("retention.json", dir_fd=parent, follow_symlinks=False))
                os.replace(temporary, "retention.json", src_dir_fd=parent, dst_dir_fd=parent)
            os.fsync(parent)
            os.fsync(root)
        finally:
            try:
                os.unlink(temporary, dir_fd=parent)
            except FileNotFoundError:
                pass
            os.close(parent)


def _preflight(root: int) -> tuple[str, ...]:
    payloads: list[str] = []

    def visit(directory: int, prefix: str, layout: str) -> None:
        for name in os.listdir(directory):
            info = os.stat(name, dir_fd=directory, follow_symlinks=False)
            path = prefix + name
            if layout == "cas":
                if _CAS.fullmatch(name) is None:
                    raise StorageError("report_retention_layout")
                _regular(info)
                payloads.append(path)
                continue
            allowed = {
                "root": {
                    "execution.lock": "keep",
                    "objects": "cas",
                    "personal": "personal",
                    "readiness.json": "payload",
                    "coordinate": "coordinate",
                },
                "personal": {"retention.json": "keep", "context.json": "keep"},
                "coordinate": {"objects": "cas", "plan.json": "payload"},
            }[layout]
            role = allowed.get(name)
            if role is None:
                raise StorageError("report_retention_layout")
            if role in {"keep", "payload"}:
                _regular(info)
                if role == "payload":
                    payloads.append(path)
            else:
                if not stat.S_ISDIR(info.st_mode):
                    raise StorageError("report_retention_unsafe_path")
                child = os.open(
                    name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=directory
                )
                try:
                    visit(child, path + "/", role)
                finally:
                    os.close(child)
            if len(payloads) > 1024:
                raise StorageError("report_retention_capacity")

    visit(root, "", "root")
    if len(payloads) > 1024:
        raise StorageError("report_retention_capacity")
    return tuple(sorted(payloads))


def _unlink_payload(root: int, path: str) -> None:
    parts = path.split("/")
    current = os.dup(root)
    try:
        for component in parts[:-1]:
            try:
                child = os.open(
                    component, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=current
                )
            except FileNotFoundError:
                return
            os.close(current)
            current = child
        try:
            _regular(os.stat(parts[-1], dir_fd=current, follow_symlinks=False))
        except FileNotFoundError:
            return
        os.unlink(parts[-1], dir_fd=current)
        os.fsync(current)
    finally:
        os.close(current)


class ReportRetentionService:
    def __init__(self, data_dir: Path, store: Store | None = None) -> None:
        self.data_dir = data_dir.absolute()
        self.store = store if store is not None else Store(data_dir / "state.sqlite3")
        if self.store.path != self.data_dir / "state.sqlite3":
            raise ValueError("retention_store_mismatch")

    def get(self, task_id: str, owner_id: str) -> ReportRetention | None:
        return retention_record(self.data_dir, self.store.get_task(task_id, owner_id))

    def public_admission(self, task: TaskRecord) -> None:
        """Keep legacy/internal engineering admissions protected; never widen mode admission."""
        if (
            task.workflow_version not in {"fixed-v1", "single-scoped-v1", "coordinate-v1"}
            or task.execution_context is None
            or task.execution_context.evaluation is not None
        ):
            return
        self.issue(task)

    def issue(self, task: TaskRecord) -> None:
        """Trusted public admission callback ONLY, before Store creates the original task row.

        Generic/internal task creation does not call this. Evaluation=None is not eligibility.
        """
        if (
            task.status != "queued"
            or task.step != 0
            or task.execution_context is None
            or task.execution_context.evaluation is not None
            or task.workflow_version not in {"fixed-v1", "single-scoped-v1", "coordinate-v1"}
        ):
            raise StorageError("report_retention_protected")
        directory = _directory(self.data_dir, task)
        try:
            safe_path(directory, file=False)
            directory.mkdir(parents=True, mode=0o700, exist_ok=True)
            safe_path(directory / "personal", file=False)
            (directory / "personal").mkdir(mode=0o700, exist_ok=True)
            lock = os.open(
                directory / "execution.lock",
                os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW | os.O_NONBLOCK,
                0o600,
            )
            try:
                _regular(os.fstat(lock))
                os.fsync(lock)
            finally:
                os.close(lock)
            notice = ReportRetention(
                task_id=task.task_id,
                owner_id=task.owner_id,
                root_hash=root_hash(task),
                created_at=task.created_at,
            )
            _save_notice(self.data_dir, task, notice, immutable=True)
        except (OSError, PersonalError, SourceError, ValueError):
            raise StorageError("report_retention_integrity") from None

    @contextmanager
    def operation(
        self, task_id: str, owner_id: str, *, wait_seconds: float = 0
    ) -> Iterator[TaskRecord]:
        """Feedback/deletion lock order: owned root -> run lock -> journal -> personal DB."""
        task = self.store.get_task(task_id, owner_id)
        with _lease(self.data_dir, task, exclusive=True, wait_seconds=wait_seconds):
            task = self.store.get_task(task_id, owner_id)
            assert_artifacts_available(self.data_dir, task)
            yield task

    def pin(self, task_id: str, owner_id: str, pin: RetentionPin) -> ReportRetention | None:
        pin = RetentionPin.model_validate_json(canonical_json(pin))
        with self.operation(task_id, owner_id) as task:
            with self.store.transaction(write=True) as connection:
                task = self.store._task(connection, task_id, owner_id)
                return self._pin_under_journal(task, pin)

    def _pin_under_journal(self, task: TaskRecord, pin: RetentionPin) -> ReportRetention | None:
        """Host seam for feedback holding this run's EX lease and the original journal write txn."""
        lease = getattr(_HELD, "leases", {}).get(
            str(_directory(self.data_dir, task) / "execution.lock")
        )
        if lease is None or not lease[0]:
            raise StorageError("task_lock_unavailable")
        old = retention_record(self.data_dir, task)
        if old is None:
            return None  # Legacy/internal original is already permanently protected.
        for previous in old.protections:
            if (previous.kind, previous.record_id) == (pin.kind, pin.record_id):
                if previous != pin:
                    raise StorageError("report_retention_pin_conflict")
                return old
        try:
            changed = ReportRetention.model_validate(
                old.model_dump() | {"protections": (*old.protections, pin)}
            )
            _save_notice(self.data_dir, task, changed)
            return changed
        except (OSError, PersonalError, ValueError):
            raise StorageError("report_retention_integrity") from None

    def delete(self, task_id: str, owner_id: str, request: ReportDeletionInput) -> ReportRetention:
        request = ReportDeletionInput.model_validate_json(canonical_json(request))
        task = self.store.get_task(task_id, owner_id)
        old = retention_record(self.data_dir, task)
        if old is None:
            raise StorageError("report_retention_protected")
        with _lease(self.data_dir, task, exclusive=True):
            try:
                with self.store.transaction(write=True) as connection:
                    task = self.store._task(connection, task_id, owner_id)
                    old = retention_record(self.data_dir, task)
                    if old is None or old.root_hash != request.expected_root_hash:
                        raise StorageError("report_retention_root_mismatch")
                    if task.status in ACTIVE or old.protections:
                        raise StorageError("report_retention_protected")
                    if old.status == "deleted":
                        return old
                    with _run_fd(self.data_dir, task) as root:
                        payloads = _preflight(root)
                        if old.status == "retained":
                            old = ReportRetention.model_validate(
                                old.model_dump()
                                | {
                                    "status": "deletion_pending",
                                    "pending_at": datetime.now(UTC),
                                    "payloads": payloads,
                                }
                            )
                            _save_notice(self.data_dir, task, old, root_fd=root)
                        elif not set(payloads).issubset(old.payloads):
                            raise StorageError("report_retention_layout")
                        for path in old.payloads:
                            _unlink_payload(root, path)
                        changed = ReportRetention.model_validate(
                            old.model_dump()
                            | {"status": "deleted", "deleted_at": datetime.now(UTC)}
                        )
                        _save_notice(self.data_dir, task, changed, root_fd=root)
                        return changed
            except (OSError, PersonalError, SourceError, ValueError):
                # A durable pending marker deliberately survives an interrupted transaction.
                raise StorageError("report_retention_failed") from None
