"""Shared tool boundary checks; synthetic sources only, no model/quality judgement."""

import asyncio
import threading
from datetime import UTC, date, datetime, timedelta

import httpx
import pytest
import pytest_asyncio
from pydantic import ValidationError

from research_assistant.acquisition import TopicConfig, collect_metadata
from research_assistant.adapters.fulltext import PermittedText
from research_assistant.adapters.sources import SafeFetcher
from research_assistant.budgets import BudgetLedger
from research_assistant.contracts import ResearchRequest, RootLimits, TaskRecord, text_sha256
from research_assistant.corpus import freeze_collection, source_reader
from research_assistant.fulltext_import import TextImportRequest, import_texts
from research_assistant.research_tools import (
    ARGUMENT_SCHEMAS,
    ResearchTools,
    ToolContext,
    normalized_result,
)
from research_assistant.retrieval import Retriever, build_index
from research_assistant.storage import Store


@pytest_asyncio.fixture
async def tool_service(tmp_path, monkeypatch):
    async def resolver(host):
        return ("93.184.216.34",)

    payload = {
        "meta": {"next_cursor": None},
        "results": [
            {
                "id": f"https://openalex.org/W{index}",
                "title": "Synthetic evaluation",
                "doi": f"https://doi.org/10.1234/fixture{index}",
                "type": "article",
                "publication_date": "2025-01-01",
                "abstract_inverted_index": {"Synthetic": [0], "evaluation": [1]},
            }
            for index in (1, 2)
        ],
    }
    state = await collect_metadata(
        TopicConfig(topic="Synthetic", search="evaluation", cutoff_date=date(2026, 10, 26)),
        tmp_path / "raw",
        limit=2,
        fetcher=SafeFetcher(
            transport=httpx.MockTransport(lambda req: httpx.Response(200, json=payload)),
            resolver=resolver,
        ),
    )
    permission = PermittedText(
        paper_id=state.records[0].paper.paper_id,
        version_id=state.records[0].paper.version_id,
        pmc_id="PMC123",
        licence="CC-BY-4.0",
        licence_url="https://creativecommons.org/licenses/by/4.0/",
        permission_evidence="Synthetic fixture licence only",
        expected_doi=state.records[0].paper.doi,
    )
    raw = (
        b"<collection><document><id>123</id>"
        b'<infon key="article-id_doi">10.1234/fixture1</infon><passage>'
        b'<infon key="section_type">METHODS</infon><offset>0</offset>'
        b"<text>Synthetic evaluation uses three folds.</text>"
        b"</passage></document></collection>"
    )
    receipt = await import_texts(
        tmp_path,
        TextImportRequest(collection_id=state.collection_id, permissions=(permission,)),
        live=True,
        fetcher=SafeFetcher(
            transport=httpx.MockTransport(
                lambda req: httpx.Response(
                    200, content=raw, headers={"content-type": "application/xml"}
                )
            ),
            resolver=resolver,
        ),
    )
    assert receipt.status == "complete", receipt
    corpus = freeze_collection(tmp_path, receipt.collection_id)
    build_index(tmp_path, corpus.corpus_id)
    now = datetime.now(UTC)
    task = TaskRecord(
        task_id="task:tools",
        owner_id="owner:tools",
        request=ResearchRequest(question="Synthetic evaluation", corpus_id=corpus.corpus_id),
        created_at=now,
        deadline_at=now + timedelta(seconds=120),
        configuration_hash=text_sha256("fixture-tool-config"),
    )
    store = Store(tmp_path / "state.sqlite3")
    store.create_task(task)
    store.claim_task(task.task_id, task.owner_id)

    async def no_network(*args, **kwargs):
        pytest.fail("frozen tools must never acquire sources")

    monkeypatch.setattr(SafeFetcher, "get", no_network)
    monkeypatch.setattr(SafeFetcher, "fetch_permitted_text", no_network)
    return ResearchTools(
        tmp_path,
        ToolContext(task_id=task.task_id, owner_id=task.owner_id, corpus_id=corpus.corpus_id),
    )


def usage(service):
    return service.ledger.usage(service.context.task_id, service.context.owner_id)


