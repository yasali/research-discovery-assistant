"""One host-bound frozen research-tool boundary; imports and construction are passive."""

import asyncio
import json
import threading
import time
from pathlib import Path
from typing import Annotated, Literal, Self, cast

from pydantic import Field, StringConstraints, model_validator

from research_assistant.adapters.sources import SourceError
from research_assistant.budgets import BudgetError, BudgetLedger
from research_assistant.contracts import (
    CorpusManifest,
    Identifier,
    PaperRecord,
    Passage,
    Record,
    ResearchFilters,
    SourceSnapshot,
    ToolResult,
    canonical_json,
    text_sha256,
)
from research_assistant.corpus import source_reader
from research_assistant.retrieval import PaperHit, Retriever
from research_assistant.storage import SourceReader, StorageError, Store, _member, _verify_source

MAX_ARGUMENT_BYTES = 65_536
MAX_RESULT_BYTES = 262_144
Query = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


class ToolContext(Record):
    """Authority supplied by trusted runtime code, never public tool arguments."""

    task_id: Identifier
    owner_id: Identifier
    corpus_id: Identifier
    acquisition_mode: Literal["frozen"] = "frozen"


class SearchPapersArgs(Record):
    query: Query
    filters: ResearchFilters = Field(default_factory=ResearchFilters)
    limit: int = Field(default=10, ge=1, le=10)


class PaperArgs(Record):
    paper_id: Identifier


class SearchPassagesArgs(Record):
    paper_ids: list[Identifier] = Field(min_length=1, max_length=5)
    query: Query
    limit: int = Field(default=10, ge=1, le=20)

    @model_validator(mode="after")
    def unique_papers(self) -> Self:
        if len(set(self.paper_ids)) != len(self.paper_ids):
            raise ValueError("duplicate paper")
        return self


class PassageArgs(Record):
    passage_id: Identifier


ARGUMENT_SCHEMAS: dict[str, type[Record]] = {
    "search_papers": SearchPapersArgs,
    "get_paper": PaperArgs,
    "search_passages": SearchPassagesArgs,
    "read_passage": PassageArgs,
    "fetch_permitted_text": PaperArgs,
}


TOOL_DESCRIPTIONS = {
    "search_papers": "Search the frozen corpus for up to ten matching paper metadata records.",
    "get_paper": "Read one registered paper's metadata, version and source access status.",
    "search_passages": "Find up to twenty exact passages from one to five registered papers.",
    "read_passage": "Read one registered passage with its exact text, source, hash and locator.",
    "fetch_permitted_text": (
        "Check registered stored full-text access. Returns source references or unavailable; "
        "does not download or supply a complete paper's text. Use passage tools to read evidence."
    ),
}


class PaperSearchPayload(Record):
    papers: tuple[PaperHit, ...] = Field(min_length=1, max_length=10)


class PaperPayload(Record):
    paper: PaperRecord


class PassageSearchPayload(Record):
    passages: tuple[Passage, ...] = Field(min_length=1, max_length=20)


class PassagePayload(Record):
    passage: Passage


class TextAccessPayload(Record):
    paper_id: Identifier
    sources: tuple[SourceSnapshot, ...] = Field(min_length=1, max_length=100)
    evidence_level: Literal["stored_access_only"] = "stored_access_only"


ToolPayload = (
    PaperSearchPayload | PaperPayload | PassageSearchPayload | PassagePayload | TextAccessPayload
)
ResearchToolResult = ToolResult[ToolPayload]
PAYLOAD_SCHEMAS: dict[str, type[Record]] = {
    "search_papers": PaperSearchPayload,
    "get_paper": PaperPayload,
    "search_passages": PassageSearchPayload,
    "read_passage": PassagePayload,
    "fetch_permitted_text": TextAccessPayload,
}


def normalized_result(result: ResearchToolResult) -> dict[str, object]:
    """One parity/public view; operational IDs/timing remain in the host envelope."""
    return ResearchToolResult.model_validate(result).model_dump(
        mode="json", exclude={"operation_id", "duration_seconds"}
    )


class _ToolFailure(Exception):
    def __init__(self, code: str, status: Literal["unavailable", "fatal_error"] = "fatal_error"):
        self.code = code
        self.status = status


