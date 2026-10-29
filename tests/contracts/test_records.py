"""Synthetic contract fixtures; these are not collected papers or quality labels."""

import json
from datetime import UTC, date, datetime, timedelta
from typing import Any

import pytest
from pydantic import ValidationError

from research_assistant.contracts import (
    Citation,
    CorpusManifest,
    EvidenceItem,
    PaperRecord,
    ParagraphLocator,
    Passage,
    ResearchReport,
    ResearchRequest,
    RootLimits,
    SourceSnapshot,
    TaskRecord,
    ToolResult,
    canonical_json,
    text_sha256,
)

NOW = datetime(2026, 10, 26, 12, tzinfo=UTC)


def source(**changes: Any) -> SourceSnapshot:
    values: dict[str, Any] = {
        "source_id": "source:1",
        "paper_id": "paper:1",
        "version_id": "v1",
        "source_type": "full_text",
        "origin_url": "https://example.org/papers/1",
        "acquired_at": NOW,
        "status": "stored",
        "content_hash": text_sha256("synthetic source bytes"),
        "byte_count": 22,
        "licence": "CC-BY-4.0",
        "permission_evidence": "Synthetic fixture permission record",
        "parser_version": "fixture-v1",
        "section_coverage": ("Methods",),
    }
    return SourceSnapshot.model_validate(values | changes)


def paper(**changes: Any) -> PaperRecord:
    values: dict[str, Any] = {
        "paper_id": "paper:1",
        "version_id": "v1",
        "title": "Synthetic evaluation fixture",
        "authors": ("Fixture Author",),
        "publication_date": date(2026, 1, 1),
        "original_doi": "https://doi.org/10.1234/EXAMPLE",
        "doi": "10.1234/example",
        "source_ids": ("source:1",),
        "full_text_status": "stored",
    }
    return PaperRecord.model_validate(values | changes)


def passage(**changes: Any) -> Passage:
    values: dict[str, Any] = {
        "passage_id": "passage:1",
        "corpus_id": "corpus:1",
        "paper_id": "paper:1",
        "version_id": "v1",
        "source_id": "source:1",
        "source_type": "full_text",
        "locator": ParagraphLocator(section="Methods", paragraph_id="p1"),
        "text": "  Exact synthetic passage.\n",
        "text_hash": text_sha256("  Exact synthetic passage.\n"),
        "parser_version": "fixture-v1",
    }
    return Passage.model_validate(values | changes)


def manifest(**changes: Any) -> CorpusManifest:
    values: dict[str, Any] = {
        "corpus_id": "corpus:1",
        "created_at": NOW,
        "topic": "Synthetic contract cases",
        "cutoff_date": date(2026, 10, 26),
        "papers": (paper(),),
        "sources": (source(),),
        "parser_versions": ("fixture-v1",),
        "configuration_hash": text_sha256("fixture configuration"),
    }
    return CorpusManifest.model_validate(values | changes)


def citation(**changes: Any) -> Citation:
    item = passage()
    values = item.model_dump(exclude={"text", "parser_version"})
    values.update(
        excerpt=item.text,
        producer_id="producer:1",
        source_url="https://example.org/papers/1",
    )
    return Citation.model_validate(values | changes)


def report(**changes: Any) -> ResearchReport:
    values: dict[str, Any] = {
        "task_id": "task:1",
        "corpus_id": "corpus:1",
        "trace_id": "trace:1",
        "status": "completed",
        "completeness": "complete",
        "findings": (
            EvidenceItem(
                claim="Synthetic claim for membership validation only",
                evidence_ids=("passage:1",),
                level="full_text",
            ),
        ),
        "citations": (citation(),),
        "corpus_date": date(2026, 10, 26),
        "run_manifest_hash": text_sha256("fixture run"),
    }
    return ResearchReport.model_validate(values | changes)


def test_records_round_trip_as_json_without_changing_exact_text() -> None:
    for record in (source(), paper(), passage(), manifest(), citation(), report()):
        encoded = canonical_json(record)
        assert type(record).model_validate_json(encoded) == record
        assert json.loads(encoded) == json.loads(record.model_dump_json())
    assert passage().text == "  Exact synthetic passage.\n"


@pytest.mark.parametrize(
    "changes", [{"owner_id": "other"}, {"ledger_id": "other"}, {"mode": "coordinate"}]
)
def test_public_request_cannot_choose_host_identity_or_future_modes(
    changes: dict[str, Any],
) -> None:
    with pytest.raises(ValidationError):
        ResearchRequest.model_validate(
            {"question": "Compare evaluation methods", "corpus_id": "corpus:1"} | changes
        )


@pytest.mark.parametrize("question", [" ", "a" * 2001, True])
def test_invalid_questions_are_rejected(question: Any) -> None:
    with pytest.raises(ValidationError):
        ResearchRequest.model_validate({"question": question, "corpus_id": "corpus:1"})


