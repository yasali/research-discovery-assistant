"""Frozen-corpus search and inspection; no network/model is needed after collection."""

from pathlib import Path

import httpx
import pytest

from research_assistant.acquisition import TopicConfig, collect_metadata
from research_assistant.adapters.sources import SafeFetcher
from research_assistant.api import create_app
from research_assistant.config import Settings
from research_assistant.corpus import freeze_collection
from research_assistant.retrieval import Retriever, build_index


async def resolver(host: str) -> tuple[str, ...]:
    return ("93.184.216.34",)


@pytest.mark.asyncio
async def test_collect_freeze_index_search_and_inspect(tmp_path: Path) -> None:
    data = tmp_path / "data"
    payload = {
        "meta": {"next_cursor": None},
        "results": [
            {
                "id": "https://openalex.org/W1",
                "title": "Reproducible evaluation benchmark",
                "publication_date": "2026-01-01",
                "doi": None,
                "abstract_inverted_index": {
                    "Evaluation": [0],
                    "uses": [1],
                    "held-out": [2],
                    "data.": [3],
                },
            },
            {
                "id": "https://openalex.org/W2",
                "title": "Unrelated astronomy",
                "publication_date": "2026-01-01",
                "doi": None,
                "abstract_inverted_index": None,
            },
        ],
    }
    topic = TopicConfig.model_validate_json(
        '{"topic":"Synthetic tests","search":"evaluation","cutoff_date":"2026-10-26"}'
    )
    fetcher = SafeFetcher(
        transport=httpx.MockTransport(lambda request: httpx.Response(200, json=payload)),
        resolver=resolver,
    )
    collected = await collect_metadata(topic, data / "raw", limit=2, fetcher=fetcher)
    corpus = freeze_collection(data, collected.collection_id)
    assert freeze_collection(data, collected.collection_id) == corpus
    receipt = build_index(data, corpus.corpus_id)
    assert build_index(data, corpus.corpus_id) == receipt
    retriever = Retriever(data)
    hits = retriever.search_papers(corpus.corpus_id, "evaluation")
    assert [hit.paper.paper_id for hit in hits] == ["openalex:W1"]
    passages = retriever.search_passages(corpus.corpus_id, ("openalex:W1",), "evaluation")
    assert any(item.source_type == "abstract" for item in passages)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=create_app(Settings(data_dir=data))),
        base_url="http://127.0.0.1:8002",
    ) as client:
        assert (await client.get("/")).status_code == 200
        assert len((await client.get("/api/corpora")).json()["corpora"]) == 1
        result = await client.post(
            "/api/search", json={"question": "evaluation", "corpus_id": corpus.corpus_id}
        )
        assert result.status_code == 200
        assert result.json()["papers"][0]["paper"]["paper_id"] == "openalex:W1"
        read = await client.get(
            f"/api/passages/{passages[0].passage_id}", params={"corpus_id": corpus.corpus_id}
        )
        assert read.status_code == 200 and read.json()["text"] == passages[0].text
        source = await client.get(
            f"/api/sources/{passages[0].source_id}", params={"corpus_id": corpus.corpus_id}
        )
        assert source.status_code == 200
        assert source.json()["source_id"] == passages[0].source_id
        assert (
            await client.get("/api/sources/unknown", params={"corpus_id": corpus.corpus_id})
        ).status_code == 404
        assert (await client.post("/api/search", content=b"x" * 65_537)).status_code == 413
        assert (
            await client.post(
                "/api/search",
                json={"question": "evaluation", "corpus_id": corpus.corpus_id, "owner_id": "other"},
            )
        ).status_code == 422
        assert (await client.get("/static/app.js")).status_code == 200
        # A changed raw artifact must never be returned as verified evidence.
        raw = next((data / "raw" / collected.collection_id / "objects").glob("*.bin"))
        raw.write_bytes(b"changed")
        invalid = await client.get(
            f"/api/passages/{passages[0].passage_id}", params={"corpus_id": corpus.corpus_id}
        )
        assert invalid.status_code >= 400
        assert (
            await client.post(
                "/api/search", json={"question": "evaluation", "corpus_id": corpus.corpus_id}
            )
        ).status_code == 409


@pytest.mark.asyncio
async def test_empty_ui_does_not_create_storage(tmp_path: Path) -> None:
    data = tmp_path / "missing"
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=create_app(Settings(data_dir=data))),
        base_url="http://127.0.0.1:8002",
    ) as client:
        assert (await client.get("/")).status_code == 200
        assert (await client.get("/api/corpora")).json() == {"corpora": []}
    assert not data.exists()
