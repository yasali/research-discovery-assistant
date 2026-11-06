"""Read-only trusted comparison admission; no qualification, model IO or attempt creation."""

import hashlib
from datetime import UTC, datetime
from pathlib import Path

from research_assistant import IMPORTED_CODE_HASH, IMPORTED_LOCK_HASH
from research_assistant.acquisition import read_regular
from research_assistant.adapters.tokenizer import QwenCounter
from research_assistant.agent_check import agent_check_criteria, load_agent_check
from research_assistant.agent_evidence import InvestigationResult
from research_assistant.agent_tokens import AgentCounter
from research_assistant.code_identity import (
    default_agent_check_plan,
    default_model_profile,
    default_required_gaps_profile,
    lock_hash,
    package_hash,
)
from research_assistant.comparison_manifest import (
    ARMS,
    Arm,
    ComparisonAdmissionError,
    ComparisonArmQualifications,
    ComparisonExecutionManifest,
    ComparisonPreparationScope,
    ComparisonReference,
    ComparisonTrialEvidence,
    NativeQualificationReferences,
    SupportedComparisonPlan,
    checked_record,
    load_supported_plan,
    read_bound,
    verify_attributed_inputs,
)
from research_assistant.comparison_qualification import (
    PHASES,
    ComparisonPhaseEvidence,
    Counter,
    comparison_qualification_root,
    verify_comparison_phase,
)
from research_assistant.comparison_runtime import ComparisonReadiness, verify_comparison_runtime
from research_assistant.conditional_description import (
    ConditionalDescriptionCounter,
    description_binding,
)
from research_assistant.config import Settings
from research_assistant.contracts import ModelIdentity, RootLimits, canonical_json, text_sha256
from research_assistant.corpus import source_reader
from research_assistant.investigate_comparison import PARENT_HASH
from research_assistant.retrieval import _checked_index
from research_assistant.single_readiness import public_single_recipe, single_settings_hash
from research_assistant.storage import Store
from research_assistant.supported_fixed import FixedReportBinding
from research_assistant.tracing import PortableRunBundle, RunProvenance, verify_bundle


def preparation_question() -> str:
    plan = load_agent_check(default_agent_check_plan())
    recipe = public_single_recipe()
    if text_sha256(canonical_json(plan)) != recipe.agent_plan_hash or (
        plan.corpus_id,
        plan.corpus_hash,
    ) != (recipe.corpus_id, recipe.corpus_hash):
        raise ComparisonAdmissionError("comparison_agent_plan_changed")
    return plan.question


def fixed_binding() -> FixedReportBinding:
    return FixedReportBinding(
        schema_version="supported-fixed-report-v1",
        proposal_hash=description_binding().proposal_hash,
        report_output=2048,
        generation_policy="one-report-no-retry-v1",
    )


def fixed_binding_hash() -> str:
    return text_sha256(canonical_json(fixed_binding()))


def verify_sources(settings: Settings, corpus_hash: str, index_hash: str | None = None) -> None:
    recipe = public_single_recipe()
    if corpus_hash != recipe.corpus_hash:
        raise ComparisonAdmissionError("comparison_source_scope")
    store = Store(settings.data_dir / "state.sqlite3")
    manifest = store.get_manifest(recipe.corpus_id)
    if text_sha256(canonical_json(manifest)) != corpus_hash:
        raise ComparisonAdmissionError("comparison_corpus_changed")
    reader = source_reader(settings.data_dir, manifest)
    for source in manifest.sources:
        if source.status == "stored":
            reader(source)
    store.list_passages(recipe.corpus_id, reader)
    index = _checked_index(settings.data_dir, recipe.corpus_id)
    if index_hash is not None and index.index_hash != index_hash:
        raise ComparisonAdmissionError("comparison_index_changed")


def verify_model(identity: ModelIdentity) -> None:
    checked = ModelIdentity.model_validate_json(canonical_json(identity))
    recipe = public_single_recipe()
    # /api/show reports physical capacity. Every dispatched wire separately fixes
    # num_ctx=24000 and admissions use min(physical_capacity, 24000).
    if (
        (checked.model_tag, checked.digest, checked.runtime_version, checked.template_hash)
        != (
            recipe.model_tag,
            recipe.model_digest,
            recipe.runtime_version,
            recipe.template_hash,
        )
        or checked.template_source != "gguf_chat_template"
        or checked.tokenizer_model != "gpt2"
    ):
        raise ComparisonAdmissionError("comparison_model_identity")


