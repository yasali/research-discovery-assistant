"""Dedicated Coordinate service; saved inspection is independent of execution readiness."""

import asyncio
import fcntl
import os
import stat
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, Response
from pydantic import ValidationError

from research_assistant.acquisition import _write_atomic, read_regular
from research_assistant.budgets import BudgetLedger
from research_assistant.code_identity import lock_hash, package_hash
from research_assistant.comparison_manifest import checked_record
from research_assistant.config import Settings
from research_assistant.contracts import (
    ComparisonRow,
    EvidenceItem,
    ExecutionContext,
    ResearchReport,
    ResearchRequest,
    RootLimits,
    TaskRecord,
    canonical_json,
    text_sha256,
)
from research_assistant.coordinate import CoordinateEngine
from research_assistant.coordinate_artifacts import verify_coordinate_bundle
from research_assistant.coordinate_contracts import (
    WORKFLOW,
    CoordinateBundle,
    CoordinateObject,
    CoordinatePlan,
    CoordinateProvenance,
    CoordinateSubmission,
    Role,
)
from research_assistant.coordinate_evidence import CoordinateEvidence, CoordinateJoin
from research_assistant.coordinate_state import CoordinateState
from research_assistant.coordinate_worker import WorkerHost
from research_assistant.export import _text, markdown_report
from research_assistant.investigate import InvestigationRunner
from research_assistant.retention import (
    ReportRetentionService,
    retained_read,
    retained_status,
    retention_record,
)
from research_assistant.single_activation import SingleActivationProof
from research_assistant.single_readiness import single_settings_hash
from research_assistant.storage import ACTIVE, StorageError, Store
from research_assistant.workflow import _exclusive_task


