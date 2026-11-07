"""One-shot T096 trial operator. Import/help/check are passive; execute is explicit.

Uses the existing sealed preparation authority, never public activation or the
fifteen-slot comparison. There is no retry, resume, replacement or automatic nonce.
"""

import argparse
import asyncio
import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal, Self

from pydantic import Field, model_validator

from research_assistant.acquisition import _write_atomic, read_regular
from research_assistant.agent_check import agent_check_criteria
from research_assistant.agent_evidence import InvestigationResult
from research_assistant.budgets import BudgetLedger, _usage
from research_assistant.code_identity import lock_hash, package_hash
from research_assistant.comparison_admission import preparation_question
from research_assistant.comparison_manifest import (
    ARMS,
    ComparisonAdmissionError,
    ComparisonPreparationScope,
    ComparisonReference,
    ComparisonTrialEvidence,
    NativeQualificationReferences,
    checked_record,
    encoded,
    read_bound,
)
from research_assistant.comparison_runner import (
    ComparisonPreparationAdmission,
    validate_root_metadata,
)
from research_assistant.comparison_runtime import verify_comparison_runtime
from research_assistant.comparison_trials import run_comparison_preparation_trial
from research_assistant.config import Settings
from research_assistant.contracts import ModelIdentity, NonBlank, Record, RootLimits, Sha256
from research_assistant.single_readiness import single_settings_hash
from research_assistant.storage import Store
from research_assistant.tracing import PortableRunBundle, RunProvenance, verify_bundle

PREREQUISITES = "configs/prospective-comparison-prerequisites.json"
PREREQUISITES_HASH = "b5f9d538278acc951f77a0913cda96860c0b3a9f43a421cce1e4512e29dc3bdd"


def digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def workspace() -> Path:
    return Path(__file__).resolve().parents[1]


class TrialInput(Record):
    scope: ComparisonPreparationScope
    native: ComparisonReference | None

    @model_validator(mode="after")
    def linkage(self) -> Self:
        if (self.scope.arm == ARMS[0]) != (self.native is None):
            raise ValueError("trial_operator_native_linkage")
        return self


class TrialRun(Record):
    schema_version: Literal["prospective-preparation-trials-run-v1"]
    envelope: Literal["T093-fixed-and-two-agent-trials-v1"]
    invocation_id: str = Field(pattern=r"^[0-9a-f]{32}$")
    operator_sha256: Sha256
    prerequisites_sha256: Literal[
        "b5f9d538278acc951f77a0913cda96860c0b3a9f43a421cce1e4512e29dc3bdd"
    ]
    requested_by: NonBlank
    settings: Settings
    model_identity: ModelIdentity
    trials: tuple[TrialInput, TrialInput, TrialInput]

    @model_validator(mode="after")
    def inventory(self) -> Self:
        if (
            tuple(t.scope.arm for t in self.trials) != ARMS
            or len({self.invocation_id, *(t.scope.attempt_id for t in self.trials)}) != 4
        ):
            raise ValueError("trial_operator_inventory")
        return self


def validate_document(raw: bytes, expected: str, prerequisite: dict[str, Any]) -> TrialRun:
    if digest(raw) != expected:
        raise ComparisonAdmissionError("trial_operator_declaration_changed")
    run = checked_record(TrialRun, raw)
    if run.settings.model_dump(mode="json") != prerequisite["settings"]:
        raise ComparisonAdmissionError("trial_operator_settings_changed")
    for trial, arm in zip(run.trials, prerequisite["arms"], strict=True):
        template = dict(arm["preparation_scope_template"])
        template.update(
            attempt_id=trial.scope.attempt_id, native_chain_hash=trial.scope.native_chain_hash
        )
        if trial.scope.model_dump(mode="json") != template:
            raise ComparisonAdmissionError("trial_operator_scope_changed")
    return run


class FrozenInputs:
    def __init__(self, path: Path, expected: str, run: TrialRun):
        self.path, self.expected, self.run = path, expected, run

    def require(self) -> None:
        if (
            digest(read_regular(self.path, 131072)) != self.expected
            or digest(read_regular(Path(__file__), 65536)) != self.run.operator_sha256
            or digest(read_regular(workspace() / PREREQUISITES, 131072)) != PREREQUISITES_HASH
            or any(
                (t.scope.code_hash, t.scope.lock_hash, t.scope.settings_hash)
                != (package_hash(), lock_hash(), single_settings_hash(self.run.settings))
                for t in self.run.trials
            )
        ):
            raise ComparisonAdmissionError("trial_operator_inputs_changed")
        for trial in self.run.trials:
            if trial.native is not None:
                native = checked_record(
                    NativeQualificationReferences, read_bound(workspace(), trial.native)
                )
                if (
                    native.identity_hash != trial.scope.native_chain_hash
                    or native.scope.arm != trial.scope.arm
                ):
                    raise ComparisonAdmissionError("trial_operator_native_changed")