def load_counters(settings: Settings) -> tuple[QwenCounter, dict[str, Counter]]:
    recipe = public_single_recipe()
    if (
        hashlib.sha256(read_regular(default_model_profile(), 65_536)).hexdigest()
        != recipe.binding.profile.base_profile_sha256
    ):
        raise ComparisonAdmissionError("comparison_model_profile_changed")
    original = AgentCounter(
        settings.data_dir,
        default_model_profile(),
        default_required_gaps_profile(),
        finish_policy=recipe.binding.policy,
    )
    if original.synthesis_binding != recipe.binding:
        raise ComparisonAdmissionError("comparison_baseline_binding_changed")
    return QwenCounter(settings.data_dir, default_model_profile()), {
        "single_required_gaps": original,
        "single_variant": ConditionalDescriptionCounter(original, description_binding()),
    }


_NATIVE_CACHE: dict[str, tuple[dict[str, str], ComparisonReadiness]] = {}


def _native_fingerprint(root: Path) -> dict[str, str]:
    if root.resolve() != root.absolute():
        raise ComparisonAdmissionError("comparison_qualification_path")
    files = [path for path in sorted(root.rglob("*")) if path.is_file()]
    if not files or len(files) > 256:
        raise ComparisonAdmissionError("comparison_qualification_files")
    result = {}
    total = 0
    for path in files:
        if path.resolve() != path.absolute() or path.name.endswith(("-wal", "-journal", "-shm")):
            raise ComparisonAdmissionError("comparison_qualification_journal_busy_or_redirected")
        raw = read_regular(path, 8_388_608)
        total += len(raw)
        if total > 67_108_864:
            raise ComparisonAdmissionError("comparison_qualification_files")
        result[path.relative_to(root).as_posix()] = hashlib.sha256(raw).hexdigest()
    return result


def native_readiness(
    settings: Settings,
    references: NativeQualificationReferences,
    counter: Counter,
    *,
    frozen_at: datetime | None = None,
) -> ComparisonReadiness:
    from research_assistant.comparison_qualification import require_current_comparison_scope

    require_current_comparison_scope(references.scope, settings, counter)
    root = comparison_qualification_root(settings, references.scope)
    if (root / "revoked.json").exists():
        raise ComparisonAdmissionError("comparison_qualification_revoked")
    if any((root / phase / "failure.json").exists() for phase in PHASES):
        raise ComparisonAdmissionError("comparison_qualification_failed")
    fingerprint = _native_fingerprint(root)
    key = (
        str(root)
        + ":"
        + references.identity_hash
        + ":"
        + (frozen_at.isoformat() if frozen_at else "preparation")
    )
    cached = _NATIVE_CACHE.get(key)
    if cached is not None and cached[0] == fingerprint:
        return ComparisonReadiness.model_validate_json(canonical_json(cached[1]))
    previous = None
    identity = None
    for phase in PHASES:
        raw = read_regular(root / phase / "evidence.json", 8_388_608)
        if text_sha256(raw.decode()) != getattr(references, phase):
            raise ComparisonAdmissionError("comparison_qualification_replaced")
        evidence = checked_record(ComparisonPhaseEvidence, raw)
        if evidence.evidence_kind != "actual_local_model":
            raise ComparisonAdmissionError("comparison_actual_qualification_required")
        previous = verify_comparison_phase(
            settings, references.scope, counter, phase, evidence, previous
        )
        for row in evidence.probes:
            if identity is not None and row.identity != identity:
                raise ComparisonAdmissionError("comparison_qualification_identity")
            identity = row.identity
        if frozen_at is not None:
            # Original journals, not record-file timestamps, establish chronology.
            for journal in evidence.journals:
                store = Store(root / phase / journal.probe_id / "state.sqlite3")
                from research_assistant.budgets import BudgetLedger
                from research_assistant.comparison_qualification import comparison_task_id

                with store.transaction() as connection:
                    connection.exec_driver_sql("PRAGMA query_only=ON")
                    records = BudgetLedger(store)._reservations(
                        connection, comparison_task_id(references.scope, phase, journal.probe_id)
                    )
                if any(r.reconciled_at is None or r.reconciled_at > frozen_at for r in records):
                    raise ComparisonAdmissionError("comparison_qualification_after_freeze")
    assert identity is not None
    verify_model(identity)
    result = ComparisonReadiness(
        scope_hash=references.scope.identity_hash,
        chain_hash=references.identity_hash,
        counter_profile_hash=counter.profile_hash,
        identity=identity,
    )
    if _native_fingerprint(root) != fingerprint:
        raise ComparisonAdmissionError("comparison_qualification_changed_during_verification")
    if len(_NATIVE_CACHE) >= 64:
        _NATIVE_CACHE.clear()
    _NATIVE_CACHE[key] = (fingerprint, result)
    return result


