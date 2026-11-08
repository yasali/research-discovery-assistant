"""Versioned private Fixed policy packet and sequential budget contract.

Preview only: no model client, execution bridge, database, task creation or writes.
New packet envelopes never inherit default PackedEvidence validation/qualification.
"""

import argparse
import contextlib
import hashlib
import io
import json
import runpy
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Literal, Self

from pydantic import AwareDatetime, Field, model_validator

from research_assistant.acquisition import read_regular
from research_assistant.budgets import BudgetUsage
from research_assistant.code_identity import default_model_profile, lock_hash, package_hash
from research_assistant.comparison_manifest import (
    ComparisonAdmissionError,
    checked_record,
    encoded,
    read_bound,
)
from research_assistant.contracts import (
    ExecutionContext,
    Identifier,
    NonBlank,
    Record,
    RootLimits,
    Sha256,
    TaskRecord,
    canonical_json,
    text_sha256,
)
from research_assistant.evidence import SYSTEM_INSTRUCTION, ModelComparison, PackedEvidence, _wire
from research_assistant.single_readiness import single_settings_hash

OWNER = "local-fixed-policy-contract"
PROPOSER = SimpleNamespace(
    **runpy.run_path(str(Path(__file__).resolve().parent / "prepare_fixed_policy_proposal.py"))
)


def runtime_hash() -> str:
    return hashlib.sha256(read_regular(Path(__file__), 65536)).hexdigest()


class PolicyBinding(Record):
    schema_version: Literal["private-fixed-report-policy-v1"]
    policy_id: Literal["supported-finding-before-gaps-v1"]
    base_system_hash: Sha256
    addition_hash: Sha256
    format_hash: Sha256
    report_output: Literal[2048]
    wire_context: Literal[24000]
    pair_policy: Literal["control-then-candidate-no-retry-v1"]

    @model_validator(mode="after")
    def supported(self) -> Self:
        if (self.base_system_hash, self.addition_hash, self.format_hash) != (
            text_sha256(SYSTEM_INSTRUCTION),
            text_sha256(PROPOSER.POLICY_ADDITION),
            text_sha256(encoded(ModelComparison.model_json_schema())),
        ):
            raise ValueError("policy_binding_changed")
        return self

    @property
    def identity_hash(self) -> str:
        return text_sha256(canonical_json(PolicyBinding.model_validate_json(canonical_json(self))))


def policy_binding() -> PolicyBinding:
    return PolicyBinding(
        schema_version="private-fixed-report-policy-v1",
        policy_id="supported-finding-before-gaps-v1",
        base_system_hash=text_sha256(SYSTEM_INSTRUCTION),
        addition_hash=text_sha256(PROPOSER.POLICY_ADDITION),
        format_hash=text_sha256(encoded(ModelComparison.model_json_schema())),
        report_output=2048,
        wire_context=24000,
        pair_policy="control-then-candidate-no-retry-v1",
    )


class RuntimeIdentity(Record):
    schema_version: Literal["private-fixed-policy-runtime-v1"]
    root_id: Identifier
    producer_id: Identifier
    source_bundle_hash: Sha256
    source_packet_hash: Sha256
    request_hash: Sha256
    corpus_hash: Sha256
    code_hash: Sha256
    lock_hash: Sha256
    runtime_hash: Sha256
    settings_hash: Sha256
    profile_hash: Sha256
    counter_method: NonBlank
    counting_exact: Literal[False]
    policy_hash: Sha256
    model_tag: NonBlank
    expected_digest: Sha256
    created_at: AwareDatetime
    deadline_at: AwareDatetime

    @model_validator(mode="after")
    def original_identity(self) -> Self:
        if (
            self.producer_id != self.root_id + ":policy-report"
            or self.deadline_at != self.created_at + timedelta(seconds=120)
        ):
            raise ValueError("policy_original_identity")
        return self

    @property
    def identity_hash(self) -> str:
        return text_sha256(
            canonical_json(RuntimeIdentity.model_validate_json(canonical_json(self)))
        )