class CoordinateService:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.store = Store(settings.data_dir / "state.sqlite3")
        self.ledger = BudgetLedger(self.store)

    def availability(self) -> dict[str, object]:
        from research_assistant.coordinate_readiness import load_coordinate_activation

        enabled = False
        try:
            load_coordinate_activation(self.settings)
            enabled = True
        except StorageError:
            pass
        return {
            "schema_version": "coordinate-availability-v1",
            "enabled": enabled,
            "reason": None if enabled else "coordinate_mode_not_ready",
            "worker_counts": [1, 2] if enabled else [],
            "implemented_worker_counts": [1, 2, 3],
        }

    def _execution(self) -> tuple[InvestigationRunner, SingleActivationProof | None]:
        from research_assistant.coordinate_readiness import (
            load_coordinate_activation,
            require_same_coordinate_activation,
        )
        from research_assistant.public_single import build_supported_runner
        from research_assistant.single_activation import load_single_activation

        proof = load_coordinate_activation(self.settings)
        single = load_single_activation(self.settings)
        if proof.declaration.single_proof_hash != single.identity_hash:
            raise StorageError("coordinate_mode_not_ready")
        runner = build_supported_runner(self.settings, single.scope, activation=single)
        native_admission = runner._admission_check

        def admission() -> None:
            require_same_coordinate_activation(self.settings, proof)
            if native_admission is not None:
                native_admission()

        runner._admission_check = admission
        return runner, single

    def directory(self, task_id: str) -> Path:
        return self.settings.data_dir.resolve() / "runs" / text_sha256(task_id) / "coordinate"

    def task(self, task_id: str, owner_id: str) -> TaskRecord:
        task = self.store.get_task(task_id, owner_id)
        if (task.request.mode, task.workflow_version) != ("single", WORKFLOW):
            raise StorageError("coordinate_task_unavailable")
        return task

    @retained_read
    def plan(self, task_id: str, owner_id: str) -> CoordinatePlan:
        self.task(task_id, owner_id)
        path = self.directory(task_id) / "plan.json"
        if path.resolve() != path.absolute():
            raise StorageError("coordinate_plan_integrity")
        try:
            plan = checked_record(CoordinatePlan, read_regular(path, 65536))
        except (ValueError, RuntimeError):
            raise StorageError("coordinate_plan_integrity") from None
        if (plan.task_id, plan.owner_id) != (task_id, owner_id):
            raise StorageError("coordinate_plan_integrity")
        return plan

    def state(self, task_id: str, owner_id: str) -> CoordinateState:
        task, plan = self.task(task_id, owner_id), self.plan(task_id, owner_id)
        evidence = CoordinateEvidence(self.settings, self.store, task, plan)
        return CoordinateState(
            self.settings, self.store, task, plan, validate_evidence=evidence.validate
        )

    def _validate_native_submission(self, submission: CoordinateSubmission, owner_id: str) -> None:
        """Trusted host policy; qualification operators use an explicit narrower host subclass."""
        from research_assistant.public_single import validate_public_single

        if submission.worker_count not in {1, 2}:
            raise StorageError("coordinate_worker_count_not_ready")
        validate_public_single(
            self.settings,
            self.store,
            ResearchRequest(
                question=submission.question,
                corpus_id=submission.corpus_id,
                filters=submission.filters,
                mode="single",
            ),
            owner_id,
            RootLimits(),
        )

    def create(
        self,
        submission: CoordinateSubmission,
        owner_id: str,
        *,
        on_admit: Callable[[TaskRecord], None] | None = None,
    ) -> TaskRecord:
        runner, activation = self._execution()
        if runner.settings != self.settings or runner.synthesis_style != "synthesis-2048-v1":
            raise StorageError("coordinate_worker_policy_mismatch")
        if runner.transport is None and activation is None:
            raise StorageError("coordinate_native_activation_required")
        if activation is not None:
            self._validate_native_submission(submission, owner_id)
        runner.qualify()
        current_lock = lock_hash()
        if current_lock is None or (runner.code_hash, runner.lock_hash) != (
            package_hash(),
            current_lock,
        ):
            raise StorageError("coordinate_source_changed")
        manifest = self.store.get_manifest(submission.corpus_id)
        now = datetime.now(UTC)
        plan = CoordinatePlan(
            task_id="task:" + uuid4().hex,
            owner_id=owner_id,
            submission=submission,
            created_at=now,
            deadline_at=now + timedelta(seconds=120),
            corpus_hash=text_sha256(canonical_json(manifest)),
            code_hash=package_hash(),
            lock_hash=current_lock,
            settings_hash=single_settings_hash(self.settings),
            native_proof_hash=activation.identity_hash
            if activation is not None
            else text_sha256("controlled-fixture-only"),
            evidence_kind="fixture" if runner.transport is not None else "actual_local_model",
            limits=RootLimits(),
        )
        task = TaskRecord(
            task_id=plan.task_id,
            owner_id=owner_id,
            request=plan.root_request,
            limits=plan.limits,
            created_at=now,
            deadline_at=plan.deadline_at,
            configuration_hash=plan.configuration_hash,
            workflow_version=WORKFLOW,
            execution_context=ExecutionContext(
                trace_id="trace:" + text_sha256(plan.task_id)[:32],
                request_hash=plan.root_request_hash,
                configuration_hash=plan.configuration_hash,
                code_hash=plan.code_hash,
                lock_hash=plan.lock_hash,
                corpus_hash=plan.corpus_hash,
                expected_model_tag=self.settings.model_tag,
                expected_model_digest=self.settings.expected_model_digest,
            ),
        )

        def publish() -> None:
            current_runner, current_activation = self._execution()
            if current_runner.settings != runner.settings or current_activation != activation:
                raise StorageError("coordinate_mode_not_ready")
            _write_atomic(
                self.directory(task.task_id) / "plan.json",
                canonical_json(plan).encode(),
                immutable=True,
            )
            if on_admit is not None:
                on_admit(task)

        return self.store.create_task(task, publish=publish)

    def engine(self, task_id: str, owner_id: str) -> CoordinateEngine:
        task = self.task(task_id, owner_id)
        runner, activation = self._execution()
        plan = self.plan(task_id, owner_id)
        return CoordinateEngine(
            WorkerHost(runner, task, plan, self.state(task_id, owner_id), activation)
        )

    async def execute(self, task_id: str, owner_id: str, *, resume: bool = False) -> CoordinateJoin:
        return await self.engine(task_id, owner_id).execute(resume=resume)

    def validate_resume(self, task_id: str, owner_id: str) -> None:
        engine = self.engine(task_id, owner_id)
        with _exclusive_task(self.directory(task_id).parent / "execution.lock"):
            engine.host.state.load()
            engine.host.check(engine.host.plan.assignments[0])

    def cancel(self, task_id: str, owner_id: str) -> TaskRecord:
        task = self.task(task_id, owner_id)
        return (
            self.store.transition_task(task_id, owner_id, "cancelled")
            if task.status in ACTIVE
            else task
        )

    def execution_active(self, task_id: str, owner_id: str) -> bool:
        self.task(task_id, owner_id)
        descriptor = None
        try:
            descriptor = os.open(
                self.directory(task_id).parent / "execution.lock",
                os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
            )
            if not stat.S_ISREG(os.fstat(descriptor).st_mode):
                raise StorageError("task_lock_unavailable")
            try:
                fcntl.flock(descriptor, fcntl.LOCK_SH | fcntl.LOCK_NB)
            except BlockingIOError:
                return True
            return False
        except FileNotFoundError:
            return False
        except OSError:
            raise StorageError("task_lock_unavailable") from None
        finally:
            if descriptor is not None:
                os.close(descriptor)

    @retained_read
    def export_bundle(self, task_id: str, owner_id: str) -> CoordinateBundle:
        task = self.task(task_id, owner_id)
        if task.report_hash is None or task.manifest_hash is None or task.checkpoint_hash is None:
            raise StorageError("coordinate_report_unavailable")
        state = self.state(task_id, owner_id)
        checkpoint = state.load(active=False)
        required = {task.report_hash, task.manifest_hash, task.checkpoint_hash}
        for slot in checkpoint.slots:
            if slot.snapshot_hash is None or slot.evidence_hash is None:
                raise StorageError("coordinate_report_unavailable")
            required.update((slot.snapshot_hash, slot.evidence_hash))
        objects = []
        for digest in sorted(required):
            body = read_regular(state.object_path(digest), 8 * 1024 * 1024).decode()
            objects.append(CoordinateObject(sha256=digest, body=body))
        with self.store.transaction() as connection:
            reservations = self.ledger._reservations(connection, task_id)
        bundle = CoordinateBundle(
            captured_at=datetime.now(UTC),
            task=task,
            corpus=self.store.get_manifest(task.request.corpus_id),
            plan=state.plan,
            report=state.read(ResearchReport, task.report_hash),
            provenance=state.read(CoordinateProvenance, task.manifest_hash),
            reservations=reservations,
            objects=tuple(objects),
        )
        if len(bundle.model_dump_json().encode()) > 32 * 1024 * 1024:
            raise StorageError("coordinate_bundle_capacity")
        verify_coordinate_bundle(bundle)
        return bundle

    @retained_read
    def read(self, task_id: str, owner_id: str) -> CoordinateJoin:
        return verify_coordinate_bundle(self.export_bundle(task_id, owner_id))

    @retained_read
    def trace(self, task_id: str, owner_id: str) -> dict[str, object]:
        task, plan = self.task(task_id, owner_id), self.plan(task_id, owner_id)
        state = self.state(task_id, owner_id)
        checkpoint = state.load(active=False) if task.checkpoint_hash is not None else None
        workers = []
        if checkpoint is not None:
            for a, slot in zip(plan.assignments, checkpoint.slots, strict=True):
                snapshot = state.worker_snapshot(checkpoint, a)
                workers.append(
                    {
                        "assignment": a.model_dump(mode="json"),
                        "slot": slot.model_dump(mode="json"),
                        "result": snapshot.result.model_dump(mode="json")
                        if snapshot is not None
                        else None,
                    }
                )
        return {
            "schema_version": "coordinate-trace-v1",
            "task_id": task_id,
            "plan": plan.model_dump(mode="json"),
            "workers": workers,
            "provenance": self.read(task_id, owner_id).provenance.model_dump(mode="json")
            if task.report_hash
            else None,
        }

    @retained_status
    def inspect(self, task_id: str, owner_id: str) -> dict[str, object]:
        task = self.task(task_id, owner_id)
        retention = retention_record(self.settings.data_dir, task)
        if retention is not None and retention.status != "retained":
            return {
                "task_id": task_id,
                "run_mode": "coordinate",
                "request_origin": "retained_native_root",
                "status": task.status,
                "request": task.request.model_dump(mode="json"),
                "created_at": task.created_at.isoformat(),
                "deadline_at": task.deadline_at.isoformat(),
                "usage": self.ledger.usage(task_id, owner_id).model_dump(mode="json"),
                "limits": task.limits.model_dump(mode="json"),
                "error": task.last_error_code,
                "execution_active": self.execution_active(task_id, owner_id),
                "checkpoint_available": False,
                "worker_count": None,
                "workers": [],
                "report": None,
                "provenance": None,
                "claim_workers": [],
                "trace_id": task.execution_context.trace_id if task.execution_context else None,
                "retention": retention.model_dump(mode="json"),
            }
        plan = self.plan(task_id, owner_id)
        checkpoint = None
        error = None
        try:
            if task.checkpoint_hash is not None:
                checkpoint = self.state(task_id, owner_id).load(active=False)
        except StorageError as failure:
            error = failure.code
        joined = self.read(task_id, owner_id) if task.report_hash else None
        report = joined.report if joined is not None else None
        claim_workers: list[dict[str, object]] = []
        if joined is not None:
            attributed: dict[str, tuple[EvidenceItem, set[Role]]] = {}
            origins = {o.claim_hash: o.worker_ids for o in joined.provenance.origins}
            objects: list[EvidenceItem | ComparisonRow] = [
                *joined.report.findings,
                *joined.report.disagreements,
                *joined.report.comparison_rows,
            ]
            for item in objects:
                workers = origins.get(text_sha256(canonical_json(item)), ())
                claims = item.evidence_items() if isinstance(item, ComparisonRow) else (item,)
                for claim in claims:
                    _, roles = attributed.setdefault(canonical_json(claim), (claim, set()))
                    roles.update(workers)
            claim_workers = [
                {
                    "claim": claim.model_dump(mode="json"),
                    "workers": tuple(role for role in plan.roles if role in roles),
                }
                for claim, roles in attributed.values()
            ]
        return {
            "task_id": task_id,
            "status": task.status,
            "request": plan.submission.model_dump(mode="json"),
            "worker_count": plan.submission.worker_count,
            "workers": [s.model_dump(mode="json") for s in checkpoint.slots]
            if checkpoint is not None
            else [],
            "created_at": task.created_at.isoformat(),
            "deadline_at": task.deadline_at.isoformat(),
            "usage": self.ledger.usage(task_id, owner_id).model_dump(mode="json"),
            "limits": task.limits.model_dump(mode="json"),
            "error": task.last_error_code or error,
            "execution_active": self.execution_active(task_id, owner_id),
            "checkpoint_available": checkpoint is not None,
            "trace_id": task.execution_context.trace_id if task.execution_context else None,
            "report": report.model_dump(mode="json") if report is not None else None,
            "provenance": joined.provenance.model_dump(mode="json") if joined is not None else None,
            "claim_workers": claim_workers,
        }

    def markdown(self, task_id: str, owner_id: str) -> str:
        task = self.task(task_id, owner_id)
        joined = self.read(task_id, owner_id)
        body = markdown_report(
            joined.report,
            task,
            joined.provenance.usage,
            mode_label="coordinate",
            selection_note="At most ten registered papers support retained worker claims. "
            "A shared source is not independent confirmation; coverage remains partial.",
        )
        body += "\n## Worker origins and overlap\n\n"
        for origin in joined.provenance.origins:
            body += f"- {_text(origin.claim_hash)}: {_text(', '.join(origin.worker_ids))}\n"
        body += f"\nRepeated tool actions: {joined.provenance.repeated_tool_actions}; "
        body += f"overlapping passages: {joined.provenance.overlapping_passages}; "
        body += f"overlapping paper versions: {joined.provenance.overlapping_paper_versions}.\n"
        return body


