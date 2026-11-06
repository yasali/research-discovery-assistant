"""Separate prospective qualification identities and read-only journal verification.

These contracts grant no public activation or experiment admission. Production phase
producers and exclusive persistent comparison admission belong to the next checkpoint.
"""

import hashlib
import json
from collections.abc import Awaitable, Callable
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Literal, Self

from pydantic import AwareDatetime, Field, model_validator

from research_assistant.acquisition import _json_object, _reject_constant, read_regular
from research_assistant.agent_capabilities import (
    SYNTHESIS_PROBE_IDS,
    _public,
    assess_decision,
    load_capability_plan,
)
from research_assistant.agent_capability_experiment import load_baseline, load_experiment
from research_assistant.agent_tokens import AgentCounter, CountEstimate, _json, counter_probe_wires
from research_assistant.budgets import BudgetLedger, BudgetUsage, _usage
from research_assistant.code_identity import (
    default_agent_policy,
    default_capability_plan,
    lock_hash,
    package_hash,
)
from research_assistant.conditional_description import (
    PROPOSAL_HASH as PROPOSAL_HASH,
)
from research_assistant.conditional_description import (
    ConditionalDescriptionCounter,
    description_probe_wires,
)
from research_assistant.config import Settings
from research_assistant.contracts import (
    Identifier,
    ModelIdentity,
    Record,
    RootLimits,
    Sha256,
    canonical_json,
    text_sha256,
)
from research_assistant.investigate import FINAL
from research_assistant.research_tools import ARGUMENT_SCHEMAS, ResearchToolResult
from research_assistant.single_readiness import public_single_recipe, single_settings_hash
from research_assistant.storage import Store

Phase = Literal["counter", "research", "synthesis"]
Counter = AgentCounter | ConditionalDescriptionCounter
PHASES: tuple[Phase, ...] = ("counter", "research", "synthesis")


class ComparisonQualificationScope(Record):
    schema_version: Literal["supported-comparison-qualification-v1"]
    proposal_hash: Literal["92e27c4b1c6c62080bae975e3dd8a3b890dc28c2c9aa8eac7ef9fea8cfab05ec"]
    attempt_id: str = Field(pattern=r"^[0-9a-f]{32}$")
    arm: Literal["single_required_gaps", "single_variant"]
    binding_hash: Sha256
    profile_hash: Sha256
    code_hash: Sha256
    lock_hash: Sha256
    settings_hash: Sha256

    @property
    def identity_hash(self) -> str:
        return text_sha256(canonical_json(ComparisonQualificationScope.model_validate(self)))

    def configuration_hash(self, phase: Phase) -> str:
        if phase not in PHASES:
            raise ValueError("comparison_qualification_phase")
        return text_sha256("comparison-probe-root-v1:" + self.identity_hash + ":" + phase)


def require_current_comparison_scope(
    scope: ComparisonQualificationScope, settings: Settings, counter: Counter
) -> ComparisonQualificationScope:
    checked = ComparisonQualificationScope.model_validate_json(canonical_json(scope))
    trusted = Settings.model_validate(settings.model_dump())
    counter.validate_assets()
    if checked.arm == "single_variant":
        if type(counter) is not ConditionalDescriptionCounter:
            raise ValueError("comparison_arm_counter")
        binding_hash = counter.binding.identity_hash
    else:
        if (
            type(counter) is not AgentCounter
            or counter.synthesis_binding != public_single_recipe().binding
            or counter.description_variant is not None
            or counter.readiness_scope is not None
        ):
            raise ValueError("comparison_arm_counter")
        binding_hash = public_single_recipe().binding.identity_hash
    if (
        (checked.binding_hash, checked.profile_hash) != (binding_hash, counter.profile_hash)
        or (checked.code_hash, checked.lock_hash, checked.settings_hash)
        != (package_hash(), lock_hash(), single_settings_hash(trusted))
        or (trusted.model_tag, trusted.expected_model_digest)
        != (counter.model_tag, _base(counter).expected_digest)
    ):
        raise ValueError("stale_comparison_qualification_scope")
    return checked


def comparison_qualification_root(settings: Settings, scope: ComparisonQualificationScope) -> Path:
    checked = ComparisonQualificationScope.model_validate_json(canonical_json(scope))
    # Pure path construction; never fall back to Single or legacy active receipts.
    return (
        settings.data_dir.resolve()
        / "qualifications"
        / "supported-comparison"
        / checked.identity_hash
    )


