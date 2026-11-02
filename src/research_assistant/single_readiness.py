"""Passive fixed pilot/scope contracts, without qualification or public activation authority.

Historical metadata checks deliberately do not check current code or model assets. Only the
explicit freshness helper does. No caller uses these helpers for admission until later tasks.
"""

from pathlib import Path
from typing import Any, Literal, Self

from pydantic import Field, field_validator, model_validator

from research_assistant.code_identity import lock_hash, package_hash
from research_assistant.config import Settings
from research_assistant.contracts import (
    Identifier,
    Record,
    RootLimits,
    Sha256,
    canonical_json,
    text_sha256,
)
from research_assistant.finish_policies import (
    SynthesisFinishBinding,
    synthesis_binding_from_result,
    synthesis_binding_from_runtime,
)

PUBLIC_SINGLE_RECIPE_HASH = "f0933cd6d6971099d1b1714c31841422049429b462ae6b1a49e9220c6876c92a"
_SCOPE = "single_readiness_scope"
_HASH = "single_readiness_scope_hash"


class PublicSingleRecipe(Record):
    """One pinned contract; changing any field requires a separately designed recipe."""

    version: Literal["public-single-required-gaps-v1"]
    binding: SynthesisFinishBinding
    style: Literal["synthesis-2048-v1"]
    research_output: Literal[512]
    final_output: Literal[2048]
    root_ceiling: RootLimits
    capability_plan_hash: Sha256
    copy_policy_hash: Sha256
    agent_plan_hash: Sha256
    corpus_id: Identifier
    corpus_hash: Sha256
    model_tag: str
    model_digest: Sha256
    runtime_version: str
    template_hash: Sha256

    @field_validator("research_output", "final_output", mode="before")
    @classmethod
    def exact_output_integer(cls, value: Any) -> Any:
        if type(value) is not int:
            raise ValueError("recipe_output_type")
        return value

    @model_validator(mode="after")
    def fixed_recipe(self) -> Self:
        if text_sha256(canonical_json(self)) != PUBLIC_SINGLE_RECIPE_HASH:
            raise ValueError("unsupported_public_recipe")
        return self

    @property
    def identity_hash(self) -> str:
        checked = PublicSingleRecipe.model_validate(self.model_dump())
        return text_sha256(canonical_json(checked))


class SingleReadinessScope(Record):
    """Explicit declaration only: no default identity fields and no generated attempt ID."""

    schema_version: Literal["single-readiness-scope-v1"]
    purpose: Literal["public-single-required-gaps-v1"]
    attempt_id: str = Field(pattern=r"^[0-9a-f]{32}$")
    code_hash: Sha256
    lock_hash: Sha256
    settings_hash: Sha256
    recipe_hash: Sha256

    @model_validator(mode="after")
    def supported_recipe(self) -> Self:
        if self.recipe_hash != PUBLIC_SINGLE_RECIPE_HASH:
            raise ValueError("unsupported_public_recipe")
        return self

    @property
    def identity_hash(self) -> str:
        return text_sha256(canonical_json(_checked_scope(self)))


def public_single_recipe() -> PublicSingleRecipe:
    """Construct independent pinned data, validating schemas but reading no assets or receipts."""
    return PublicSingleRecipe.model_validate_json(_RECIPE_JSON)


def _checked_scope(scope: SingleReadinessScope) -> SingleReadinessScope:
    # Frozen Pydantic copies/constructs can bypass validation; public helpers revalidate.
    return SingleReadinessScope.model_validate(scope.model_dump())


def _scope_binding(
    scope: SingleReadinessScope, binding: SynthesisFinishBinding | None
) -> SingleReadinessScope:
    checked = _checked_scope(scope)
    if binding is None or (
        SynthesisFinishBinding.model_validate(binding.model_dump())
        != public_single_recipe().binding
    ):
        raise ValueError("readiness_scope_binding")
    return checked


def single_settings_hash(settings: Settings) -> str:
    """Hash validated trusted settings with a resolved data path; never create that path."""
    checked = Settings.model_validate(settings.model_dump())
    normalized = checked.model_copy(update={"data_dir": checked.data_dir.resolve()})
    return text_sha256(canonical_json(normalized))


def require_current_scope(scope: SingleReadinessScope, settings: Settings) -> SingleReadinessScope:
    """Explicit read-only current identity check, separate from historical interpretation."""
    checked = _checked_scope(scope)
    trusted = Settings.model_validate(settings.model_dump())
    recipe = public_single_recipe()
    if (trusted.model_tag, trusted.expected_model_digest) != (
        recipe.model_tag,
        recipe.model_digest,
    ):
        raise ValueError("readiness_scope_settings")
    if (checked.code_hash, checked.lock_hash, checked.settings_hash) != (
        package_hash(),
        lock_hash(),
        single_settings_hash(trusted),
    ):
        raise ValueError("stale_readiness_scope")
    return checked


def scoped_readiness_root(
    legacy_root: Path,
    scope: SingleReadinessScope | None,
    *,
    binding: SynthesisFinishBinding | None = None,
) -> Path:
    """Only calculate a suffix on the trusted binding root; neither inspect nor create it."""
    if scope is None:
        return legacy_root
    checked = _scope_binding(scope, binding)
    if legacy_root.parts[-2:] != (
        "synthesis-finish-variants",
        public_single_recipe().binding.identity_hash,
    ):
        raise ValueError("readiness_scope_root")
    return legacy_root / "readiness-epochs" / checked.identity_hash


def readiness_result(
    scope: SingleReadinessScope | None, *, binding: SynthesisFinishBinding | None = None
) -> dict[str, Any]:
    if scope is None:
        return {}
    checked = _scope_binding(scope, binding)
    return {_SCOPE: checked.model_dump(mode="json"), _HASH: checked.identity_hash}


