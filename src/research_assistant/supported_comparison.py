"""Fifteen-slot supported comparison coordinator. Execution is explicit, never readiness."""

import asyncio
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx

from research_assistant.acquisition import _write_atomic, read_regular
from research_assistant.budgets import BudgetLedger, BudgetUsage
from research_assistant.comparison_admission import ComparisonAdmission
from research_assistant.comparison_manifest import (
    Arm,
    ComparisonAdmissionError,
    ComparisonExecutionManifest,
    encoded,
)
from research_assistant.comparison_runner import build_comparison_runner
from research_assistant.config import Settings
from research_assistant.contracts import (
    EvaluationBinding,
    ResearchRequest,
    canonical_json,
    text_sha256,
)
from research_assistant.evaluation import material_claims
from research_assistant.single_artifacts import export_bundle
from research_assistant.single_readiness import public_single_recipe
from research_assistant.storage import ACTIVE, StorageError, Store, _root
from research_assistant.tracing import verify_bundle
from research_assistant.workflow import FixedWorkflow, _exclusive_task


def _directory(settings: Settings, manifest_hash: str) -> Path:
    if len(manifest_hash) != 64 or any(c not in "0123456789abcdef" for c in manifest_hash):
        raise ComparisonAdmissionError("comparison_manifest_hash")
    path = (
        settings.data_dir.resolve() / "runs" / text_sha256("supported-comparison:" + manifest_hash)
    )
    if path.resolve() != path.absolute():
        raise ComparisonAdmissionError("comparison_run_path")
    return path


def _write(path: Path, value: Any, *, immutable: bool = True) -> None:
    _write_atomic(path, encoded(value).encode(), immutable=immutable)


def _read(path: Path) -> Any:
    from research_assistant.comparison_manifest import decode

    return decode(read_regular(path, 16_777_216))


def _error(error: BaseException) -> str:
    if isinstance(error, asyncio.CancelledError):
        return "cancelled"
    if isinstance(error, (ComparisonAdmissionError, StorageError)):
        return error.code
    from research_assistant.adapters.model import ModelError
    from research_assistant.budgets import BudgetError

    if isinstance(error, (ModelError, BudgetError)):
        return error.code
    return "comparison_execution_interrupted"


def _observe(settings: Settings, root_id: str) -> dict[str, Any]:
    store = Store(settings.data_dir / "state.sqlite3")
    owner = "local-comparison"
    task = store.get_task(root_id, owner)
    book = BudgetLedger(store)
    with store.transaction() as connection:
        connection.exec_driver_sql("PRAGMA query_only=ON")
        reservations = book._reservations(connection, root_id)
    usage = book.usage(root_id, owner)
    result: dict[str, Any] = {
        "root_id": root_id,
        "status": task.status,
        "error": task.last_error_code,
        "root_hash": text_sha256(_root(task)),
        "report_hash": task.report_hash,
        "manifest_hash": task.manifest_hash,
        "original_created_at": task.created_at.isoformat(),
        "original_deadline_at": task.deadline_at.isoformat(),
        "usage": usage.model_dump(mode="json"),
        "reservations": [row.model_dump(mode="json") for row in reservations],
        "total_material_claims": None,
        "claim_reviews": 0,
        "semantic_review": None,
    }
    if task.report_hash is not None:
        try:
            bundle = (
                export_bundle(settings.data_dir, root_id, owner)
                if task.request.mode == "single"
                else FixedWorkflow(settings).export_bundle(root_id, owner)
            )
            report = verify_bundle(bundle)
            if bundle.task != task or bundle.reservations != reservations:
                raise ValueError("journal_changed")
            # New comparison reports may never be rehabilitated after their original deadline.
            objects = {o.digest: o.text for o in bundle.objects}
            from research_assistant.tracing import RunProvenance

            prov = RunProvenance.model_validate_json(objects[task.manifest_hash or ""])
            if (
                prov.published_at is None
                or not task.created_at <= prov.published_at < task.deadline_at
            ):
                raise ValueError("late_comparison_publication")
            result.update(
                total_material_claims=len(material_claims(report)),
                semantic_review=report.semantic_review,
                error=report.error_code,
            )
        except Exception:
            result["observation_error"] = "comparison_report_unavailable_or_changed"
    return result