def mount_coordinate_routes(
    app: FastAPI,
    service: CoordinateService,
    jobs: dict[str, asyncio.Task[None]],
    *,
    owner: Callable[[], str],
) -> None:
    retention = ReportRetentionService(service.settings.data_dir, service.store)

    async def execute(task_id: str, *, recover: bool = False) -> None:
        try:
            await service.execute(task_id, owner(), resume=recover)
        except asyncio.CancelledError:
            raise
        except Exception:
            # A rejected admission/recovery may be concurrent with the actual lock holder.
            # Never transition another execution's root on behalf of this request.
            pass

    def schedule(task_id: str, *, recover: bool = False) -> None:
        job = asyncio.create_task(execute(task_id, recover=recover), name=task_id)
        jobs[task_id] = job
        job.add_done_callback(lambda done: jobs.pop(task_id, None))

    @app.get("/api/coordinate/availability")
    def availability() -> dict[str, object]:
        return service.availability()

    @app.post("/api/coordinate/tasks", status_code=202)
    async def create(request: Request) -> JSONResponse:
        try:
            submission = CoordinateSubmission.model_validate_json(await request.body())
        except ValidationError:
            return JSONResponse({"error": "invalid_request"}, status_code=422)
        if jobs:
            return JSONResponse({"error": "workspace_busy"}, status_code=409)
        task = service.create(submission, owner(), on_admit=retention.public_admission)
        schedule(task.task_id)
        return JSONResponse({"task_id": task.task_id, "status": task.status}, status_code=202)

    @app.get("/api/coordinate/tasks/{task_id}")
    def status(task_id: str) -> dict[str, object]:
        view = service.inspect(task_id, owner())
        view["execution_active"] = bool(view["execution_active"] or task_id in jobs)
        return view

    @app.get("/api/coordinate/tasks/{task_id}/report")
    def report(task_id: str) -> Response:
        return Response(
            service.read(task_id, owner()).report.model_dump_json(), media_type="application/json"
        )

    @app.get("/api/coordinate/tasks/{task_id}/provenance")
    def provenance(task_id: str) -> Response:
        return Response(
            service.read(task_id, owner()).provenance.model_dump_json(),
            media_type="application/json",
        )

    @app.get("/api/coordinate/tasks/{task_id}/trace")
    def trace(task_id: str) -> JSONResponse:
        return JSONResponse(service.trace(task_id, owner()), headers={"Cache-Control": "no-store"})

    @app.post("/api/coordinate/tasks/{task_id}/cancel")
    async def cancel(task_id: str) -> dict[str, str]:
        task = service.cancel(task_id, owner())
        job = jobs.get(task_id)
        if job is not None:
            job.cancel()
        return {"task_id": task_id, "status": task.status}

    @app.post("/api/coordinate/tasks/{task_id}/resume", status_code=202)
    async def resume(task_id: str) -> JSONResponse:
        # Check ownership even when workspace admission or actual readiness is closed.
        service.task(task_id, owner())
        if jobs:
            return JSONResponse({"error": "workspace_busy"}, status_code=409)
        service.validate_resume(task_id, owner())
        schedule(task_id, recover=True)
        return JSONResponse({"task_id": task_id, "status": "resuming"}, status_code=202)

    @app.get("/api/coordinate/tasks/{task_id}/export")
    def export(task_id: str, format: str = "markdown") -> Response:
        if format == "bundle":
            return Response(
                service.export_bundle(task_id, owner()).model_dump_json(),
                media_type="application/json",
                headers={"Content-Disposition": 'attachment; filename="coordinate-run.json"'},
            )
        if format != "markdown":
            return JSONResponse({"error": "invalid_export_format"}, status_code=422)
        return Response(
            service.markdown(task_id, owner()),
            media_type="text/markdown",
            headers={"Content-Disposition": 'attachment; filename="coordinate-report.md"'},
        )
