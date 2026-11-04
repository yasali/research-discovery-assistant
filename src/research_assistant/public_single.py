"""One trusted public recipe; current proof and source/owner/budget checks precede work."""

from research_assistant.adapters.model import ModelError
from research_assistant.code_identity import (
    default_agent_policy,
    default_capability_plan,
    default_model_profile,
    default_required_gaps_profile,
)
from research_assistant.config import Settings
from research_assistant.contracts import (
    EvaluationBinding,
    ResearchRequest,
    RootLimits,
    canonical_json,
    text_sha256,
)
from research_assistant.corpus import source_reader
from research_assistant.investigate import InvestigationRunner
from research_assistant.single_activation import (
    SingleActivationProof,
    load_single_activation,
    require_same_activation,
)
from research_assistant.single_readiness import (
    SingleReadinessScope,
    public_single_recipe,
    require_public_root_limits,
    require_scope_match,
)
from research_assistant.storage import StorageError, Store

PUBLIC_OWNER = "local-user"


def require_public_single_acceptance(settings: Settings) -> SingleActivationProof:
    return load_single_activation(settings)


def build_supported_runner(
    settings: Settings,
    scope: SingleReadinessScope,
    *,
    activation: SingleActivationProof | None = None,
) -> InvestigationRunner:
    from research_assistant.agent_tokens import AgentCounter

    recipe = public_single_recipe()
    if activation is not None:
        require_scope_match(activation.scope, scope)

    def admission() -> None:
        if activation is None:
            return
        try:
            require_same_activation(settings, activation)
        except StorageError:
            raise ModelError("single_mode_not_ready") from None

    return InvestigationRunner(
        settings,
        counter=AgentCounter(
            settings.data_dir,
            default_model_profile(),
            default_required_gaps_profile(),
            finish_policy=recipe.binding.policy,
            readiness_scope=scope,
        ),
        capability_plan=default_capability_plan(),
        policy=default_agent_policy(),
        synthesis_style=recipe.style,
        admission_check=admission if activation is not None else None,
    )


def validate_public_single(
    settings: Settings,
    store: Store,
    request: ResearchRequest,
    owner_id: str,
    limits: RootLimits,
    evaluation: EvaluationBinding | None = None,
) -> RootLimits:
    recipe = public_single_recipe()
    if owner_id != PUBLIC_OWNER:
        raise StorageError("single_owner_not_supported")
    if request.mode != "single" or request.corpus_id != recipe.corpus_id:
        raise StorageError("single_corpus_not_supported")
    if evaluation is not None:
        raise StorageError("single_comparison_not_accepted")
    try:
        checked = require_public_root_limits(limits)
    except ValueError:
        raise StorageError("single_limits_not_supported") from None
    manifest = store.get_manifest(request.corpus_id)
    if text_sha256(canonical_json(manifest)) != recipe.corpus_hash:
        raise StorageError("single_corpus_changed")
    # Recheck frozen source bytes and permissions, with no acquisition or index provisioning.
    reader = source_reader(settings.data_dir, manifest)
    for source in manifest.sources:
        if source.status == "stored":
            reader(source)
    store.list_passages(manifest.corpus_id, reader)
    return checked
