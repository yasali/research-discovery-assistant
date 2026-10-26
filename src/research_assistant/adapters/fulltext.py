"""Permission-recorded BioC text with original paragraph/offset locators and no XML fallback."""

import hashlib
import re
from datetime import datetime
from typing import Literal, Self

from defusedxml.ElementTree import fromstring
from pydantic import Field, model_validator

from research_assistant.adapters.records import ParsedFullText, ParsedSection
from research_assistant.adapters.sources import SourceError
from research_assistant.contracts import (
    Identifier,
    NonBlank,
    ParagraphLocator,
    Record,
    SourceSnapshot,
    normalize_doi,
    text_sha256,
)

PARSER_VERSION = "bioc-v2"


class PermittedText(Record):
    paper_id: Identifier
    version_id: Identifier
    pmc_id: str = Field(pattern=r"^PMC[1-9][0-9]*$", max_length=32)
    licence: Literal["CC0-1.0", "CC-BY-4.0", "CC-BY-3.0", "CC-BY-2.5", "CC-BY-2.0"]
    licence_url: str
    permission_evidence: NonBlank
    expected_doi: NonBlank | None = None

    @model_validator(mode="after")
    def licence_record(self) -> Self:
        suffix = self.licence.removeprefix("CC-BY-")
        expected = (
            "https://creativecommons.org/publicdomain/zero/1.0/"
            if self.licence == "CC0-1.0"
            else f"https://creativecommons.org/licenses/by/{suffix}/"
        )
        if self.licence_url != expected:
            raise ValueError("licence identifier and URL differ")
        if self.expected_doi is not None and normalize_doi(self.expected_doi) != self.expected_doi:
            raise ValueError("expected DOI must be normalized")
        return self


def parse_bioc(raw: bytes, permission: PermittedText, acquired_at: datetime) -> ParsedFullText:
    try:
        permission = PermittedText.model_validate(permission)
        if not raw or len(raw) > 20 * 1024 * 1024:
            raise ValueError("XML bound")
        # BioC emits this fixed declaration. Discard it without loading any DTD;
        # every other declaration/entity remains rejected by the safe parser.
        xml = re.sub(
            rb'\A(\s*(?:<\?xml[^>]{0,256}\?>\s*)?)<!DOCTYPE collection SYSTEM "BioC.dtd">',
            rb"\1",
            raw,
            count=1,
        )
        root = fromstring(xml, forbid_dtd=True, forbid_entities=True, forbid_external=True)
        documents = root.findall("document")
        if len(documents) != 1:
            raise ValueError("one registered article required")
        document = documents[0]
        infons = {item.attrib.get("key"): item.text for item in document.findall("infon")}
        for front in document.findall("passage"):
            fields = {item.attrib.get("key"): item.text for item in front.findall("infon")}
            if fields.get("type") != "front":
                continue
            for key in ("article-id_pmc", "article-id_doi"):
                if key in fields:
                    if key in infons and infons[key] != fields[key]:
                        raise ValueError("conflicting article identity")
                    infons[key] = fields[key]
        identity = infons.get("article-id_pmc") or document.findtext("id") or ""
        if identity.removeprefix("PMC") != permission.pmc_id.removeprefix("PMC"):
            raise ValueError("article identity differs")
        if permission.expected_doi is not None:
            if normalize_doi(infons.get("article-id_doi")) != permission.expected_doi:
                raise ValueError("article DOI differs or is absent")
        source_identity = (
            permission.paper_id + permission.version_id + hashlib.sha256(raw).hexdigest()
        )
        source_id = f"pmc:{text_sha256(source_identity)}"
        sections = []
        offsets = set()
        for passage in document.findall("passage"):
            content = passage.findtext("text")
            if content is None or not content.strip():
                continue
            offset = int(passage.findtext("offset") or "-1")
            if offset < 0 or offset in offsets:
                raise ValueError("missing or repeated source offset")
            offsets.add(offset)
            fields = {item.attrib.get("key"): item.text for item in passage.findall("infon")}
            section = fields.get("section_type") or fields.get("type") or "Unlabelled"
            sections.append(
                ParsedSection(
                    source_id=source_id,
                    source_type="full_text",
                    text=content,
                    locator=ParagraphLocator(
                        section=section, paragraph_id=f"{permission.pmc_id}:{offset}"
                    ),
                    parser_version=PARSER_VERSION,
                )
            )
        if not sections:
            raise ValueError("no usable paragraphs")
        source = SourceSnapshot(
            source_id=source_id,
            paper_id=permission.paper_id,
            version_id=permission.version_id,
            source_type="full_text",
            origin_url=(
                "https://www.ncbi.nlm.nih.gov/research/bionlp/RESTful/pmcoa.cgi/"
                f"BioC_xml/{permission.pmc_id}/unicode"
            ),
            acquired_at=acquired_at,
            status="stored",
            content_hash=hashlib.sha256(raw).hexdigest(),
            byte_count=len(raw),
            licence=permission.licence,
            permission_evidence=f"{permission.permission_evidence} ({permission.licence_url})",
            parser_version=PARSER_VERSION,
            section_coverage=tuple(
                dict.fromkeys(
                    item.locator.section
                    for item in sections
                    if isinstance(item.locator, ParagraphLocator)
                )
            ),
        )
        return ParsedFullText(source=source, sections=tuple(sections))
    except Exception as error:
        if isinstance(error, SourceError):
            raise
        raise SourceError("unusable_full_text") from None