def _base(counter: Counter) -> AgentCounter:
    return counter._baseline if isinstance(counter, ConditionalDescriptionCounter) else counter


class ComparisonQualificationClaim(Record):
    schema_version: Literal["comparison-qualification-claim-v1"]
    scope: ComparisonQualificationScope
    evidence_kind: Literal["fixture", "actual_local_model"]
    created_at: AwareDatetime
    deadline_at: AwareDatetime

    @model_validator(mode="after")
    def original_envelope(self) -> Self:
        if self.deadline_at != self.created_at + timedelta(seconds=1320):
            raise ValueError("comparison_qualification_envelope")
        return self


class ComparisonPhaseIntent(Record):
    schema_version: Literal["comparison-phase-intent-v1"]
    scope_hash: Sha256
    claim_hash: Sha256
    phase: Phase
    prerequisite_hash: Sha256 | None
    evidence_kind: Literal["fixture", "actual_local_model"]
    created_at: AwareDatetime
    deadline_at: AwareDatetime

    @model_validator(mode="after")
    def original_envelope(self) -> Self:
        maximum = 120 if self.phase == "counter" else 600
        if not 0 < (self.deadline_at - self.created_at).total_seconds() <= maximum:
            raise ValueError("comparison_qualification_phase_envelope")
        return self


class ComparisonProbeEvidence(Record):
    probe_id: Identifier
    task_id: Identifier
    operation_id: Identifier
    wire: str = Field(min_length=1, max_length=1_048_576)
    estimate: CountEstimate
    identity: ModelIdentity
    actual_input: int = Field(ge=0)
    actual_output: int = Field(ge=0, le=128)
    public_message: dict[str, Any]


class ComparisonToolObservation(Record):
    operation_id: Identifier
    name: Identifier
    arguments: dict[str, Any]
    result: ResearchToolResult


class ComparisonJournalReference(Record):
    """Locations are derived from scope/phase/probe, never caller-selected paths."""

    probe_id: Identifier
    sha256: Sha256
    usage: BudgetUsage
    completed_at: AwareDatetime | None = None
    tool_observations: tuple[ComparisonToolObservation, ...] = Field(default=(), max_length=2)


class ComparisonPhaseEvidence(Record):
    schema_version: Literal["comparison-phase-evidence-v1"]
    scope_hash: Sha256
    evidence_kind: Literal["fixture", "actual_local_model"] = "fixture"
    producer_intent_hash: Sha256 | None = None
    completed_at: AwareDatetime | None = None
    phase: Phase
    prerequisite_hash: Sha256 | None
    plan_hash: Sha256
    probes: tuple[ComparisonProbeEvidence, ...] = Field(min_length=3, max_length=10)
    journals: tuple[ComparisonJournalReference, ...] = Field(min_length=1, max_length=10)

    @model_validator(mode="after")
    def unique_rows(self) -> Self:
        if (
            len({r.probe_id for r in self.probes}) != len(self.probes)
            or len({r.probe_id for r in self.journals}) != len(self.journals)
            or len({(r.task_id, r.operation_id) for r in self.probes}) != len(self.probes)
        ):
            raise ValueError("comparison_duplicate_probe")
        return self

    @property
    def identity_hash(self) -> str:
        return text_sha256(canonical_json(ComparisonPhaseEvidence.model_validate(self)))


def comparison_probe_wires(counter: Counter, phase: Phase) -> dict[str, str]:
    if phase == "counter":
        return (
            description_probe_wires(counter)
            if isinstance(counter, ConditionalDescriptionCounter)
            else counter_probe_wires(counter.model_tag, finish_policy=counter.finish_policy)
        )
    if phase not in PHASES:
        raise ValueError("comparison_qualification_phase")
    plan = load_capability_plan(default_capability_plan())
    policy = load_experiment(default_agent_policy(), plan)
    baseline = load_baseline(policy)
    wires = {}
    for row in baseline["probes"]:
        if phase == "synthesis" and row["probe_id"] not in SYNTHESIS_PROBE_IDS:
            continue
        body = json.loads(row["wire_json"])
        body["messages"][0]["content"] = policy.system + (FINAL if phase == "synthesis" else "")
        body["tools"] = counter.synthesis_tools if phase == "synthesis" else counter.tools
        # Everything else, including options, source messages and expected decisions,
        # comes from the immutable public native baseline; no model result is reused.
        if body["model"] != counter.model_tag or body["options"]["num_predict"] != 128:
            raise ValueError("comparison_probe_baseline_identity")
        wires[row["probe_id"]] = _json(body)
    return wires


