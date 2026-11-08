"""Passive selected-Fixed evidence worksheet; never generation or semantic acceptance.

Only explicit hash-bound selected preparation bundles and agent-authored drafts
are read. Output is JSON on stdout; no database, source acquisition or model IO.
"""

import argparse
import hashlib
import json
import re
from pathlib import Path
from typing import Any, Literal

from pydantic import Field

from research_assistant.comparison_manifest import (
    ComparisonAdmissionError,
    ComparisonReference,
    checked_record,
    decode,
    encoded,
    read_bound,
)
from research_assistant.contracts import (
    EvidenceItem,
    ExactText,
    FixedPaperRequest,
    Identifier,
    NonBlank,
    Record,
    Sha256,
    canonical_json,
    text_sha256,
)
from research_assistant.evidence import (
    ModelComparison,
    PackedEvidence,
    _explicit_abstract,
    validate_comparison,
)
from research_assistant.tracing import PortableRunBundle, RunProvenance, verify_bundle
from research_assistant.workflow import RunCheckpoint

BUNDLE_PATTERN = r"data/qualifications/selected-preparation-trials/[0-9a-f]{64}/bundle\.json"
DRAFT_PATTERN = r"experiments/[A-Za-z0-9._-]+/[A-Za-z0-9._-]+/draft\.json"


def workspace() -> Path:
    return Path(__file__).resolve().parents[1]


def digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


class QuoteAnchor(Record):
    passage_id: Identifier
    text: ExactText
    sha256: Sha256


class ReviewDraft(Record):
    schema_version: Literal["selected-report-review-draft-v1"]
    origin: Literal["agent_authored_review"]
    state: Literal["agent_draft_unreviewed"]
    author: NonBlank
    bundle: ComparisonReference
    finding: EvidenceItem
    quotes: tuple[QuoteAnchor, ...] = Field(min_length=1, max_length=100)


def records(
    bundle: PortableRunBundle,
) -> tuple[Any, RunProvenance, PackedEvidence, ModelComparison]:
    report = verify_bundle(bundle)
    task = bundle.task
    if (
        not isinstance(task.request, FixedPaperRequest)
        or task.request.mode != "fixed"
        or task.workflow_version != "fixed-v1"
        or task.owner_id != "local-selected-preparation"
    ):
        raise ComparisonAdmissionError("review_selected_fixed_bundle_required")
    objects = {item.digest: item.text for item in bundle.objects}
    provenance = checked_record(RunProvenance, objects[task.manifest_hash or ""].encode())
    if not task.checkpoint_hash or not provenance.packet_object_hash:
        raise ComparisonAdmissionError("review_model_context_missing")
    checkpoint = checked_record(RunCheckpoint, objects[task.checkpoint_hash].encode())
    packet = checked_record(PackedEvidence, objects[provenance.packet_object_hash].encode())
    if (
        checkpoint.task_id != task.task_id
        or checkpoint.request_hash != provenance.request_hash
        or checkpoint.configuration_hash != task.configuration_hash
        or checkpoint.code_hash != provenance.code_hash
        or checkpoint.lock_hash != provenance.lock_hash
        or checkpoint.corpus_hash != text_sha256(canonical_json(bundle.corpus))
        or checkpoint.packet != packet
        or checkpoint.generated is None
        or checkpoint.generated.prompt_hash != packet.prompt_hash
        or checkpoint.generated.response_hash != provenance.model_response_hash
        or checkpoint.generated.identity.model_dump(mode="json") != provenance.model_identity
        or checkpoint.generated.response_json != objects.get(provenance.response_object_hash or "")
        or packet.producer_id != provenance.producer_id
        or packet.request != task.request
        or tuple(p.paper_id for p in packet.papers) != task.request.paper_ids
        or tuple(h.paper.paper_id for h in checkpoint.hits) != task.request.paper_ids
        or tuple(p.passage_id for p in checkpoint.retained) != packet.candidate_ids
    ):
        raise ComparisonAdmissionError("review_context_linkage")
    retained = {p.passage_id: p for p in checkpoint.retained}
    if len(retained) != len(checkpoint.retained) or any(
        retained.get(p.passage_id) != p for p in packet.passages
    ):
        raise ComparisonAdmissionError("review_passage_linkage")
    decode(objects[provenance.response_object_hash or ""].encode())
    public = ModelComparison.model_validate_json(objects[provenance.response_object_hash or ""])
    return report, provenance, packet, public