async def call(service, name, args, operation="tool:1"):
    return await service.execute(name, args, operation_id=operation)


def test_constructor_and_schema_are_passive_and_have_no_public_authority(tmp_path):
    service = ResearchTools(
        tmp_path / "absent",
        ToolContext(task_id="task:1", owner_id="owner:1", corpus_id="corpus:1"),
    )
    assert service.context.acquisition_mode == "frozen"
    assert not (tmp_path / "absent").exists()
    assert set(ARGUMENT_SCHEMAS) == {
        "search_papers",
        "get_paper",
        "search_passages",
        "read_passage",
        "fetch_permitted_text",
    }
    for schema in ARGUMENT_SCHEMAS.values():
        public = schema.model_json_schema()
        assert public["additionalProperties"] is False
        assert not {"task_id", "owner_id", "corpus_id", "mode", "operation_id", "url"} & set(
            public["properties"]
        )
    with pytest.raises(ValidationError):
        service.context.owner_id = "owner:other"
    with pytest.raises(ValidationError):
        ToolContext(
            task_id="task:1", owner_id="owner:1", corpus_id="corpus:1", acquisition_mode="live"
        )
    with pytest.raises(ValueError, match="ledger_context_mismatch"):
        ResearchTools(tmp_path, service.context, ledger=BudgetLedger(Store(tmp_path / "other.db")))


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "name,args,code",
    [
        ("shell", {}, "unknown_tool"),
        ("get_paper", {"paper_id": "https://example.org/private"}, "invalid_arguments"),
        ("get_paper", {"paper_id": "openalex:W1", "owner_id": "owner:other"}, "invalid_arguments"),
        (
            "get_paper",
            {"paper_id": "openalex:W1", "corpus_id": "corpus:other"},
            "invalid_arguments",
        ),
        (
            "get_paper",
            {"paper_id": "openalex:W1", "operation_id": "permit:other"},
            "invalid_arguments",
        ),
        ("search_papers", {"query": " "}, "invalid_arguments"),
        ("search_papers", {"query": "x" * 2001}, "invalid_arguments"),
        ("search_papers", {"query": "evaluation", "limit": True}, "invalid_arguments"),
        ("search_papers", {"query": "evaluation", "limit": "2"}, "invalid_arguments"),
        ("search_papers", {"query": "evaluation", "limit": 11}, "invalid_arguments"),
        ("search_papers", {"query": "evaluation", "limit": float("nan")}, "invalid_arguments"),
        (
            "search_papers",
            {"query": "evaluation", "filters": {"full_text_only": 1}},
            "invalid_arguments",
        ),
        ("search_papers", {"query": "evaluation", "extra": "x" * 66000}, "invalid_arguments"),
        ("search_papers", ["evaluation"], "invalid_arguments"),
        (
            "search_papers",
            {"query": "evaluation", "filters": {"year_from": 2026, "year_to": 2020}},
            "invalid_arguments",
        ),
        ("search_passages", {"paper_ids": [], "query": "folds"}, "invalid_arguments"),
        (
            "search_passages",
            {"paper_ids": ["openalex:W1"] * 2, "query": "folds"},
            "invalid_arguments",
        ),
        (
            "search_passages",
            {"paper_ids": [f"paper:{i}" for i in range(6)], "query": "folds"},
            "invalid_arguments",
        ),
        (
            "search_passages",
            {"paper_ids": ["openalex:W1"], "query": "folds", "limit": 21},
            "invalid_arguments",
        ),
        ("get_paper", {"paper_id": "paper:other-corpus"}, "unregistered_paper"),
        ("read_passage", {"passage_id": "passage:other-corpus"}, "unregistered_passage"),
        (
            "search_passages",
            {"paper_ids": ["paper:other-corpus"], "query": "folds"},
            "unregistered_paper",
        ),
        ("fetch_permitted_text", {"paper_id": "paper:other-corpus"}, "unregistered_paper"),
    ],
)
async def test_rejection_has_no_source_io_or_charge(tool_service, monkeypatch, name, args, code):
    def denied(*args):
        pytest.fail("rejected call reached source reader")

    monkeypatch.setattr("research_assistant.research_tools.source_reader", denied)
    result = await call(tool_service, name, args)
    assert result.code == code and result.payload is None and not result.provenance
    assert usage(tool_service).tool_attempts == 0


