"""Local mode routing; saved reads require neither inference permission nor model assets."""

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
)
from research_assistant.single_artifacts import export_bundle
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


def public_modes() -> dict[str, object]:
    return {
        "default": "fixed",
        "fixed": {"enabled": True},
        "single": {"enabled": False, "reason": "single_mode_not_ready"},
    }


class ResearchWorkflow(FixedWorkflow):
    def __init__(self, settings: Settings, *, investigation: "InvestigationRunner | None" = None):
        super().__init__(settings)
        if investigation is not None and investigation.settings != settings:
            raise ValueError("workflow_settings_mismatch")
        self._investigation = investigation

    def _single(self) -> "InvestigationRunner":
        if self._investigation is None:
            from research_assistant.agent_tokens import AgentCounter
            from research_assistant.code_identity import (
                default_agent_policy,
                default_agent_profile,
                default_capability_plan,
                default_model_profile,
            )
            from research_assistant.investigate import InvestigationRunner

            self._investigation = InvestigationRunner(
                self.settings,
                counter=AgentCounter(
                    self.settings.data_dir, default_model_profile(), default_agent_profile()
                ),
                capability_plan=default_capability_plan(),
                policy=default_agent_policy(),
            )
        return self._investigation

    def create_task(
        self,
        request: ResearchRequest,
        owner_id: str,
        *,
        limits: RootLimits | None = None,
        evaluation: EvaluationBinding | None = None,
    ) -> TaskRecord:
        request = ResearchRequest.model_validate(request)
        if request.mode == "fixed":
            return super().create_task(request, owner_id, limits=limits, evaluation=evaluation)
        self._assert_code()
        require_single_acceptance()
        runner = self._single()
        runner.qualify()
        manifest = self.store.get_manifest(request.corpus_id)
        ceilings = limits or RootLimits()
        now = datetime.now(UTC)
        task_id = "task:" + uuid4().hex
        config = runner.configuration_hash(ceilings)
        return self.store.create_task(
            TaskRecord(
                task_id=task_id,
                owner_id=owner_id,
                request=request,
                limits=ceilings,
                created_at=now,
                deadline_at=now + timedelta(seconds=ceilings.deadline_seconds),
                configuration_hash=config,
                workflow_version="single-v1",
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
        )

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
        require_single_acceptance()
        return await self._single().execute(task_id, owner_id)

    def validate_resume(self, task_id: str, owner_id: str) -> None:
        if not self._is_single(task_id, owner_id):
            return super().validate_resume(task_id, owner_id)
        self._assert_code()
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
        require_single_acceptance()
        return await self._single().resume(task_id, owner_id)

    def export_bundle(self, task_id: str, owner_id: str) -> PortableRunBundle:
        if self._is_single(task_id, owner_id):
            return export_bundle(self.settings.data_dir, task_id, owner_id)
        return super().export_bundle(task_id, owner_id)

    def read_report(self, task_id: str, owner_id: str) -> ResearchReport:
        if self._is_single(task_id, owner_id):
            return verify_bundle(self.export_bundle(task_id, owner_id))
        return super().read_report(task_id, owner_id)

    def read_provenance(self, task_id: str, owner_id: str) -> RunProvenance:
        if not self._is_single(task_id, owner_id):
            return super().read_provenance(task_id, owner_id)
        bundle = self.export_bundle(task_id, owner_id)
        body = next(o.text for o in bundle.objects if o.digest == bundle.task.manifest_hash)
        return RunProvenance.model_validate_json(body)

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
