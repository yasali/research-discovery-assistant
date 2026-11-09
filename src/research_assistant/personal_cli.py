"""Explicit structured personal commands; parser/help do not import execution services."""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from collections.abc import Callable
from pathlib import Path


def register(commands: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    personal = commands.add_parser(
        "personal", help="Explicit saved preferences, feedback and retention"
    )
    groups = personal.add_subparsers(dest="personal_group", required=True)
    for group, actions in {
        "preferences": ("list", "get", "save", "edit", "delete", "purge"),
        "feedback": ("list", "get", "submit", "review", "draft"),
        "drafts": ("get", "export"),
        "exports": ("get",),
    }.items():
        parent = groups.add_parser(group)
        subcommands = parent.add_subparsers(dest="personal_action", required=True)
        for action in actions:
            command = subcommands.add_parser(action)
            command.add_argument("--settings", type=Path)
            if group == "preferences" and action in {"get", "edit", "delete"}:
                command.add_argument("--preference", required=True)
            if group == "feedback" and action in {"get", "review", "draft"}:
                command.add_argument("--feedback", required=True)
            if group == "drafts":
                command.add_argument("--draft", required=True)
                command.add_argument("--version", required=True, type=int)
            if group == "exports":
                command.add_argument("--export", required=True)
            if (group == "preferences" and action in {"save", "edit", "delete"}) or (
                group == "feedback" and action in {"submit", "review", "draft"}
            ):
                command.add_argument(
                    "--input",
                    required=True,
                    type=Path,
                    help="Exact JSON action (at most65,536 bytes)",
                )
    for action in ("preview", "run", "context", "retention", "delete-artifacts", "claims"):
        command = groups.add_parser(action)
        command.add_argument("--settings", type=Path)
        if action in {"preview", "run", "delete-artifacts"}:
            command.add_argument("--input", required=True, type=Path)
        if action not in {"preview", "run"}:
            command.add_argument("--task", required=True)


def execute(arguments: argparse.Namespace) -> int:
    from research_assistant.acquisition import read_regular
    from research_assistant.adapters.model import ModelError
    from research_assistant.adapters.sources import SourceError
    from research_assistant.budgets import BudgetError
    from research_assistant.config import ConfigurationError, load_settings
    from research_assistant.contracts import Record, TaskRecord
    from research_assistant.coordinate_api import CoordinateService
    from research_assistant.coordinate_contracts import CoordinateSubmission
    from research_assistant.evidence import EvidenceError
    from research_assistant.execution import ResearchWorkflow
    from research_assistant.feedback import FeedbackService
    from research_assistant.personal_contracts import (
        RETAINED_DATA,
        FeedbackInput,
        FeedbackReviewInput,
        NativePersonalRequest,
        PersonalDraft,
        PersonalSubmission,
        PreferenceDelete,
        PreferenceEdit,
        PreferenceSave,
        RegressionDraftInput,
        ReportDeletionInput,
    )
    from research_assistant.personal_storage import PersonalError
    from research_assistant.preferences import PreferenceStore, read_context
    from research_assistant.retention import ReportRetentionService
    from research_assistant.storage import StorageError

    def parsed[T: Record](kind: type[T]) -> T:
        return kind.model_validate_json(read_regular(arguments.input, 65536))

    try:
        settings = load_settings(arguments.settings)
        owner = "local-user"
        preferences = PreferenceStore(settings.data_dir / "personal/preferences.sqlite3")
        group = arguments.personal_group
        action = getattr(arguments, "personal_action", group)
        result: Record | dict[str, object]
        if group == "preferences":
            if action == "list":
                result = {
                    "preferences": [p.model_dump(mode="json") for p in preferences.list(owner)],
                    "storage_present": preferences.storage_present,
                }
            elif action == "get":
                result = preferences.get(arguments.preference, owner)
            elif action == "save":
                result = preferences.save(parsed(PreferenceSave), owner)
            elif action == "edit":
                result = preferences.edit(arguments.preference, parsed(PreferenceEdit), owner)
            elif action == "delete":
                preferences.delete(arguments.preference, parsed(PreferenceDelete), owner)
                result = {"deleted": arguments.preference, "retained_data": RETAINED_DATA}
            else:
                result = {"deleted": preferences.purge(owner), "retained_data": RETAINED_DATA}
        elif group == "preview":
            result = preferences.preview(parsed(PersonalDraft), owner)
        elif group == "feedback":
            feedback = FeedbackService(settings)
            if action == "list":
                result = {
                    "feedback": [f.model_dump(mode="json") for f in feedback.list(owner)],
                    "storage_present": feedback.records.storage_present,
                }
            elif action == "get":
                result = feedback.inspect(arguments.feedback, owner)
            elif action == "submit":
                result = feedback.submit(parsed(FeedbackInput), owner)
            elif action == "review":
                result = feedback.review(arguments.feedback, parsed(FeedbackReviewInput), owner)
            else:
                result = feedback.draft(arguments.feedback, parsed(RegressionDraftInput), owner)
        elif group == "drafts":
            feedback = FeedbackService(settings)
            result = (
                feedback.export(arguments.draft, arguments.version, owner)
                if action == "export"
                else (feedback.records.get_draft(arguments.draft, arguments.version, owner))
            )
        elif group == "exports":
            result = FeedbackService(settings).records.get_export(arguments.export, owner)
        else:
            runner = ResearchWorkflow(settings)
            retention = ReportRetentionService(settings.data_dir, runner.store)
            if group == "run":
                coordinate = CoordinateService(settings)
                submission = parsed(PersonalSubmission)

                def admit(
                    native: NativePersonalRequest, callback: Callable[[TaskRecord], None]
                ) -> TaskRecord:
                    return (
                        coordinate.create(native, owner, on_admit=callback)
                        if isinstance(native, CoordinateSubmission)
                        else (runner.create_task(native, owner, on_admit=callback))
                    )

                task = preferences.admit(
                    submission, owner, admit, settings.data_dir, on_admit=retention.public_admission
                )
                if submission.draft.mode == "coordinate":
                    result = asyncio.run(coordinate.execute(task.task_id, owner)).report
                else:
                    result = asyncio.run(runner.execute(task.task_id, owner))
            elif group == "context":
                task = runner.store.get_task(arguments.task, owner)
                context = read_context(task, owner, settings.data_dir)
                result = {
                    "context": context.model_dump(mode="json") if context else None,
                    "retained_data": RETAINED_DATA,
                }
            elif group == "retention":
                value = retention.get(arguments.task, owner)
                result = {
                    "retention": value.model_dump(mode="json") if value else None,
                    "protected_by_default": value is None,
                    "retained_data": RETAINED_DATA,
                }
            elif group == "delete-artifacts":
                result = retention.delete(arguments.task, owner, parsed(ReportDeletionInput))
            else:
                result = {
                    "claims": [
                        c.model_dump(mode="json")
                        for c in FeedbackService(settings).claims(arguments.task, owner)
                    ]
                }
        print(
            json.dumps(
                result.model_dump(mode="json") if isinstance(result, Record) else result,
                sort_keys=True,
                ensure_ascii=False,
            )
        )
        return (
            1
            if group == "run"
            and isinstance(result, Record)
            and getattr(result, "status", None) == "failed"
            else 0
        )
    except (
        PersonalError,
        StorageError,
        SourceError,
        ModelError,
        BudgetError,
        EvidenceError,
        ConfigurationError,
        ValueError,
        OSError,
    ) as error:
        print(json.dumps({"error": getattr(error, "code", "invalid_request")}), file=sys.stderr)
        return 1