def output_directory(run: TrialRun) -> Path:
    return workspace() / "experiments/prospective-preparation-trials" / run.invocation_id


def trial_directory(run: TrialRun, scope: ComparisonPreparationScope) -> Path:
    return (
        run.settings.data_dir / "qualifications/supported-comparison-trials" / scope.identity_hash
    )


def preflight(
    path: Path, expected: str
) -> tuple[FrozenInputs, list[ComparisonPreparationAdmission]]:
    if Path.cwd().resolve() != workspace():
        raise ComparisonAdmissionError("trial_operator_workspace")
    prerequisite_raw = read_regular(workspace() / PREREQUISITES, 131072)
    if digest(prerequisite_raw) != PREREQUISITES_HASH:
        raise ComparisonAdmissionError("trial_operator_prerequisites_changed")
    prerequisite = json.loads(prerequisite_raw)
    run = validate_document(read_regular(path, 131072), expected, prerequisite)
    frozen = FrozenInputs(path, expected, run)
    frozen.require()
    if output_directory(run).exists() or any(
        trial_directory(run, t.scope).exists() for t in run.trials
    ):
        raise ComparisonAdmissionError("trial_operator_consumed_no_resume")
    authorities = []
    for trial in run.trials:
        native = (
            checked_record(NativeQualificationReferences, read_bound(workspace(), trial.native))
            if trial.native is not None
            else None
        )
        authority = ComparisonPreparationAdmission(
            run.settings, trial.scope, run.model_identity, native
        )
        authority.validate()
        authorities.append(authority)
    for asset in prerequisite["local_assets"]:
        if digest(read_regular(Path(asset["path"]), 20 * 1024 * 1024)) != asset["sha256"]:
            raise ComparisonAdmissionError("trial_operator_asset_changed")
    return frozen, authorities


def verify_trial(
    authority: ComparisonPreparationAdmission, trial: ComparisonTrialEvidence
) -> dict[str, Any]:
    """Reproduce the later admission criteria without inventing a comparison freeze."""
    authority.validate()
    if trial.scope != authority.scope:
        raise ComparisonAdmissionError("comparison_trial_scope")
    bundle = checked_record(PortableRunBundle, read_bound(workspace(), trial.bundle, 16_777_216))
    store = Store(authority.settings.data_dir / "state.sqlite3")
    with store.transaction() as connection:
        connection.exec_driver_sql("PRAGMA query_only=ON")
        original = store._task(connection, bundle.task.task_id, "local-comparison-check")
        rows = BudgetLedger(store)._reservations(connection, original.task_id)
    if (
        original != bundle.task
        or rows != bundle.reservations
        or _usage(rows) != bundle.journal_usage
    ):
        raise ComparisonAdmissionError("comparison_trial_owned_root")
    objects = {o.digest: o.text for o in bundle.objects}
    provenance = RunProvenance.model_validate_json(objects[bundle.task.manifest_hash or ""])
    binding = verify_comparison_runtime(
        provenance.host_runtime, bundle.task, provenance.counter_profile_hash
    )
    if binding is not None:
        validate_root_metadata(authority.settings, binding, bundle.task)
    report = verify_bundle(bundle)
    scope = authority.scope
    if (
        binding is None
        or binding.purpose != "qualification"
        or binding.scope_hash != scope.identity_hash
        or binding.arm != scope.arm
        or binding.profile_hash != scope.profile_hash
        or binding.binding_hash != scope.binding_hash
        or binding.qualification_hash != scope.native_chain_hash
        or binding.evidence_kind != "actual_local_model"
        or bundle.task.limits != RootLimits()
        or report.error_code is not None
        or not report.citations
        or bundle.journal_usage.unresolved
        or not rows
        or provenance.model_identity != authority.identity.model_dump(mode="json")
        or provenance.published_at is None
        or provenance.published_at > datetime.now(UTC)
        or not bundle.task.created_at <= provenance.published_at < bundle.task.deadline_at
    ):
        raise ComparisonAdmissionError("comparison_actual_trial_required")
    for row in rows:
        if (
            row.state != "settled"
            or row.outcome != "ok"
            or row.overrun
            or row.retry_of is not None
            or row.created_at is None
            or row.reconciled_at is None
            or not bundle.task.created_at
            <= row.created_at
            <= row.reconciled_at
            < bundle.task.deadline_at
            or (row.kind == "model" and row.model_identity != authority.identity)
        ):
            raise ComparisonAdmissionError("comparison_trial_original_journal")
    if bundle.task.request.question != preparation_question():
        raise ComparisonAdmissionError("comparison_trial_question")
    criteria = None
    if scope.arm == ARMS[0]:
        if bundle.journal_usage.model_calls != 1 or provenance.model_options != {
            "temperature": 0,
            "seed": 0,
            "num_ctx": 24000,
            "num_predict": 2048,
        }:
            raise ComparisonAdmissionError("comparison_fixed_trial_allocation")
    else:
        observation = InvestigationResult.model_validate_json(
            objects[provenance.agent_trace_hash or ""]
        )
        criteria = agent_check_criteria(observation, report)
        if observation.evidence_kind != "actual_local_model" or not all(criteria.values()):
            raise ComparisonAdmissionError("comparison_agent_trial_criteria")
    return {
        "root_id": original.task_id,
        "usage": bundle.journal_usage.model_dump(mode="json"),
        "criteria": criteria,
        "published_at": provenance.published_at.isoformat(),
        "original_deadline_at": original.deadline_at.isoformat(),
    }