@pytest.mark.asyncio
async def test_all_five_tools_use_verified_frozen_sources_and_one_charge(tool_service):
    service = tool_service
    papers = await call(
        service, "search_papers", {"query": "evaluation", "filters": {"article_types": ["article"]}}
    )
    assert papers.status == "ok" and len(papers.payload.papers) == 2
    assert not papers.provenance
    paper = await call(service, "get_paper", {"paper_id": "openalex:W1"}, "tool:2")
    assert paper.payload.paper == next(
        hit.paper for hit in papers.payload.papers if hit.paper.paper_id == "openalex:W1"
    )
    passages = await call(
        service, "search_passages", {"paper_ids": ["openalex:W1"], "query": "folds"}, "tool:3"
    )
    passage = passages.payload.passages[0]
    assert passage.text == "Synthetic evaluation uses three folds."
    assert passage.source_type == "full_text" and passage.locator.section == "METHODS"
    assert passages.provenance == (passage.passage_id,)
    read = await call(service, "read_passage", {"passage_id": passage.passage_id}, "tool:4")
    assert read.payload.passage == passage and read.provenance == passages.provenance
    access = await call(service, "fetch_permitted_text", {"paper_id": "openalex:W1"}, "tool:5")
    assert access.status == "ok" and access.payload.evidence_level == "stored_access_only"
    assert all(
        source.source_type == "full_text" and source.status == "stored"
        for source in access.payload.sources
    )
    assert not access.provenance
    missing = await call(service, "fetch_permitted_text", {"paper_id": "openalex:W2"}, "tool:6")
    assert missing.status == "unavailable" and missing.code == "frozen_text_unavailable"
    empty = await call(service, "search_papers", {"query": "quasar"}, "tool:7")
    assert empty.status == "empty" and empty.payload is None
    assert usage(service).tool_attempts == 7 and usage(service).unresolved == 0
    assert "operation_id" not in normalized_result(read)
    assert "duration_seconds" not in normalized_result(read)
    assert normalized_result(read)["payload"]["passage"]["text_hash"] == passage.text_hash


@pytest.mark.asyncio
async def test_ownership_context_deadline_and_duplicate_permit_stop_execution(tool_service):
    service = tool_service
    for context, code in [
        (service.context.model_copy(update={"owner_id": "owner:other"}), "task_unavailable"),
        (service.context.model_copy(update={"corpus_id": "corpus:other"}), "tool_context_mismatch"),
    ]:
        denied = ResearchTools(service.data_dir, context)
        result = await call(denied, "get_paper", {"paper_id": "openalex:W1"})
        assert result.code == code
    first = await call(service, "get_paper", {"paper_id": "openalex:W1"})
    again = await call(service, "get_paper", {"paper_id": "openalex:W1"})
    assert first.status == "ok" and again.code == "operation_already_reserved"
    assert usage(service).tool_attempts == 1
    task = service.store.get_task(service.context.task_id, service.context.owner_id)
    service.ledger.clock = lambda: task.deadline_at + timedelta(seconds=1)
    result = await call(service, "get_paper", {"paper_id": "openalex:W1"}, "tool:expired")
    assert result.code == "deadline_exhausted" and usage(service).tool_attempts == 1


@pytest.mark.asyncio
async def test_source_tampering_and_safe_errors_settle_single_attempt(tool_service, monkeypatch):
    service = tool_service

    def changed_reader(data_dir, manifest):
        return lambda source: b"changed"

    monkeypatch.setattr("research_assistant.research_tools.source_reader", changed_reader)
    result = await call(service, "get_paper", {"paper_id": "openalex:W1"})
    assert result.status == "fatal_error" and result.code == "source_integrity"
    assert usage(service).tool_attempts == 1 and usage(service).unresolved == 0

    def secret_reader(data_dir, manifest):
        raise RuntimeError("secret-canary: credentials")

    monkeypatch.setattr("research_assistant.research_tools.source_reader", secret_reader)
    result = await call(service, "get_paper", {"paper_id": "openalex:W1"}, "tool:2")
    assert result.code == "tool_execution_failed" and "secret" not in result.model_dump_json()
    assert usage(service).tool_attempts == 2 and usage(service).unresolved == 0


