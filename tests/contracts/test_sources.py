"""Controlled external-source boundaries; no real API/model calls in these cases."""

import asyncio
from datetime import UTC, datetime
from typing import Any

import httpx
import pytest
from pydantic import ValidationError

from research_assistant.adapters.fulltext import PermittedText, parse_bioc
from research_assistant.adapters.openalex import normalize_work
from research_assistant.adapters.sources import SafeFetcher, SourceError


async def public_dns(host: str) -> tuple[str, ...]:
    return ("93.184.216.34",)


def fetcher(handler: Any, **kwargs: Any) -> SafeFetcher:
    return SafeFetcher(transport=httpx.MockTransport(handler), resolver=public_dns, **kwargs)


@pytest.mark.asyncio
async def test_host_tls_identity_and_credentials_are_not_taken_from_urls() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.host == "93.184.216.34"
        assert request.headers["host"] == "api.openalex.org"
        assert request.extensions["sni_hostname"] == "api.openalex.org"
        assert request.headers["authorization"] == "Bearer private-canary"
        assert "private-canary" not in str(request.url)
        return httpx.Response(200, json={"results": []})

    raw = await fetcher(handler).get(
        "openalex", "/works", params={"search": "reproducibility"}, api_key="private-canary"
    )
    assert raw.startswith(b"{")


@pytest.mark.asyncio
async def test_private_dns_and_invalid_routes_never_dispatch() -> None:
    calls: list[httpx.Request] = []

    async def private_dns(host: str) -> tuple[str, ...]:
        return ("127.0.0.1",)

    client = SafeFetcher(
        transport=httpx.MockTransport(lambda request: calls.append(request)), resolver=private_dns
    )
    for service, path in [("openalex", "/works"), ("openalex", "https://evil.example/works")]:
        with pytest.raises(SourceError):
            await client.get(service, path)  # type: ignore[arg-type]
    assert calls == []


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "response,code",
    [
        (
            httpx.Response(302, headers={"location": "http://127.0.0.1/private"}),
            "redirect_not_permitted",
        ),
        (
            httpx.Response(
                200, content=b"<html>not JSON</html>", headers={"content-type": "text/html"}
            ),
            "unsupported_content_type",
        ),
        (
            httpx.Response(200, content=b"x" * 33, headers={"content-type": "application/json"}),
            "source_too_large",
        ),
        (httpx.Response(429, headers={"retry-after": "20"}), "rate_limited"),
        (httpx.Response(403), "source_access_denied"),
    ],
)
async def test_response_failures_are_typed_and_do_not_retry(
    response: httpx.Response, code: str
) -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return response

    with pytest.raises(SourceError, match=code) as error:
        await fetcher(handler, max_bytes=32).get("openalex", "/works")
    assert calls == 1
    if code == "rate_limited":
        assert error.value.retryable and error.value.retry_after == 20.0


@pytest.mark.asyncio
async def test_overall_timeout_covers_the_request() -> None:
    async def handler(request: httpx.Request) -> httpx.Response:
        await asyncio.sleep(1)
        return httpx.Response(200, json={})

    with pytest.raises(SourceError, match="source_timeout"):
        await fetcher(handler, timeout_seconds=0.01).get("openalex", "/works")


def work(**changes: Any) -> dict[str, Any]:
    return {
        "id": "https://openalex.org/W123",
        "title": "Synthetic reproducibility study",
        "doi": "https://doi.org/10.1234/EXAMPLE",
        "publication_date": "2025-01-01",
        "type": "article",
        "authorships": [{"author": {"display_name": "Fixture Author"}}],
        "abstract_inverted_index": {"Evaluation": [0], "methods": [1]},
    } | changes


def test_metadata_abstract_and_full_text_availability_remain_distinct() -> None:
    paper = normalize_work(work(), b'{"fixture":"raw page"}', datetime.now(UTC))
    assert paper.paper.doi == "10.1234/example"
    assert paper.paper.abstract_available
    assert paper.paper.full_text_status == "unavailable"
    assert paper.sections[-1].text == "Evaluation methods"
    assert all(source.source_type != "full_text" for source in paper.sources)


