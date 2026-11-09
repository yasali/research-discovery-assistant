"""Trusted prospective Fixed report binding; no public routing or experiment acceptance."""

from collections.abc import Callable
from pathlib import Path
from typing import Any, Literal

from pydantic import field_validator

from research_assistant.adapters.model import ModelAdapter, ModelCounter
from research_assistant.config import Settings
from research_assistant.contracts import (
    EvaluationBinding,
    Record,
    ResearchRequest,
    RootLimits,
    TaskRecord,
    canonical_json,
    text_sha256,
)
from research_assistant.single_readiness import require_public_root_limits
from research_assistant.storage import StorageError
from research_assistant.workflow import FixedWorkflow


class FixedReportBinding(Record):
    """One adopted prospective allocation, never a generic approval or readiness flag."""

    schema_version: Literal["supported-fixed-report-v1"]
    proposal_hash: Literal["92e27c4b1c6c62080bae975e3dd8a3b890dc28c2c9aa8eac7ef9fea8cfab05ec"]
    report_output: Literal[2048]
    generation_policy: Literal["one-report-no-retry-v1"]

    @field_validator("report_output", mode="before")
    @classmethod
    def exact_integer(cls, value: Any) -> Any:
        if type(value) is not int:
            raise ValueError("supported_fixed_output_integer")
        return value


class SupportedFixedWorkflow(FixedWorkflow):
    """Library-only report-2048 execution under the existing Fixed pipeline and ledger.

    Future comparison admission must authenticate its own plan, reviews and qualifications.
    This class neither admits an experiment nor changes ordinary or legacy Fixed selection.
    """

    def __init__(
        self,
        settings: Settings,
        *,
        binding: FixedReportBinding,
        counter: ModelCounter | None = None,
        model: ModelAdapter | None = None,
        profile: Path | None = None,
    ) -> None:
        if not isinstance(binding, FixedReportBinding):
            raise ValueError("supported_fixed_binding_required")
        # Reparse copied/constructed models before storage, even if Pydantic was bypassed.
        checked = FixedReportBinding.model_validate_json(canonical_json(binding))
        self._binding_json = canonical_json(checked)
        super().__init__(settings, counter=counter, model=model, profile=profile)

    @property
    def binding(self) -> FixedReportBinding:
        try:
            if self._comparison_output_limit is not None:
                raise ValueError("mixed_fixed_binding")
            return FixedReportBinding.model_validate_json(self._binding_json)
        except (ValueError, TypeError):
            raise StorageError("checkpoint_incompatible") from None

    @property
    def model_output_limit(self) -> int:
        return self.binding.report_output

    @staticmethod
    def _limits(limits: RootLimits) -> RootLimits:
        try:
            return require_public_root_limits(limits)
        except ValueError:
            raise StorageError("supported_fixed_root_ceiling") from None

    def configuration_hash(self, limits: RootLimits) -> str:
        limits = self._limits(limits)
        base = super().configuration_hash(limits)
        return text_sha256(base + ":supported_fixed:" + canonical_json(self.binding))

    def create_task(
        self,
        request: ResearchRequest,
        owner_id: str,
        *,
        limits: RootLimits | None = None,
        evaluation: EvaluationBinding | None = None,
        on_admit: Callable[[TaskRecord], None] | None = None,
    ) -> TaskRecord:
        checked = self._limits(limits or RootLimits())
        # Validate the full selected binding before even reading the requested corpus.
        _ = self.binding
        return super().create_task(
            request, owner_id, limits=checked, evaluation=evaluation, on_admit=on_admit
        )