class PolicyPacket(Record):
    schema_version: Literal["private-fixed-policy-packet-v1"]
    binding: PolicyBinding
    identity: RuntimeIdentity
    stage: Literal["control", "candidate"]
    base: PackedEvidence
    wire_json: str = Field(max_length=1048576)
    prompt_hash: Sha256
    input_tokens: int = Field(ge=0, le=20000)

    @model_validator(mode="after")
    def coherent(self) -> Self:
        expected = (
            self.base.wire_json
            if self.stage == "control"
            else PROPOSER.paired_wires(self.base.wire_json)[0]
        )
        if (
            self.wire_json != expected
            or self.prompt_hash != text_sha256(expected)
            or self.identity.policy_hash != self.binding.identity_hash
            or self.base.producer_id != self.identity.producer_id
            or text_sha256(canonical_json(self.base.request)) != self.identity.request_hash
            or self.base.corpus_hash != self.identity.corpus_hash
            or self.base.model_tag != self.identity.model_tag
            or self.base.count_method != self.identity.counter_method
            or self.base.counting_exact != self.identity.counting_exact
            or self.base.output_limit != 2048
            or self.input_tokens > self.base.input_limit
            or self.input_tokens + 2048 > 24000
        ):
            raise ValueError("policy_packet_coherence")
        return self


class PolicyPair(Record):
    schema_version: Literal["private-fixed-policy-pair-v1"]
    binding: PolicyBinding
    identity: RuntimeIdentity
    control: PolicyPacket
    candidate: PolicyPacket

    @model_validator(mode="after")
    def linkage(self) -> Self:
        if (
            (self.control.stage, self.candidate.stage) != ("control", "candidate")
            or any(
                p.identity != self.identity or p.binding != self.binding
                for p in [self.control, self.candidate]
            )
            or self.control.base != self.candidate.base
        ):
            raise ValueError("policy_pair_linkage")
        return self


def make_identity(
    bundle: Any, basis: Any, counter: Any, *, root_id: str, producer_id: str, created_at: datetime
) -> RuntimeIdentity:
    _, provenance, captured, _ = PROPOSER.REVIEW["records"](bundle)
    if (
        producer_id == captured.producer_id
        or captured.producer_id.startswith(root_id + ":")
        or (basis.code_hash, basis.lock_hash) != (package_hash(), lock_hash())
        or (provenance.code_hash, provenance.lock_hash) != (basis.code_hash, basis.lock_hash)
        or counter.profile_hash != provenance.counter_profile_hash
        or (counter.model_tag, counter.expected_digest)
        != (basis.settings.model_tag, basis.settings.expected_model_digest)
    ):
        raise ComparisonAdmissionError("policy_fresh_identity_required")
    return RuntimeIdentity(
        schema_version="private-fixed-policy-runtime-v1",
        root_id=root_id,
        producer_id=producer_id,
        source_bundle_hash=text_sha256(canonical_json(bundle)),
        source_packet_hash=text_sha256(canonical_json(captured)),
        request_hash=text_sha256(canonical_json(captured.request)),
        corpus_hash=captured.corpus_hash,
        code_hash=basis.code_hash,
        lock_hash=basis.lock_hash,
        runtime_hash=runtime_hash(),
        settings_hash=single_settings_hash(basis.settings),
        profile_hash=counter.profile_hash,
        counter_method=counter.name,
        counting_exact=counter.exact,
        policy_hash=policy_binding().identity_hash,
        model_tag=counter.model_tag,
        expected_digest=counter.expected_digest,
        created_at=created_at,
        deadline_at=created_at + timedelta(seconds=120),
    )


def build_pair(bundle: Any, identity: RuntimeIdentity, counter: Any) -> PolicyPair:
    identity = checked_record(RuntimeIdentity, canonical_json(identity).encode())
    _, _, captured, _ = PROPOSER.REVIEW["records"](bundle)
    binding = policy_binding()
    if (
        identity.runtime_hash != runtime_hash()
        or (identity.code_hash, identity.lock_hash) != (package_hash(), lock_hash())
        or identity.policy_hash != binding.identity_hash
        or identity.profile_hash != counter.profile_hash
        or identity.counter_method != counter.name
        or identity.counting_exact != counter.exact
        or (identity.model_tag, identity.expected_digest)
        != (counter.model_tag, counter.expected_digest)
        or identity.source_bundle_hash != text_sha256(canonical_json(bundle))
        or identity.source_packet_hash != text_sha256(canonical_json(captured))
        or identity.producer_id == captured.producer_id
        or captured.producer_id.startswith(identity.root_id + ":")
    ):
        raise ComparisonAdmissionError("policy_runtime_inputs_changed")
    counter.validate_assets()
    control = _wire(
        captured.request,
        identity.producer_id,
        captured.model_tag,
        captured.papers,
        captured.passages,
        captured.omitted_ids,
        captured.input_limit,
        captured.output_limit,
        packing_version=captured.packing_version,
    )
    control_count = counter.count(control)
    body = captured.model_dump(mode="json") | {
        "producer_id": identity.producer_id,
        "wire_json": control,
        "prompt_hash": text_sha256(control),
        "input_tokens": control_count,
    }
    base = checked_record(PackedEvidence, encoded(body).encode())
    candidate, paths = PROPOSER.paired_wires(control)
    if paths != ["messages.0.content"]:
        raise ComparisonAdmissionError("policy_single_variable_required")
    packets = []
    for stage, wire in [("control", control), ("candidate", candidate)]:
        packets.append(
            PolicyPacket(
                schema_version="private-fixed-policy-packet-v1",
                binding=binding,
                identity=identity,
                stage=stage,
                base=base,
                wire_json=wire,
                prompt_hash=text_sha256(wire),
                input_tokens=counter.count(wire),
            )
        )
    return PolicyPair(
        schema_version="private-fixed-policy-pair-v1",
        binding=binding,
        identity=identity,
        control=packets[0],
        candidate=packets[1],
    )


