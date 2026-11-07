"""Read-only Fixed trial coverage inspection; never execution, readiness or source review.

Reads one explicitly hash-bound portable bundle and writes metadata to stdout only.
Literal registered-ID mentions are observations, not interpreted user intent.
"""

import argparse
import hashlib
import re
from pathlib import Path
from typing import Any

from research_assistant.comparison_manifest import (
    ComparisonAdmissionError,
    ComparisonReference,
    checked_record,
    encoded,
    read_bound,
)
from research_assistant.contracts import canonical_json, text_sha256
from research_assistant.evidence import PackedEvidence
from research_assistant.tracing import PortableRunBundle, RunProvenance, verify_bundle
from research_assistant.workflow import RunCheckpoint


def workspace() -> Path:
    return Path(__file__).resolve().parents[1]


def digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def coverage_mentions(
    question: str,
    registered: tuple[str, ...],
    ranked: tuple[str, ...],
    selected: tuple[str, ...],
    retained: dict[str, str],
    candidates: tuple[str, ...],
    supplied: tuple[str, ...],
) -> list[dict[str, Any]]:
    if (
        any(
            len(set(items)) != len(items)
            for items in (registered, ranked, selected, candidates, supplied)
        )
        or not set(ranked) <= set(registered)
        or not set(selected) <= set(ranked)
        or not set(retained.values()) <= set(selected)
        or not set(candidates) <= retained.keys()
        or not set(supplied) <= set(candidates)
    ):
        raise ComparisonAdmissionError("coverage_inventory_invalid")
    rows = []
    for paper in registered:
        # This deliberately does not parse negation, intent or source instructions.
        if (
            re.search(r"(?<![\w:.-])" + re.escape(paper) + r"(?![\w:-]|\.[\w:.-])", question)
            is None
        ):
            continue
        kept = {key for key, owner in retained.items() if owner == paper}
        candidate = kept & set(candidates)
        present = candidate & set(supplied)
        if paper not in ranked:
            stage = "not_in_ranked_hits"
        elif paper not in selected:
            stage = "outside_selected_papers"
        elif not kept:
            stage = "no_retained_passages"
        elif not candidate:
            stage = "not_in_packing_candidates"
        elif not present:
            stage = "omitted_from_prompt"
        else:
            stage = "supplied_to_model"
        rows.append(
            {
                "paper_id": paper,
                "rank": ranked.index(paper) + 1 if paper in ranked else None,
                "selected": paper in selected,
                "retained_passages": len(kept),
                "candidate_passages": len(candidate),
                "supplied_passages": len(present),
                "omitted_passages": len(candidate - present),
                "coverage_stage": stage,
            }
        )
    return rows


def inspect_bundle(bundle: PortableRunBundle) -> dict[str, Any]:
    report = verify_bundle(bundle)
    task = bundle.task
    if task.request.mode != "fixed" or task.workflow_version != "fixed-v1":
        raise ComparisonAdmissionError("coverage_fixed_bundle_required")
    objects = {o.digest: o.text for o in bundle.objects}
    provenance = checked_record(RunProvenance, objects[task.manifest_hash or ""].encode())
    if not task.checkpoint_hash or not provenance.packet_object_hash:
        raise ComparisonAdmissionError("coverage_evidence_missing")
    checkpoint = checked_record(RunCheckpoint, objects[task.checkpoint_hash].encode())
    packet = checked_record(PackedEvidence, objects[provenance.packet_object_hash].encode())
    papers = {p.paper_id: p for p in bundle.corpus.papers}
    sources = {s.source_id: s for s in bundle.corpus.sources}
    ranked = tuple(h.paper.paper_id for h in checkpoint.hits)
    selected = tuple(p.paper_id for p in packet.papers)
    retained = {p.passage_id: p for p in checkpoint.retained}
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
        or selected != ranked[:5]
        or len(retained) != len(checkpoint.retained)
        or any(papers.get(h.paper.paper_id) != h.paper for h in checkpoint.hits)
        or any(papers.get(p.paper_id) != p for p in packet.papers)
        or any(retained.get(p.passage_id) != p for p in packet.passages)
    ):
        raise ComparisonAdmissionError("coverage_record_linkage")
    for passage in checkpoint.retained:
        source = sources.get(passage.source_id)
        paper = papers.get(passage.paper_id)
        if (
            source is None
            or paper is None
            or source.status != "stored"
            or passage.corpus_id != bundle.corpus.corpus_id
            or source.source_id not in paper.source_ids
            or (passage.paper_id, passage.version_id, passage.source_type, passage.parser_version)
            != (source.paper_id, source.version_id, source.source_type, source.parser_version)
        ):
            raise ComparisonAdmissionError("coverage_record_linkage")
    return {
        "schema_version": "preparation-coverage-inspection-v1",
        "task_id": task.task_id,
        "bundle_integrity_verified": True,
        "checkpoint_and_packet_linkage_verified": True,
        "original_journal_and_raw_source_authentication": "not_performed",
        "current_readiness_or_acceptance_granted": False,
        "literal_mentions_are_not_semantic_intent_or_authority": True,
        "ranked_papers": list(ranked),
        "selected_papers": list(selected),
        "candidate_passages": len(packet.candidate_ids),
        "supplied_passages": len(packet.passages),
        "omitted_passages": len(packet.omitted_ids),
        "mentioned_registered_papers": coverage_mentions(
            task.request.question,
            tuple(papers),
            ranked,
            selected,
            {key: p.paper_id for key, p in retained.items()},
            packet.candidate_ids,
            tuple(p.passage_id for p in packet.passages),
        ),
        "report": {
            "completeness": report.completeness,
            "error_code": report.error_code,
            "findings": len(report.findings),
            "citations": len(report.citations),
        },
        "model_abstention_cause": "not_established",
        "semantic_source_review": "not_performed",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", required=True)
    parser.add_argument("--sha256", required=True)
    args = parser.parse_args(argv)
    try:
        reference = ComparisonReference(path=args.bundle, sha256=args.sha256)
        if (
            re.fullmatch(
                r"data/qualifications/supported-comparison-trials/[0-9a-f]{64}/bundle\.json",
                reference.path,
            )
            is None
        ):
            raise ComparisonAdmissionError("coverage_preparation_reference_required")
        bundle = checked_record(PortableRunBundle, read_bound(workspace(), reference, 16_777_216))
        result = {
            "status": "inspected",
            "bundle_sha256": reference.sha256,
            **inspect_bundle(bundle),
        }
    except (ValueError, OSError, RuntimeError, KeyError) as error:
        print(encoded({"status": "invalid", "error": getattr(error, "code", "coverage_invalid")}))
        return 2
    print(encoded(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