def save(path: Path, body: Any) -> None:
    _write_atomic(path, encoded(body).encode(), immutable=True)


async def execute(path: Path, expected: str) -> dict[str, Any]:
    frozen, authorities = preflight(path, expected)
    run = frozen.run
    directory = output_directory(run)
    if directory.resolve() != directory.absolute():
        raise ComparisonAdmissionError("trial_operator_output_path")
    try:
        directory.mkdir(parents=True, exist_ok=False)
    except FileExistsError:
        raise ComparisonAdmissionError("trial_operator_consumed_no_resume") from None
    save(
        directory / "claim.json",
        {
            "declaration_sha256": expected,
            "declaration": run.model_dump(mode="json"),
            "started_at": datetime.now(UTC).isoformat(),
            "maximum_roots": 3,
            "maximum_model_calls": 21,
            "sum_of_independent_input_ceilings": 60000,
            "sum_of_effective_output_ceilings": 10048,
            "root_limits": RootLimits().model_dump(mode="json"),
            "comparison_public_activation_authorized": False,
        },
    )
    outcomes = [
        {"arm": t.scope.arm, "scope_hash": t.scope.identity_hash, "status": "unstarted"}
        for t in run.trials
    ]
    current = None
    failure = None
    try:
        for authority, current in zip(authorities, outcomes, strict=True):
            frozen.require()
            current["status"] = "started"
            trial = await run_comparison_preparation_trial(
                authority, reference_root=workspace(), resume=False
            )
            frozen.require()
            if trial is None:
                raise ComparisonAdmissionError("comparison_trial_no_report")
            current.update(verify_trial(authority, trial))
            frozen.require()
            current["status"] = "passed"
            save(
                directory / (authority.scope.arm + "-references.json"),
                trial.model_dump(mode="json"),
            )
            save(directory / (authority.scope.arm + "-assessment.json"), current)
    except BaseException as error:
        if not isinstance(error, (Exception, asyncio.CancelledError)):
            raise
        failure = (
            "cancelled"
            if isinstance(error, asyncio.CancelledError)
            else getattr(error, "code", "trial_operator_stopped")
        )
        if current is not None:
            current.update(status="failed", error=failure)
    result = {
        "schema_version": "prospective-preparation-trials-result-v1",
        "invocation_id": run.invocation_id,
        "declaration_sha256": expected,
        "status": "stopped" if failure else "preparation_protocol_trials_passed",
        "error": failure,
        "trials": outcomes,
        "completed_at": datetime.now(UTC).isoformat(),
        "comparison_public_activation_executed": False,
    }
    save(directory / "result.json", result)
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("check", "execute"))
    parser.add_argument("declaration", type=Path)
    parser.add_argument("sha256")
    args = parser.parse_args(argv)
    try:
        if args.action == "check":
            frozen, _ = preflight(args.declaration, args.sha256)
            result = {
                "status": "declaration_valid_not_executed",
                "invocation_id": frozen.run.invocation_id,
            }
        else:
            result = asyncio.run(execute(args.declaration, args.sha256))
    except (ValueError, OSError, RuntimeError) as error:
        print(
            encoded(
                {"status": "blocked", "error": getattr(error, "code", "trial_operator_invalid")}
            )
        )
        return 2
    print(encoded(result))
    return 1 if result.get("error") else 0


if __name__ == "__main__":
    raise SystemExit(main())
