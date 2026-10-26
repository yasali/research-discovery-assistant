"""Normalize bibliographic metadata and exact reconstructed abstracts, never generated text."""

import hashlib
import json
import re
from datetime import date, datetime
from typing import Any, Literal

from research_assistant.adapters.records import NormalizedPaper, ParsedSection
from research_assistant.adapters.sources import SourceError
from research_assistant.contracts import (
    MetadataLocator,
    PaperRecord,
    ParagraphLocator,
    ProviderIdentifier,
    SourceSnapshot,
    normalize_doi,
    text_sha256,
)

PARSER_VERSION: Literal["openalex-v1"] = "openalex-v1"


def reconstruct_abstract(value: object) -> str | None:
    if value is None or value == {}:
        return None
    if not isinstance(value, dict) or len(value) > 10_000:
        raise ValueError("abstract shape")
    words: dict[int, str] = {}
    for word, positions in value.items():
        if not isinstance(word, str) or not word or not isinstance(positions, list):
            raise ValueError("abstract token")
        for position in positions:
            if type(position) is not int or not 0 <= position < 10_000 or position in words:
                raise ValueError("abstract offset")
            words[position] = word
    if not words or set(words) != set(range(max(words) + 1)):
        raise ValueError("incomplete abstract offsets")
    result = " ".join(words[index] for index in range(len(words)))
    if len(result) > 20_000:
        raise ValueError("abstract bound")
    return result


def normalize_work(work: dict[str, Any], raw_page: bytes, acquired_at: datetime) -> NormalizedPaper:
    try:
        identifier = work.get("id")
        if not isinstance(identifier, str) or not re.fullmatch(
            r"https://openalex.org/W[0-9]+", identifier
        ):
            raise ValueError("provider identity")
        provider_id = identifier.rsplit("/", 1)[1]
        paper_id = f"openalex:{provider_id}"
        raw_work = json.dumps(work, sort_keys=True, ensure_ascii=False, allow_nan=False)
        version = f"snapshot:{text_sha256(raw_work)[:24]}"
        source_prefix = text_sha256(f"{paper_id}:{version}")[:32]
        metadata_id = f"openalex:{source_prefix}:metadata"
        title = work.get("title")
        if not isinstance(title, str) or not title.strip():
            raise ValueError("missing title")
        abstract = reconstruct_abstract(work.get("abstract_inverted_index"))
        original_doi = work.get("doi")
        if original_doi is not None and not isinstance(original_doi, str):
            raise ValueError("DOI type")
        doi = normalize_doi(original_doi)
        issues = ["invalid_doi"] if original_doi is not None and doi is None else []
        published = work.get("publication_date")
        published_date = date.fromisoformat(published) if published is not None else None
        if published_date is None:
            issues.append("missing_publication_date")
        authorships = work.get("authorships", [])
        if not isinstance(authorships, list) or len(authorships) > 1000:
            raise ValueError("authorships")
        authors = tuple(item["author"]["display_name"] for item in authorships)
        source_fields: dict[str, Any] = {
            "paper_id": paper_id,
            "version_id": version,
            "origin_url": identifier,
            "acquired_at": acquired_at,
            "status": "stored",
            "content_hash": hashlib.sha256(raw_page).hexdigest(),
            "byte_count": len(raw_page),
            "parser_version": PARSER_VERSION,
        }
        sources = [
            SourceSnapshot(
                source_id=metadata_id,
                source_type="metadata",
                licence="CC0-1.0",
                permission_evidence=(
                    "OpenAlex metadata release; article full-text rights are separate"
                ),
                section_coverage=("metadata",),
                **source_fields,
            )
        ]
        sections = [
            ParsedSection(
                source_id=metadata_id,
                source_type="metadata",
                locator=MetadataLocator(field="title"),
                text=title,
                parser_version=PARSER_VERSION,
            )
        ]
        if abstract is not None:
            abstract_id = f"openalex:{source_prefix}:abstract"
            sources.append(
                SourceSnapshot(
                    source_id=abstract_id,
                    source_type="abstract",
                    section_coverage=("Abstract",),
                    **source_fields,
                )
            )
            sections.append(
                ParsedSection(
                    source_id=abstract_id,
                    source_type="abstract",
                    locator=ParagraphLocator(section="Abstract", paragraph_id="abstract"),
                    text=abstract,
                    parser_version=PARSER_VERSION,
                )
            )
        identities = [ProviderIdentifier(provider="openalex", value=identifier)]
        if doi is not None:
            identities.append(ProviderIdentifier(provider="doi", value=doi))
        paper = PaperRecord(
            paper_id=paper_id,
            version_id=version,
            provider_ids=tuple(identities),
            title=title,
            authors=authors,
            publication_date=published_date,
            article_type=work.get("type"),
            original_doi=original_doi,
            doi=doi,
            source_ids=tuple(item.source_id for item in sources),
            abstract_available=abstract is not None,
            full_text_status="unavailable",
        )
        return NormalizedPaper(
            paper=paper,
            sources=tuple(sources),
            sections=tuple(sections),
            normalization_issues=tuple(issues),
        )
    except (ValueError, TypeError, KeyError, OverflowError):
        raise SourceError("invalid_metadata") from None
