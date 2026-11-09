"""Local mode routing; saved reads require neither inference permission nor model assets."""

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING
from uuid import uuid4

from research_assistant.config import Settings
from research_assistant.contracts import (
    EvaluationBinding,
    ExecutionContext,
    ResearchReport,
    ResearchRequest,
    RootLimits,
    TaskRecord,
    canonical_json,
    text_sha256,
    validate_research_request,
)
from research_assistant.public_single import (
    build_supported_runner,
    require_public_single_acceptance,
    validate_public_single,
)
from research_assistant.retention import retained_read
from research_assistant.runtime_readiness import (
    SCOPED_WORKFLOW,
    load_task_readiness,
    publish_task_readiness,
)
from research_assistant.single_activation import SingleActivationProof
from research_assistant.single_artifacts import export_bundle
from research_assistant.single_readiness import SingleReadinessScope, require_scope_match
from research_assistant.storage import StorageError
from research_assistant.tracing import (
    PortableRunBundle,
    RunProvenance,
    TaskDiagnostic,
    verify_bundle,
)
from research_assistant.workflow import FixedWorkflow, _exclusive_task

if TYPE_CHECKING:
    from research_assistant.investigate import InvestigationRunner


def require_single_acceptance() -> None:
    # T014/T025 actual-agent checks failed, with unresolved provider consumption. New
    # counter receipts alone cannot accept that failure or authorize public inference.
    # A later evidence-backed acceptance change must remove this gate; no user setting does.
    raise StorageError("single_mode_not_ready")


def public_modes(settings: Settings | None = None) -> dict[str, object]:
    enabled = False
    if settings is not None:
        try:
            require_public_single_acceptance(settings)
            enabled = True
        except StorageError:
            pass
    return {
        "default": "fixed",
        "fixed": {"enabled": True},
        "single": {"enabled": True}
        if enabled
        else {"enabled": False, "reason": "single_mode_not_ready"},
    }