def inspect_bundle(bundle: PortableRunBundle) -> dict[str, Any]:
    report, provenance, packet, public = records(bundle)
    wire = json.loads(packet.wire_json)
    public_json = {o.digest: o.text for o in bundle.objects}[provenance.response_object_hash or ""]
    return {
        "schema_version": "selected-report-review-inspection-v1",
        "task_id": bundle.task.task_id,
        "bundle_integrity_and_context_linkage_verified": True,
        "original_journal_and_raw_source_authentication": "not_performed",
        "question": packet.request.question,
        "request": packet.request.model_dump(mode="json"),
        "selected_paper_ids": [p.paper_id for p in packet.papers],
        "candidate_passage_ids": list(packet.candidate_ids),
        "supplied_passages": [
            {
                **p.model_dump(mode="json"),
                "evidence_level": "abstract" if _explicit_abstract(p) else p.source_type,
            }
            for p in packet.passages
        ],
        "omitted_passage_ids": list(packet.omitted_ids),
        "packing_context_gaps": list(packet.gaps),
        "system_instruction": wire["messages"][0]["content"],
        "model_format": wire["format"],
        "model_options": wire["options"],
        "public_model_output": decode(public_json.encode()),
        "original_public_model_json": public_json,
        "report": {
            "status": report.status,
            "error_code": report.error_code,
            "findings": len(report.findings),
            "citations": len(report.citations),
            "gaps": list(report.gaps),
        },
        "recorded_usage": bundle.journal_usage.model_dump(mode="json"),
        "provenance_hash": bundle.task.manifest_hash,
        "prompt_hash": packet.prompt_hash,
        "model_response_hash": provenance.model_response_hash,
        "new_execution_performed": False,
        "semantic_review": "not_performed",
        "readiness_or_acceptance_granted": False,
        "model_abstention_cause": "not_established",
    }


def check_draft(
    bundle: PortableRunBundle, reference: ComparisonReference, draft: ReviewDraft
) -> dict[str, Any]:
    draft = checked_record(ReviewDraft, canonical_json(draft).encode())
    _, _, packet, _ = records(bundle)
    if draft.bundle != reference or re.fullmatch(BUNDLE_PATTERN, reference.path) is None:
        raise ComparisonAdmissionError("review_draft_bundle_mismatch")
    anchors = {q.passage_id: q for q in draft.quotes}
    passages = {p.passage_id: p for p in packet.passages}
    if len(anchors) != len(draft.quotes) or set(anchors) != set(draft.finding.evidence_ids):
        raise ComparisonAdmissionError("review_quote_inventory")
    for key, quote in anchors.items():
        if (
            key not in passages
            or quote.text not in passages[key].text
            or text_sha256(quote.text) != quote.sha256
        ):
            raise ComparisonAdmissionError("review_exact_quote_required")
    # This existing validator resolves supplied IDs/levels. It cannot decide semantic support.
    validate_comparison(
        ModelComparison(
            completeness="partial",
            findings=(draft.finding,),
            gaps=("Agent-authored review draft; human semantic review has not been performed.",),
        ),
        packet,
        bundle.corpus,
    )
    return {
        "structural_and_exact_quote_checks": "passed",
        "draft": draft.model_dump(mode="json"),
        "semantic_review": "not_performed",
        "actual_model_evidence": False,
        "readiness_or_acceptance_granted": False,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", required=True)
    parser.add_argument("--sha256", required=True)
    parser.add_argument("--draft")
    parser.add_argument("--draft-sha256")
    args = parser.parse_args(argv)
    try:
        reference = ComparisonReference(path=args.bundle, sha256=args.sha256)
        if re.fullmatch(BUNDLE_PATTERN, reference.path) is None:
            raise ComparisonAdmissionError("review_selected_reference_required")
        if (args.draft is None) != (args.draft_sha256 is None):
            raise ComparisonAdmissionError("review_draft_hash_required")
        bundle = checked_record(PortableRunBundle, read_bound(workspace(), reference, 16777216))
        result = {"status": "inspected", "bundle": reference.model_dump(), **inspect_bundle(bundle)}
        if args.draft is not None:
            draft_reference = ComparisonReference(path=args.draft, sha256=args.draft_sha256)
            if re.fullmatch(DRAFT_PATTERN, draft_reference.path) is None:
                raise ComparisonAdmissionError("review_draft_reference_required")
            draft = checked_record(ReviewDraft, read_bound(workspace(), draft_reference, 65536))
            result["proposal"] = check_draft(bundle, reference, draft)
    except (ValueError, OSError, RuntimeError, KeyError) as error:
        print(encoded({"status": "invalid", "error": getattr(error, "code", "review_invalid")}))
        return 2
    print(encoded(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
