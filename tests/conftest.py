"""Small synthetic sources shared by deterministic storage/control checks."""

from datetime import UTC, date, datetime, timedelta

import pytest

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