def verify_preparation_scope(
    settings: Settings,
    scope: ComparisonPreparationScope,
    profile_hash: str,
    binding_hash: str,
    native_hash: str | None,
) -> None:
    checked = ComparisonPreparationScope.model_validate_json(canonical_json(scope))
    if (
        (checked.code_hash, checked.lock_hash, checked.settings_hash)
        != (package_hash(), lock_hash(), single_settings_hash(settings))
        or (checked.profile_hash, checked.binding_hash, checked.native_chain_hash)
        != (profile_hash, binding_hash, native_hash)
        or checked.corpus_hash != public_single_recipe().corpus_hash
    ):
        raise ComparisonAdmissionError("comparison_preparation_scope_changed")


class ComparisonAdmission:
    """Sealed frozen inputs and trusted counters. validate() is explicitly read-only."""

    def __init__(self, settings: Settings, root: Path, reference: ComparisonReference):
        self.settings = Settings.model_validate(settings.model_dump()).model_copy(
            update={"data_dir": settings.data_dir.resolve()}
        )
        self.root = root.resolve()
        self._reference_json = canonical_json(
            ComparisonReference.model_validate_json(canonical_json(reference))
        )
        raw = read_bound(self.root, reference, 131_072)
        manifest = checked_record(ComparisonExecutionManifest, raw)
        self._manifest_json = canonical_json(manifest)
        self._manifest_raw_hash = text_sha256(raw.decode())
        self.fixed_counter, self.counters = load_counters(self.settings)
        self._trial_cache: dict[str, tuple[str, str]] = {}

    @property
    def manifest(self) -> ComparisonExecutionManifest:
        return ComparisonExecutionManifest.model_validate_json(self._manifest_json)

    @property
    def identity_hash(self) -> str:
        return self.manifest.identity_hash

    @property
    def plan(self) -> SupportedComparisonPlan:
        return load_supported_plan(self.root, self.manifest.proposal)

    def qualification(self, arm: Arm) -> ComparisonArmQualifications:
        return next(q for q in self.manifest.qualifications if q.arm == arm)

    def profile_hash(self, arm: Arm) -> str:
        return (
            self.fixed_counter.profile_hash if arm == ARMS[0] else self.counters[arm].profile_hash
        )

    def binding_hash(self, arm: Arm) -> str:
        if arm == ARMS[0]:
            return fixed_binding_hash()
        counter = self.counters[arm]
        binding = counter.synthesis_binding
        assert binding is not None
        return binding.identity_hash

    def readiness(self, arm: Arm) -> ComparisonReadiness:
        references = self.qualification(arm).native
        if references is None:
            raise ComparisonAdmissionError("comparison_native_arm_required")
        return native_readiness(
            self.settings, references, self.counters[arm], frozen_at=self.manifest.frozen_at
        )

    def _verify_trial(self, arm: Arm) -> None:
        qualification = self.qualification(arm)
        trial = checked_record(ComparisonTrialEvidence, read_bound(self.root, qualification.trial))
        verify_preparation_scope(
            self.settings,
            trial.scope,
            self.profile_hash(arm),
            self.binding_hash(arm),
            qualification.native.identity_hash if qualification.native else None,
        )
        if trial.scope.arm != arm or trial.scope.index_hash != self.manifest.index_hash:
            raise ComparisonAdmissionError("comparison_trial_arm")
        bundle = checked_record(PortableRunBundle, read_bound(self.root, trial.bundle, 16_777_216))
        # Reproduce the original owned root, rather than trusting a copied portable receipt.
        from research_assistant.budgets import BudgetLedger, _usage

        store = Store(self.settings.data_dir / "state.sqlite3")
        with store.transaction() as connection:
            connection.exec_driver_sql("PRAGMA query_only=ON")
            original = store._task(connection, bundle.task.task_id, "local-comparison-check")
            rows = BudgetLedger(store)._reservations(connection, original.task_id)
        if (
            original != bundle.task
            or rows != bundle.reservations
            or _usage(rows) != bundle.journal_usage
        ):
            raise ComparisonAdmissionError("comparison_trial_owned_root")
        objects = {o.digest: o.text for o in bundle.objects}
        provenance = RunProvenance.model_validate_json(objects[bundle.task.manifest_hash or ""])
        binding = verify_comparison_runtime(
            provenance.host_runtime, bundle.task, provenance.counter_profile_hash
        )
        if binding is not None:
            from research_assistant.comparison_runner import validate_root_metadata

            validate_root_metadata(self.settings, binding, bundle.task)
        cache_key = (trial.scope.identity_hash, trial.bundle.sha256)
        if self._trial_cache.get(arm) == cache_key:
            return
        report = verify_bundle(bundle)
        if (
            binding is None
            or binding.purpose != "qualification"
            or binding.scope_hash != trial.scope.identity_hash
            or binding.arm != arm
            or binding.profile_hash != self.profile_hash(arm)
            or binding.binding_hash != self.binding_hash(arm)
            or binding.qualification_hash != trial.scope.native_chain_hash
            or binding.evidence_kind != "actual_local_model"
            or bundle.task.limits != RootLimits()
            or report.error_code is not None
            or not report.citations
            or bundle.journal_usage.unresolved
            or not bundle.reservations
            or provenance.model_identity != self.manifest.model_identity.model_dump(mode="json")
            or provenance.published_at is None
            or provenance.published_at > self.manifest.frozen_at
            or not bundle.task.created_at <= provenance.published_at < bundle.task.deadline_at
        ):
            raise ComparisonAdmissionError("comparison_actual_trial_required")
        for row in bundle.reservations:
            if (
                row.state != "settled"
                or row.outcome != "ok"
                or row.overrun
                or row.retry_of is not None
                or row.created_at is None
                or row.reconciled_at is None
                or not bundle.task.created_at
                <= row.created_at
                <= row.reconciled_at
                < bundle.task.deadline_at
                or (row.kind == "model" and row.model_identity != self.manifest.model_identity)
            ):
                raise ComparisonAdmissionError("comparison_trial_original_journal")
        if bundle.task.request.question != preparation_question():
            raise ComparisonAdmissionError("comparison_trial_question")
        if arm == ARMS[0]:
            if bundle.journal_usage.model_calls != 1 or provenance.model_options != {
                "temperature": 0,
                "seed": 0,
                "num_ctx": 24000,
                "num_predict": 2048,
            }:
                raise ComparisonAdmissionError("comparison_fixed_trial_allocation")
        else:
            observation = InvestigationResult.model_validate_json(
                objects[provenance.agent_trace_hash or ""]
            )
            if observation.evidence_kind != "actual_local_model" or not all(
                agent_check_criteria(observation, report).values()
            ):
                raise ComparisonAdmissionError("comparison_agent_trial_criteria")
        self._trial_cache[arm] = cache_key

    def validate(self) -> None:
        from research_assistant.comparison_sources import verify_protocol_files

        verify_protocol_files()
        manifest = self.manifest
        ref = ComparisonReference.model_validate_json(self._reference_json)
        if text_sha256(read_bound(self.root, ref, 131_072).decode()) != self._manifest_raw_hash:
            raise ComparisonAdmissionError("comparison_manifest_replaced")
        if (
            (manifest.code_hash, manifest.lock_hash, manifest.settings_hash)
            != (package_hash(), lock_hash(), single_settings_hash(self.settings))
            or (manifest.code_hash, manifest.lock_hash) != (IMPORTED_CODE_HASH, IMPORTED_LOCK_HASH)
            or manifest.corpus_hash != public_single_recipe().corpus_hash
        ):
            raise ComparisonAdmissionError("comparison_current_identity")
        verify_model(manifest.model_identity)
        if (self.settings.model_tag, self.settings.expected_model_digest) != (
            manifest.model_identity.model_tag,
            manifest.model_identity.digest,
        ):
            raise ComparisonAdmissionError("comparison_model_settings")
        plan = self.plan
        if manifest.frozen_at > datetime.now(UTC):
            raise ComparisonAdmissionError("comparison_future_freeze")
        verify_attributed_inputs(self.root, manifest)
        verify_sources(self.settings, manifest.corpus_hash, manifest.index_hash)
        self.fixed_counter.validate_assets()
        # The profile file itself is pinned, in addition to the loaded tokenizer assets.
        if (
            hashlib.sha256(read_regular(default_model_profile(), 65_536)).hexdigest()
            != public_single_recipe().binding.profile.base_profile_sha256
        ):
            raise ComparisonAdmissionError("comparison_profile_changed")
        for arm in ARMS:
            if arm != ARMS[0]:
                counting = self.readiness(arm)
                if counting.identity != manifest.model_identity:
                    raise ComparisonAdmissionError("comparison_native_model_identity")
            self._verify_trial(arm)
        if plan.body["legacy_parent_hash"] != PARENT_HASH:
            raise ComparisonAdmissionError("comparison_parent_changed")