def verify_pair(pair: PolicyPair, bundle: Any, counter: Any) -> PolicyPair:
    checked = checked_record(PolicyPair, canonical_json(pair).encode())
    expected = build_pair(bundle, checked.identity, counter)
    if checked != expected:
        raise ComparisonAdmissionError("policy_pair_changed")
    return checked


def preview_root(pair: PolicyPair, created_at: datetime) -> TaskRecord:
    identity = pair.identity
    if created_at != identity.created_at:
        raise ComparisonAdmissionError("policy_original_clock")
    return TaskRecord(
        task_id=identity.root_id,
        owner_id=OWNER,
        request=pair.control.base.request,
        created_at=created_at,
        deadline_at=identity.deadline_at,
        configuration_hash=identity.identity_hash,
        status="running",
        execution_context=ExecutionContext(
            trace_id="trace:" + text_sha256(identity.root_id)[:32],
            request_hash=identity.request_hash,
            configuration_hash=identity.identity_hash,
            code_hash=identity.code_hash,
            lock_hash=identity.lock_hash,
            corpus_hash=identity.corpus_hash,
            expected_model_tag=identity.model_tag,
            expected_model_digest=identity.expected_digest,
        ),
    )


def forecast(
    pair: PolicyPair,
    bundle: Any,
    counter: Any,
    root: TaskRecord,
    usage: BudgetUsage,
    *,
    stage: Literal["control", "candidate"],
    now: datetime,
    control_completed: bool,
    control_wire_hash: str | None,
    cancelled: bool,
) -> dict[str, Any]:
    if type(control_completed) is not bool or type(cancelled) is not bool:
        raise ComparisonAdmissionError("policy_strict_flags_required")
    pair = verify_pair(pair, bundle, counter)
    root = checked_record(TaskRecord, canonical_json(root).encode())
    usage = checked_record(BudgetUsage, canonical_json(usage).encode())
    identity = pair.identity
    context = root.execution_context
    if (
        root.task_id != identity.root_id
        or root.owner_id != OWNER
        or root.workflow_version != "fixed-v1"
        or root.request != pair.control.base.request
        or root.configuration_hash != identity.identity_hash
        or root.limits != RootLimits()
        or (root.created_at, root.deadline_at) != (identity.created_at, identity.deadline_at)
        or context is None
        or context.evaluation is not None
        or context.request_hash != identity.request_hash
        or context.configuration_hash != identity.identity_hash
        or context.code_hash != identity.code_hash
        or context.lock_hash != identity.lock_hash
        or context.corpus_hash != identity.corpus_hash
        or context.expected_model_tag != identity.model_tag
        or context.expected_model_digest != identity.expected_digest
        or root.status not in {"running", "synthesizing"}
    ):
        raise ComparisonAdmissionError("policy_original_root_changed")
    if now.utcoffset() is None or not root.created_at <= now < root.deadline_at or cancelled:
        raise ComparisonAdmissionError("policy_cancelled_or_original_deadline")
    if usage.unresolved or usage.tool_attempts > 12:
        raise ComparisonAdmissionError("policy_unsettled_or_tool_usage")
    if (
        (
            stage == "control"
            and (
                usage.model_calls != 0
                or usage.input_tokens
                or usage.output_tokens
                or control_completed
                or control_wire_hash is not None
            )
        )
        or (
            stage == "candidate"
            and (
                usage.model_calls != 1
                or not control_completed
                or control_wire_hash != pair.control.prompt_hash
            )
        )
        or stage not in {"control", "candidate"}
    ):
        raise ComparisonAdmissionError("policy_stage_order_or_replay")
    packet = pair.control if stage == "control" else pair.candidate
    if (
        usage.input_tokens + packet.input_tokens > 20000
        or usage.output_tokens + 2048 > 4000
        or usage.model_calls + 1 > 2
    ):
        raise ComparisonAdmissionError("policy_remaining_capacity")
    return {
        "stage": stage,
        "wire_sha256": packet.prompt_hash,
        "input_allocation": packet.input_tokens,
        "output_allocation": 2048,
        "remaining_input_after_reservation": 20000 - usage.input_tokens - packet.input_tokens,
        "remaining_output_after_reservation": 4000 - usage.output_tokens - 2048,
        "original_deadline_at": root.deadline_at.isoformat(),
        "within_original_budget": True,
        "dispatch_authorized": False,
        "ledger_reservation_performed": False,
        "qualification_or_research_acceptance": False,
    }