class ResearchWorkflow(FixedWorkflow):
    def __init__(self, settings: Settings, *, investigation: "InvestigationRunner | None" = None):
        super().__init__(settings)
        if investigation is not None and investigation.settings != settings:
            raise ValueError("workflow_settings_mismatch")
        self._investigation = investigation

    def _single(
        self,
        scope: SingleReadinessScope | None = None,
        activation: SingleActivationProof | None = None,
    ) -> "InvestigationRunner":
        if scope is not None:
            runner = build_supported_runner(self.settings, scope, activation=activation)
            require_scope_match(runner.readiness_scope, scope)
            return runner
        # Legacy injected engineering fixtures still require the separate closed baseline gate.
        if (
            self._investigation is not None
            and getattr(self._investigation, "readiness_scope", None) is None
        ):
            return self._investigation
        raise StorageError("single_mode_not_ready")

    def _public_runner(self, task: TaskRecord) -> "InvestigationRunner":
        proof = require_public_single_acceptance(self.settings)
        if task.workflow_version != SCOPED_WORKFLOW:
            raise StorageError("single_mode_not_ready")
        try:
            declared = load_task_readiness(self.settings.data_dir, task)
            if declared is None:
                raise ValueError("missing original scope")
            require_scope_match(declared.scope, proof.scope)
        except ValueError:
            raise StorageError("single_mode_not_ready") from None
        validate_public_single(
            self.settings,
            self.store,
            task.request,
            task.owner_id,
            task.limits,
            task.execution_context.evaluation if task.execution_context else None,
        )
        runner = self._single(declared.scope, proof)
        runner.qualify()
        runner.check_task_readiness(task)
        return runner

    def create_task(
        self,
        request: ResearchRequest,
        owner_id: str,
        *,
        limits: RootLimits | None = None,
        evaluation: EvaluationBinding | None = None,
        on_admit: Callable[[TaskRecord], None] | None = None,
    ) -> TaskRecord:
        request = validate_research_request(request)
        if request.mode == "fixed":
            return super().create_task(
                request, owner_id, limits=limits, evaluation=evaluation, on_admit=on_admit
            )
        self._assert_code()
        legacy = (
            self._investigation is not None
            and getattr(self._investigation, "readiness_scope", None) is None
        )
        if legacy:
            require_single_acceptance()
            runner = self._single()
            ceilings = limits or RootLimits()
        else:
            proof = require_public_single_acceptance(self.settings)
            ceilings = validate_public_single(
                self.settings, self.store, request, owner_id, limits or RootLimits(), evaluation
            )
            runner = self._single(proof.scope, proof)
        runner.qualify()
        manifest = self.store.get_manifest(request.corpus_id)
        now = datetime.now(UTC)
        task_id = "task:" + uuid4().hex
        config = runner.configuration_hash(ceilings)
        task = TaskRecord(
            task_id=task_id,
            owner_id=owner_id,
            request=request,
            limits=ceilings,
            created_at=now,
            deadline_at=now + timedelta(seconds=ceilings.deadline_seconds),
            configuration_hash=config,
            workflow_version=runner.workflow_version,
            execution_context=ExecutionContext(
                trace_id="trace:" + text_sha256(task_id)[:32],
                request_hash=text_sha256(canonical_json(request)),
                configuration_hash=config,
                code_hash=runner.code_hash,
                lock_hash=runner.lock_hash,
                corpus_hash=text_sha256(canonical_json(manifest)),
                expected_model_tag=self.settings.model_tag,
                expected_model_digest=self.settings.expected_model_digest,
                evaluation=evaluation,
            ),
        )
        if legacy:
            return self.store.create_task(
                task, publish=(lambda: on_admit(task)) if on_admit is not None else None
            )

        def publish() -> None:
            # Recheck revocation inside the create transaction before publishing the declaration.
            from research_assistant.single_activation import require_same_activation

            require_same_activation(self.settings, proof)
            try:
                publish_task_readiness(self.settings.data_dir, task, runner.task_readiness(task))
            except ValueError:
                raise StorageError("single_mode_not_ready") from None
            if on_admit is not None:
                on_admit(task)

        return self.store.create_task(task, publish=publish)

    def _is_single(self, task_id: str, owner_id: str) -> bool:
        task = self.store.get_task(task_id, owner_id)
        if (task.request.mode, task.workflow_version) in {
            ("single", "single-v1"),
            ("single", "single-scoped-v1"),
        }:
            return True
        if task.request.mode != "fixed":
            raise StorageError("checkpoint_incompatible")
        return False

    async def execute(self, task_id: str, owner_id: str) -> ResearchReport:
        if not self._is_single(task_id, owner_id):
            return await super().execute(task_id, owner_id)
        task = self.store.get_task(task_id, owner_id)
        if task.workflow_version == SCOPED_WORKFLOW:
            return await self._public_runner(task).execute(task_id, owner_id)
        require_single_acceptance()
        return await self._single().execute(task_id, owner_id)

    def validate_resume(self, task_id: str, owner_id: str) -> None:
        if not self._is_single(task_id, owner_id):
            return super().validate_resume(task_id, owner_id)
        self._assert_code()
        task = self.store.get_task(task_id, owner_id)
        if task.workflow_version == SCOPED_WORKFLOW:
            runner = self._public_runner(task)
        else:
            require_single_acceptance()
            runner = self._single()
        from research_assistant.agent_state import AgentState

        with _exclusive_task(self.directory(task_id) / "execution.lock"):
            task = self.store.get_task(task_id, owner_id)
            checkpoint = AgentState(runner).load(task)
            if not checkpoint.terminal:
                runner.check(task)

    async def resume(self, task_id: str, owner_id: str) -> ResearchReport:
        if not self._is_single(task_id, owner_id):
            return await super().resume(task_id, owner_id)
        task = self.store.get_task(task_id, owner_id)
        if task.workflow_version == SCOPED_WORKFLOW:
            return await self._public_runner(task).resume(task_id, owner_id)
        require_single_acceptance()
        return await self._single().resume(task_id, owner_id)

    @retained_read
    def export_bundle(self, task_id: str, owner_id: str) -> PortableRunBundle:
        if self._is_single(task_id, owner_id):
            return export_bundle(self.settings.data_dir, task_id, owner_id)
        return super().export_bundle(task_id, owner_id)

    @retained_read
    def read_report(self, task_id: str, owner_id: str) -> ResearchReport:
        if self._is_single(task_id, owner_id):
            return verify_bundle(self.export_bundle(task_id, owner_id))
        return super().read_report(task_id, owner_id)

    @retained_read
    def read_provenance(self, task_id: str, owner_id: str) -> RunProvenance:
        if not self._is_single(task_id, owner_id):
            return super().read_provenance(task_id, owner_id)
        bundle = self.export_bundle(task_id, owner_id)
        body = next(o.text for o in bundle.objects if o.digest == bundle.task.manifest_hash)
        return RunProvenance.model_validate_json(body)

    @retained_read
    def read_trace_document(self, task_id: str, owner_id: str) -> tuple[str, bytes]:
        if not self._is_single(task_id, owner_id):
            return super().read_trace_document(task_id, owner_id)
        task = self.store.get_task(task_id, owner_id)
        if task.report_hash is not None:
            bundle = self.export_bundle(task_id, owner_id)
            provenance = RunProvenance.model_validate_json(
                next(o.text for o in bundle.objects if o.digest == task.manifest_hash)
            )
            digest = provenance.agent_trace_hash
            if digest is None:
                raise StorageError("artifact_integrity")
            return digest, next(o.text.encode() for o in bundle.objects if o.digest == digest)
        body = canonical_json(self.diagnostic_trace(task_id, owner_id)).encode()
        return text_sha256(body.decode()), body

    def diagnostic_trace(self, task_id: str, owner_id: str) -> TaskDiagnostic:
        if not self._is_single(task_id, owner_id):
            return super().diagnostic_trace(task_id, owner_id)
        from research_assistant.budgets import _usage

        with self.store.transaction() as connection:
            task = self.store._task(connection, task_id, owner_id)
            records = self.ledger._reservations(connection, task_id)
        return TaskDiagnostic(
            task_id=task_id,
            status=task.status,
            context=task.execution_context,
            context_status="captured" if task.execution_context else "legacy_not_recorded",
            created_at=task.created_at,
            deadline_at=task.deadline_at,
            configuration_hash=task.configuration_hash,
            error_code=task.last_error_code,
            checkpoint_hash=task.checkpoint_hash,
            checkpoint_stage=None,
            checkpoint_inspection_error="not_inspected_diagnostic_only"
            if task.checkpoint_hash
            else None,
            counter_profile_hash=None,
            events=(),
            reservations=records,
            usage=_usage(records),
        )