class ResearchTools:
    def __init__(self, data_dir: Path, context: ToolContext, *, ledger: BudgetLedger | None = None):
        self.data_dir = data_dir
        self.context = ToolContext.model_validate(context)
        self.store = Store(data_dir / "state.sqlite3")
        if ledger is not None and ledger.store.path != self.store.path:
            raise ValueError("ledger_context_mismatch")
        self.ledger = ledger or BudgetLedger(self.store)

    def _preflight(self, name: str, arguments: object) -> tuple[Record, CorpusManifest, float]:
        task = self.store.get_task(self.context.task_id, self.context.owner_id)
        if task.request.corpus_id != self.context.corpus_id:
            raise _ToolFailure("tool_context_mismatch")
        self.ledger.remaining_seconds(self.context.task_id, self.context.owner_id)
        schema = ARGUMENT_SCHEMAS.get(name)
        if schema is None:
            raise _ToolFailure("unknown_tool")
        try:
            if type(arguments) is not dict:
                raise ValueError("object required")
            body = json.dumps(arguments, ensure_ascii=False, allow_nan=False).encode("utf-8")
            if len(body) > MAX_ARGUMENT_BYTES:
                raise ValueError("oversize arguments")
            args = schema.model_validate_json(body)
        except (ValueError, TypeError, OverflowError):
            raise _ToolFailure("invalid_arguments") from None
        manifest = self.store.get_manifest(self.context.corpus_id)
        if task.execution_context is not None and task.execution_context.corpus_hash != text_sha256(
            canonical_json(manifest)
        ):
            raise _ToolFailure("tool_context_mismatch")
        known = {paper.paper_id for paper in manifest.papers}
        ids = (
            (args.paper_id,)
            if isinstance(args, PaperArgs)
            else tuple(args.paper_ids)
            if isinstance(args, SearchPassagesArgs)
            else ()
        )
        if not set(ids) <= known:
            raise _ToolFailure("unregistered_paper", "unavailable")
        if isinstance(args, PassageArgs) and not self.store.has_registered_passage(
            manifest.corpus_id, args.passage_id
        ):
            raise _ToolFailure("unregistered_passage", "unavailable")
        return args, manifest, task.limits.tool_timeout_seconds

    def _run(
        self, name: str, args: Record, manifest: CorpusManifest, stopped: threading.Event
    ) -> tuple[ToolPayload | None, tuple[str, ...]]:
        def active() -> None:
            if stopped.is_set():
                raise _ToolFailure("tool_stopped")
            self.ledger.remaining_seconds(self.context.task_id, self.context.owner_id)

        active()
        original = source_reader(self.data_dir, manifest)
        sources = {source.source_id: source for source in manifest.sources}

        def read(source: SourceSnapshot) -> bytes:
            active()
            if sources.get(source.source_id) != source or source.status != "stored":
                raise StorageError("evidence_membership")
            try:
                data = original(source)
            except SourceError as error:
                if error.code in {"cache_unavailable", "cache_integrity"}:
                    raise StorageError(
                        "source_unavailable"
                        if error.code == "cache_unavailable"
                        else "source_integrity"
                    ) from None
                raise
            active()
            _verify_source(source, lambda _: data)
            return data

        payload = self._dispatch(name, args, manifest, read)
        active()
        if payload is None:
            return None, ()
        try:
            payload = cast(ToolPayload, PAYLOAD_SCHEMAS[name].model_validate(payload))
            papers = {paper.paper_id: paper for paper in manifest.papers}
            if isinstance(payload, PaperSearchPayload):
                assert isinstance(args, SearchPapersArgs)
                if len(payload.papers) > args.limit or len(
                    {hit.paper.paper_id for hit in payload.papers}
                ) != len(payload.papers):
                    raise ValueError("paper limits")
                if any(papers.get(hit.paper.paper_id) != hit.paper for hit in payload.papers):
                    raise ValueError("paper membership")
            elif isinstance(payload, PaperPayload):
                assert isinstance(args, PaperArgs)
                if papers.get(args.paper_id) != payload.paper:
                    raise ValueError("paper membership")
            elif isinstance(payload, TextAccessPayload):
                assert isinstance(args, PaperArgs)
                if payload.paper_id != args.paper_id or any(
                    sources.get(source.source_id) != source
                    or source.paper_id != args.paper_id
                    or source.source_type != "full_text"
                    or source.status != "stored"
                    for source in payload.sources
                ):
                    raise ValueError("source membership")
            passages = (
                payload.passages
                if isinstance(payload, PassageSearchPayload)
                else (payload.passage,)
                if isinstance(payload, PassagePayload)
                else ()
            )
            for passage in passages:
                _member(manifest, passage)
                if self.store.get_passage(manifest.corpus_id, passage.passage_id, read) != passage:
                    raise ValueError("passage record differs")
                if isinstance(args, SearchPassagesArgs) and (
                    passage.paper_id not in args.paper_ids or len(passages) > args.limit
                ):
                    raise ValueError("passage selection")
                if isinstance(args, PassageArgs) and passage.passage_id != args.passage_id:
                    raise ValueError("passage identity")
            provenance = tuple(passage.passage_id for passage in passages)
            if len(set(provenance)) != len(provenance):
                raise ValueError("duplicate passage")
        except (ValueError, TypeError, StorageError, AssertionError):
            raise _ToolFailure("invalid_tool_result") from None
        return payload, provenance

    def _dispatch(
        self, name: str, args: Record, manifest: CorpusManifest, reader: SourceReader
    ) -> ToolPayload | None:
        retriever = Retriever(self.data_dir, reader_factory=lambda _: reader)
        if isinstance(args, SearchPapersArgs):
            hits = retriever.search_papers(
                manifest.corpus_id, args.query, filters=args.filters, limit=args.limit
            )
            return PaperSearchPayload(papers=hits) if hits else None
        if isinstance(args, SearchPassagesArgs):
            passages = retriever.search_passages(
                manifest.corpus_id, tuple(args.paper_ids), args.query, limit=args.limit
            )
            return PassageSearchPayload(passages=passages) if passages else None
        if isinstance(args, PassageArgs):
            return PassagePayload(
                passage=self.store.get_passage(manifest.corpus_id, args.passage_id, reader)
            )
        assert isinstance(args, PaperArgs)
        paper = next(paper for paper in manifest.papers if paper.paper_id == args.paper_id)
        sources = tuple(
            source
            for source in manifest.sources
            if source.source_id in paper.source_ids and source.status == "stored"
        )
        if name == "fetch_permitted_text":
            sources = tuple(source for source in sources if source.source_type == "full_text")
            if not sources:
                raise _ToolFailure("frozen_text_unavailable", "unavailable")
        for source in sources:
            reader(source)
        return (
            TextAccessPayload(paper_id=paper.paper_id, sources=sources)
            if name == "fetch_permitted_text"
            else PaperPayload(paper=paper)
        )

    async def execute(
        self, name: str, arguments: object, *, operation_id: str, retry_of: str | None = None
    ) -> ResearchToolResult:
        # Operation identity is host-only. Invalid host identities are programming errors.
        ResearchToolResult(
            operation_id=operation_id, corpus_id=self.context.corpus_id, status="empty"
        )
        started = time.monotonic()
        stopped = threading.Event()
        reserved = False
        outcome: Literal["ok", "fatal_error", "retryable_error"] = "fatal_error"

        def result(
            status: Literal[
                "ok", "empty", "unavailable", "retryable_error", "fatal_error", "budget_exhausted"
            ],
            code: str | None = None,
            payload: ToolPayload | None = None,
            provenance: tuple[str, ...] = (),
        ) -> ResearchToolResult:
            frame = ResearchToolResult(
                operation_id=operation_id,
                corpus_id=self.context.corpus_id,
                status=status,
                code=code,
                payload=payload,
                provenance=provenance,
                duration_seconds=time.monotonic() - started,
            )
            if len(frame.model_dump_json().encode("utf-8")) > MAX_RESULT_BYTES:
                raise _ToolFailure("tool_result_too_large")
            return frame

        try:
            args, manifest, timeout = self._preflight(name, arguments)
            self.ledger.reserve(
                self.context.task_id, self.context.owner_id, operation_id, "tool", retry_of=retry_of
            )
            reserved = True
            remaining = self.ledger.remaining_seconds(self.context.task_id, self.context.owner_id)
            payload, provenance = await asyncio.wait_for(
                asyncio.to_thread(self._run, name, args, manifest, stopped),
                timeout=min(timeout, remaining),
            )
            self.ledger.remaining_seconds(self.context.task_id, self.context.owner_id)
            frame = result(
                "ok" if payload is not None else "empty", payload=payload, provenance=provenance
            )
            outcome = "ok"
            return frame
        except asyncio.CancelledError:
            raise
        except TimeoutError:
            outcome = "retryable_error"
            return result("retryable_error", "tool_timeout")
        except _ToolFailure as error:
            return result(error.status, error.code)
        except BudgetError as error:
            safe = {
                "task_inactive",
                "workflow_incompatible",
                "deadline_exhausted",
                "operation_already_reserved",
                "retry_not_permitted",
                "budget_exhausted",
            }
            return result(
                "budget_exhausted"
                if error.code in {"budget_exhausted", "deadline_exhausted"}
                else "fatal_error",
                error.code if error.code in safe else "tool_admission_failed",
            )
        except (StorageError, SourceError) as error:
            # A reader error may mask a cancellation/deadline. Never return late findings.
            if reserved:
                try:
                    self.ledger.remaining_seconds(self.context.task_id, self.context.owner_id)
                except BudgetError as guard:
                    code = (
                        "deadline_exhausted"
                        if guard.code == "deadline_exhausted"
                        else "task_inactive"
                    )
                    return result("fatal_error", code)
            safe = {
                "task_unavailable",
                "schema_incompatible",
                "journal_integrity",
                "source_integrity",
                "index_integrity",
                "evidence_membership",
                "corpus_origin_invalid",
                "source_unavailable",
                "passage_unavailable",
            }
            code = error.code if error.code in safe else "tool_execution_failed"
            return result(
                "unavailable"
                if code in {"source_unavailable", "passage_unavailable"}
                else "fatal_error",
                code,
            )
        except Exception:
            return result("fatal_error", "tool_execution_failed")
        finally:
            stopped.set()
            if reserved:
                self.ledger.reconcile(
                    self.context.task_id, self.context.owner_id, operation_id, outcome=outcome
                )