def verify_legacy_rejection(pair: PolicyPair) -> dict[str, Any]:
    rejected = []
    for packet in (pair.control, pair.candidate):
        try:
            PackedEvidence.model_validate_json(canonical_json(packet))
        except ValueError:
            rejected.append(packet.stage)
        else:
            raise ComparisonAdmissionError("policy_legacy_envelope_unexpectedly_accepts")
    attempted = pair.candidate.base.model_dump(mode="json") | {
        "wire_json": pair.candidate.wire_json,
        "prompt_hash": pair.candidate.prompt_hash,
        "input_tokens": pair.candidate.input_tokens,
    }
    try:
        PackedEvidence.model_validate_json(encoded(attempted))
    except ValueError:
        return {"envelopes_rejected": rejected, "unwrapped_candidate_rejected": True}
    raise ComparisonAdmissionError("policy_legacy_candidate_unexpectedly_accepts")


def require_execution(qualification: object = None, declaration: object = None) -> None:
    raise ComparisonAdmissionError(
        "policy_execution_bridge_missing_dedicated_qualification_and_declaration"
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--basis", required=True)
    parser.add_argument("--sha256", required=True)
    args = parser.parse_args(argv)
    try:
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = PROPOSER.main(["--basis", args.basis, "--sha256", args.sha256])
        if code != 0:
            raise ComparisonAdmissionError("policy_preview_basis_invalid")
        proposal = json.loads(out.getvalue())
        basis = checked_record(PROPOSER.ProposalBasis, encoded(proposal["basis"]).encode())
        bundle = checked_record(
            PROPOSER.REVIEW["PortableRunBundle"],
            read_bound(Path(__file__).resolve().parents[1], basis.bundle, 16777216),
        )
        counter = PROPOSER.QwenCounter(basis.settings.data_dir, default_model_profile())
        start = datetime(2000, 1, 1, tzinfo=UTC)
        identity = make_identity(
            bundle,
            basis,
            counter,
            root_id="task:fixed-policy-contract-preview",
            producer_id="task:fixed-policy-contract-preview:policy-report",
            created_at=start,
        )
        pair = build_pair(bundle, identity, counter)
        root = preview_root(pair, start)
        control = forecast(
            pair,
            bundle,
            counter,
            root,
            BudgetUsage(
                tool_attempts=0, model_calls=0, input_tokens=0, output_tokens=0, unresolved=0
            ),
            stage="control",
            now=start,
            control_completed=False,
            control_wire_hash=None,
            cancelled=False,
        )
        example = forecast(
            pair,
            bundle,
            counter,
            root,
            BudgetUsage(
                tool_attempts=1,
                model_calls=1,
                input_tokens=pair.control.input_tokens,
                output_tokens=1952,
                unresolved=0,
            ),
            stage="candidate",
            now=start + timedelta(seconds=1),
            control_completed=True,
            control_wire_hash=pair.control.prompt_hash,
            cancelled=False,
        )
        try:
            require_execution({"passed": True}, {"approved": True})
        except ComparisonAdmissionError:
            bridge = "closed"
        result = {
            "status": "private_policy_contract_preview_not_executable",
            "pair": pair.model_dump(mode="json"),
            "clock_kind": "relative_example_not_current_authorization",
            "example_root": root.model_dump(mode="json"),
            "control_forecast": control,
            "candidate_boundary_forecast_assuming_1952_control_output": example,
            "execution_bridge": bridge,
            "legacy_rejection": verify_legacy_rejection(pair),
            "root_persisted_or_attempt_claimed": False,
            "model_or_source_io": False,
            "semantic_or_model_quality_acceptance": False,
        }
    except (ValueError, RuntimeError, OSError, KeyError, TypeError) as error:
        print(
            encoded(
                {"status": "invalid", "error": getattr(error, "code", "policy_contract_invalid")}
            )
        )
        return 2
    print(encoded(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
