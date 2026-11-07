"""Explicit selection is trusted request input, never inferred from prose."""

import json

import pytest
from pydantic import ValidationError

from research_assistant.contracts import (
    FixedPaperRequest,
    ResearchRequest,
    canonical_json,
    read_research_request,
)


def test_default_request_keeps_historical_canonical_bytes():
    expected = (
        '{"corpus_id":"corpus:fixture","filters":{"article_types":[],'
        '"full_text_only":false,"year_from":null,"year_to":null},'
        '"mode":"fixed","question":"Synthetic question"}'
    )
    request = ResearchRequest(question="Synthetic question", corpus_id="corpus:fixture")
    assert canonical_json(request) == expected
    assert ResearchRequest.model_validate_json(expected) == request
    assert "paper_ids" not in request.model_dump(mode="json")


def test_selection_keeps_order_and_changes_request_identity():
    body = {
        "question": "Do not infer IDs from prose",
        "corpus_id": "corpus:fixture",
        "paper_ids": ["paper:B", "paper:A"],
    }
    request = read_research_request(json.dumps(body))
    assert request.paper_ids == ("paper:B", "paper:A")
    assert json.loads(canonical_json(request))["paper_ids"] == body["paper_ids"]
    assert read_research_request(canonical_json(request)) == request


@pytest.mark.parametrize(
    "ids",
    [
        ["paper:A", "paper:A"],
        [f"paper:{i}" for i in range(6)],
        ["https://example.org/x"],
        [True],
        "paper:A",
        [""],
    ],
)
def test_invalid_selection_is_rejected(ids):
    with pytest.raises(ValidationError):
        read_research_request(
            json.dumps({"question": "Synthetic", "corpus_id": "corpus:fixture", "paper_ids": ids})
        )


def test_single_cannot_silently_ignore_explicit_selection():
    with pytest.raises(ValidationError, match="paper_selection_fixed_only"):
        FixedPaperRequest(
            question="Synthetic", corpus_id="corpus:fixture", mode="single", paper_ids=("paper:A",)
        )


def test_packer_cannot_substitute_papers_for_explicit_request(sample_corpus):
    from research_assistant.evidence import EvidenceError, pack_evidence

    corpus, passages, _ = sample_corpus
    request = FixedPaperRequest(
        question="Synthetic", corpus_id=corpus.corpus_id, paper_ids=("paper:other",)
    )
    with pytest.raises(EvidenceError, match="invalid_evidence_request"):
        pack_evidence(
            request,
            corpus,
            producer_id="model:fixture",
            paper_ids=("paper:1",),
            candidate_ids=(passages[0].passage_id,),
            read_passage=lambda _: pytest.fail("substituted source was read"),
            model_tag="fixture",
        )


def test_frozen_comparison_rejects_selection_before_authority_or_io(monkeypatch):
    from research_assistant.comparison_runner import (
        ComparisonPreparationAdmission,
        build_comparison_runner,
    )

    authority = object.__new__(ComparisonPreparationAdmission)
    monkeypatch.setattr(
        ComparisonPreparationAdmission,
        "validate",
        lambda _: pytest.fail("frozen authority consulted"),
    )
    request = FixedPaperRequest(
        question="Synthetic", corpus_id="corpus:fixture", paper_ids=("paper:A",)
    )
    with pytest.raises(ValueError, match="comparison_paper_selection_not_declared"):
        build_comparison_runner(
            authority,
            arm="matched_fixed_report2048",
            slot="qualification:matched_fixed_report2048",
            request=request,
            evaluation=None,
        )
