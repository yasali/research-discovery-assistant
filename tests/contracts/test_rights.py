"""Rights inspection uses front matter, binds original IDs, and cannot fetch full article bodies."""

from datetime import UTC, datetime

import httpx
import pytest

from research_assistant.adapters.rights import parse_rights
from research_assistant.adapters.sources import SafeFetcher, SourceError
from research_assistant.contracts import PaperRecord

FRONT = b"""<OAI-PMH xmlns="http://www.openarchives.org/OAI/2.0/">
<GetRecord><record><header><identifier>oai:pubmedcentral.nih.gov:123</identifier></header>
<metadata><article><front><article-meta>
<article-id pub-id-type="pmc">123</article-id>
<article-id pub-id-type="doi">10.1234/test</article-id>
<permissions><license xmlns:xlink="http://www.w3.org/1999/xlink" xlink:href="http://creativecommons.org/licenses/by/4.0/">
<license-p>Synthetic licence fixture only.</license-p></license></permissions>
</article-meta></front></article></metadata></record></GetRecord></OAI-PMH>"""


@pytest.mark.parametrize("ali_reference", [False, True])
def test_rights_bind_identity_and_only_allow_supported_reuse_licences(ali_reference: bool) -> None:
    paper = PaperRecord(
        paper_id="paper:1",
        version_id="version:1",
        title="Synthetic",
        doi="10.1234/test",
        original_doi="10.1234/test",
    )
    raw_metadata = FRONT
    if ali_reference:
        raw_metadata = FRONT.replace(
            b'xlink:href="http://creativecommons.org/licenses/by/4.0/"', b""
        ).replace(
            b"<license-p>",
            b'<license_ref xmlns="http://www.niso.org/schemas/ali/1.0/">https://creativecommons.org/licenses/by/4.0/</license_ref><license-p>',
        )
    review = parse_rights(raw_metadata, paper, "PMC123", datetime.now(UTC))
    assert review.status == "permitted"
    assert review.permission.expected_doi == paper.doi
    assert review.permission.licence == "CC-BY-4.0"
    restricted = parse_rights(
        FRONT.replace(b"licenses/by/", b"licenses/by-nc/"), paper, "PMC123", datetime.now(UTC)
    )
    assert restricted.status == "not_permitted" and restricted.permission is None
    for raw in (
        FRONT.replace(b"10.1234/test", b"10.1234/other"),
        FRONT.replace(b"<article><front>", b"<article><body>unpermitted body</body><front>"),
        b'<!DOCTYPE x [<!ENTITY a SYSTEM "file:///etc/passwd">]><x>&a;</x>',
    ):
        with pytest.raises(SourceError):
            parse_rights(raw, paper, "PMC123", datetime.now(UTC))


@pytest.mark.asyncio
async def test_rights_fetcher_route_cannot_be_used_for_full_text() -> None:
    calls = []

    async def resolver(host: str) -> tuple[str, ...]:
        return ("93.184.216.34",)

    def respond(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        assert request.headers["host"] == "pmc.ncbi.nlm.nih.gov"
        return httpx.Response(200, content=FRONT, headers={"content-type": "application/xml"})

    fetcher = SafeFetcher(transport=httpx.MockTransport(respond), resolver=resolver)
    params = {
        "verb": "GetRecord",
        "identifier": "oai:pubmedcentral.nih.gov:123",
        "metadataPrefix": "pmc_fm",
    }
    assert await fetcher.get("pmc_rights", "/api/oai/v1/mh/", params=params) == FRONT
    with pytest.raises(SourceError, match="unsupported_source_route"):
        await fetcher.get(
            "pmc_rights", "/api/oai/v1/mh/", params=params | {"metadataPrefix": "pmc"}
        )
    assert len(calls) == 1


@pytest.mark.asyncio
async def test_rights_cache_requires_live_selection_and_rejects_forged_receipt(tmp_path) -> None:
    import json
    from datetime import date

    from research_assistant.acquisition import TopicConfig, collect_metadata
    from research_assistant.adapters.rights import inspect_rights

    async def resolver(host: str) -> tuple[str, ...]:
        return ("93.184.216.34",)

    metadata = {
        "meta": {"next_cursor": None},
        "results": [
            {
                "id": "https://openalex.org/W1",
                "title": "Synthetic",
                "doi": "https://doi.org/10.1234/test",
                "abstract_inverted_index": None,
            }
        ],
    }
    calls = []

    def respond(req: httpx.Request) -> httpx.Response:
        calls.append(req)
        if req.headers["host"] == "api.openalex.org":
            return httpx.Response(200, json=metadata)
        return httpx.Response(200, content=FRONT, headers={"content-type": "application/xml"})

    fetcher = SafeFetcher(transport=httpx.MockTransport(respond), resolver=resolver)
    state = await collect_metadata(
        TopicConfig(topic="Synthetic", search="test", cutoff_date=date(2026, 10, 26)),
        tmp_path / "raw",
        limit=1,
        fetcher=fetcher,
    )
    with pytest.raises(SourceError, match="live_rights_check_required"):
        await inspect_rights(
            tmp_path, state.collection_id, "openalex:W1", "PMC123", fetcher=fetcher
        )
    assert len(calls) == 1
    review = await inspect_rights(
        tmp_path, state.collection_id, "openalex:W1", "PMC123", live=True, fetcher=fetcher
    )
    assert review.status == "permitted" and len(calls) == 2
    assert (
        await inspect_rights(
            tmp_path, state.collection_id, "openalex:W1", "PMC123", fetcher=fetcher
        )
        == review
    )
    assert len(calls) == 2
    receipt = next((tmp_path / "raw" / "rights").glob("*.json"))
    value = json.loads(receipt.read_bytes())
    value.update(status="not_permitted", permission=None)
    receipt.write_text(json.dumps(value))
    with pytest.raises(SourceError, match="rights_integrity"):
        await inspect_rights(
            tmp_path, state.collection_id, "openalex:W1", "PMC123", fetcher=fetcher
        )
    assert len(calls) == 2
    assert not (tmp_path / "state.sqlite3").exists()
