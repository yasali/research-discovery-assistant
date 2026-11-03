"""Explicit one-time qualification phase claims; imports and passive readers never provision."""

import json
import re
from pathlib import Path
from typing import Any, Literal

from research_assistant.acquisition import _write_atomic, read_regular
from research_assistant.adapters.model import ModelError
from research_assistant.config import Settings
from research_assistant.contracts import canonical_json
from research_assistant.finish_policies import SynthesisFinishBinding, synthesis_experiment_root
from research_assistant.single_readiness import (
    SingleReadinessScope,
    readiness_scope_from_result,
    require_current_scope,
    require_scope_match,
    scoped_readiness_root,
)

Phase = Literal["counter", "research", "synthesis", "agent"]
_NAMES = {
    "counter": "agent-counter-smoke",
    "research": "agent-capability-query-copy",
    "synthesis": "agent-capability-synthesis",
    "agent": "agent-smoke",
}


def readiness_experiment_root(
    binding: SynthesisFinishBinding, scope: SingleReadinessScope | None
) -> Path:
    return scoped_readiness_root(synthesis_experiment_root(binding), scope, binding=binding)


def _roots(
    settings: Settings, binding: SynthesisFinishBinding, scope: SingleReadinessScope
) -> tuple[Path, Path]:
    require_current_scope(scope, settings)
    roots = (
        scoped_readiness_root(
            settings.data_dir.resolve()
            / "qualifications/synthesis-finish-variants"
            / binding.identity_hash,
            scope,
            binding=binding,
        ),
        readiness_experiment_root(binding, scope),
    )
    if any(root.resolve() != root.absolute() for root in roots):
        raise ValueError("readiness_attempt_path")
    return roots


def _intent(experiment: Path, phase: Phase, record: str) -> bytes:
    path = Path(record)
    if (
        phase not in _NAMES
        or path.name != "result.json"
        or path.parent.parent.parent != experiment
        or path.parent.parent.name != _NAMES[phase]
        or re.fullmatch(r"[0-9a-f]{32}", path.parent.name) is None
        or path.resolve() != path.absolute()
    ):
        raise ValueError("readiness_producer_path")
    return json.dumps(
        {"phase": phase, "record": record}, sort_keys=True, separators=(",", ":")
    ).encode()


def _check_roots(roots: tuple[Path, Path], scope: SingleReadinessScope) -> None:
    for root in roots:
        if (
            root.resolve() != root.absolute()
            or read_regular(root / "scope.json", 4096) != canonical_json(scope).encode()
        ):
            raise ValueError("readiness_attempt_identity")


def claim_readiness_phase(
    settings: Settings,
    binding: SynthesisFinishBinding | None,
    scope: SingleReadinessScope | None,
    phase: Phase,
    record: str,
) -> None:
    """One exclusive claim per phase; partial claims remain consumed and are never reset."""
    if scope is None:
        return
    try:
        if binding is None:
            raise ValueError("missing_binding")
        roots = _roots(settings, binding, scope)
        body = _intent(roots[1], phase, record)
        if phase == "counter":
            # Never overwrite an occupied epoch, including an incomplete prior creation.
            for root in (roots[1], roots[0]):
                root.mkdir(parents=True, exist_ok=False)
                _write_atomic(root / "scope.json", canonical_json(scope).encode(), immutable=True)
        _check_roots(roots, scope)
        claim = roots[1] / "phase-intents" / phase
        if claim.parent.resolve() != claim.parent.absolute():
            raise ValueError("readiness_claim_path")
        claim.mkdir(parents=True, exist_ok=False)
        _write_atomic(claim / "intent.json", body, immutable=True)
    except FileExistsError:
        raise ModelError("readiness_attempt_already_claimed") from None
    except Exception:
        raise ModelError("invalid_readiness_attempt") from None


def verify_readiness_result(
    settings: Settings,
    binding: SynthesisFinishBinding | None,
    scope: SingleReadinessScope | None,
    phase: Phase,
    result: dict[str, Any],
    raw: bytes,
) -> None:
    """Verify exact declared presence, original producing bytes and immutable phase intent."""
    require_scope_match(readiness_scope_from_result(result), scope)
    if scope is None:
        return
    if binding is None:
        raise ValueError("missing_readiness_binding")
    roots = _roots(settings, binding, scope)
    _check_roots(roots, scope)
    record = result.get("record")
    if not isinstance(record, str):
        raise ValueError("missing_readiness_record")
    intent = _intent(roots[1], phase, record)
    intent_path = roots[1] / "phase-intents" / phase / "intent.json"
    if (
        intent_path.resolve() != intent_path.absolute()
        or read_regular(intent_path, 8192) != intent
        or read_regular(Path(record), 2_097_152) != raw
        or result.get("code_hash") != scope.code_hash
        or result.get("lock_hash") != scope.lock_hash
    ):
        raise ValueError("readiness_producing_result")


def require_readiness_plans(
    scope: SingleReadinessScope | None,
    *,
    plan_hash: str,
    policy_hash: str | None,
    agent_plan_hash: str | None = None,
) -> None:
    if scope is None:
        return
    from research_assistant.single_readiness import public_single_recipe

    recipe = public_single_recipe()
    if (
        plan_hash != recipe.capability_plan_hash
        or policy_hash != recipe.copy_policy_hash
        or (agent_plan_hash is not None and agent_plan_hash != recipe.agent_plan_hash)
    ):
        raise ModelError("invalid_readiness_recipe_plan")
