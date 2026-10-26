"""Inspect only PMC OAI front matter; rights and registered identity precede text acquisition."""

import hashlib
import re
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal
from xml.etree.ElementTree import Element

from defusedxml.ElementTree import fromstring
from pydantic import AwareDatetime

from research_assistant.acquisition import (
    MAX_STATE_BYTES,
    CollectionCheckpoint,
    _write_atomic,
    read_raw,
    read_regular,
    write_raw,
)
from research_assistant.adapters.fulltext import PermittedText
from research_assistant.adapters.sources import SafeFetcher, SourceError
from research_assistant.contracts import (
    Identifier,
    PaperRecord,
    Record,
    Sha256,
    canonical_json,
    normalize_doi,
    text_sha256,
)
from research_assistant.corpus import collection_path

RIGHTS_PARSER_VERSION = "pmc-rights-v2"


class RightsReview(Record):
    parser_version: Literal["pmc-rights-v2"] = "pmc-rights-v2"
    paper_id: Identifier
    version_id: Identifier
    pmc_id: str
    checked_at: AwareDatetime
    raw_hash: Sha256
    status: Literal["permitted", "not_permitted"]
    permission: PermittedText | None = None
    reason: str


def _nodes(parent: Element, tag: str) -> tuple[Element, ...]:
    return tuple(item for item in parent.iter() if item.tag.rsplit("}", 1)[-1] == tag)


def parse_rights(raw: bytes, paper: PaperRecord, pmc_id: str, checked_at: datetime) -> RightsReview:
    try:
        if (
            not re.fullmatch(r"PMC[1-9][0-9]*", pmc_id)
            or not paper.doi
            or len(raw) > 4 * 1024 * 1024
        ):
            raise ValueError("rights input")
        root = fromstring(raw, forbid_dtd=True, forbid_entities=True, forbid_external=True)
        articles = _nodes(root, "article")
        if len(articles) != 1 or _nodes(root, "body") or _nodes(root, "error"):
            raise ValueError("one metadata-only article required")
        identifiers = {"".join(item.itertext()).strip() for item in _nodes(root, "identifier")}
        if identifiers != {f"oai:pubmedcentral.nih.gov:{pmc_id[3:]}"}:
            raise ValueError("OAI identity")
        article = articles[0]
        ids = _nodes(article, "article-id")
        dois = {normalize_doi(item.text) for item in ids if item.get("pub-id-type") == "doi"}
        pmcs = {
            str(item.text).removeprefix("PMC")
            for item in ids
            if item.get("pub-id-type") in {"pmc", "pmcid"}
        }
        if dois != {paper.doi} or pmcs != {pmc_id[3:]}:
            raise ValueError("article identity")
        urls = set()
        statements = []
        for licence in _nodes(article, "license"):
            statements.append(" ".join(" ".join(licence.itertext()).split()))
            for reference in _nodes(licence, "license_ref"):
                value = "".join(reference.itertext()).strip()
                if value.startswith(
                    ("http://creativecommons.org/", "https://creativecommons.org/")
                ):
                    urls.add(value.replace("http://", "https://", 1).rstrip("/") + "/")
            for item in licence.iter():
                for key, value in item.attrib.items():
                    if key.rsplit("}", 1)[-1] == "href" and value.startswith(
                        ("http://creativecommons.org/", "https://creativecommons.org/")
                    ):
                        urls.add(value.replace("http://", "https://", 1).rstrip("/") + "/")
        allowed = {
            f"https://creativecommons.org/licenses/by/{version}/": f"CC-BY-{version}"
            for version in ("4.0", "3.0", "2.5", "2.0")
        }
        allowed["https://creativecommons.org/publicdomain/zero/1.0/"] = "CC0-1.0"
        digest = hashlib.sha256(raw).hexdigest()
        permission = None
        if len(urls) == 1 and urls <= allowed.keys() and statements:
            url = next(iter(urls))
            permission = PermittedText.model_validate(
                {
                    "paper_id": paper.paper_id,
                    "version_id": paper.version_id,
                    "pmc_id": pmc_id,
                    "licence": allowed[url],
                    "licence_url": url,
                    "expected_doi": paper.doi,
                    "permission_evidence": (
                        f"PMC OAI front matter checked {checked_at.isoformat()}; SHA-256 {digest}. "
                        + " ".join(statements)[:1600]
                        + " Attribution: retain registered authors/title/DOI and licence link. "
                        "Identify BioC paragraph extraction; images and supplements excluded; "
                        "third-party exceptions remain applicable."
                    ),
                }
            )
        return RightsReview(
            paper_id=paper.paper_id,
            version_id=paper.version_id,
            pmc_id=pmc_id,
            checked_at=checked_at,
            raw_hash=digest,
            permission=permission,
            status="permitted" if permission else "not_permitted",
            reason="recorded_supported_licence" if permission else "missing_or_unsupported_licence",
        )
    except (ValueError, TypeError, AttributeError):
        raise SourceError("invalid_rights_metadata") from None
    except Exception:
        raise SourceError("invalid_rights_metadata") from None


async def inspect_rights(
    data_dir: Path,
    collection_id: str,
    paper_id: str,
    pmc_id: str,
    *,
    live: bool = False,
    fetcher: SafeFetcher | None = None,
) -> RightsReview:
    try:
        state = CollectionCheckpoint.model_validate_json(
            read_regular(
                collection_path(data_dir, collection_id) / "collection.json", MAX_STATE_BYTES
            )
        )
    except ValueError:
        raise SourceError("cache_integrity") from None
    if state.collection_id != collection_id or state.status not in {"complete", "partial"}:
        raise SourceError("collection_not_ready")
    paper = next((item.paper for item in state.records if item.paper.paper_id == paper_id), None)
    if paper is None or not re.fullmatch(r"PMC[1-9][0-9]*", pmc_id):
        raise SourceError("unregistered_rights_request")
    key = text_sha256(canonical_json(paper) + pmc_id + RIGHTS_PARSER_VERSION)
    directory = data_dir / "raw" / "rights"
    receipt = directory / f"{key}.json"
    if receipt.exists():
        try:
            review = RightsReview.model_validate_json(read_regular(receipt, 65_536))
        except ValueError:
            raise SourceError("rights_integrity") from None
        if (review.paper_id, review.version_id, review.pmc_id) != (
            paper_id,
            paper.version_id,
            pmc_id,
        ):
            raise SourceError("rights_integrity")
        # Reparse originals so a receipt cannot invent rights or mismatch its raw bytes.
        raw = read_raw(directory, review.raw_hash)
        if parse_rights(raw, paper, pmc_id, review.checked_at) != review:
            raise SourceError("rights_integrity")
        return review
    if not live:
        raise SourceError("live_rights_check_required")
    raw = await (fetcher or SafeFetcher()).get(
        "pmc_rights",
        "/api/oai/v1/mh/",
        params={
            "verb": "GetRecord",
            "identifier": f"oai:pubmedcentral.nih.gov:{pmc_id[3:]}",
            "metadataPrefix": "pmc_fm",
        },
    )
    write_raw(directory, raw)
    review = parse_rights(raw, paper, pmc_id, datetime.now(UTC))
    _write_atomic(receipt, canonical_json(review).encode(), immutable=True)
    return review
