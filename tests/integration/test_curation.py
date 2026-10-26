"""Explicit cohort selection preserves original bytes and immutable parent collections."""

from datetime import date
from pathlib import Path

import httpx
import pytest

from research_assistant.acquisition import TopicConfig, collect_metadata
from research_assistant.adapters.sources import SafeFetcher, SourceError
from research_assistant.corpus import freeze_collection
from research_assistant.curation import CurationChoice, CurationRequest, curate_collections
from research_assistant.retrieval import Retriever, build_index


@pytest.mark.asyncio
async def test_explicit_selection_is_immutable_and_rejects_unknown_or_repeated_ids(
    tmp_path: Path,
) -> None:
    async def resolver(host: str) -> tuple[str, ...]:
        return ("93.184.216.34",)

    groups = []
    for index, numbers in enumerate(((1, 2), (3,))):
        payload = {
            "meta": {"next_cursor": None},
            "results": [
                {
                    "id": f"https://openalex.org/W{number}",
                    "title": f"Synthetic evaluation {number}",
                    "abstract_inverted_index": None,
                }
                for number in numbers
            ],
        }
        groups.append(
            await collect_metadata(
                TopicConfig(
                    topic="Synthetic", search=f"query{index}", cutoff_date=date(2026, 10, 26)
                ),
                tmp_path / "raw",
                limit=len(numbers),
                fetcher=SafeFetcher(
                    transport=httpx.MockTransport(
                        lambda req, value=payload: httpx.Response(200, json=value)
                    ),
                    resolver=resolver,
                ),
            )
        )
    request = CurationRequest(
        choices=(
            CurationChoice(
                collection_id=groups[0].collection_id,
                paper_ids=("openalex:W1",),
                reason="Synthetic selection; exclude W2 for this fixture",
            ),
            CurationChoice(
                collection_id=groups[1].collection_id,
                paper_ids=("openalex:W3",),
                reason="Synthetic complementary source",
            ),
        ),
        max_records=2,
    )
    originals = [
        (tmp_path / "raw" / item.collection_id / "collection.json").read_bytes() for item in groups
    ]
    receipt = curate_collections(tmp_path, request)
    assert curate_collections(tmp_path, request) == receipt
    assert receipt.selected_count == 2
    assert [item.paper_id for item in receipt.excluded] == ["openalex:W2"]
    corpus = freeze_collection(tmp_path, receipt.collection_id)
    build_index(tmp_path, corpus.corpus_id)
    assert {
        item.paper.paper_id
        for item in Retriever(tmp_path).search_papers(corpus.corpus_id, "evaluation")
    } == {"openalex:W1", "openalex:W3"}
    assert originals == [
        (tmp_path / "raw" / item.collection_id / "collection.json").read_bytes() for item in groups
    ]
    invalid = request.model_copy(
        update={"choices": (request.choices[0].model_copy(update={"paper_ids": ("unknown",)}),)}
    )
    with pytest.raises(SourceError, match="unregistered_curation_paper"):
        curate_collections(tmp_path, invalid)
    duplicate = request.model_copy(update={"choices": (request.choices[0], request.choices[0])})
    with pytest.raises(SourceError, match="duplicate_curation_paper"):
        curate_collections(tmp_path, duplicate)
