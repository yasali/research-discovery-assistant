"""Checkout-only prospective comparison tooling. No model, task or execution operation."""

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any

from research_assistant.acquisition import _json_object, _reject_constant, read_regular
from research_assistant.adapters.sources import SourceError
from research_assistant.code_identity import lock_hash, package_hash
from research_assistant.investigate_comparison import PARENT_HASH
from research_assistant.single_readiness import public_single_recipe

ROOT = Path(__file__).resolve().parents[1]
DIRECTORY = Path("experiments/supported-comparison-proposals")
MAXIMUM = 131_072


class ProposalError(ValueError):
    """A bounded design-input error, without raw paths or source contents."""


def digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def encode(body: Any) -> bytes:
    return json.dumps(
        body, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False
    ).encode()


def _hash(value: Any) -> str:
    if not isinstance(value, str) or re.fullmatch(r"[a-f0-9]{64}", value) is None:
        raise ProposalError("proposal_reference_hash")
    return value


def _parent(root: Path) -> dict[str, Any]:
    path = root / "configs/investigate-development.json"
    if path.resolve() != path.absolute():
        raise ProposalError("proposal_parent_path")
    raw = read_regular(path, MAXIMUM)
    if digest(raw) != PARENT_HASH:
        raise ProposalError("proposal_parent_changed")
    body = json.loads(raw, object_pairs_hook=_json_object, parse_constant=_reject_constant)
    if not isinstance(body, dict):
        raise ProposalError("proposal_parent_invalid")
    return body


def _body(root: Path, code: str, lock: str, planner: str) -> dict[str, Any]:
    parent = _parent(root)
    context, change = parent["frozen_context"], parent["one_variable"]
    recipe = public_single_recipe()
    if (recipe.corpus_id, recipe.corpus_hash) != (context["corpus_id"], context["corpus_hash"]):
        raise ProposalError("proposal_corpus_mismatch")
    fixed, single, variant = "matched_fixed_report2048", "single_required_gaps", "single_variant"
    order = []
    for index, task in enumerate(parent["tasks"]):
        for arm in (fixed, single) if index % 2 == 0 else (single, fixed):
            order.append((arm, task["task_id"]))
    order.extend((variant, task["task_id"]) for task in parent["tasks"])
    return {
        "schema_version": "supported-comparison-proposal-v1",
        "purpose": "prospective_design_only",
        "execution_authorized": False,
        "execution_supported": False,
        "legacy_parent_hash": PARENT_HASH,
        "legacy_plan_disposition": "preserved_unexecuted_not_replaced_or_accepted",
        "reference_application_hash": _hash(code),
        "reference_lock_hash": _hash(lock),
        "reference_planner_hash": _hash(planner),
        "reference_identity_scope": "preparation_reference_not_execution_qualification",
        "reference_public_recipe_hash": recipe.identity_hash,
        "corpus_id": recipe.corpus_id,
        "corpus_hash": recipe.corpus_hash,
        "expected_model": context["expected_model"],
        "model_options": {"temperature": 0, "seed": 0, "num_ctx": 24000},
        "stream": False,
        "think": False,
        "allocation": {"action_selection": 512, "report_synthesis": 2048},
        "allocation_interpretation": "common_role_policy_not_identical_options_for_every_call",
        "root_limits": context["root_limits"],
        "fixed_behavior": "deterministic_lookup_then_at_most_one_report_call",
        "single_behavior": "bounded_native_actions_then_required_gap_synthesis",
        "description_delta": {
            "tool": change["tool"],
            "json_pointer": change["json_pointer"],
            "baseline": change["baseline"],
            "replacement": change["variant"],
            "application": "research_description_only_finish_schema_and_allocations_unchanged",
        },
        "tasks": [
            {key: task[key] for key in ("task_id", "question", "completion_criteria")}
            for task in parent["tasks"]
        ],
        "planned_slots": [
            {"slot": f"proposal-v1:{arm}:{task}:1", "status": "not_started", "root_id": None}
            for arm, task in order
        ],
        "research_envelope": parent["schedule"]["maximum_research_envelope"],
        "concurrent_roots": 1,
        "preparation_accounting": "separate_prospective_declaration_required_no_calls_authorized",
        "qualification_manifest": None,
        "execution_manifest": None,
        "human_records": None,
        "cache_source_records": None,
        "actual_results": None,
        "claim_task_reviews": None,
        "limitations": [
            "Configured-system comparison; prompt/schema/routing differences are disclosed.",
            "No causal framework-quality or latency claim from equal root ceilings.",
            "Historical failures and unknown usage remain unchanged.",
            "Blanket approval supplies no learner prediction or semantic review.",
        ],
        "requires_implementation": [
            "trusted_fixed_report2048_binding_without_changing_default_or_legacy512",
            "conditional_description_variant_binding_counting_and_exact_delta",
            "distinct_qualification_and_original_journal_linkage_for_each_arm",
            "separate_prospective_manifest_admission_and_scope_bound_recovery",
            "original_ledger_reservations_deadlines_unknown_usage_and_one_shot_slots",
            "source_freeze_then_explicit_qualification_and_attributed_inputs_before_execution",
        ],
    }


