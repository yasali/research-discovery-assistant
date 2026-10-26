"""Metadata cache/pagination integration through controlled public-source responses."""

import json
from pathlib import Path

import httpx
import pytest

from research_assistant.acquisition import (
    CollectionCheckpoint,
    collect_metadata,
    collection_directory,
    load_topic,
)
from research_assistant.adapters.sources import SafeFetcher
from research_assistant.contracts import canonical_json


def topic_file(tmp_path: Path) -> Path:
    path = tmp_path / "topic.json"
    path.write_text(
        json.dumps(
            {
                "topic": "Synthetic collection",
                "search": "reproducibility",
                "cutoff_date": "2026-10-26",
                "pilot_metadata_limit": 2,
                "pilot_full_text_target": 1,
                "metadata_target": 10,
                "full_text_target": 1,
            }
        )
    )
    return path


async def public_dns(host: str) -> tuple[str, ...]:
    return ("93.184.216.34",)


def page(number: int, next_cursor: str | None) -> dict[str, object]:
    return {
        "meta": {"next_cursor": next_cursor},
        "results": [
            {
                "id": f"https://openalex.org/W{number}",
                "title": f"Synthetic study {number}",
                "doi": None,
                "publication_date": "2026-01-01",
                "abstract_inverted_index": None,
            }
        ],
    }


@pytest.mark.asyncio
async def test_cached_complete_collection_performs_no_more_network(tmp_path: Path) -> None:
    topic = load_topic(topic_file(tmp_path))
    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(200, json=page(1, None))

    fetcher = SafeFetcher(transport=httpx.MockTransport(handler), resolver=public_dns)
    first = await collect_metadata(topic, tmp_path / "raw", limit=1, fetcher=fetcher)
    second = await collect_metadata(topic, tmp_path / "raw", limit=1, fetcher=fetcher)
    assert first == second and first.status == "complete"
    assert len(calls) == 1 and first.request_attempts == 1
    assert first.records[0].paper.full_text_status == "unavailable"


@pytest.mark.asyncio
async def test_cursor_resume_requires_key_without_restarting_first_page(tmp_path: Path) -> None:
    topic = load_topic(topic_file(tmp_path))
    cursors: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        cursor = request.url.params["cursor"]
        cursors.append(cursor)
        return httpx.Response(200, json=page(1, "second") if cursor == "*" else page(2, None))

    fetcher = SafeFetcher(transport=httpx.MockTransport(handler), resolver=public_dns)
    partial = await collect_metadata(topic, tmp_path / "raw", limit=2, fetcher=fetcher)
    assert partial.last_error == "api_key_required" and len(partial.records) == 1
    complete = await collect_metadata(
        topic, tmp_path / "raw", limit=2, fetcher=fetcher, api_key="private-canary"
    )
    assert complete.status == "complete" and len(complete.records) == 2
    assert cursors == ["*", "second"]
    path = collection_directory(topic, 2, tmp_path / "raw") / "collection.json"
    assert "private-canary" not in path.read_text()


@pytest.mark.asyncio
async def test_uncertain_attempt_does_not_dispatch_without_explicit_retry(tmp_path: Path) -> None:
    topic = load_topic(topic_file(tmp_path))
    directory = collection_directory(topic, 1, tmp_path / "raw")
    directory.mkdir(parents=True)
    state = CollectionCheckpoint(
        collection_id=directory.name,
        topic=topic,
        requested_limit=1,
        request_attempts=1,
        pending=True,
    )
    (directory / "collection.json").write_text(canonical_json(state))
    calls: list[httpx.Request] = []
    fetcher = SafeFetcher(
        transport=httpx.MockTransport(lambda request: calls.append(request)), resolver=public_dns
    )
    result = await collect_metadata(topic, tmp_path / "raw", limit=1, fetcher=fetcher)
    assert result.last_error == "uncertain_request" and result.request_attempts == 1
    assert not calls


@pytest.mark.asyncio
async def test_bad_json_is_saved_as_raw_evidence_without_success_records(tmp_path: Path) -> None:
    topic = load_topic(topic_file(tmp_path))
    fetcher = SafeFetcher(
        transport=httpx.MockTransport(
            lambda request: httpx.Response(
                200, content=b"not JSON", headers={"content-type": "application/json"}
            )
        ),
        resolver=public_dns,
    )
    result = await collect_metadata(topic, tmp_path / "raw", limit=1, fetcher=fetcher)
    assert result.status == "blocked" and result.last_error == "invalid_source_response"
    assert result.records == () and result.request_attempts == 1
    assert result.last_response_hash is not None
    path = (
        collection_directory(topic, 1, tmp_path / "raw")
        / "objects"
        / f"{result.last_response_hash}.bin"
    )
    assert path.read_bytes() == b"not JSON"


@pytest.mark.asyncio
async def test_retry_after_is_preserved_across_collection_invocations(tmp_path: Path) -> None:
    topic = load_topic(topic_file(tmp_path))
    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(429, headers={"retry-after": "20"})

    fetcher = SafeFetcher(transport=httpx.MockTransport(handler), resolver=public_dns)
    await collect_metadata(topic, tmp_path / "raw", limit=1, fetcher=fetcher)
    await collect_metadata(topic, tmp_path / "raw", limit=1, fetcher=fetcher)
    assert len(calls) == 1
