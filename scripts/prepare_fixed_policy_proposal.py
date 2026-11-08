"""Offline one-variable Fixed report-policy proposal; no execution action exists.

Reads explicit hash-bound review context and pinned local tokenizer assets.
Emits a proposal to stdout. No database, provisioning, network or model IO.
"""

import argparse
import copy
import hashlib
import re
import runpy
from pathlib import Path
from typing import Any, Literal

from pydantic import Field

from research_assistant.acquisition import read_regular
from research_assistant.adapters.tokenizer import QwenCounter
from research_assistant.code_identity import default_model_profile, lock_hash, package_hash
from research_assistant.comparison_manifest import (
    ComparisonAdmissionError,
    ComparisonReference,
    checked_record,
    decode,
    encoded,
    read_bound,
)
from research_assistant.config import Settings
from research_assistant.contracts import (
    NonBlank,
    Record,
    RootLimits,
    Sha256,
    canonical_json,
    text_sha256,
)
from research_assistant.evidence import SYSTEM_INSTRUCTION, ModelComparison, PackedEvidence

POLICY_ADDITION = (
    " When supplied passages support a limited finding, include that finding with its supplied "
    "passage IDs before listing missing context. Missing dimensions do not preclude a narrower "
    "supported finding. If no supported finding is possible, return insufficient with explicit "
    "gaps. Never invent claims or values merely to satisfy this instruction."
)


def workspace() -> Path:
    return Path(__file__).resolve().parents[1]


def digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


REVIEW = runpy.run_path(str(Path(__file__).resolve().parent / "inspect_selected_report.py"))


class ContinuationReceipt(Record):
    schema_version: Literal["fixed-policy-continuation-v1"]
    user_message: NonBlank
    context: ComparisonReference
    draft: ComparisonReference
    source_quote_hashes: tuple[Sha256, ...] = Field(min_length=1, max_length=100)
    scope: Literal["offline_proposal_preparation"]
    semantic_verdict: Literal["not_explicitly_stated"]
    generation_authorized: Literal[False]


class ProposalBasis(Record):
    schema_version: Literal["fixed-policy-basis-v1"]
    bundle: ComparisonReference
    draft: ComparisonReference
    context: ComparisonReference
    approval: ComparisonReference
    counter_profile: ComparisonReference
    settings: Settings
    code_hash: Sha256
    lock_hash: Sha256


def changed_paths(left: Any, right: Any, prefix: str = "") -> list[str]:
    if type(left) is not type(right):
        return [prefix]
    if isinstance(left, dict):
        if left.keys() != right.keys():
            return [prefix]
        return [
            path
            for key in sorted(left)
            for path in changed_paths(left[key], right[key], f"{prefix}.{key}".strip("."))
        ]
    if isinstance(left, list):
        if len(left) != len(right):
            return [prefix]
        return [
            path
            for i, (a, b) in enumerate(zip(left, right, strict=True))
            for path in changed_paths(a, b, f"{prefix}.{i}".strip("."))
        ]
    return [] if left == right else [prefix]


def paired_wires(control: str) -> tuple[str, list[str]]:
    body = decode(control.encode())
    if (
        not isinstance(body, dict)
        or set(body) != {"model", "messages", "format", "options", "stream", "think"}
        or encoded(body) != control
        or body["stream"] is not False
        or body["think"] is not False
        or body["format"] != ModelComparison.model_json_schema()
        or len(body["messages"]) != 2
        or [m["role"] for m in body["messages"]] != ["system", "user"]
        or body["messages"][0]["content"] != SYSTEM_INSTRUCTION
        or body["options"] != {"temperature": 0, "seed": 0, "num_predict": 2048, "num_ctx": 24000}
    ):
        raise ComparisonAdmissionError("policy_control_wire_contract")
    candidate = copy.deepcopy(body)
    candidate["messages"][0]["content"] += POLICY_ADDITION
    paths = changed_paths(body, candidate)
    if paths != ["messages.0.content"]:
        raise ComparisonAdmissionError("policy_single_variable_required")
    return encoded(candidate), paths