def comparison_probe_limits(phase: Phase) -> RootLimits:
    """Original finite qualification allocations; never the research-run ledger."""
    if phase not in PHASES:
        raise ValueError("comparison_qualification_phase")
    if phase == "counter":
        return RootLimits(max_model_calls=5, max_output_tokens=640)
    return RootLimits(max_model_calls=1, max_tool_attempts=2, max_output_tokens=128)


def comparison_task_id(scope: ComparisonQualificationScope, phase: Phase, probe_id: str) -> str:
    return f"comparison:{scope.identity_hash[:32]}:{phase}:{probe_id}"


def _verify_journal(
    settings: Settings,
    scope: ComparisonQualificationScope,
    phase: Phase,
    reference: ComparisonJournalReference,
    rows: tuple[ComparisonProbeEvidence, ...],
    expected_tools: int,
) -> tuple[datetime, datetime]:
    directory = comparison_qualification_root(settings, scope) / phase / reference.probe_id
    path = directory / "state.sqlite3"
    if path.resolve() != path.absolute():
        raise ValueError("comparison_journal_path")
    before = hashlib.sha256(read_regular(path, 4_194_304)).hexdigest()
    if before != reference.sha256:
        raise ValueError("comparison_journal_digest")
    store = Store(path)
    book = BudgetLedger(store)
    owner = "local-agent-counter" if phase == "counter" else "local-capability"
    task_id = comparison_task_id(scope, phase, reference.probe_id)
    with store.transaction() as connection:
        connection.exec_driver_sql("PRAGMA query_only=ON")
        task = store._task(connection, task_id, owner)
        reservations = book._reservations(connection, task_id)
        manifest = store._manifest(connection, task.request.corpus_id)
    context = task.execution_context
    if phase != "counter" and reference.completed_at is not None:
        from research_assistant.comparison_sources import public_fixture

        if (
            text_sha256(canonical_json(manifest))
            != public_fixture(reference.probe_id)["corpus_hash"]
        ):
            raise ValueError("comparison_public_fixture_source_drift")
    if (
        reference.completed_at is not None
        and not task.created_at <= reference.completed_at < task.deadline_at
    ):
        raise ValueError("comparison_original_completion_deadline")
    if (
        any(row.task_id != task_id for row in rows)
        or task.status != "partial"
        or task.last_error_code
        != ("counter_probe_only" if phase == "counter" else "capability_probe_only")
        or task.configuration_hash != scope.configuration_hash(phase)
        or task.limits != comparison_probe_limits(phase)
        or task.deadline_at != task.created_at + timedelta(seconds=task.limits.deadline_seconds)
        or context is None
        or (context.code_hash, context.lock_hash, context.configuration_hash)
        != (scope.code_hash, scope.lock_hash, scope.configuration_hash(phase))
        or context.corpus_hash != text_sha256(canonical_json(manifest))
        or context.evaluation is not None
        or (context.expected_model_tag, context.expected_model_digest)
        != (rows[0].identity.model_tag, rows[0].identity.digest)
        or _usage(reservations) != reference.usage
        or reference.usage.unresolved != 0
        or reference.usage.model_calls != len(rows)
        or reference.usage.tool_attempts != expected_tools
    ):
        raise ValueError("comparison_journal_root")
    models = {r.operation_id: r for r in reservations if r.kind == "model"}
    if set(models) != {r.operation_id for r in rows}:
        raise ValueError("comparison_journal_operations")
    expected_denials: set[str] = set()
    if reference.completed_at is not None:
        observations = reference.tool_observations
        if len(observations) != expected_tools or len(
            {o.operation_id for o in observations}
        ) != len(observations):
            raise ValueError("comparison_tool_observation_inventory")
        if observations:
            probe = next(
                p
                for p in load_capability_plan(default_capability_plan()).probes
                if p.probe_id == reference.probe_id
            )
            expected_calls = [
                (c.name, c.arguments) for c in probe.expected if c.name != "ModelComparison"
            ]
            if probe.seed_paper is not None:
                expected_calls.insert(0, ("get_paper", {"paper_id": probe.seed_paper}))
            actual_calls = []
            for observation in observations:
                schema = ARGUMENT_SCHEMAS[observation.name]
                arguments = canonical_json(schema.model_validate_json(_json(observation.arguments)))
                actual_calls.append((observation.name, arguments))
                denied = (
                    probe.probe_id == "native-frozen-text"
                    and observation.name == "fetch_permitted_text"
                )
                if (
                    observation.result.operation_id != observation.operation_id
                    or observation.result.corpus_id != task.request.corpus_id
                    or (
                        observation.result.status != ("unavailable" if denied else "ok")
                        or observation.result.code
                        != ("frozen_text_unavailable" if denied else None)
                    )
                ):
                    raise ValueError("comparison_tool_observation_outcome")
                if denied:
                    expected_denials.add(observation.operation_id)
            expected_normalized = [
                (name, canonical_json(ARGUMENT_SCHEMAS[name].model_validate_json(_json(args))))
                for name, args in expected_calls
            ]
            if sorted(actual_calls) != sorted(expected_normalized):
                raise ValueError("comparison_tool_observation_arguments")
        if {r.operation_id for r in reservations if r.kind == "tool"} != {
            o.operation_id for o in observations
        }:
            raise ValueError("comparison_tool_observation_operations")
    for reservation in reservations:
        if (
            reservation.state != "settled"
            or reservation.outcome
            != (
                "fatal_error"
                if reservation.kind == "tool" and reservation.operation_id in expected_denials
                else "ok"
            )
            or reservation.overrun
            or reservation.retry_of is not None
            or reservation.created_at is None
            or reservation.reconciled_at is None
            or not task.created_at
            <= reservation.created_at
            <= reservation.reconciled_at
            < task.deadline_at
        ):
            raise ValueError("comparison_original_deadline_or_charge")
    for row in rows:
        reservation = models[row.operation_id]
        if (
            reservation.model_identity != row.identity
            or reservation.model_observed_at is None
            or reservation.created_at is None
            or reservation.reconciled_at is None
            or not reservation.created_at
            <= reservation.model_observed_at
            <= reservation.reconciled_at
            or (reservation.actual_input, reservation.actual_output)
            != (row.actual_input, row.actual_output)
            or (reservation.input_reserved, reservation.output_reserved)
            != (row.estimate.estimated_input, 128)
        ):
            raise ValueError("comparison_journal_model_identity")
    if hashlib.sha256(read_regular(path, 4_194_304)).hexdigest() != before:
        raise ValueError("comparison_journal_changed")
    last = max(r.reconciled_at for r in reservations if r.reconciled_at is not None)
    if reference.completed_at is not None and last > reference.completed_at:
        raise ValueError("comparison_completion_before_charge")
    return task.created_at, reference.completed_at or last


