"""Scope-bound runtime metadata; passive interpretation never requires current readiness."""

import re
from pathlib import Path
from typing import Literal

from research_assistant import single_readiness
from research_assistant.acquisition import _write_atomic, read_regular
from research_assistant.adapters.sources import SourceError
from research_assistant.contracts import (
    Identifier,
    Record,
    Sha256,
    TaskRecord,
    canonical_json,
    text_sha256,
)
from research_assistant.finish_policies import SynthesisFinishBinding
from research_assistant.single_readiness import SingleReadinessScope

SCOPED_WORKFLOW: Literal["single-scoped-v1"] = "single-scoped-v1"
_BASE = "single_readiness_base_configuration_hash"
_KEYS = ("single_readiness_scope", "single_readiness_scope_hash", _BASE)


def scoped_configuration_hash(base: str, scope: SingleReadinessScope) -> str:
    if not isinstance(base, str) or re.fullmatch(r"[0-9a-f]{64}", base) is None:
        raise ValueError("readiness_configuration_hash")
    checked = SingleReadinessScope.model_validate(scope.model_dump())
    return text_sha256(base + "\nreadiness:" + checked.identity_hash)


class TaskReadinessBinding(Record):
    schema_version: Literal["single-task-readiness-v1"]
    task_id: Identifier
    owner_id: Identifier
    scope: SingleReadinessScope
    base_configuration_hash: Sha256

    @property
    def configuration_hash(self) -> str:
        return scoped_configuration_hash(self.base_configuration_hash, self.scope)

    def validate_task(self, task: TaskRecord) -> None:
        checked = TaskReadinessBinding.model_validate(self.model_dump())
        if (
            (task.request.mode, task.workflow_version) != ("single", SCOPED_WORKFLOW)
            or (checked.task_id, checked.owner_id) != (task.task_id, task.owner_id)
            or checked.configuration_hash != task.configuration_hash
        ):
            raise ValueError("task_readiness_identity")
        context = task.execution_context
        if context is not None and (
            context.configuration_hash != task.configuration_hash
            or context.code_hash != checked.scope.code_hash
            or context.lock_hash != checked.scope.lock_hash
        ):
            raise ValueError("task_readiness_context")


def binding_for_task(
    task: TaskRecord, scope: SingleReadinessScope | None, base: str
) -> TaskReadinessBinding | None:
    if scope is None:
        if (task.request.mode, task.workflow_version) != ("single", "single-v1"):
            raise ValueError("missing_task_readiness")
        return None
    binding = TaskReadinessBinding(
        schema_version="single-task-readiness-v1",
        task_id=task.task_id,
        owner_id=task.owner_id,
        scope=scope,
        base_configuration_hash=base,
    )
    binding.validate_task(task)
    return binding


def task_readiness_path(data_dir: Path, task_id: str) -> Path:
    return data_dir.resolve() / "runs" / text_sha256(task_id) / "readiness.json"


def load_task_readiness(data_dir: Path, task: TaskRecord) -> TaskReadinessBinding | None:
    path = task_readiness_path(data_dir, task.task_id)
    try:
        present = path.exists() or path.is_symlink()
        if task.workflow_version == "single-v1":
            if present:
                raise ValueError("unexpected_task_readiness")
            return None
        if task.workflow_version != SCOPED_WORKFLOW or not present:
            raise ValueError("missing_task_readiness")
        if path.resolve() != path.absolute():
            raise ValueError("task_readiness_path")
        raw = read_regular(path, 4096)
        binding = TaskReadinessBinding.model_validate_json(raw)
        if raw.decode() != canonical_json(binding):
            raise ValueError("task_readiness_encoding")
        binding.validate_task(task)
        return binding
    except (OSError, SourceError, ValueError):
        raise ValueError("task_readiness_integrity") from None


def publish_task_readiness(
    data_dir: Path, task: TaskRecord, binding: TaskReadinessBinding | None
) -> None:
    """Called only during explicit task checkpoint publication, never an import/read action."""
    if binding is None:
        if load_task_readiness(data_dir, task) is not None:
            raise ValueError("unexpected_task_readiness")
        return
    binding.validate_task(task)
    path = task_readiness_path(data_dir, task.task_id)
    if path.resolve() != path.absolute():
        raise ValueError("task_readiness_path")
    try:
        _write_atomic(path, canonical_json(binding).encode(), immutable=True)
    except (OSError, SourceError):
        raise ValueError("task_readiness_integrity") from None


def runtime_readiness(
    declaration: TaskReadinessBinding | None, *, binding: SynthesisFinishBinding | None
) -> dict[str, str]:
    if declaration is None:
        return {}
    checked = TaskReadinessBinding.model_validate(declaration.model_dump())
    return single_readiness.readiness_runtime(checked.scope, binding=binding) | {
        _BASE: checked.base_configuration_hash
    }


def verify_runtime_readiness(
    runtime: dict[str, str | None],
    task: TaskRecord,
    *,
    code_hash: str,
    lock_hash: str | None,
    profile_hash: str | None,
    expected_model_tag: str | None,
    expected_model_digest: str | None,
) -> TaskReadinessBinding | None:
    """Validate against recorded producing identities; no current code/settings/assets lookup."""
    if task.workflow_version == "single-v1":
        if any(key in runtime for key in _KEYS):
            raise ValueError("unexpected_runtime_readiness")
        return None
    if task.workflow_version != SCOPED_WORKFLOW:
        raise ValueError("runtime_readiness_workflow")
    scope = single_readiness.readiness_scope_from_runtime(runtime)
    base = runtime.get(_BASE)
    if scope is None or not isinstance(base, str):
        raise ValueError("missing_runtime_readiness")
    recipe = single_readiness.public_single_recipe()
    if (
        scope.code_hash,
        scope.lock_hash,
        profile_hash,
        expected_model_tag,
        expected_model_digest,
    ) != (code_hash, lock_hash, recipe.binding.profile_hash, recipe.model_tag, recipe.model_digest):
        raise ValueError("runtime_readiness_identity")
    return binding_for_task(task, scope, base)
