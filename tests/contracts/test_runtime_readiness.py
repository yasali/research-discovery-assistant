"""Scope-bound task/provenance metadata; synthetic contracts confer no runtime readiness."""

import json
from datetime import UTC, datetime, timedelta

import pytest

from research_assistant.code_identity import lock_hash, package_hash
from research_assistant.config import Settings
from research_assistant.contracts import ResearchRequest, TaskRecord
from research_assistant.finish_policies import synthesis_runtime
from research_assistant.runtime_readiness import (
    SCOPED_WORKFLOW,
    TaskReadinessBinding,
    binding_for_task,
    load_task_readiness,
    publish_task_readiness,
    runtime_readiness,
    scoped_configuration_hash,
    task_readiness_path,
    verify_runtime_readiness,
)
from research_assistant.single_readiness import (
    SingleReadinessScope,
    public_single_recipe,
    single_settings_hash,
)


@pytest.fixture
def bound(tmp_path):
    settings = Settings(data_dir=tmp_path / "data")
    recipe = public_single_recipe()
    scope = SingleReadinessScope(
        schema_version="single-readiness-scope-v1",
        purpose=recipe.version,
        attempt_id="1" * 32,
        code_hash=package_hash(),
        lock_hash=lock_hash(),
        settings_hash=single_settings_hash(settings),
        recipe_hash=recipe.identity_hash,
    )
    now = datetime.now(UTC)
    base = "a" * 64
    task = TaskRecord(
        task_id="task:scope",
        owner_id="owner:scope",
        request=ResearchRequest(question="Synthetic", corpus_id="corpus:synthetic", mode="single"),
        created_at=now,
        deadline_at=now + timedelta(seconds=120),
        configuration_hash=scoped_configuration_hash(base, scope),
        workflow_version=SCOPED_WORKFLOW,
    )
    return settings, recipe, scope, task, base


def test_declared_scope_changes_configuration_without_changing_legacy_base(bound):
    settings, recipe, scope, task, base = bound
    root = binding_for_task(task, scope, base)
    assert root.configuration_hash == task.configuration_hash
    other = SingleReadinessScope.model_validate(scope.model_dump() | {"attempt_id": "2" * 32})
    assert scoped_configuration_hash(base, scope) != scoped_configuration_hash(base, other)
    legacy = task.model_copy(update={"workflow_version": "single-v1", "configuration_hash": base})
    assert binding_for_task(legacy, None, base) is None
    assert runtime_readiness(None, binding=None) == {}
    with pytest.raises(ValueError):
        binding_for_task(legacy, scope, base)
    with pytest.raises(ValueError):
        binding_for_task(task, None, base)


def test_task_binding_is_immutable_and_owner_configuration_bound(bound):
    settings, recipe, scope, task, base = bound
    declaration = binding_for_task(task, scope, base)
    publish_task_readiness(settings.data_dir, task, declaration)
    path = task_readiness_path(settings.data_dir, task.task_id)
    raw = path.read_bytes()
    assert load_task_readiness(settings.data_dir, task) == declaration
    publish_task_readiness(settings.data_dir, task, declaration)
    assert path.read_bytes() == raw
    for field, value in [
        ("owner_id", "owner:other"),
        ("task_id", "task:other"),
        ("base_configuration_hash", "f" * 64),
    ]:
        changed = TaskReadinessBinding.model_validate(declaration.model_dump() | {field: value})
        with pytest.raises(ValueError):
            publish_task_readiness(settings.data_dir, task, changed)
        assert path.read_bytes() == raw