def readiness_runtime(
    scope: SingleReadinessScope | None, *, binding: SynthesisFinishBinding | None = None
) -> dict[str, str]:
    if scope is None:
        return {}
    checked = _scope_binding(scope, binding)
    return {_SCOPE: canonical_json(checked), _HASH: checked.identity_hash}


def readiness_scope_from_result(result: dict[str, Any]) -> SingleReadinessScope | None:
    if not any(key in result for key in (_SCOPE, _HASH)):
        return None
    body = result.get(_SCOPE)
    if not isinstance(body, dict):
        raise ValueError("readiness_scope_result")
    scope = SingleReadinessScope.model_validate(body)
    if result.get(_HASH) != scope.identity_hash:
        raise ValueError("readiness_scope_result")
    return _scope_binding(scope, synthesis_binding_from_result(result))


def readiness_scope_from_runtime(runtime: dict[str, str | None]) -> SingleReadinessScope | None:
    if not any(key in runtime for key in (_SCOPE, _HASH)):
        return None
    raw = runtime.get(_SCOPE)
    if not isinstance(raw, str):
        raise ValueError("readiness_scope_runtime")
    scope = SingleReadinessScope.model_validate_json(raw)
    if raw != canonical_json(scope) or runtime.get(_HASH) != scope.identity_hash:
        raise ValueError("readiness_scope_runtime")
    return _scope_binding(scope, synthesis_binding_from_runtime(runtime))


def require_scope_match(
    actual: SingleReadinessScope | None, expected: SingleReadinessScope | None
) -> None:
    """Exact presence as well as identity: a legacy absence is never a scoped fallback."""
    left = _checked_scope(actual) if actual is not None else None
    right = _checked_scope(expected) if expected is not None else None
    if left != right:
        raise ValueError("readiness_scope_mismatch")


def require_public_root_limits(limits: RootLimits) -> RootLimits:
    """Validate the future public ceiling without narrowing the shared probe/history schema."""
    checked = RootLimits.model_validate(limits.model_dump())
    ceiling = public_single_recipe().root_ceiling.model_dump()
    if any(value > ceiling[key] for key, value in checked.model_dump().items()):
        raise ValueError("public_root_ceiling")
    return checked


# Frozen T077 recipe data, independent of any local model/source/qualification files.
_RECIPE_JSON = r"""
{
  "version": "public-single-required-gaps-v1",
  "binding": {
    "schema_version": "synthesis-finish-binding-v1",
    "policy": "findings-on-synthesis-required-gaps-v1",
    "profile": {
      "profile_version": "agent-counter-synthesis-required-gaps-v1",
      "base_profile_sha256": "934f8321de32fb59cc27b546f11b134a1a4c8945bf74b8b819a848f8a60be8e6",
      "tool_schema_sha256": "76a96051149c0321b8a5040c661e111edd8063373f79d8ac7d9b2d2fad51a421",
      "synthesis_tool_schema_sha256":
        "a5d2006adfdc89f4b6b7c9b74162cd918bb7c31fbe6a0556eb08cf2d62971829",
      "framework_schema_sha256": "2839d112b22a603f782cc199ba35c6d392533358f64d3e2c906ed7e2e96279c9",
      "synthesis_schema_sha256": "13f7b46f51b3d7f0893c9dab85df605ea6ad37e9dbf61eaeb68db90d1a7b2747",
      "langchain_core_version": "1.7.0",
      "jinja2_version": "3.1.6",
      "fixed_guard": 256,
      "message_guard": 16,
      "tool_guard": 32
    },
    "profile_hash": "ad3f1a0de015b1b9726e83fa08bd8ab8220afe809d9d61730f9d2970c82147b5",
    "research_registry_hash": "76a96051149c0321b8a5040c661e111edd8063373f79d8ac7d9b2d2fad51a421",
    "synthesis_registry_hash": "a5d2006adfdc89f4b6b7c9b74162cd918bb7c31fbe6a0556eb08cf2d62971829",
    "framework_schema_hash": "2839d112b22a603f782cc199ba35c6d392533358f64d3e2c906ed7e2e96279c9",
    "synthesis_schema_hash": "13f7b46f51b3d7f0893c9dab85df605ea6ad37e9dbf61eaeb68db90d1a7b2747"
  },
  "style": "synthesis-2048-v1",
  "research_output": 512,
  "final_output": 2048,
  "root_ceiling": {
    "max_tool_attempts": 12,
    "max_model_calls": 10,
    "max_input_tokens": 20000,
    "max_output_tokens": 4000,
    "deadline_seconds": 120.0,
    "tool_timeout_seconds": 10.0,
    "max_retries_per_operation": 1
  },
  "capability_plan_hash": "0bdd4136febf6587281d9ff9c217dcc80b2c27c63ff815d9e5ebd49eea35819a",
  "copy_policy_hash": "43aa6f9c7003269c743aa4aa353768d382555e0ba97ff381226404976f47385b",
  "agent_plan_hash": "47d74bd95542452e6716bf449f8475ebe0e6749c7eac91e41c1758f9d106ee8e",
  "corpus_id": "corpus:3b7b03c6d4bb188ae4eb13913dd0336a961f6adf9cb7f932f4d4b875706a98ac",
  "corpus_hash": "6e9855136435eb2c39064767bb886135576178be668b8a8e33342cfdbde15f2a",
  "model_tag": "qwen3:4b-instruct-2507-q4_K_M",
  "model_digest": "0edcdef34593eac1aa2be9c7d06c432dcf81945adca5eca2f27662c18f168ba0",
  "runtime_version": "0.40.11",
  "template_hash": "40c21f34cf67d8c760ef72f8ad3ae5afad514299d4b06e91dd9a8d705af7b541"
}
"""