def _scheduled(plan: dict[str, Any]) -> list[dict[str, Any]]:
    return [dict(row) for row in plan["planned_slots"]]


def _header(settings: Settings, manifest_hash: str) -> tuple[Path, dict[str, Any], dict[str, Any]]:
    directory = _directory(settings, manifest_hash)
    header = _read(directory / "header.json")
    manifest = ComparisonExecutionManifest.model_validate_json(header["manifest_json"])
    if manifest.identity_hash != manifest_hash or header["manifest_hash"] != manifest_hash:
        raise ComparisonAdmissionError("comparison_run_header")
    raw = header["proposal_json"].encode()
    if text_sha256(raw.decode()) != manifest.proposal.sha256:
        raise ComparisonAdmissionError("comparison_run_proposal")
    from research_assistant.comparison_manifest import decode

    plan = decode(raw)
    if len(plan["planned_slots"]) != 15:
        raise ComparisonAdmissionError("comparison_run_inventory")
    return directory, header, plan


def inspect_supported_comparison(settings: Settings, manifest_hash: str) -> dict[str, Any]:
    """Passive historical observation. No current qualification, assets or model permission."""
    directory, header, plan = _header(settings, manifest_hash)
    rows = _scheduled(plan)
    seen: set[str] = set()
    for index, row in enumerate(rows):
        intent_path, linked_path, outcome_path = [
            directory / f"{kind}-{index:02}.json" for kind in ("intent", "linked", "outcome")
        ]
        row.update(
            root_id=None,
            creation_intent=False,
            root_linked=False,
            usage=None,
            total_material_claims=None,
            claim_reviews=0,
            semantic_review=None,
            latency_seconds=None,
        )
        if not intent_path.exists():
            if linked_path.exists() or outcome_path.exists():
                raise ComparisonAdmissionError("comparison_orphan_slot_event")
            continue
        intent = _read(intent_path)
        expected_id = "task:" + text_sha256(manifest_hash + ":" + row["slot"])[:32]
        if intent["slot"] != row["slot"] or intent["root_id"] != expected_id or expected_id in seen:
            raise ComparisonAdmissionError("comparison_creation_intent_identity")
        seen.add(expected_id)
        row.update(root_id=expected_id, creation_intent=True, status="uncertain")
        if not linked_path.exists():
            # Retain any consumed charge even if the creation/link boundary was interrupted.
            try:
                row.update(_observe(settings, expected_id))
                row.update(status="uncertain", error="comparison_creation_link_uncertain")
            except StorageError:
                row["error"] = "comparison_creation_link_uncertain"
            continue
        linked = _read(linked_path)
        actual = _observe(settings, expected_id)
        if linked["root_id"] != expected_id or linked["root_hash"] != actual["root_hash"]:
            raise ComparisonAdmissionError("comparison_original_root_changed")
        row.update(actual, root_linked=True)
        if outcome_path.exists():
            outcome = _read(outcome_path)
            # Reconstruct usage/status from the original owned journal; a summary is not authority.
            if outcome["root_id"] != expected_id or any(
                outcome.get(key) != actual.get(key)
                for key in (
                    "status",
                    "root_hash",
                    "report_hash",
                    "manifest_hash",
                    "usage",
                    "reservations",
                    "original_created_at",
                    "original_deadline_at",
                    "total_material_claims",
                    "semantic_review",
                )
            ):
                raise ComparisonAdmissionError("comparison_outcome_journal_changed")
            started = datetime.fromisoformat(intent["started_at"])
            finished = datetime.fromisoformat(outcome["finished_at"])
            if (
                started > datetime.fromisoformat(actual["original_created_at"])
                or finished < datetime.fromisoformat(actual["original_created_at"])
                or outcome.get("latency_seconds") != (finished - started).total_seconds()
            ):
                raise ComparisonAdmissionError("comparison_original_latency_changed")
            row["latency_seconds"] = outcome["latency_seconds"]
            row["execution_error"] = outcome.get("execution_error")
    usages = [BudgetUsage.model_validate(row["usage"]) for row in rows if row["usage"] is not None]
    totals = {
        key: sum(getattr(usage, key) for usage in usages)
        for key in (
            "tool_attempts",
            "model_calls",
            "input_tokens",
            "output_tokens",
            "unresolved",
        )
    }
    stop = _read(directory / "stop.json") if (directory / "stop.json").exists() else None
    return {
        "schema_version": "supported-comparison-observation-v1",
        "manifest_hash": manifest_hash,
        "producing_code_hash": json.loads(header["manifest_json"])["code_hash"],
        "planned": 15,
        "creation_intents": sum(row["creation_intent"] for row in rows),
        "linked_roots": sum(row["root_linked"] for row in rows),
        "unstarted": sum(not row["creation_intent"] for row in rows),
        "outcomes": rows,
        "usage": totals,
        "stop": stop,
        "claim_reviews": 0,
        "task_semantic_reviews": 0,
        "scientific_acceptance": "unreviewed",
        "state": "stopped"
        if stop
        else "completed"
        if all(row["status"] in {"completed", "partial"} for row in rows)
        else "interrupted",
    }