@pytest.mark.asyncio
async def test_last_tool_race_has_one_execution(tool_service, monkeypatch):
    service = tool_service
    # Use a separate original root, rather than modifying a persisted task's ceilings.
    previous = service.store.get_task(service.context.task_id, service.context.owner_id)
    task = TaskRecord.model_validate(
        previous.model_dump()
        | {
            "task_id": "task:last",
            "status": "queued",
            "step": 0,
            "limits": RootLimits(max_tool_attempts=1),
        }
    )
    service.store.create_task(task)
    service.store.claim_task(task.task_id, task.owner_id)
    service = ResearchTools(
        service.data_dir, service.context.model_copy(update={"task_id": task.task_id})
    )
    results = await asyncio.gather(
        *[call(service, "get_paper", {"paper_id": "openalex:W1"}, f"tool:{i}") for i in range(4)]
    )
    assert [r.status for r in results].count("ok") == 1
    assert [r.code for r in results].count("budget_exhausted") == 3
    assert usage(service).tool_attempts == 1


@pytest.mark.asyncio
@pytest.mark.parametrize("reason", ["cancel", "timeout", "task_cancel", "late_deadline"])
async def test_inflight_stop_withholds_findings_and_stops_next_read(
    tool_service, monkeypatch, reason
):
    service = tool_service
    entered, release, finished = threading.Event(), threading.Event(), threading.Event()
    reads = []

    def slow_reader(data_dir, manifest):
        original = source_reader(data_dir, manifest)

        def read(source):
            reads.append(source.source_id)
            entered.set()
            release.wait(3)
            try:
                return original(source)
            finally:
                finished.set()

        return read

    monkeypatch.setattr("research_assistant.research_tools.source_reader", slow_reader)
    if reason == "timeout":
        previous = service.store.get_task(service.context.task_id, service.context.owner_id)
        task = TaskRecord.model_validate(
            previous.model_dump()
            | {
                "task_id": "task:timeout",
                "status": "queued",
                "step": 0,
                "limits": RootLimits(tool_timeout_seconds=0.05),
            }
        )
        service.store.create_task(task)
        service.store.claim_task(task.task_id, task.owner_id)
        service = ResearchTools(
            service.data_dir, service.context.model_copy(update={"task_id": task.task_id})
        )
    running = asyncio.create_task(call(service, "get_paper", {"paper_id": "openalex:W1"}))
    assert await asyncio.to_thread(entered.wait, 2)
    try:
        if reason == "cancel":
            running.cancel()
            with pytest.raises(asyncio.CancelledError):
                await running
        elif reason == "task_cancel":
            service.store.transition_task(
                service.context.task_id, service.context.owner_id, "cancelled"
            )
            release.set()
            result = await running
            assert result.code == "task_inactive" and result.payload is None
        elif reason == "late_deadline":
            task = service.store.get_task(service.context.task_id, service.context.owner_id)
            service.ledger.clock = lambda: task.deadline_at + timedelta(seconds=1)
            release.set()
            result = await running
            assert result.code == "deadline_exhausted" and result.payload is None
        else:
            result = await running
            assert result.code == "tool_timeout" and result.payload is None
        assert usage(service).tool_attempts == 1 and usage(service).unresolved == 0
    finally:
        release.set()
        assert await asyncio.to_thread(finished.wait, 2)
    await asyncio.sleep(0.03)
    assert len(reads) == 1


@pytest.mark.asyncio
async def test_malformed_or_oversize_result_is_withheld(tool_service, monkeypatch):
    from research_assistant.research_tools import PaperSearchPayload
    from research_assistant.retrieval import PaperHit

    service = tool_service
    paper = service.store.get_manifest(service.context.corpus_id).papers[0]
    for index, payload in enumerate(
        [
            PaperSearchPayload.model_construct(papers=("not-a-paper",)),
            PaperSearchPayload(papers=(PaperHit(paper=paper, score=1.0, reason="x" * 270000),)),
        ]
    ):
        monkeypatch.setattr(service, "_dispatch", lambda *args, payload=payload: payload)
        result = await call(service, "search_papers", {"query": "evaluation"}, f"tool:{index}")
        assert result.status == "fatal_error" and result.payload is None
        assert result.code in {"invalid_tool_result", "tool_result_too_large"}
    assert usage(service).tool_attempts == 2 and usage(service).unresolved == 0


