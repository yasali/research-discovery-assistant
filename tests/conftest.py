"""Small synthetic sources shared by deterministic storage/control checks."""

from datetime import UTC, date, datetime, timedelta

import httpx
import pytest
import pytest_asyncio

from research_assistant.acquisition import TopicConfig, collect_metadata
from research_assistant.adapters.fulltext import PermittedText
from research_assistant.adapters.sources import SafeFetcher
from research_assistant.contracts import (
    CorpusManifest,
    PaperRecord,
    ParagraphLocator,
    Passage,
    ResearchRequest,
    SourceSnapshot,
    TaskRecord,
    text_sha256,
)
from research_assistant.corpus import freeze_collection
from research_assistant.fulltext_import import TextImportRequest, import_texts
from research_assistant.research_tools import ResearchTools, ToolContext
from research_assistant.retrieval import build_index
from research_assistant.storage import Store


@pytest.fixture
def sample_corpus() -> tuple[CorpusManifest, tuple[Passage, ...], dict[str, bytes]]:
    raw = b"<article><sec>  Exact synthetic passage.\n</sec></article>"
    source = SourceSnapshot(
        source_id="source:1",
        paper_id="paper:1",
        version_id="v1",
        source_type="full_text",
        origin_url="https://example.org/paper",
        acquired_at=datetime(2026, 10, 26, tzinfo=UTC),
        status="stored",
        content_hash=text_sha256(raw.decode()),
        byte_count=len(raw),
        licence="CC-BY-4.0",
        permission_evidence="Synthetic contract fixture only",
        parser_version="fixture-v1",
        section_coverage=("Methods",),
    )
    paper = PaperRecord(
        paper_id="paper:1",
        version_id="v1",
        title="Synthetic fixture",
        source_ids=("source:1",),
        full_text_status="stored",
    )
    corpus = CorpusManifest(
        corpus_id="corpus:1",
        created_at=datetime(2026, 10, 26, tzinfo=UTC),
        topic="Synthetic contract checks",
        cutoff_date=date(2026, 10, 26),
        papers=(paper,),
        sources=(source,),
        parser_versions=("fixture-v1",),
        configuration_hash=text_sha256("config"),
    )
    passage = Passage(
        passage_id="passage:1",
        corpus_id="corpus:1",
        paper_id="paper:1",
        version_id="v1",
        source_id="source:1",
        source_type="full_text",
        parser_version="fixture-v1",
        locator=ParagraphLocator(section="Methods", paragraph_id="p1"),
        text="  Exact synthetic passage.\n",
        text_hash=text_sha256("  Exact synthetic passage.\n"),
    )
    return corpus, (passage,), {"source:1": raw}


@pytest.fixture
def sample_task() -> TaskRecord:
    now = datetime.now(UTC)
    return TaskRecord(
        task_id="task:1",
        owner_id="owner:1",
        request=ResearchRequest(question="Compare evaluation", corpus_id="corpus:1"),
        created_at=now,
        deadline_at=now + timedelta(seconds=120),
        configuration_hash=text_sha256("config"),
    )


@pytest_asyncio.fixture
async def tool_service(tmp_path, monkeypatch, request):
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
    from xml.sax.saxutils import escape

    text = escape(getattr(request, "param", "Synthetic evaluation uses three folds."))
    raw = (
        b"<collection><document><id>123</id>"
        b'<infon key="article-id_doi">10.1234/fixture1</infon><passage>'
        b'<infon key="section_type">METHODS</infon><offset>0</offset>'
        b"<text>" + text.encode() + b"</text>"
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
