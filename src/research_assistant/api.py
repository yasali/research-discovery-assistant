"""Local search/evidence API. Read paths never provision storage or contact sources/models."""

from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from jinja2 import Environment, PackageLoader, select_autoescape
from pydantic import ValidationError
from starlette.concurrency import run_in_threadpool
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from research_assistant.adapters.sources import SourceError
from research_assistant.config import Settings
from research_assistant.contracts import ResearchRequest
from research_assistant.corpus import source_reader
from research_assistant.retrieval import Retriever
from research_assistant.storage import StorageError, Store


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


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()
    application = FastAPI(title="Research Discovery Assistant", docs_url=None, redoc_url=None)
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

    @application.exception_handler(SourceError)
    async def source_failure(request: Request, error: SourceError) -> JSONResponse:
        return JSONResponse({"error": error.code}, status_code=409)

    @application.exception_handler(StorageError)
    async def storage_failure(request: Request, error: StorageError) -> JSONResponse:
        status = 404 if error.code.endswith("unavailable") else 503
        return JSONResponse({"error": error.code}, status_code=status)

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