@pytest.mark.asyncio
async def test_real_other_corpus_ids_are_denied_before_source_io(
    tool_service, sample_corpus, monkeypatch
):
    service = tool_service
    manifest, passages, raw = sample_corpus
    service.store.publish_corpus(manifest, passages, lambda source: raw[source.source_id])

    def denied(*args):
        pytest.fail("wrong corpus call reached sources")

    monkeypatch.setattr("research_assistant.research_tools.source_reader", denied)
    for name, args in [
        ("get_paper", {"paper_id": manifest.papers[0].paper_id}),
        ("read_passage", {"passage_id": passages[0].passage_id}),
        ("search_passages", {"paper_ids": [manifest.papers[0].paper_id], "query": "Exact"}),
    ]:
        result = await call(service, name, args)
        assert result.status == "unavailable" and result.code.startswith("unregistered_")
    assert usage(service).tool_attempts == 0


@pytest.mark.asyncio
async def test_unregistered_or_rewritten_passage_result_is_withheld(tool_service, monkeypatch):
    from research_assistant.research_tools import PassagePayload

    service = tool_service
    passage = Retriever(service.data_dir).search_passages(
        service.context.corpus_id, ("openalex:W1",), "folds"
    )[0]
    for index, changed in enumerate(
        [
            passage.model_copy(update={"passage_id": "passage:invented"}),
            passage.model_copy(
                update={"text": "Changed text", "text_hash": text_sha256("Changed text")}
            ),
        ]
    ):
        monkeypatch.setattr(
            service, "_dispatch", lambda *args, changed=changed: PassagePayload(passage=changed)
        )
        result = await call(
            service, "read_passage", {"passage_id": passage.passage_id}, f"tool:{index}"
        )
        assert result.code == "invalid_tool_result" and result.payload is None
    assert usage(service).tool_attempts == 2


@pytest.mark.asyncio
async def test_retry_is_explicit_counted_and_cannot_fork(tool_service, monkeypatch):
    service = tool_service
    original = service._dispatch
    attempts = []

    def dispatch(*args):
        attempts.append(args[0])
        if len(attempts) == 1:
            raise TimeoutError("secret diagnostic")
        return original(*args)

    monkeypatch.setattr(service, "_dispatch", dispatch)
    first = await call(service, "get_paper", {"paper_id": "openalex:W1"})
    assert first.code == "tool_timeout" and len(attempts) == 1
    second = await service.execute(
        "get_paper", {"paper_id": "openalex:W1"}, operation_id="tool:2", retry_of="tool:1"
    )
    assert second.status == "ok" and len(attempts) == 2
    third = await service.execute(
        "get_paper", {"paper_id": "openalex:W1"}, operation_id="tool:3", retry_of="tool:1"
    )
    assert third.code == "retry_not_permitted" and len(attempts) == 2
    assert usage(service).tool_attempts == 2 and usage(service).unresolved == 0


@pytest.mark.asyncio
async def test_frozen_registered_text_with_missing_local_bytes_is_unavailable(tool_service):
    service = tool_service
    source = next(
        source
        for source in service.store.get_manifest(service.context.corpus_id).sources
        if source.source_type == "full_text"
    )
    paths = list((service.data_dir / "raw").glob(f"collection-*/objects/{source.content_hash}.bin"))
    assert paths
    for path in paths:
        path.unlink()  # Synthetic temporary fixture only; original corpus assets are untouched.
    result = await call(service, "fetch_permitted_text", {"paper_id": "openalex:W1"})
    assert result.status == "unavailable" and result.code == "source_unavailable"
    assert result.payload is None and not result.provenance
    assert usage(service).tool_attempts == 1 and usage(service).unresolved == 0