def _inputs(
    admission: ComparisonAdmission, slot: str
) -> tuple[Arm, ResearchRequest, EvaluationBinding]:
    plan = admission.plan.body
    task = next(t for t in plan["tasks"] if slot.endswith(":" + t["task_id"] + ":1"))
    arm = next(
        arm
        for arm in ("matched_fixed_report2048", "single_required_gaps", "single_variant")
        if slot == f"proposal-v1:{arm}:{task['task_id']}:1"
    )
    from typing import cast

    evaluation = EvaluationBinding(
        evaluation_id="supported-comparison:" + admission.identity_hash,
        development_task_id=task["task_id"],
        repetition=1,
        taskset_hash=text_sha256(encoded(plan["tasks"])),
        source_task_file_hash=admission.manifest.proposal.sha256,
        review_basis="human_source_review",
    )
    request = ResearchRequest(
        question=task["question"],
        corpus_id=public_single_recipe().corpus_id,
        mode="fixed" if arm == "matched_fixed_report2048" else "single",
    )
    return cast(Arm, arm), request, evaluation


async def run_supported_comparison(
    admission: ComparisonAdmission,
    *,
    transport: httpx.AsyncBaseTransport | None = None,
    resume: bool = False,
) -> dict[str, Any]:
    if type(admission) is not ComparisonAdmission:
        raise ComparisonAdmissionError("comparison_trusted_authority_required")
    admission.validate()  # Before any directory, lock, slot claim or provider request.
    settings, manifest = admission.settings, admission.manifest
    directory = _directory(settings, admission.identity_hash)
    if resume:
        _, header, _ = _header(settings, admission.identity_hash)
        if header["manifest_json"] != canonical_json(manifest):
            raise ComparisonAdmissionError("comparison_recovery_manifest_changed")
    else:
        try:
            directory.mkdir(parents=True, exist_ok=False)
        except FileExistsError:
            raise ComparisonAdmissionError("comparison_attempt_already_claimed") from None
        _write(
            directory / "header.json",
            {
                "schema_version": "supported-comparison-run-v1",
                "manifest_hash": admission.identity_hash,
                "manifest_json": canonical_json(manifest),
                "proposal_json": admission.plan.raw.decode(),
                "claimed_at": datetime.now(UTC).isoformat(),
            },
        )
    with _exclusive_task(directory / "execution.lock"):
        if (directory / "stop.json").exists():
            raise ComparisonAdmissionError("comparison_stopped_no_retry")
        admission.validate()
        for index, planned in enumerate(admission.plan.schedule):
            outcome_path = directory / f"outcome-{index:02}.json"
            if outcome_path.exists():
                # Verify all prior original roots/denominators before another dependent slot.
                prior = inspect_supported_comparison(settings, admission.identity_hash)
                row = prior["outcomes"][index]
                if (
                    row["status"] not in {"completed", "partial"}
                    or row.get("error") is not None
                    or row.get("execution_error") is not None
                    or row.get("usage") is None
                    or row["usage"]["unresolved"]
                    or row.get("observation_error") is not None
                ):
                    _write(
                        directory / "stop.json",
                        {
                            "slot": planned["slot"],
                            "error": "comparison_unsuccessful_recovered_outcome",
                        },
                    )
                    break
                continue
            intent_path, linked_path = (
                directory / f"intent-{index:02}.json",
                directory / f"linked-{index:02}.json",
            )
            runner = None
            root = None
            execution_error = None
            started_at = datetime.now(UTC)
            try:
                admission.validate()
                arm, request, evaluation = _inputs(admission, planned["slot"])
                runner = build_comparison_runner(
                    admission,
                    arm=arm,
                    slot=planned["slot"],
                    request=request,
                    evaluation=evaluation,
                    transport=transport,
                )
                binding = runner.root_binding
                if intent_path.exists():
                    if not resume or not linked_path.exists():
                        raise ComparisonAdmissionError("comparison_creation_link_uncertain")
                    intent = _read(intent_path)
                    started_at = datetime.fromisoformat(intent["started_at"])
                    if intent["binding_json"] != canonical_json(binding):
                        raise ComparisonAdmissionError("comparison_recovery_binding_changed")
                    root = runner.store.get_task(binding.root_id, "local-comparison")
                    linked = _read(linked_path)
                    if linked["root_hash"] != text_sha256(_root(root)):
                        raise ComparisonAdmissionError("comparison_original_root_changed")
                    runner.check_root(root)
                    usage = BudgetLedger(runner.store).usage(root.task_id, root.owner_id)
                    if root.status in {"completed", "partial", "failed", "cancelled"}:
                        pass
                    elif root.status == "queued" and not (
                        usage.model_calls
                        or usage.tool_attempts
                        or usage.unresolved
                        or root.checkpoint_hash
                    ):
                        await runner.execute(root.task_id, root.owner_id)
                    else:
                        await runner.resume(root.task_id, root.owner_id)
                else:
                    _write(
                        intent_path,
                        {
                            "slot": planned["slot"],
                            "root_id": binding.root_id,
                            "binding_json": canonical_json(binding),
                            "created_at": datetime.now(UTC).isoformat(),
                            "started_at": started_at.isoformat(),
                        },
                    )
                    root = runner.create_bound_task(request)
                    _write(
                        linked_path,
                        {"root_id": root.task_id, "root_hash": text_sha256(_root(root))},
                    )
                    await runner.execute(root.task_id, root.owner_id)
            except BaseException as error:
                if not isinstance(error, (Exception, asyncio.CancelledError)):
                    raise
                execution_error = _error(error)
                if root is not None:
                    store = Store(settings.data_dir / "state.sqlite3")
                    current = store.get_task(root.task_id, root.owner_id)
                    if current.status in ACTIVE:
                        store.transition_task(
                            root.task_id,
                            root.owner_id,
                            "cancelled" if isinstance(error, asyncio.CancelledError) else "failed",
                            code=execution_error,
                        )
            if root is not None:
                actual = _observe(settings, root.task_id)
                actual["execution_error"] = execution_error
                finished = datetime.now(UTC)
                actual["finished_at"] = finished.isoformat()
                actual["latency_seconds"] = (finished - started_at).total_seconds()
                _write(outcome_path, actual)
                unsuccessful = (
                    actual["status"] not in {"completed", "partial"}
                    or actual["error"] is not None
                    or actual["usage"]["unresolved"]
                    or actual.get("observation_error") is not None
                )
            else:
                unsuccessful = True
            if execution_error is not None or unsuccessful:
                _write(
                    directory / "stop.json",
                    {
                        "slot": planned["slot"],
                        "error": execution_error or "comparison_unsuccessful_outcome",
                    },
                )
                break
        result = inspect_supported_comparison(settings, admission.identity_hash)
        _write(directory / "summary.json", result, immutable=False)
        return result