@pytest.mark.parametrize(
    "changes",
    [
        {"id": "https://evil.example/W123"},
        {"title": None},
        {"abstract_inverted_index": {"one": [0], "two": [0]}},
        {"abstract_inverted_index": {"one": [999999999]}},
        {"publication_date": "invalid-date"},
    ],
)
def test_malformed_metadata_does_not_become_generated_source_text(changes: dict[str, Any]) -> None:
    with pytest.raises(SourceError, match="invalid_metadata"):
        normalize_work(work(**changes), b"raw", datetime.now(UTC))


def test_missing_doi_and_abstract_are_explicit() -> None:
    paper = normalize_work(work(doi=None, abstract_inverted_index=None), b"raw", datetime.now(UTC))
    assert paper.paper.doi is None and not paper.paper.abstract_available
    assert all(section.source_type == "metadata" for section in paper.sections)


BIOC = (
    b'<collection><document><id>123</id><passage><infon key="section_type">METHODS</infon>'
    b"<offset>17</offset><text>Exact licensed fixture.</text></passage></document></collection>"
)


def permission(**changes: Any) -> PermittedText:
    return PermittedText.model_validate(
        {
            "paper_id": "openalex:W123",
            "version_id": "v1",
            "pmc_id": "PMC123",
            "licence": "CC-BY-4.0",
            "permission_evidence": "Synthetic licence record",
            "licence_url": "https://creativecommons.org/licenses/by/4.0/",
        }
        | changes
    )


def test_bioc_uses_original_paragraphs_and_honest_offsets() -> None:
    text = parse_bioc(BIOC, permission(), datetime.now(UTC))
    assert text.sections[0].text == "Exact licensed fixture."
    assert text.sections[0].locator.paragraph_id == "PMC123:17"
    assert text.sections[0].source_type == "full_text"
    assert text.source.licence == "CC-BY-4.0"


@pytest.mark.parametrize(
    "changes",
    [
        {"permission_evidence": ""},
        {"licence": "unknown"},
        {"licence_url": "https://example.org/not-the-licence"},
        {"pmc_id": "PMC123/../../private"},
    ],
)
def test_download_permission_is_explicit_and_registered(changes: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        permission(**changes)


@pytest.mark.parametrize(
    "raw",
    [
        b'<!DOCTYPE x [<!ENTITY secret SYSTEM "file:///etc/passwd">]><collection>&secret;</collection>',
        BIOC.replace(b"<id>123</id>", b"<id>999</id>"),
        b"malformed XML",
    ],
)
def test_unsafe_or_wrong_article_xml_is_rejected(raw: bytes) -> None:
    with pytest.raises(SourceError):
        parse_bioc(raw, permission(), datetime.now(UTC))


@pytest.mark.asyncio
async def test_frozen_mode_bypasses_missing_text_network() -> None:
    calls: list[httpx.Request] = []
    client = fetcher(lambda request: calls.append(request))
    result = await client.fetch_permitted_text(permission(), live=False)
    assert result is None and calls == []


def test_bioc_fixed_doctype_and_front_identifiers_without_external_loading() -> None:
    raw = (
        b'<!DOCTYPE collection SYSTEM "BioC.dtd"><collection><document><id>123</id>'
        b'<passage><infon key="type">front</infon>'
        b'<infon key="article-id_pmc">123</infon>'
        b'<infon key="article-id_doi">10.1234/test</infon>'
        b"<offset>0</offset><text>Synthetic title</text></passage></document></collection>"
    )
    parsed = parse_bioc(raw, permission(expected_doi="10.1234/test"), datetime.now(UTC))
    assert parsed.sections[0].text == "Synthetic title"
    assert parsed.source.parser_version == "bioc-v2"
    with pytest.raises(SourceError):
        parse_bioc(
            raw.replace(b"BioC.dtd", b"https://example.org/external.dtd"),
            permission(),
            datetime.now(UTC),
        )
    with pytest.raises(SourceError):
        parse_bioc(
            raw.replace(b"<document>", b'<document><infon key="article-id_pmc">999</infon>'),
            permission(),
            datetime.now(UTC),
        )


def test_bioc_declaration_text_inside_a_passage_is_preserved() -> None:
    raw = BIOC.replace(
        b"Exact licensed fixture.",
        b'<![CDATA[<!DOCTYPE collection SYSTEM "BioC.dtd">]]>',
    )
    parsed = parse_bioc(raw, permission(), datetime.now(UTC))
    assert parsed.sections[0].text == '<!DOCTYPE collection SYSTEM "BioC.dtd">'
