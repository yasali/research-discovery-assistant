"""Explicit IDs are validated as a complete set before stored source reads."""

import pytest
from test_retrieval import library as library

from research_assistant.adapters.sources import SourceError
from research_assistant.contracts import ResearchFilters
from research_assistant.retrieval import Retriever


@pytest.mark.parametrize(
    "filters",
    [
        ResearchFilters(year_from=2024),
        ResearchFilters(year_to=2019),
        ResearchFilters(article_types=("dataset",)),
        ResearchFilters(full_text_only=True),
    ],
)
def test_filter_conflicts_never_read_or_substitute_sources(library, filters):
    data, corpus = library
    reads = []
    service = Retriever(
        data, reader_factory=lambda _: lambda source: reads.append(source.source_id)
    )
    with pytest.raises(SourceError, match="selection_filter_conflict"):
        service.select_papers(corpus, ("openalex:W1",), filters=filters)
    assert reads == []


@pytest.mark.parametrize(
    "ids",
    [
        ("openalex:W1", "paper:missing"),
        ("openalex:W1", "openalex:W1"),
        (),
        tuple(f"paper:{i}" for i in range(6)),
    ],
)
def test_invalid_set_never_reads_even_its_valid_first_paper(library, ids):
    data, corpus = library
    reads = []
    service = Retriever(
        data, reader_factory=lambda _: lambda source: reads.append(source.source_id)
    )
    with pytest.raises(SourceError):
        service.select_papers(corpus, ids)
    assert reads == []
