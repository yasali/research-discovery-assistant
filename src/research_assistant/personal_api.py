"""Explicit local personal controls; trusted identity and native execution remain host owned."""

import asyncio
from collections.abc import Callable

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, Response
from pydantic import ValidationError
from starlette.concurrency import run_in_threadpool

from research_assistant.config import Settings
from research_assistant.contracts import Record, TaskRecord
from research_assistant.coordinate_api import CoordinateService
from research_assistant.coordinate_contracts import CoordinateSubmission
from research_assistant.feedback import FeedbackService
from research_assistant.personal_contracts import (
    RETAINED_DATA,
    DraftExportInput,
    FeedbackInput,
    FeedbackReviewInput,
    NativePersonalRequest,
    PersonalDraft,
    PersonalEmptyAction,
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
from research_assistant.workflow import FixedWorkflow


async def parsed[T: Record](request: Request, kind: type[T]) -> T:
    try:
        return kind.model_validate_json(await request.body())
    except ValidationError:
        raise PersonalError("personal_invalid_request") from None


def mount_personal_routes(
    app: FastAPI,
    settings: Settings,
    runner: FixedWorkflow,
    coordinate: CoordinateService,
    jobs: dict[str, asyncio.Task[None]],
    *,
    owner: Callable[[], str],
) -> None:
    preferences = PreferenceStore(settings.data_dir / "personal/preferences.sqlite3")
    feedback = FeedbackService(settings)
    retention = ReportRetentionService(settings.data_dir, runner.store)

    @app.exception_handler(PersonalError)
    async def failure(request: Request, error: PersonalError) -> JSONResponse:
        status = (
            404
            if error.code == "personal_unavailable"
            else (
                422
                if error.code
                in {
                    "personal_invalid_request",
                    "personal_invalid_request_values",
                    "personal_question_required",
                    "personal_identity",
                }
                else (
                    409
                    if error.code
                    in {
                        "personal_stale",
                        "personal_preview_changed",
                        "personal_kind_exists",
                        "personal_kind_change",
                        "personal_ambiguous_preference",
                        "personal_idempotency_conflict",
                        "personal_review_required",
                        "personal_source_binding",
                        "personal_claim_binding",
                        "personal_report_binding",
                    }
                    else 503
                )
            )
        )
        return JSONResponse({"error": error.code}, status_code=status)

    @app.get("/api/personal/preferences")
    def list_preferences() -> dict[str, object]:
        return {
            "preferences": [p.model_dump(mode="json") for p in preferences.list(owner())],
            "storage_present": preferences.storage_present,
        }

    @app.get("/api/personal/preferences/{preference_id}")
    def get_preference(preference_id: str) -> dict[str, object]:
        return preferences.get(preference_id, owner()).model_dump(mode="json")

    @app.post("/api/personal/preferences", status_code=201)
    async def save_preference(request: Request) -> JSONResponse:
        value = preferences.save(await parsed(request, PreferenceSave), owner())
        return JSONResponse(value.model_dump(mode="json"), status_code=201)

    @app.post("/api/personal/preferences/purge")
    async def purge_preferences(request: Request) -> dict[str, object]:
        await parsed(request, PersonalEmptyAction)
        return {"deleted": preferences.purge(owner()), "retained_data": RETAINED_DATA}

    @app.post("/api/personal/preferences/{preference_id}/edit")
    async def edit_preference(preference_id: str, request: Request) -> dict[str, object]:
        return preferences.edit(
            preference_id, await parsed(request, PreferenceEdit), owner()
        ).model_dump(mode="json")

    @app.post("/api/personal/preferences/{preference_id}/delete")
    async def delete_preference(preference_id: str, request: Request) -> dict[str, object]:
        preferences.delete(preference_id, await parsed(request, PreferenceDelete), owner())
        return {"deleted": preference_id, "retained_data": RETAINED_DATA}

    @app.post("/api/personal/preview")
    async def preview(request: Request) -> dict[str, object]:
        return preferences.preview(await parsed(request, PersonalDraft), owner()).model_dump(
            mode="json"
        )

    @app.post("/api/personal/tasks", status_code=202)
    async def create(request: Request) -> JSONResponse:
        submission = await parsed(request, PersonalSubmission)
        if jobs:
            return JSONResponse({"error": "workspace_busy"}, status_code=409)
        who = owner()

        def admit(
            native: NativePersonalRequest, callback: Callable[[TaskRecord], None]
        ) -> TaskRecord:
            if isinstance(native, CoordinateSubmission):
                return coordinate.create(native, who, on_admit=callback)
            return runner.create_task(native, who, on_admit=callback)

        # No await between the native admission and shared workspace job registration.
        task = preferences.admit(
            submission, who, admit, settings.data_dir, on_admit=retention.public_admission
        )

        async def execute() -> None:
            try:
                if submission.draft.mode == "coordinate":
                    await coordinate.execute(task.task_id, who)
                else:
                    await runner.execute(task.task_id, who)
            except asyncio.CancelledError:
                raise
            except Exception:
                # The actual lock holder owns failure publication; no secondary root mutation.
                pass

        job = asyncio.create_task(execute(), name=task.task_id)
        jobs[task.task_id] = job
        job.add_done_callback(lambda done: jobs.pop(task.task_id, None))
        return JSONResponse(
            {"task_id": task.task_id, "status": task.status, "mode": submission.draft.mode},
            status_code=202,
        )

    @app.get("/api/personal/tasks/{task_id}/context")
    def context(task_id: str) -> dict[str, object]:
        task = runner.store.get_task(task_id, owner())
        value = read_context(task, owner(), settings.data_dir)
        return {
            "context": value.model_dump(mode="json") if value is not None else None,
            "retained_data": RETAINED_DATA,
        }

    @app.get("/api/personal/tasks/{task_id}/retention")
    def retained(task_id: str) -> dict[str, object]:
        value = retention.get(task_id, owner())
        return {
            "retention": value.model_dump(mode="json") if value is not None else None,
            "retained_data": RETAINED_DATA,
            "protected_by_default": value is None,
        }

    @app.post("/api/personal/tasks/{task_id}/artifacts/delete")
    async def delete_artifacts(task_id: str, request: Request) -> dict[str, object]:
        query = await parsed(request, ReportDeletionInput)
        return (await run_in_threadpool(retention.delete, task_id, owner(), query)).model_dump(
            mode="json"
        )

    @app.get("/api/personal/tasks/{task_id}/claims")
    async def claims(task_id: str) -> dict[str, object]:
        values = await run_in_threadpool(feedback.claims, task_id, owner())
        return {"claims": [v.model_dump(mode="json") for v in values]}

    @app.get("/api/personal/feedback")
    def list_feedback() -> dict[str, object]:
        return {
            "feedback": [v.model_dump(mode="json") for v in feedback.list(owner())],
            "storage_present": feedback.records.storage_present,
        }

    @app.post("/api/personal/feedback", status_code=201)
    async def submit_feedback(request: Request) -> JSONResponse:
        query = await parsed(request, FeedbackInput)
        value = await run_in_threadpool(feedback.submit, query, owner())
        return JSONResponse(value.model_dump(mode="json"), status_code=201)

    @app.get("/api/personal/feedback/{feedback_id}")
    def get_feedback(feedback_id: str) -> dict[str, object]:
        return feedback.inspect(feedback_id, owner())

    @app.post("/api/personal/feedback/{feedback_id}/reviews", status_code=201)
    async def review_feedback(feedback_id: str, request: Request) -> JSONResponse:
        query = await parsed(request, FeedbackReviewInput)
        value = await run_in_threadpool(feedback.review, feedback_id, query, owner())
        return JSONResponse(value.model_dump(mode="json"), status_code=201)

    @app.post("/api/personal/feedback/{feedback_id}/regression-drafts", status_code=201)
    async def create_draft(feedback_id: str, request: Request) -> JSONResponse:
        query = await parsed(request, RegressionDraftInput)
        value = await run_in_threadpool(feedback.draft, feedback_id, query, owner())
        return JSONResponse(value.model_dump(mode="json"), status_code=201)

    @app.get("/api/personal/regression-drafts/{draft_id}")
    def get_draft(draft_id: str, version: int) -> dict[str, object]:
        return feedback.records.get_draft(draft_id, version, owner()).model_dump(mode="json")

    @app.post("/api/personal/regression-drafts/{draft_id}/versions", status_code=201)
    async def version_draft(draft_id: str, request: Request) -> JSONResponse:
        query = await parsed(request, RegressionDraftInput)
        previous = feedback.records.get_draft(draft_id, query.expected_version, owner())
        value = await run_in_threadpool(feedback.draft, previous.feedback_id, query, owner())
        return JSONResponse(value.model_dump(mode="json"), status_code=201)

    @app.post("/api/personal/regression-drafts/{draft_id}/exports", status_code=201)
    async def export_draft(draft_id: str, request: Request) -> JSONResponse:
        query = await parsed(request, DraftExportInput)
        value = await run_in_threadpool(feedback.export, draft_id, query.version, owner())
        return JSONResponse(value.model_dump(mode="json"), status_code=201)

    @app.get("/api/personal/exports/{export_id}")
    def get_export(export_id: str) -> Response:
        value = feedback.records.get_export(export_id, owner())
        return Response(
            value.model_dump_json(),
            media_type="application/json",
            headers={"Content-Disposition": 'attachment; filename="development-regression.json"'},
        )
