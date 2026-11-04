"""Explicit scoped qualification journal checks, never passive availability or provisioning."""

from datetime import timedelta
from pathlib import Path
from typing import Any

from research_assistant.budgets import BudgetLedger, BudgetUsage, _usage
from research_assistant.contracts import ModelIdentity
from research_assistant.storage import Store


def verify_probe_journal(
    directory: Path,
    task_id: str,
    owner_id: str,
    usage: dict[str, Any],
    identity: dict[str, Any],
    profile_hash: str,
) -> None:
    """Retain late charges; reject their use as successful qualification evidence."""
    path = directory / "state.sqlite3"
    if path.resolve() != path.absolute():
        raise ValueError("qualification_journal_path")
    store = Store(path)
    book = BudgetLedger(store)
    with store.transaction() as connection:
        task = store._task(connection, task_id, owner_id)
        reservations = book._reservations(connection, task_id)
    expected_code = (
        "counter_probe_only" if owner_id == "local-agent-counter" else "capability_probe_only"
    )
    if (
        owner_id not in {"local-agent-counter", "local-capability"}
        or task.status != "partial"
        or task.last_error_code != expected_code
        or task.configuration_hash != profile_hash
        or task.limits.deadline_seconds > 120
        or task.deadline_at != task.created_at + timedelta(seconds=task.limits.deadline_seconds)
        or not reservations
        or _usage(reservations) != BudgetUsage.model_validate(usage)
        or _usage(reservations).unresolved != 0
    ):
        raise ValueError("qualification_journal_root")
    expected_identity = ModelIdentity.model_validate(identity)
    for row in reservations:
        if (
            row.state != "settled"
            or row.outcome is None
            or row.created_at is None
            or row.reconciled_at is None
            or not task.created_at <= row.created_at <= row.reconciled_at < task.deadline_at
        ):
            raise ValueError("qualification_original_deadline")
        if row.kind == "model" and (
            row.outcome != "ok"
            or row.model_identity != expected_identity
            or row.model_observed_at is None
            or not row.created_at <= row.model_observed_at <= row.reconciled_at
        ):
            raise ValueError("qualification_journal_identity")


def verify_counter_deadlines(result: dict[str, Any]) -> None:
    directory = Path(result["record"]).parent
    if result["task_id"] != "counter-task:" + directory.name:
        raise ValueError("qualification_counter_root")
    verify_probe_journal(
        directory,
        result["task_id"],
        "local-agent-counter",
        result["usage"],
        result["probes"][0]["identity"],
        result["counter_profile_hash"],
    )


def verify_native_deadlines(result: dict[str, Any]) -> None:
    parent = Path(result["record"]).parent
    for row in result["probes"]:
        directory = parent / row["probe_id"]
        if (
            Path(row["data_dir"]).absolute() != directory.absolute()
            or row["task_id"] != f"capability-task:{parent.name}:{row['probe_id']}"
        ):
            raise ValueError("qualification_native_root")
        verify_probe_journal(
            directory,
            row["task_id"],
            "local-capability",
            row["usage"],
            row["identity"],
            result["counter_profile_hash"],
        )