def verify_comparison_phase(
    settings: Settings,
    scope: ComparisonQualificationScope,
    counter: Counter,
    phase: Phase,
    evidence: ComparisonPhaseEvidence,
    prerequisite_hash: str | None,
) -> str:
    scope = require_current_comparison_scope(scope, settings, counter)
    checked = ComparisonPhaseEvidence.model_validate_json(canonical_json(evidence))
    plan = load_capability_plan(default_capability_plan())
    if text_sha256(canonical_json(plan)) != public_single_recipe().capability_plan_hash:
        raise ValueError("comparison_probe_expectations_drift")
    intent = None
    if checked.producer_intent_hash is not None:
        from research_assistant.comparison_sources import verify_protocol_files

        verify_protocol_files()
        root = comparison_qualification_root(settings, scope)
        claim_raw = read_regular(root / "claim.json", 131_072)
        raw = read_regular(root / phase / "intent.json", 131_072)
        for body in (raw, claim_raw):
            json.loads(body, object_pairs_hook=_json_object, parse_constant=_reject_constant)
        claim = ComparisonQualificationClaim.model_validate_json(claim_raw)
        intent = ComparisonPhaseIntent.model_validate_json(raw)
        if (
            claim_raw.decode() != canonical_json(claim)
            or raw.decode() != canonical_json(intent)
            or text_sha256(raw.decode()) != checked.producer_intent_hash
            or intent.claim_hash != text_sha256(claim_raw.decode())
            or claim.scope != scope
            or intent.scope_hash != scope.identity_hash
            or intent.phase != phase
            or intent.prerequisite_hash != prerequisite_hash
            or claim.evidence_kind != checked.evidence_kind
            or intent.evidence_kind != checked.evidence_kind
            or not claim.created_at <= intent.created_at < intent.deadline_at <= claim.deadline_at
            or checked.completed_at is None
            or not intent.created_at <= checked.completed_at < intent.deadline_at
            or any(
                ref.completed_at is None or ref.completed_at > checked.completed_at
                for ref in checked.journals
            )
        ):
            raise ValueError("comparison_producer_intent_identity")
    elif checked.evidence_kind == "actual_local_model":
        raise ValueError("comparison_actual_producer_intent_required")
    expected = comparison_probe_wires(counter, phase)
    plan_hash = text_sha256(_json(expected))
    if (
        checked.scope_hash != scope.identity_hash
        or checked.phase != phase
        or checked.prerequisite_hash != prerequisite_hash
        or (phase == "counter") != (prerequisite_hash is None)
        or checked.plan_hash != plan_hash
        or tuple(r.probe_id for r in checked.probes) != tuple(expected)
    ):
        raise ValueError("comparison_qualification_linkage")
    probes = {p.probe_id: p for p in plan.probes}
    base = _base(counter)
    identity = None
    for row in checked.probes:
        if checked.producer_intent_hash is not None and (
            row.identity.template_source != "gguf_chat_template"
            or row.identity.tokenizer_model != "gpt2"
        ):
            raise ValueError("comparison_probe_rendering_identity")
        if (
            row.wire != expected[row.probe_id]
            or row.estimate != counter.estimate(row.wire)
            or row.actual_input > row.estimate.estimated_input
            or (
                row.identity.model_tag,
                row.identity.digest,
                row.identity.runtime_version,
                row.identity.template_hash,
            )
            != (base.model_tag, base.expected_digest, base.runtime_version, base.template_hash)
            or (identity is not None and row.identity != identity)
        ):
            raise ValueError("comparison_probe_identity")
        identity = row.identity
        if phase == "counter":
            if _public(row.public_message).tool_calls:
                raise ValueError("comparison_counter_tools")
        elif not assess_decision(
            probes[row.probe_id],
            row.public_message,
            finish_view="findings-required-gaps-v1" if phase == "synthesis" else "full",
        )["passed"]:
            raise ValueError("comparison_native_decision")
    groups = (
        {"counter": checked.probes}
        if phase == "counter"
        else {r.probe_id: (r,) for r in checked.probes}
    )
    if tuple(r.probe_id for r in checked.journals) != tuple(groups):
        raise ValueError("comparison_journal_inventory")
    windows = []
    for reference in checked.journals:
        tool_count = 0
        if phase != "counter":
            probe = probes[reference.probe_id]
            tool_count = int(probe.seed_paper is not None) + sum(
                c.name != "ModelComparison" for c in probe.expected
            )
        windows.append(
            _verify_journal(
                settings, scope, phase, reference, groups[reference.probe_id], tool_count
            )
        )
    if (max(end for _, end in windows) - min(start for start, _ in windows)).total_seconds() > (
        120 if phase == "counter" else 600
    ):
        raise ValueError("comparison_phase_deadline")
    if intent is not None and any(
        start < intent.created_at or end >= intent.deadline_at for start, end in windows
    ):
        raise ValueError("comparison_original_phase_deadline")
    return checked.identity_hash


async def comparison_qualification_sequence(
    settings: Settings,
    scope: ComparisonQualificationScope,
    counter: Counter,
    produce: Callable[[Phase, str | None], Awaitable[ComparisonPhaseEvidence]],
) -> tuple[ComparisonPhaseEvidence, ...]:
    """Serial validation boundary for a future trusted producer; no receipts or IO here.

    Exceptions/cancellation propagate. Failed, unknown, late or stale evidence cannot
    schedule a dependent phase. The caller owns exclusive attempt claims and dispatch.
    """
    result: list[ComparisonPhaseEvidence] = []
    previous = None
    for phase in PHASES:
        require_current_comparison_scope(scope, settings, counter)
        prior_hash = None
        for prior in result:
            prior_hash = verify_comparison_phase(
                settings, scope, counter, prior.phase, prior, prior_hash
            )
        evidence = ComparisonPhaseEvidence.model_validate_json(
            canonical_json(await produce(phase, previous))
        )
        previous = verify_comparison_phase(settings, scope, counter, phase, evidence, previous)
        result.append(evidence)
    return tuple(result)
