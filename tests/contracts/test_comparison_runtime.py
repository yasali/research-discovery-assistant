"""Comparison-specific metadata boundaries, entirely synthetic and offline."""

from datetime import UTC, datetime, timedelta

import pytest
from contracts.test_conditional_description import agent_files as agent_files
from contracts.test_conditional_description import counter_files as counter_files
from contracts.test_conditional_description import counters as counters

from research_assistant import comparison_runtime as runtime
from research_assistant.contracts import (
    EvaluationBinding,
    ExecutionContext,
    ModelIdentity,
    ResearchRequest,
    TaskRecord,
    canonical_json,
    text_sha256,
)


def bound_task(**updates):
    request = ResearchRequest(
        question="Synthetic comparison question", corpus_id="corpus:fixture", mode="single"
    )
    evaluation = EvaluationBinding(
        evaluation_id="supported-comparison:" + "a" * 64,
        development_task_id="dev-01",
        repetition=1,
        taskset_hash="b" * 64,
        source_task_file_hash="c" * 64,
        review_basis="human_source_review",
    )
    binding = runtime.ComparisonRootBinding(
        schema_version="supported-comparison-root-v1",
        purpose="comparison",
        proposal_hash=runtime.PROPOSAL_HASH,
        scope_hash="a" * 64,
        arm="single_required_gaps",
        slot="proposal-v1:single_required_gaps:dev-01:1",
        root_id="task:fixture",
        request_hash=text_sha256(canonical_json(request)),
        base_configuration_hash="d" * 64,
        code_hash="e" * 64,
        lock_hash="f" * 64,
        settings_hash="1" * 64,
        corpus_hash="2" * 64,
        profile_hash="3" * 64,
        model_identity=ModelIdentity(
            model_tag="fixture-model",
            digest="0" * 64,
            runtime_version="fixture",
            template_hash="0" * 64,
            template_source="fixture",
            context_tokens=24000,
            tokenizer_model="fixture",
        ),
        binding_hash="4" * 64,
        qualification_hash="5" * 64,
        evaluation=evaluation,
        evidence_kind="fixture",
    ).model_copy(update=updates)
    now = datetime.now(UTC)
    task = TaskRecord(
        task_id="task:fixture",
        owner_id="local-comparison",
        request=request,
        created_at=now,
        deadline_at=now + timedelta(seconds=120),
        workflow_version="single-v1",
        configuration_hash=binding.identity_hash,
        execution_context=ExecutionContext(
            trace_id="trace:" + text_sha256("task:fixture")[:32],
            request_hash=binding.request_hash,
            configuration_hash=binding.identity_hash,
            code_hash="e" * 64,
            lock_hash="f" * 64,
            corpus_hash="2" * 64,
            expected_model_tag="fixture-model",
            expected_model_digest="0" * 64,
            evaluation=evaluation,
        ),
    )
    return binding, task


def test_runtime_binding_is_separate_and_round_trips():
    binding, task = bound_task()
    value = runtime.comparison_runtime(binding)
    assert runtime.verify_comparison_runtime(value, task, "3" * 64) == binding
    assert value["supported_comparison_root_hash"] == binding.identity_hash
    assert "single_readiness_scope" not in value


@pytest.mark.parametrize(
    "fault", ["missing", "hash", "profile", "scope", "owner", "code", "evaluation"]
)
def test_changed_or_removed_binding_cannot_be_accepted(fault):
    binding, task = bound_task()
    value = runtime.comparison_runtime(binding)
    if fault == "missing":
        value = {}
    elif fault == "hash":
        value["supported_comparison_root_hash"] = "0" * 64
    elif fault in {"profile", "scope"}:
        changed = binding.model_copy(
            update={"profile_hash" if fault == "profile" else "scope_hash": "0" * 64}
        )
        value = {
            "supported_comparison_root": canonical_json(changed),
            "supported_comparison_root_hash": text_sha256(canonical_json(changed)),
        }
    elif fault == "owner":
        task = task.model_copy(update={"owner_id": "local-user"})
    elif fault in {"code", "evaluation"}:
        context = task.execution_context.model_copy(
            update={
                "code_hash" if fault == "code" else "evaluation": "0" * 64
                if fault == "code"
                else None
            }
        )
        task = task.model_copy(update={"execution_context": context})
    with pytest.raises(ValueError):
        runtime.verify_comparison_runtime(value, task, "3" * 64)


def test_legacy_metadata_remains_uninterpreted():
    _, task = bound_task()
    legacy = task.model_copy(
        update={"execution_context": task.execution_context.model_copy(update={"evaluation": None})}
    )
    assert runtime.verify_comparison_runtime({}, legacy, "3" * 64) is None


def test_public_single_rejects_comparison_evaluation_before_source_reads():
    from research_assistant.config import Settings
    from research_assistant.contracts import RootLimits
    from research_assistant.execution import require_single_acceptance
    from research_assistant.public_single import validate_public_single
    from research_assistant.single_readiness import public_single_recipe
    from research_assistant.storage import StorageError

    recipe = public_single_recipe()
    _, task = bound_task()

    class NoSourceReads:
        def get_manifest(self, *args):
            raise AssertionError("unexpected source read")

    request = ResearchRequest(
        question="Public comparison fixture", corpus_id=recipe.corpus_id, mode="single"
    )
    with pytest.raises(StorageError, match="single_comparison_not_accepted"):
        validate_public_single(
            Settings(),
            NoSourceReads(),
            request,
            "local-user",
            RootLimits(),
            task.execution_context.evaluation,
        )
    with pytest.raises(StorageError, match="single_mode_not_ready"):
        require_single_acceptance()


def test_conditional_counter_cannot_select_ordinary_runner(counters, tmp_path):
    from research_assistant.adapters.model import ModelError
    from research_assistant.code_identity import default_agent_policy, default_capability_plan
    from research_assistant.config import Settings
    from research_assistant.investigate import InvestigationRunner

    _, variant = counters
    directory = tmp_path / "must-stay-absent"
    settings = Settings(
        data_dir=directory,
        model_tag=variant.model_tag,
        expected_model_digest=variant.expected_digest,
    )
    runner = InvestigationRunner(
        settings,
        counter=variant,
        capability_plan=default_capability_plan(),
        policy=default_agent_policy(),
        synthesis_style="synthesis-2048-v1",
    )
    with pytest.raises(ModelError, match="comparison_admission_required"):
        runner.qualify()
    assert not directory.exists()
