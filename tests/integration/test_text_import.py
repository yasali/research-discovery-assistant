"""Explicit full-text import binds permissions to the registered metadata version."""

from datetime import date
from pathlib import Path

import httpx
import pytest

from research_assistant.acquisition import TopicConfig, collect_metadata
from research_assistant.adapters.fulltext import PermittedText
from research_assistant.adapters.sources import SafeFetcher, SourceError
from research_assistant.corpus import freeze_collection
from research_assistant.fulltext_import import TextImportRequest, import_texts
from research_assistant.retrieval import Retriever, build_index


@pytest.mark.asyncio
@pytest.mark.parametrize("reparse", [False, True])
async def test_import_is_explicit_version_bound_and_reuses_cached_bytes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, reparse: bool
) -> None:
    async def resolver(host: str) -> tuple[str, ...]:
        return ("93.184.216.34",)

    payload = {
        "meta": {"next_cursor": None},
        "results": [
            {
                "id": "https://openalex.org/W1",
                "title": "Synthetic evaluation",
                "doi": "https://doi.org/10.1234/example",
                "abstract_inverted_index": None,
            }
        ],
    }
    collection = await collect_metadata(
        TopicConfig(topic="Synthetic", search="evaluation", cutoff_date=date(2026, 10, 26)),
        tmp_path / "raw",
        limit=1,
        fetcher=SafeFetcher(
            transport=httpx.MockTransport(lambda request: httpx.Response(200, json=payload)),
            resolver=resolver,
        ),
    )
    original_checkpoint = (
        tmp_path / "raw" / collection.collection_id / "collection.json"
    ).read_bytes()
    paper = collection.records[0].paper
    permission = PermittedText(
        paper_id=paper.paper_id,
        version_id=paper.version_id,
        pmc_id="PMC123",
        licence="CC-BY-4.0",
        licence_url="https://creativecommons.org/licenses/by/4.0/",
        permission_evidence="Synthetic fixture licence only",
        expected_doi=paper.doi,
    )
    request = TextImportRequest(collection_id=collection.collection_id, permissions=(permission,))
    calls = []
    raw = (
        b"<collection><document><id>123</id>"
        b'<infon key="article-id_doi">10.1234/example</infon>'
        b'<passage><infon key="section_type">METHODS</infon><offset>100</offset>'
        b"<text>Synthetic evaluation uses three folds.</text></passage>"
        b'<passage><infon key="section_type">INTRO</infon><offset>5</offset>'
        b"<text>Synthetic introduction.</text></passage></document></collection>"
    )

    def respond(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(200, content=raw, headers={"content-type": "application/xml"})

    fetcher = SafeFetcher(transport=httpx.MockTransport(respond), resolver=resolver)
    with pytest.raises(SourceError, match="live_import_required"):
        await import_texts(tmp_path, request, live=False, fetcher=fetcher)
    assert not calls
    wrong = request.model_copy(
        update={"permissions": (permission.model_copy(update={"version_id": "wrong"}),)}
    )
    with pytest.raises(SourceError, match="unregistered_text_version"):
        await import_texts(tmp_path, wrong, live=True, fetcher=fetcher)
    assert not calls
    if reparse:

        def fail_parser(*args: object) -> None:
            raise SourceError("unusable_full_text")

        with monkeypatch.context() as patch:
            patch.setattr("research_assistant.fulltext_import.parse_bioc", fail_parser)
            failed = await import_texts(tmp_path, request, live=True, fetcher=fetcher)
        assert failed.status == "blocked" and len(calls) == 1
        assert await import_texts(tmp_path, request, live=True, fetcher=fetcher) == failed
        assert len(calls) == 1
        digest = next((tmp_path / "raw" / failed.collection_id / "objects").glob("*.bin")).stem
        receipt = await import_texts(tmp_path, request, reparse_cached=digest, fetcher=fetcher)
        assert receipt.reprocessed_from_cache
    else:
        receipt = await import_texts(tmp_path, request, live=True, fetcher=fetcher)
    assert receipt.status == "complete" and len(calls) == 1
    assert await import_texts(tmp_path, request, live=True, fetcher=fetcher) == receipt
    assert len(calls) == 1
    corpus = freeze_collection(tmp_path, receipt.collection_id)
    assert corpus.papers[0].full_text_status == "stored"
    build_index(tmp_path, corpus.corpus_id)
    passages = Retriever(tmp_path).search_passages(corpus.corpus_id, (paper.paper_id,), "folds")
    assert len(passages) == 1 and passages[0].source_type == "full_text"
    inspection = Retriever(tmp_path).paper_passages(corpus.corpus_id, paper.paper_id)
    assert [item.text for item in inspection if item.source_type == "full_text"] == [
        "Synthetic introduction.",
        "Synthetic evaluation uses three folds.",
    ]
    assert (
        tmp_path / "raw" / collection.collection_id / "collection.json"
    ).read_bytes() == original_checkpoint
