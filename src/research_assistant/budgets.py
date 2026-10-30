"""One durable host-owned allowance. Reserve before dispatch; unknown usage is not zero."""

import time
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Literal, Self

from pydantic import AwareDatetime, Field, model_validator
from sqlalchemy import Connection, text

from research_assistant.contracts import Identifier, ModelIdentity, Record, TaskRecord
from research_assistant.storage import ACTIVE, Store, _decoded, _encoded

CallKind = Literal["tool", "model"]
Outcome = Literal["ok", "retryable_error", "fatal_error"]


class BudgetError(RuntimeError):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


class Reservation(Record):
    task_id: Identifier
    operation_id: Identifier
    kind: CallKind
    input_reserved: int = Field(default=0, ge=0)
    output_reserved: int = Field(default=0, ge=0)
    actual_input: int | None = Field(default=None, ge=0)
    actual_output: int | None = Field(default=None, ge=0)
    state: Literal["reserved", "uncertain", "settled"] = "reserved"
    outcome: Outcome | None = None
    retry_of: Identifier | None = None
    attempt: int = Field(default=0, ge=0, le=1)
    created_at: AwareDatetime | None = None
    reconciled_at: AwareDatetime | None = None
    model_identity: ModelIdentity | None = None
    model_observed_at: AwareDatetime | None = None

    @model_validator(mode="after")
    def consistent_attempt(self) -> Self:
        if self.kind == "tool" and self.model_identity is not None:
            raise ValueError("tool reservation cannot carry model identity")
        if (self.model_identity is None) != (self.model_observed_at is None):
            raise ValueError("model observation identity and time differ")
        if self.kind == "tool" and any(
            (
                self.input_reserved,
                self.output_reserved,
                self.actual_input,
                self.actual_output,
            )
        ):
            raise ValueError("tool reservation cannot hide model tokens")
        if (self.retry_of is None) != (self.attempt == 0):
            raise ValueError("retry identity differs from attempt")
        if self.state == "reserved" and (
            self.outcome is not None
            or self.actual_input is not None
            or self.actual_output is not None
            or self.reconciled_at is not None
        ):
            raise ValueError("unreconciled reservation has no usage result")
        if self.state != "reserved" and self.outcome is None:
            raise ValueError("reconciled outcome required")
        if self.state == "settled" and (self.actual_input is None or self.actual_output is None):
            raise ValueError("unknown usage must remain uncertain")
        if (
            self.created_at is not None
            and self.reconciled_at is not None
            and (self.reconciled_at < self.created_at)
        ):
            raise ValueError("usage observation precedes reservation")
        return self

    @property
    def overrun(self) -> bool:
        return (self.actual_input is not None and self.actual_input > self.input_reserved) or (
            self.actual_output is not None and self.actual_output > self.output_reserved
        )


class BudgetUsage(Record):
    tool_attempts: int = Field(ge=0)
    model_calls: int = Field(ge=0)
    input_tokens: int = Field(ge=0)
    output_tokens: int = Field(ge=0)
    unresolved: int = Field(ge=0)
    accounting: Literal["reported_and_reserved"] = "reported_and_reserved"


def _usage(reservations: tuple[Reservation, ...]) -> BudgetUsage:
    return BudgetUsage(
        tool_attempts=sum(item.kind == "tool" for item in reservations),
        model_calls=sum(item.kind == "model" for item in reservations),
        input_tokens=sum(
            item.input_reserved if item.actual_input is None else item.actual_input
            for item in reservations
        ),
        output_tokens=sum(
            item.output_reserved if item.actual_output is None else item.actual_output
            for item in reservations
        ),
        unresolved=sum(item.state != "settled" for item in reservations),
    )


