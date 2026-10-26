"""Deterministic literal retrieval and version identity using synthetic, labelled fixtures only."""

import asyncio
from datetime import UTC, date, datetime
from pathlib import Path

import httpx
import pytest

from research_assistant.acquisition import TopicConfig, collect_metadata
from research_assistant.adapters.openalex import normalize_work
from research_assistant.adapters.sources import SafeFetcher, SourceError
from research_assistant.cli import main
from research_assistant.contracts import ResearchFilters
from research_assistant.corpus import corpus_path, freeze_collection, group_versions
from research_assistant.retrieval import Retriever, build_index, literal_query


@pytest.fixture
def library(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Path, str]:
    monkeypatch.chdir(tmp_path)
    data = Path("data")  # Exercise the normal CLI's relative default, not only absolute temp paths.
    payload = {
        "meta": {"next_cursor": None},
        "results": [
            {
                "id": "https://openalex.org/W1",
                "title": "Evaluation study",
                "type": "article",
                "publication_date": "2020-01-01",
                "abstract_inverted_index": None,
            },
            {
                "id": "https://openalex.org/W2",
                "title": "Evaluation study",
                "type": "dataset",
                "publication_date": "2025-01-01",
                "abstract_inverted_index": None,
            },
            {
                "id": "https://openalex.org/W3",
                "title": "Unrelated astronomy",
                "abstract_inverted_index": None,
            },
        ],
    }

    async def resolver(host: str) -> tuple[str, ...]:
        return ("93.184.216.34",)

    fetcher = SafeFetcher(
        transport=httpx.MockTransport(lambda request: httpx.Response(200, json=payload)),
        resolver=resolver,
    )
    topic = TopicConfig(topic="Synthetic", search="evaluation", cutoff_date=date(2026, 10, 26))
    state = asyncio.run(collect_metadata(topic, data / "raw", limit=3, fetcher=fetcher))
    corpus = freeze_collection(data, state.collection_id)
    build_index(data, corpus.corpus_id)
    return data, corpus.corpus_id


def test_ties_filters_literal_terms_and_read_bounds(library: tuple[Path, str]) -> None:
    data, corpus_id = library
    retriever = Retriever(data)
    hits = retriever.search_papers(corpus_id, "Evaluation")
    assert [item.paper.paper_id for item in hits] == ["openalex:W1", "openalex:W2"]
    assert retriever.search_papers(corpus_id, "Evaluation") == hits
    assert retriever.search_papers(corpus_id, 'NOT * OR " "; --') == ()
    assert retriever.search_papers(corpus_id, "!!!") == ()
    recent = retriever.search_papers(
        corpus_id, "evaluation", filters=ResearchFilters(year_from=2024)
    )
    assert [item.paper.paper_id for item in recent] == ["openalex:W2"]
    assert (
        retriever.search_papers(
            corpus_id, "evaluation", filters=ResearchFilters(full_text_only=True)
        )
        == ()
    )
    article = retriever.search_papers(
        corpus_id, "evaluation", filters=ResearchFilters(article_types=("article",))
    )
    assert [item.paper.paper_id for item in article] == ["openalex:W1"]
    with pytest.raises(SourceError, match="invalid_result_limit"):
        retriever.search_papers(corpus_id, "evaluation", limit=11)
    with pytest.raises(SourceError, match="unregistered_paper"):
        retriever.search_passages(corpus_id, ("other",), "evaluation")
    assert literal_query("café café OR") == '"café" OR "OR"'


def test_changed_index_is_rejected(library: tuple[Path, str]) -> None:
    data, corpus_id = library
    index = corpus_path(data, corpus_id) / "index.sqlite3"
    index.write_bytes(index.read_bytes() + b"changed")
    with pytest.raises(SourceError, match="index_integrity"):
        Retriever(data).search_papers(corpus_id, "evaluation")


def test_cli_search_from_relative_data_directory(
    library: tuple[Path, str], capsys: pytest.CaptureFixture[str]
) -> None:
    _, corpus_id = library
    assert main(["search", "--corpus", corpus_id, "--query", "evaluation"]) == 0
    assert '"openalex:W1"' in capsys.readouterr().out


def test_shared_doi_groups_versions_without_title_merge() -> None:
    now = datetime(2026, 10, 26, tzinfo=UTC)
    records = tuple(
        normalize_work(
            {
                "id": f"https://openalex.org/W{number}",
                "title": "Identical title",
                "doi": "https://doi.org/10.1234/example" if number < 3 else None,
                "abstract_inverted_index": None,
            },
            b"synthetic raw",
            now,
        )
        for number in (1, 2, 3)
    )
    grouped = group_versions(records)
    assert len(grouped) == 3
    assert (
        grouped[0].paper.version_group_id
        == grouped[1].paper.version_group_id
        == "doi:10.1234/example"
    )
    assert grouped[2].paper.version_group_id is None
    assert len({item.paper.paper_id for item in grouped}) == 3