def build_proposal(root: Path = ROOT) -> dict[str, Any]:
    locked = lock_hash()
    if locked is None:
        raise ProposalError("proposal_lock_required")
    return _body(root, package_hash(), locked, digest(Path(__file__).read_bytes()))


def validate_proposal(raw: bytes, root: Path = ROOT) -> dict[str, Any]:
    try:
        if len(raw) > MAXIMUM:
            raise ValueError("size")
        body = json.loads(raw, object_pairs_hook=_json_object, parse_constant=_reject_constant)
        if not isinstance(body, dict):
            raise ValueError("object")
        expected = _body(
            root,
            body["reference_application_hash"],
            body["reference_lock_hash"],
            body["reference_planner_hash"],
        )
        if encode(expected) != raw:
            raise ValueError("canonical exact contract")
        return expected
    except (ValueError, KeyError, TypeError, UnicodeError) as error:
        raise ProposalError("proposal_contract_invalid") from error


def _directory(path: Path, root: Path) -> Path:
    absolute = path.absolute()
    base = root.absolute() / DIRECTORY
    try:
        relative = absolute.relative_to(base)
        if (
            len(relative.parts) != 1
            or re.fullmatch(r"[a-z0-9][a-z0-9-]{0,63}", relative.name) is None
            or absolute.resolve() != absolute
        ):
            raise ValueError()
    except ValueError as error:
        raise ProposalError("proposal_path_invalid") from error
    return absolute


def prepare(path: Path, body: dict[str, Any], root: Path = ROOT) -> None:
    directory = _directory(path, root)
    validate_proposal(encode(body))
    # Exclusive planning output only. A failed write leaves its claim; never overwrite or reset.
    try:
        directory.parent.mkdir(parents=True, exist_ok=True)
        directory.mkdir()
        with (directory / "proposal.json").open("xb") as stream:
            stream.write(encode(body))
    except OSError as error:
        raise ProposalError("proposal_output_unavailable") from error


def read_proposal(
    path: Path, expected: str, root: Path = ROOT, definition_root: Path | None = None
) -> dict[str, Any]:
    if path.name != "proposal.json" or path.resolve() != path.absolute():
        raise ProposalError("proposal_path_invalid")
    _directory(path.parent, root)
    _hash(expected)
    raw = read_regular(path, MAXIMUM)
    if digest(raw) != expected:
        raise ProposalError("proposal_bytes_changed")
    return validate_proposal(raw, definition_root or root)


def assess(body: dict[str, Any]) -> dict[str, Any]:
    validate_proposal(encode(body))
    return {
        "status": "proposal_valid_execution_unsupported",
        "proposal_hash": digest(encode(body)),
        "application_reference_current": body["reference_application_hash"] == package_hash(),
        "lock_reference_current": body["reference_lock_hash"] == lock_hash(),
        "planner_reference_current": body["reference_planner_hash"]
        == digest(Path(__file__).read_bytes()),
        "execution_supported": False,
        "execution_authorized": False,
        "provider_requests": 0,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("describe")
    create = commands.add_parser("prepare")
    create.add_argument("--output", type=Path, required=True)
    check = commands.add_parser("check")
    check.add_argument("--proposal", type=Path, required=True)
    check.add_argument("--sha256", required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "describe":
            print(encode(build_proposal()).decode())
        elif args.command == "prepare":
            body = build_proposal()
            prepare(args.output, body)
            print(json.dumps(assess(body), sort_keys=True))
        else:
            body = read_proposal(args.proposal, args.sha256)
            print(json.dumps(assess(body), sort_keys=True))
        return 0
    except (ProposalError, SourceError, OSError, ValueError):
        print(json.dumps({"error": "proposal_input_or_output_invalid"}), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