class BudgetLedger:
    def __init__(
        self,
        store: Store,
        *,
        clock: Callable[[], datetime] | None = None,
        monotonic: Callable[[], float] = time.monotonic,
    ) -> None:
        self.store = store
        self.clock = clock or (lambda: datetime.now(UTC))
        self.monotonic = monotonic
        self.started_wall = self.clock()
        self.started_monotonic = monotonic()

    def _now(self) -> datetime:
        observed = self.clock()
        if observed.utcoffset() is None or self.started_wall.utcoffset() is None:
            raise BudgetError("invalid_clock")
        elapsed = max(0.0, self.monotonic() - self.started_monotonic)
        return max(observed, self.started_wall + timedelta(seconds=elapsed))

    def _active(self, task: TaskRecord) -> None:
        if task.status not in ACTIVE or task.status == "queued":
            raise BudgetError("task_inactive")
        if not task.workflow_supported:
            raise BudgetError("workflow_incompatible")
        if self._now() >= task.deadline_at:
            raise BudgetError("deadline_exhausted")

    def _reservations(self, connection: Connection, task_id: str) -> tuple[Reservation, ...]:
        rows = (
            connection.execute(
                text(
                    "SELECT operation_id,record,record_hash FROM reservations WHERE task_id=:task"
                ),
                {"task": task_id},
            )
            .mappings()
            .all()
        )
        results = []
        for row in rows:
            record = _decoded(Reservation, row["record"], row["record_hash"])
            if record.task_id != task_id or record.operation_id != row["operation_id"]:
                raise BudgetError("reservation_integrity")
            results.append(record)
        return tuple(results)

    def usage(self, task_id: str, owner_id: str) -> BudgetUsage:
        with self.store.transaction() as connection:
            self.store._task(connection, task_id, owner_id)
            return _usage(self._reservations(connection, task_id))

    def remaining_seconds(self, task_id: str, owner_id: str) -> float:
        with self.store.transaction() as connection:
            task = self.store._task(connection, task_id, owner_id)
            self._active(task)
            return max(0.0, (task.deadline_at - self._now()).total_seconds())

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
        try:
            candidate = Reservation(
                task_id=task_id,
                operation_id=operation_id,
                kind=kind,
                input_reserved=input_tokens,
                output_reserved=output_tokens,
                retry_of=retry_of,
                attempt=int(retry_of is not None),
                created_at=self._now(),
            )
        except ValueError:
            raise BudgetError("invalid_reservation") from None
        with self.store.transaction(write=True) as connection:
            task = self.store._task(connection, task_id, owner_id)
            self._active(task)
            previous = self._reservations(connection, task_id)
            if any(item.operation_id == operation_id for item in previous):
                # Reusing a permit must not enable a second uncounted dispatch.
                raise BudgetError("operation_already_reserved")
            if retry_of is not None:
                parent = next((item for item in previous if item.operation_id == retry_of), None)
                if (
                    parent is None
                    or parent.kind != kind
                    or parent.state != "settled"
                    or parent.overrun
                    or parent.outcome != "retryable_error"
                    or parent.attempt >= task.limits.max_retries_per_operation
                    or any(item.retry_of == retry_of for item in previous)
                ):
                    raise BudgetError("retry_not_permitted")
            usage = _usage(previous + (candidate,))
            limits = task.limits
            if (
                usage.tool_attempts > limits.max_tool_attempts
                or usage.model_calls > limits.max_model_calls
                or usage.input_tokens > limits.max_input_tokens
                or usage.output_tokens > limits.max_output_tokens
            ):
                raise BudgetError("budget_exhausted")
            body, checksum = _encoded(candidate)
            connection.execute(
                text(
                    "INSERT INTO reservations(task_id,operation_id,record,record_hash) "
                    "VALUES(:task,:operation,:record,:digest)"
                ),
                {"task": task_id, "operation": operation_id, "record": body, "digest": checksum},
            )
            self.store._event(connection, task_id, f"reserved:{kind}")
            return candidate

    def observe_model_identity(
        self, task_id: str, owner_id: str, operation_id: str, identity: ModelIdentity
    ) -> None:
        identity = ModelIdentity.model_validate(identity)
        with self.store.transaction(write=True) as connection:
            task = self.store._task(connection, task_id, owner_id)
            previous = next(
                (
                    item
                    for item in self._reservations(connection, task_id)
                    if item.operation_id == operation_id
                ),
                None,
            )
            if previous is None or previous.kind != "model":
                raise BudgetError("invalid_model_observation")
            if task.execution_context is not None and (
                task.execution_context.expected_model_tag != identity.model_tag
                or task.execution_context.expected_model_digest != identity.digest
            ):
                raise BudgetError("model_observation_mismatch")
            if previous.model_identity is not None:
                if previous.model_identity != identity:
                    raise BudgetError("model_observation_conflict")
                return
            changed = Reservation.model_validate(
                previous.model_dump()
                | {
                    "model_identity": identity,
                    "model_observed_at": max(self._now(), previous.created_at or self._now()),
                }
            )
            body, digest = _encoded(changed)
            connection.execute(
                text(
                    "UPDATE reservations SET record=:record,record_hash=:digest "
                    "WHERE task_id=:task AND operation_id=:operation"
                ),
                {"record": body, "digest": digest, "task": task_id, "operation": operation_id},
            )
            self.store._event(connection, task_id, "model_identity_observed")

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
        # Deliberately allowed after cancellation/deadline: already consumed usage still counts.
        with self.store.transaction(write=True) as connection:
            task = self.store._task(connection, task_id, owner_id)
            previous = next(
                (
                    item
                    for item in self._reservations(connection, task_id)
                    if item.operation_id == operation_id
                ),
                None,
            )
            if previous is None:
                raise BudgetError("reservation_unavailable")
            if previous.kind == "tool":
                actual_input = 0 if actual_input is None else actual_input
                actual_output = 0 if actual_output is None else actual_output
            values = previous.model_dump() | {
                "actual_input": actual_input,
                "actual_output": actual_output,
                "outcome": outcome,
                "state": "settled"
                if actual_input is not None and actual_output is not None
                else "uncertain",
                "reconciled_at": previous.reconciled_at
                if previous.state == "settled"
                else max(self._now(), previous.created_at or self._now()),
            }
            try:
                changed = Reservation.model_validate(values)
            except ValueError:
                raise BudgetError("invalid_usage") from None
            if previous.state == "settled" and changed != previous:
                raise BudgetError("reconciliation_conflict")
            if previous != changed:
                # Once a counter has been observed, uncertainty cannot erase or reduce it.
                if previous.state == "uncertain" and (
                    (
                        previous.actual_input is not None
                        and changed.actual_input != previous.actual_input
                    )
                    or (
                        previous.actual_output is not None
                        and changed.actual_output != previous.actual_output
                    )
                ):
                    raise BudgetError("reconciliation_conflict")
                body, checksum = _encoded(changed)
                connection.execute(
                    text(
                        "UPDATE reservations SET record=:record,record_hash=:digest "
                        "WHERE task_id=:task AND operation_id=:operation"
                    ),
                    {
                        "record": body,
                        "digest": checksum,
                        "task": task_id,
                        "operation": operation_id,
                    },
                )
                self.store._event(connection, task_id, "usage_reconciled")
                if changed.overrun:
                    updated = TaskRecord.model_validate(
                        task.model_dump()
                        | {
                            "status": "failed" if task.status in ACTIVE else task.status,
                            "last_error_code": "usage_overrun",
                            "step": task.step + 1,
                        }
                    )
                    self.store._save_task(connection, updated)
                    self.store._event(connection, task_id, "usage_overrun")
        if changed.overrun:
            # Raise after commit so the real usage is never rolled back by the error.
            raise BudgetError("usage_overrun")
        return changed
