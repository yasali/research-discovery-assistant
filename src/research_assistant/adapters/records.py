"""Parser output before a frozen corpus identity is assigned."""

from pydantic import Field

from research_assistant.contracts import (
    ExactText,
    Identifier,
    Locator,
    NonBlank,
    PaperRecord,
    Passage,
    Record,
    SourceSnapshot,
    SourceType,
    canonical_json,
    text_sha256,
)


class ParsedSection(Record):
    source_id: Identifier
    source_type: SourceType
    locator: Locator
    text: ExactText
    parser_version: NonBlank

    def passage(self, corpus_id: str, paper_id: str, version_id: str) -> Passage:
        identity = text_sha256(f"{corpus_id}:{paper_id}:{version_id}:{canonical_json(self)}")
        return Passage(
            passage_id=f"passage:{identity}",
            corpus_id=corpus_id,
            paper_id=paper_id,
            version_id=version_id,
            source_id=self.source_id,
            source_type=self.source_type,
            locator=self.locator,
            text=self.text,
            text_hash=text_sha256(self.text),
            parser_version=self.parser_version,
        )


class NormalizedPaper(Record):
    paper: PaperRecord
    sources: tuple[SourceSnapshot, ...]
    sections: tuple[ParsedSection, ...]
    normalization_issues: tuple[NonBlank, ...] = Field(default=(), max_length=100)


class ParsedFullText(Record):
    source: SourceSnapshot
    sections: tuple[ParsedSection, ...]