@pytest.mark.parametrize(
    "fault", ["missing", "null", "space", "extra", "owner", "scope", "symlink"]
)
def test_root_declaration_rejects_missing_corrupt_or_cross_scope_data(bound, fault):
    settings, recipe, scope, task, base = bound
    declaration = binding_for_task(task, scope, base)
    publish_task_readiness(settings.data_dir, task, declaration)
    path = task_readiness_path(settings.data_dir, task.task_id)
    if fault == "missing":
        path.unlink()
    elif fault == "space":
        path.write_bytes(path.read_bytes() + b" ")
    elif fault == "symlink":
        destination = path.with_name("preserved.json")
        path.rename(destination)
        path.symlink_to(destination.name)
    else:
        value = declaration.model_dump(mode="json")
        if fault == "null":
            value["scope"] = None
        elif fault == "extra":
            value["approved"] = True
        elif fault == "owner":
            value["owner_id"] = "owner:other"
        else:
            value["scope"]["attempt_id"] = "2" * 32
        path.write_text(json.dumps(value))
    with pytest.raises(ValueError):
        load_task_readiness(settings.data_dir, task)


def test_legacy_absence_is_read_only_and_unexpected_scope_cannot_be_ignored(bound):
    settings, recipe, scope, task, base = bound
    legacy = task.model_copy(update={"workflow_version": "single-v1", "configuration_hash": base})
    assert load_task_readiness(settings.data_dir, legacy) is None
    publish_task_readiness(settings.data_dir, legacy, None)
    assert not settings.data_dir.exists()
    publish_task_readiness(settings.data_dir, task, binding_for_task(task, scope, base))
    with pytest.raises(ValueError):
        load_task_readiness(settings.data_dir, legacy)


@pytest.mark.parametrize(
    "fault",
    [
        None,
        "no_scope",
        "no_base",
        "hash",
        "base",
        "code",
        "lock",
        "profile",
        "tag",
        "digest",
        "legacy",
    ],
)
def test_portable_provenance_binds_recorded_identity_and_requires_scope(bound, fault, monkeypatch):
    settings, recipe, scope, task, base = bound
    declaration = binding_for_task(task, scope, base)
    runtime = synthesis_runtime(recipe.binding) | runtime_readiness(
        declaration, binding=recipe.binding
    )
    kwargs = dict(
        code_hash=scope.code_hash,
        lock_hash=scope.lock_hash,
        profile_hash=recipe.binding.profile_hash,
        expected_model_tag=recipe.model_tag,
        expected_model_digest=recipe.model_digest,
    )
    if fault == "no_scope":
        runtime.pop("single_readiness_scope")
        runtime.pop("single_readiness_scope_hash")
    elif fault == "no_base":
        runtime.pop("single_readiness_base_configuration_hash")
    elif fault in {"hash", "base"}:
        runtime[
            "single_readiness_scope_hash"
            if fault == "hash"
            else "single_readiness_base_configuration_hash"
        ] = "f" * 64
    elif fault in {"code", "lock", "profile"}:
        kwargs[fault + "_hash"] = "f" * 64
    elif fault in {"tag", "digest"}:
        kwargs["expected_model_" + fault] = "other" if fault == "tag" else "f" * 64
    elif fault == "legacy":
        task = task.model_copy(update={"workflow_version": "single-v1"})

    # This must interpret recorded identity; it must not query current code, readiness or assets.
    def denied(*a, **k):
        pytest.fail("historical provenance touched assets or current readiness")

    monkeypatch.setattr("research_assistant.code_identity.package_hash", denied)
    monkeypatch.setattr("research_assistant.agent_tokens.read_regular", denied)
    if fault is None:
        assert verify_runtime_readiness(runtime, task, **kwargs) == declaration
    else:
        with pytest.raises(ValueError):
            verify_runtime_readiness(runtime, task, **kwargs)


def test_scoped_version_cannot_be_attached_to_fixed_mode(bound):
    settings, recipe, scope, task, base = bound
    with pytest.raises(ValueError):
        TaskRecord.model_validate(
            task.model_dump()
            | {
                "request": ResearchRequest(
                    question="Synthetic", corpus_id="corpus:synthetic", mode="fixed"
                )
            }
        )
