"""Local search/evidence API. Read paths never provision storage or contact sources/models."""

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import urlsplit

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from jinja2 import Environment, PackageLoader, select_autoescape
from pydantic import ValidationError
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import Headers
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from research_assistant.adapters.model import ModelError
from research_assistant.adapters.sources import SourceError
from research_assistant.budgets import BudgetError
from research_assistant.config import Settings
from research_assistant.contracts import ResearchRequest
from research_assistant.coordinate_api import CoordinateService, mount_coordinate_routes
from research_assistant.corpus import source_reader
from research_assistant.evaluation import EvaluationError, read_recorded_reviews
from research_assistant.evidence import EvidenceError
from research_assistant.execution import ResearchWorkflow, public_modes
from research_assistant.export import markdown_report
from research_assistant.personal_api import mount_personal_routes
from research_assistant.retention import ReportRetentionService
from research_assistant.retrieval import Retriever
from research_assistant.storage import ACTIVE, StorageError, Store
from research_assistant.workflow import FixedWorkflow

LOCAL_OWNER = "local-user"


class LocalRequests:
    """Reject DNS rebinding and cross-site browser writes before task admission."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        headers = Headers(scope=scope)
        host = headers.get("host", "")
        allowed = False
        try:
            parsed = urlsplit("http://" + host)
            allowed = (
                len(headers.getlist("host")) == 1
                and parsed.hostname in {"127.0.0.1", "::1", "localhost"}
                and parsed.username is None
                and parsed.password is None
                and not (parsed.path or parsed.query or parsed.fragment)
                and (parsed.port is None or 1 <= parsed.port <= 65535)
            )
        except ValueError:
            pass
        error = None if allowed else "local_request_required"
        status = 403
        if scope["method"] == "POST" and error is None:
            origin = headers.get("origin")
            if (
                len(headers.getlist("origin")) > 1
                or (origin is not None and origin != f"{scope['scheme']}://{host}")
                or headers.get("sec-fetch-site") == "cross-site"
            ):
                error = "same_origin_required"
            elif headers.get("content-type", "").split(";", 1)[0].strip().lower() != (
                "application/json"
            ):
                error, status = "json_required", 415
        if error is not None:
            await JSONResponse({"error": error}, status_code=status)(scope, receive, send)
            return
        await self.app(scope, receive, send)


class BodyLimit:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        body = bytearray()
        while True:
            event = await receive()
            if event["type"] == "http.disconnect":
                return
            body.extend(event.get("body", b""))
            if len(body) > 65_536:
                await JSONResponse({"error": "request_too_large"}, status_code=413)(
                    scope, receive, send
                )
                return
            if not event.get("more_body", False):
                break
        delivered = False

        async def replay() -> Message:
            nonlocal delivered
            if not delivered:
                delivered = True
                return {"type": "http.request", "body": bytes(body), "more_body": False}
            return await receive()

        await self.app(scope, replay, send)


def create_app(
    settings: Settings | None = None,
    *,
    workflow: FixedWorkflow | None = None,
    coordinate: CoordinateService | None = None,
) -> FastAPI:
    settings = settings or Settings()
    workflow = workflow or ResearchWorkflow(settings)
    if workflow.settings != settings:
        raise ValueError("workflow_settings_mismatch")
    runner = workflow
    jobs: dict[str, asyncio.Task[None]] = {}

    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        yield
        pending = list(jobs.items())
        for task_id, job in pending:
            try:
                task = runner.store.get_task(task_id, LOCAL_OWNER)
                if task.status in ACTIVE:
                    runner.store.transition_task(task_id, LOCAL_OWNER, "cancelled")
            except StorageError:
                pass
            job.cancel()
        await asyncio.gather(*(job for _, job in pending), return_exceptions=True)

    application = FastAPI(
        title="Research Discovery Assistant", docs_url=None, redoc_url=None, lifespan=lifespan
    )
    application.state.jobs = jobs
    coordinate = coordinate or CoordinateService(settings)
    if coordinate.settings != settings:
        raise ValueError("coordinate_settings_mismatch")
    mount_coordinate_routes(application, coordinate, jobs, owner=lambda: LOCAL_OWNER)
    mount_personal_routes(
        application, settings, runner, coordinate, jobs, owner=lambda: LOCAL_OWNER
    )
    retention = ReportRetentionService(settings.data_dir, runner.store)
    application.add_middleware(LocalRequests)
    application.add_middleware(BodyLimit)
    templates = Environment(
        loader=PackageLoader("research_assistant", "templates"),
        autoescape=select_autoescape(["html"]),
    )
    application.mount(
        "/static", StaticFiles(directory=Path(__file__).parent / "static"), name="static"
    )
    store = Store(settings.data_dir / "state.sqlite3")
    retriever = Retriever(settings.data_dir)

    async def execute(task_id: str, *, recover: bool = False) -> None:
        try:
            if recover:
                await runner.resume(task_id, LOCAL_OWNER)
            else:
                await runner.execute(task_id, LOCAL_OWNER)
        except asyncio.CancelledError:
            raise
        except Exception:
            # The workflow records failures while it owns the execution lock. An admission
            # race (another process acquired it first) must never fail that process's root.
            pass

    @application.exception_handler(BudgetError)
    async def budget_failure(request: Request, error: BudgetError) -> JSONResponse:
        return JSONResponse({"error": error.code}, status_code=409)

    @application.exception_handler(SourceError)
    async def source_failure(request: Request, error: SourceError) -> JSONResponse:
        return JSONResponse({"error": error.code}, status_code=409)

    @application.exception_handler(ModelError)
    async def model_failure(request: Request, error: ModelError) -> JSONResponse:
        return JSONResponse({"error": error.code}, status_code=409)

    @application.exception_handler(EvaluationError)
    async def review_failure(request: Request, error: EvaluationError) -> JSONResponse:
        return JSONResponse({"error": error.code}, status_code=409)

    @application.exception_handler(StorageError)
    async def storage_failure(request: Request, error: StorageError) -> JSONResponse:
        status = (
            404
            if error.code.endswith("unavailable")
            else (
                409
                if error.code
                in {
                    "task_inactive",
                    "invalid_transition",
                    "task_already_started",
                    "task_busy",
                    "checkpoint_incompatible",
                    "deadline_exhausted",
                    "single_mode_not_ready",
                    "coordinate_mode_not_ready",
                    "report_artifacts_deleted",
                    "report_retention_protected",
                    "report_retention_root_mismatch",
                    "report_retention_pin_conflict",
                    "report_retention_layout",
                }
                else 503
            )
        )
        return JSONResponse({"error": error.code}, status_code=status)

    @application.exception_handler(EvidenceError)
    async def evidence_failure(request: Request, error: EvidenceError) -> JSONResponse:
        return JSONResponse({"error": error.code}, status_code=503)

    @application.post("/api/tasks", status_code=202)
    async def start_task(request: Request) -> JSONResponse:
        try:
            from research_assistant.contracts import read_research_request

            query = read_research_request(await request.body())
        except ValidationError:
            return JSONResponse({"error": "invalid_request"}, status_code=422)
        if jobs:
            return JSONResponse({"error": "workspace_busy"}, status_code=409)
        # No await between admission and schedule: one in-process local run at a time.
        task = runner.create_task(query, LOCAL_OWNER, on_admit=retention.public_admission)
        job = asyncio.create_task(execute(task.task_id), name=task.task_id)
        jobs[task.task_id] = job
        job.add_done_callback(lambda done: jobs.pop(task.task_id, None))
        return JSONResponse({"task_id": task.task_id, "status": task.status}, status_code=202)

    @application.get("/api/tasks/{task_id}")
    def task_status(task_id: str) -> dict[str, object]:
        view = runner.inspect(task_id, LOCAL_OWNER)
        view["execution_active"] = bool(view["execution_active"] or task_id in jobs)
        return view

    @application.post("/api/tasks/{task_id}/resume", status_code=202)
    async def resume_task(task_id: str) -> JSONResponse:
        if jobs:
            return JSONResponse({"error": "workspace_busy"}, status_code=409)
        runner.validate_resume(task_id, LOCAL_OWNER)
        job = asyncio.create_task(execute(task_id, recover=True), name=task_id)
        jobs[task_id] = job
        job.add_done_callback(lambda done: jobs.pop(task_id, None))
        return JSONResponse({"task_id": task_id, "status": "resuming"}, status_code=202)

    @application.post("/api/tasks/{task_id}/cancel")
    async def cancel_task(task_id: str) -> dict[str, str]:
        task = runner.cancel(task_id, LOCAL_OWNER)
        job = jobs.get(task_id)
        if job is not None:
            job.cancel()
        return {"task_id": task_id, "status": task.status}

    @application.get("/api/tasks/{task_id}/export")
    def export_task(task_id: str, format: str = "markdown") -> Response:
        if format == "bundle":
            bundle = runner.export_bundle(task_id, LOCAL_OWNER)
            return Response(
                bundle.model_dump_json(),
                media_type="application/json",
                headers={"Content-Disposition": 'attachment; filename="research-run.json"'},
            )
        if format != "markdown":
            return JSONResponse({"error": "invalid_export_format"}, status_code=422)
        task = runner.store.get_task(task_id, LOCAL_OWNER)
        report = runner.read_report(task_id, LOCAL_OWNER)
        body = markdown_report(
            report,
            task,
            runner.ledger.usage(task_id, LOCAL_OWNER),
            runner.read_provenance(task_id, LOCAL_OWNER),
        )
        return Response(
            body,
            media_type="text/markdown",
            headers={"Content-Disposition": 'attachment; filename="research-report.md"'},
        )

    @application.get("/api/tasks/{task_id}/trace")
    def task_trace(task_id: str) -> Response:
        digest, body = runner.read_trace_document(task_id, LOCAL_OWNER)
        return Response(
            body,
            media_type="application/json",
            headers={
                "ETag": f'"{digest}"',
                "Cache-Control": "no-store",
            },
        )

    @application.get("/api/tasks/{task_id}/reviews")
    def task_reviews(task_id: str) -> JSONResponse:
        return JSONResponse(
            read_recorded_reviews(runner, task_id, LOCAL_OWNER),
            headers={"Cache-Control": "no-store"},
        )

    @application.get("/", response_class=HTMLResponse)
    def home() -> HTMLResponse:
        return HTMLResponse(templates.get_template("index.html").render())

    @application.get("/api/corpora")
    def corpora() -> dict[str, object]:
        if not (settings.data_dir / "state.sqlite3").is_file():
            return {"corpora": []}
        return {
            "corpora": [
                {
                    "corpus_id": item.corpus_id,
                    "topic": item.topic,
                    "date": item.created_at.date().isoformat(),
                    "papers": len(item.papers),
                    "abstracts": sum(paper.abstract_available for paper in item.papers),
                    "full_texts": sum(paper.full_text_status == "stored" for paper in item.papers),
                    "review_status": "unreviewed_development_snapshot",
                }
                for item in store.list_manifests()
            ]
        }

    @application.get("/api/modes")
    def modes() -> dict[str, object]:
        return public_modes(settings)

    @application.post("/api/search")
    async def search(request: Request) -> JSONResponse:
        try:
            query = ResearchRequest.model_validate_json(await request.body())
        except ValidationError:
            return JSONResponse({"error": "invalid_request"}, status_code=422)
        hits = await run_in_threadpool(
            retriever.search_papers, query.corpus_id, query.question, filters=query.filters
        )
        return JSONResponse({"papers": [hit.model_dump(mode="json") for hit in hits]})

    @application.get("/api/papers/{paper_id}")
    def paper(paper_id: str, corpus_id: str) -> JSONResponse:
        manifest = store.get_manifest(corpus_id)
        selected = next((item for item in manifest.papers if item.paper_id == paper_id), None)
        if selected is None:
            return JSONResponse({"error": "unregistered_paper"}, status_code=404)
        return JSONResponse(selected.model_dump(mode="json"))

    @application.get("/api/papers/{paper_id}/passages")
    def paper_evidence(paper_id: str, corpus_id: str) -> dict[str, object]:
        passages = retriever.paper_passages(corpus_id, paper_id)
        return {"passages": [item.model_dump(mode="json") for item in passages]}

    @application.get("/api/passages/{passage_id}")
    def passage(passage_id: str, corpus_id: str) -> JSONResponse:
        manifest = store.get_manifest(corpus_id)
        item = store.get_passage(corpus_id, passage_id, source_reader(settings.data_dir, manifest))
        return JSONResponse(item.model_dump(mode="json"))

    @application.get("/api/sources/{source_id}")
    def source(source_id: str, corpus_id: str) -> JSONResponse:
        manifest = store.get_manifest(corpus_id)
        selected = next((item for item in manifest.sources if item.source_id == source_id), None)
        if selected is None:
            return JSONResponse({"error": "unregistered_source"}, status_code=404)
        if selected.status == "stored":
            source_reader(settings.data_dir, manifest)(selected)
        return JSONResponse(selected.model_dump(mode="json"))

    return application


app = create_app()