def prepare_proposal(
    basis: ProposalBasis, receipt: ContinuationReceipt, bundle: Any, draft: Any, counter: Any
) -> dict[str, Any]:
    basis = checked_record(ProposalBasis, canonical_json(basis).encode())
    receipt = checked_record(ContinuationReceipt, canonical_json(receipt).encode())
    if (
        receipt.context != basis.context
        or receipt.draft != basis.draft
        or receipt.source_quote_hashes != tuple(q.sha256 for q in draft.quotes)
        or digest(canonical_json(receipt).encode()) != basis.approval.sha256
        or digest(canonical_json(draft).encode()) != basis.draft.sha256
        or (basis.code_hash, basis.lock_hash) != (package_hash(), lock_hash())
    ):
        raise ComparisonAdmissionError("policy_basis_scope_changed")
    REVIEW["check_draft"](bundle, basis.bundle, draft)
    _, provenance, packet, _ = REVIEW["records"](bundle)
    if (
        provenance.code_hash != basis.code_hash
        or provenance.lock_hash != basis.lock_hash
        or counter.profile_hash != provenance.counter_profile_hash
        or counter.name != packet.count_method
        or counter.exact != packet.counting_exact
        or (counter.model_tag, counter.expected_digest)
        != (basis.settings.model_tag, basis.settings.expected_model_digest)
        or packet.model_tag != basis.settings.model_tag
    ):
        raise ComparisonAdmissionError("policy_counter_or_model_changed")
    counter.validate_assets()
    control = packet.wire_json
    candidate, paths = paired_wires(control)
    control_count, candidate_count = counter.count(control), counter.count(candidate)
    limits = RootLimits()
    if (
        control_count != packet.input_tokens
        or max(control_count, candidate_count) > min(packet.input_limit, limits.max_input_tokens)
        or max(control_count, candidate_count) + packet.output_limit > 24000
        or packet.output_limit != 2048
    ):
        raise ComparisonAdmissionError("policy_count_or_ceiling")
    # Candidate is deliberately outside today's packet contract, never dispatched around it.
    attempted = packet.model_dump(mode="json") | {
        "wire_json": candidate,
        "prompt_hash": text_sha256(candidate),
        "input_tokens": candidate_count,
    }
    try:
        PackedEvidence.model_validate_json(encoded(attempted))
    except ValueError:
        rejected = True
    else:
        raise ComparisonAdmissionError("policy_current_contract_unexpectedly_accepts")
    return {
        "schema_version": "fixed-report-policy-proposal-v1",
        "purpose": "offline_review_only_not_an_execution_declaration",
        "basis": basis.model_dump(mode="json"),
        "user_instruction": receipt.user_message,
        "authorization_scope": receipt.scope,
        "semantic_verdict": receipt.semantic_verdict,
        "captured_task_id_read_only": bundle.task.task_id,
        "control_wire": control,
        "control_sha256": text_sha256(control),
        "candidate_wire": candidate,
        "candidate_sha256": text_sha256(candidate),
        "policy_addition": POLICY_ADDITION,
        "changed_paths": paths,
        "counter_profile_hash": counter.profile_hash,
        "counter_method": counter.name,
        "counting_exact": counter.exact,
        "count_label": "local_schema_guard_estimate_not_provider_usage_or_candidate_qualification",
        "control_input_estimate": control_count,
        "candidate_input_estimate": candidate_count,
        "input_estimate_delta": candidate_count - control_count,
        "requested_output_tokens": 2048,
        "wire_context_tokens": 24000,
        "root_limits": limits.model_dump(mode="json"),
        "current_packet_contract_rejects_candidate": rejected,
        "generation_authorized": False,
        "candidate_qualified": False,
        "new_execution_performed": False,
        "readiness_comparison_scientific_learning_acceptance": False,
        "model_abstention_cause_or_future_success": "not_established",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--basis", required=True)
    parser.add_argument("--sha256", required=True)
    args = parser.parse_args(argv)
    try:
        reference = ComparisonReference(path=args.basis, sha256=args.sha256)
        if (
            re.fullmatch(r"experiments/[A-Za-z0-9._-]+/[A-Za-z0-9._-]+/basis\.json", reference.path)
            is None
        ):
            raise ComparisonAdmissionError("policy_basis_reference_required")
        basis = checked_record(ProposalBasis, read_bound(workspace(), reference, 65536))
        if (
            re.fullmatch(REVIEW["BUNDLE_PATTERN"], basis.bundle.path) is None
            or re.fullmatch(REVIEW["DRAFT_PATTERN"], basis.draft.path) is None
            or basis.context.path != "docs/selected-report-source-review.md"
            or re.fullmatch(
                r"experiments/[A-Za-z0-9._-]+/[A-Za-z0-9._-]+/continuation\.json",
                basis.approval.path,
            )
            is None
            or basis.counter_profile.path != "configs/model-profile.json"
            or basis.settings.data_dir.resolve() != (workspace() / "data").resolve()
        ):
            raise ComparisonAdmissionError("policy_input_reference_required")
        read_bound(workspace(), basis.context, 65536)
        receipt = checked_record(
            ContinuationReceipt, read_bound(workspace(), basis.approval, 65536)
        )
        draft = checked_record(REVIEW["ReviewDraft"], read_bound(workspace(), basis.draft, 65536))
        bundle = checked_record(
            REVIEW["PortableRunBundle"], read_bound(workspace(), basis.bundle, 16777216)
        )
        profile = read_bound(workspace(), basis.counter_profile, 65536)
        if profile != read_regular(default_model_profile(), 65536):
            raise ComparisonAdmissionError("policy_current_profile_changed")
        counter = QwenCounter(basis.settings.data_dir, default_model_profile())
        result = prepare_proposal(basis, receipt, bundle, draft, counter)
    except (ValueError, RuntimeError, OSError, KeyError, TypeError) as error:
        print(
            encoded(
                {"status": "invalid", "error": getattr(error, "code", "policy_proposal_invalid")}
            )
        )
        return 2
    print(encoded({"status": "prepared_not_executable", **result}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