@pytest.mark.parametrize(
    "changes",
    [
        {"licence": None},
        {"permission_evidence": None},
        {"content_hash": None},
        {"byte_count": -1},
        {"origin_url": "http://user:secret@example.org/paper"},
        {"origin_url": "https://example.org/paper?api_key=secret"},
        {"acquired_at": NOW.replace(tzinfo=None)},
    ],
)
def test_stored_full_text_requires_permission_and_safe_provenance(changes: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        source(**changes)


def test_invalid_doi_is_retained_without_becoming_a_canonical_identity() -> None:
    record = paper(original_doi="unparseable provider DOI", doi=None)
    assert record.original_doi == "unparseable provider DOI"
    assert record.doi is None
    with pytest.raises(ValidationError):
        paper(doi="10.1234/different")


@pytest.mark.parametrize(
    "changes",
    [
        {"text": "changed source text"},
        {"text_hash": "bad-hash"},
        {"locator": {"kind": "page_span", "page": 0, "start": 0, "end": 8}},
        {"locator": {"kind": "page_span", "page": 1, "start": 8, "end": 4}},
        {"locator": {"kind": "paragraph", "section": "Methods", "paragraph_id": "p1", "page": 1}},
        {"locator": {"kind": "metadata", "field": "title"}},
    ],
)
def test_passages_preserve_hashes_and_honest_locators(changes: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        passage(**changes)


def test_manifest_rejects_duplicate_or_wrong_version_sources() -> None:
    for changes in [
        {"papers": (paper(), paper())},
        {"sources": (source(), source())},
        {"sources": (source(version_id="v2"),)},
        {"sources": ()},
    ]:
        with pytest.raises(ValidationError):
            manifest(**changes)


def test_unavailable_is_not_an_ok_payload_or_a_hidden_retry() -> None:
    result = ToolResult[PaperRecord](
        operation_id="op:1", corpus_id="corpus:1", status="unavailable", code="missing_text"
    )
    assert result.payload is None
    for values in [
        {"status": "ok"},
        {"status": "fatal_error", "payload": paper(), "code": "bad"},
        {"status": "retryable_error"},
    ]:
        with pytest.raises(ValidationError):
            ToolResult[PaperRecord].model_validate(
                {"operation_id": "op:1", "corpus_id": "corpus:1"} | values
            )


def test_manifest_badges_cutoff_and_reused_instances_are_checked() -> None:
    for changes in [
        {"papers": (paper(full_text_status="unavailable"),)},
        {"papers": (paper(abstract_available=True),)},
        {"papers": (paper(publication_date=date(2027, 1, 1)),)},
        {"parser_versions": ()},
        {"papers": (paper().model_copy(update={"title": True}),)},
    ]:
        with pytest.raises(ValidationError):
            manifest(**changes)


def test_abstract_cannot_be_relabelled_as_full_text_in_a_report() -> None:
    with pytest.raises(ValidationError):
        report(citations=(citation(source_type="abstract"),))


def test_report_requires_citation_membership_and_honest_completeness() -> None:
    for changes in [
        {"citations": ()},
        {"citations": (citation(corpus_id="other:corpus"),)},
        {"citations": (citation(), citation())},
        {"findings": (), "citations": ()},
        {"completeness": "insufficient"},
        {"status": "partial", "completeness": "partial", "gaps": ()},
    ]:
        with pytest.raises(ValidationError):
            report(**changes)
    partial = report(
        status="partial",
        completeness="insufficient",
        findings=(),
        citations=(),
        gaps=("No methods",),
    )
    assert partial.status == "partial"


def test_schema_consistency_does_not_claim_semantic_support() -> None:
    # A schema cannot decide whether a passage supports a plausible-looking claim.
    unverified = report(
        findings=(
            EvidenceItem(
                claim="Unsupported synthetic claim", evidence_ids=("passage:1",), level="full_text"
            ),
        )
    )
    assert unverified.findings[0].claim == "Unsupported synthetic claim"


def test_task_deadline_and_administrative_limits_are_typed() -> None:
    request = ResearchRequest(question="Compare reproducibility", corpus_id="corpus:1")
    task = TaskRecord(
        task_id="task:1",
        owner_id="owner:1",
        request=request,
        created_at=NOW,
        deadline_at=NOW + timedelta(seconds=120),
        configuration_hash=text_sha256("config"),
    )
    assert task.limits.max_tool_attempts == 12
    for values in [
        {"max_tool_attempts": True},
        {"max_input_tokens": -1},
        {"deadline_seconds": float("inf")},
    ]:
        with pytest.raises(ValidationError):
            RootLimits.model_validate(values)
    with pytest.raises(ValidationError):
        TaskRecord.model_validate(task.model_dump() | {"deadline_at": NOW - timedelta(seconds=1)})
