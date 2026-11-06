"""Explicit separately scoped preparation trials; never invoked by readiness or imports."""

import asyncio
import hashlib
from pathlib import Path

import httpx

from research_assistant.acquisition import _write_atomic
from research_assistant.comparison_admission import preparation_question
from research_assistant.comparison_manifest import (
    ARMS,
    ComparisonAdmissionError,
    ComparisonReference,
    ComparisonTrialEvidence,
    encoded,
)
from research_assistant.comparison_runner import (
    ComparisonPreparationAdmission,
    build_comparison_runner,
)
from research_assistant.contracts import ResearchRequest, canonical_json
from research_assistant.single_readiness import public_single_recipe
from research_assistant.storage import ACTIVE
from research_assistant.supported_comparison import _error
from research_assistant.tracing import verify_bundle


async def run_comparison_preparation_trial(
    authority: ComparisonPreparationAdmission,
    *,
    reference_root: Path,
    transport: httpx.AsyncBaseTransport | None = None,
    resume: bool = False,
) -> ComparisonTrialEvidence | None:
    if type(authority) is not ComparisonPreparationAdmission:
        raise ComparisonAdmissionError("comparison_preparation_authority_required")
    authority.validate()
    scope = authority.scope
    directory = (
        authority.settings.data_dir
        / "qualifications"
        / "supported-comparison-trials"
        / scope.identity_hash
    )
    if directory.resolve() != directory.absolute() or not directory.is_relative_to(
        reference_root.resolve()
    ):
        raise ComparisonAdmissionError("comparison_trial_reference_root")
    request = ResearchRequest(
        question=preparation_question(),
        corpus_id=public_single_recipe().corpus_id,
        mode="fixed" if scope.arm == ARMS[0] else "single",
    )
    runner = build_comparison_runner(
        authority,
        arm=scope.arm,
        slot="qualification:" + scope.arm,
        request=request,
        evaluation=None,
        transport=transport,
    )
    task = None
    failure = None
    try:
        if resume:
            task = runner.store.get_task(runner.root_binding.root_id, "local-comparison-check")
            runner.check_root(task)
            if task.report_hash is not None:
                pass
            elif task.status == "queued":
                from research_assistant.budgets import BudgetLedger

                usage = BudgetLedger(runner.store).usage(task.task_id, task.owner_id)
                if (
                    usage.model_calls
                    or usage.tool_attempts
                    or usage.unresolved
                    or task.checkpoint_hash
                ):
                    raise ComparisonAdmissionError("comparison_preparation_creation_uncertain")
                await runner.execute(task.task_id, task.owner_id)
            else:
                await runner.resume(task.task_id, task.owner_id)
        else:
            task = runner.create_bound_task(request)
            await runner.execute(task.task_id, task.owner_id)
    except BaseException as error:
        if not isinstance(error, (Exception, asyncio.CancelledError)):
            raise
        failure = _error(error)
        if task is not None:
            current = runner.store.get_task(task.task_id, task.owner_id)
            if current.status in ACTIVE:
                runner.store.transition_task(
                    task.task_id,
                    task.owner_id,
                    "cancelled" if isinstance(error, asyncio.CancelledError) else "failed",
                    code=failure,
                )
    if task is None:
        # A consumed/uncertain creation boundary is never silently retried or replaced.
        if failure is not None:
            raise ComparisonAdmissionError(failure)
        return None
    from research_assistant.budgets import BudgetLedger

    current = runner.store.get_task(task.task_id, task.owner_id)
    status = {
        "root_id": task.task_id,
        "scope_hash": scope.identity_hash,
        "status": current.status,
        "error": failure or current.last_error_code,
        "usage": BudgetLedger(runner.store)
        .usage(task.task_id, task.owner_id)
        .model_dump(mode="json"),
        "original_created_at": task.created_at.isoformat(),
        "original_deadline_at": task.deadline_at.isoformat(),
    }
    # An append-only status observation preserves failures and unknown charges.
    raw = encoded(status).encode()
    digest = hashlib.sha256(raw).hexdigest()
    _write_atomic(directory / "observations" / (digest + ".json"), raw, immutable=True)
    if current.report_hash is None:
        return None
    bundle = runner.export_bundle(task.task_id, task.owner_id)
    verify_bundle(bundle)
    body = canonical_json(bundle).encode()
    bundle_path = directory / "bundle.json"
    _write_atomic(bundle_path, body, immutable=True)
    trial = ComparisonTrialEvidence(
        schema_version="comparison-trial-evidence-v1",
        scope=scope,
        bundle=ComparisonReference(
            path=bundle_path.relative_to(reference_root.resolve()).as_posix(),
            sha256=hashlib.sha256(body).hexdigest(),
        ),
    )
    _write_atomic(directory / "trial.json", canonical_json(trial).encode(), immutable=True)
    return trial
