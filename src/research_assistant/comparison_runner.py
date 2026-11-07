"""Trusted private runners for supported comparison or separately declared preparation."""

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, Literal

import httpx
from langchain_core.utils.function_calling import convert_to_openai_tool

from research_assistant import IMPORTED_CODE_HASH, IMPORTED_LOCK_HASH
from research_assistant.acquisition import _write_atomic, read_regular
from research_assistant.adapters.model import ModelAdapter, ModelError
from research_assistant.budgets import BudgetLedger
from research_assistant.code_identity import (
    default_agent_policy,
    default_capability_plan,
    lock_hash,
    package_hash,
)
from research_assistant.comparison_admission import (
    ComparisonAdmission,
    fixed_binding,
    fixed_binding_hash,
    load_counters,
    native_readiness,
    preparation_question,
    verify_model,
    verify_preparation_scope,
    verify_sources,
)
from research_assistant.comparison_manifest import (
    ARMS,
    Arm,
    ComparisonAdmissionError,
    ComparisonPreparationScope,
    NativeQualificationReferences,
)
from research_assistant.comparison_runtime import (
    ComparisonReadiness,
    ComparisonRootBinding,
    comparison_runtime,
    verify_comparison_runtime,
)
from research_assistant.conditional_description import ConditionalDescriptionCounter
from research_assistant.config import Settings
from research_assistant.contracts import (
    EvaluationBinding,
    ExecutionContext,
    ModelIdentity,
    ResearchRequest,
    RootLimits,
    TaskRecord,
    canonical_json,
    text_sha256,
)
from research_assistant.investigate import FINAL, SYSTEM, InvestigationRunner
from research_assistant.research_tools import ResearchTools
from research_assistant.single_readiness import public_single_recipe, single_settings_hash
from research_assistant.storage import Store
from research_assistant.supported_fixed import SupportedFixedWorkflow


def base_configuration(
    settings: Settings, profile_hash: str, binding_hash: str, policy_hash: str, arm: Arm
) -> str:
    if arm == ARMS[0]:
        base = text_sha256(settings.model_dump_json() + canonical_json(RootLimits()))
        return text_sha256(base + ":supported_fixed:" + canonical_json(fixed_binding()))
    body = (
        settings.model_dump_json()
        + canonical_json(RootLimits())
        + profile_hash
        + policy_hash
        + text_sha256(SYSTEM)
        + "\nsynthesis-finish:"
        + binding_hash
        + "\nsynthesis:synthesis-2048-v1:"
        + text_sha256(FINAL)
        + ":allocation:512:2048"
    )
    return text_sha256(body)


class ComparisonPreparationAdmission:
    """One explicit preparation scope. Construction is passive; no auto attempt or IO."""

    def __init__(
        self,
        settings: Settings,
        scope: ComparisonPreparationScope,
        identity: ModelIdentity,
        native: NativeQualificationReferences | None,
    ):
        self.settings = Settings.model_validate(settings.model_dump()).model_copy(
            update={"data_dir": settings.data_dir.resolve()}
        )
        self._scope_json = canonical_json(
            ComparisonPreparationScope.model_validate_json(canonical_json(scope))
        )
        self._identity_json = canonical_json(
            ModelIdentity.model_validate_json(canonical_json(identity))
        )
        self._native_json = canonical_json(native) if native is not None else None
        self.fixed_counter, self.counters = load_counters(self.settings)

    @property
    def scope(self) -> ComparisonPreparationScope:
        return ComparisonPreparationScope.model_validate_json(self._scope_json)

    @property
    def identity(self) -> ModelIdentity:
        return ModelIdentity.model_validate_json(self._identity_json)

    @property
    def native(self) -> NativeQualificationReferences | None:
        return (
            NativeQualificationReferences.model_validate_json(self._native_json)
            if self._native_json
            else None
        )

    def profile_hash(self, arm: Arm) -> str:
        if arm != self.scope.arm:
            raise ComparisonAdmissionError("comparison_preparation_arm")
        return (
            self.fixed_counter.profile_hash if arm == ARMS[0] else self.counters[arm].profile_hash
        )

    def binding_hash(self, arm: Arm) -> str:
        if arm == ARMS[0]:
            return fixed_binding_hash()
        binding = self.counters[arm].synthesis_binding
        assert binding is not None
        return binding.identity_hash

    def readiness(self, arm: Arm) -> ComparisonReadiness:
        native = self.native
        if native is None or native.scope.arm != arm:
            raise ComparisonAdmissionError("comparison_preparation_native_required")
        result = native_readiness(self.settings, native, self.counters[arm])
        if result.identity != self.identity:
            raise ComparisonAdmissionError("comparison_preparation_model")
        return result

    def validate(self) -> None:
        from research_assistant.comparison_sources import verify_protocol_files

        verify_protocol_files()
        scope = self.scope
        native = self.native
        verify_preparation_scope(
            self.settings,
            scope,
            self.profile_hash(scope.arm),
            self.binding_hash(scope.arm),
            native.identity_hash if native else None,
        )
        if (scope.code_hash, scope.lock_hash) != (IMPORTED_CODE_HASH, IMPORTED_LOCK_HASH):
            raise ComparisonAdmissionError("comparison_restart_required")
        verify_model(self.identity)
        if (self.settings.model_tag, self.settings.expected_model_digest) != (
            self.identity.model_tag,
            self.identity.digest,
        ):
            raise ComparisonAdmissionError("comparison_preparation_model")
        self.fixed_counter.validate_assets()
        for counter in self.counters.values():
            counter.validate_assets()
        verify_sources(self.settings, scope.corpus_hash, scope.index_hash)
        if scope.arm != ARMS[0]:
            self.readiness(scope.arm)


Authority = ComparisonAdmission | ComparisonPreparationAdmission


def _authority_scope(authority: Authority) -> str:
    return (
        authority.identity_hash
        if isinstance(authority, ComparisonAdmission)
        else authority.scope.identity_hash
    )


def _binding_path(settings: Settings, root_id: str) -> Path:
    path = settings.data_dir / "runs" / text_sha256(root_id) / "comparison-root.json"
    if path.resolve() != path.absolute():
        raise ComparisonAdmissionError("comparison_root_binding_path")
    return path


def validate_root_metadata(
    settings: Settings, binding: ComparisonRootBinding, task: TaskRecord
) -> None:
    from research_assistant.comparison_manifest import decode

    if read_regular(_binding_path(settings, task.task_id), 131_072).decode() != canonical_json(
        binding
    ):
        raise ComparisonAdmissionError("comparison_root_binding_replaced")
    verify_comparison_runtime(comparison_runtime(binding), task, binding.profile_hash)
    if binding.purpose == "qualification":
        path = (
            settings.data_dir
            / "qualifications"
            / "supported-comparison-trials"
            / binding.scope_hash
            / "intent.json"
        )
        if path.resolve() != path.absolute():
            raise ComparisonAdmissionError("comparison_preparation_intent_path")
        intent = decode(read_regular(path, 131_072))
        if (
            intent["root_binding"] != json.loads(canonical_json(binding))
            or datetime.fromisoformat(intent["created_at"]) != task.created_at
            or datetime.fromisoformat(intent["deadline_at"]) != task.deadline_at
        ):
            raise ComparisonAdmissionError("comparison_preparation_intent_changed")


class _ComparisonAdapter(ModelAdapter):
    def __init__(self, authority: Authority, binding: ComparisonRootBinding, **kwargs: Any):
        self.authority, self.binding = authority, binding
        super().__init__(authority.settings, **kwargs)

    async def _json(self, *args: Any, **kwargs: Any) -> dict[str, Any]:
        self.authority.validate()
        store = Store(self.settings.data_dir / "state.sqlite3")
        owner = (
            "local-comparison" if self.binding.purpose == "comparison" else "local-comparison-check"
        )
        task = store.get_task(self.binding.root_id, owner)
        validate_root_metadata(self.settings, self.binding, task)
        BudgetLedger(store).remaining_seconds(task.task_id, owner)
        return await super()._json(*args, **kwargs)


class _BoundRunner:
    settings: Settings
    authority: Authority
    _root_json: str

    @property
    def root_binding(self) -> ComparisonRootBinding:
        return ComparisonRootBinding.model_validate_json(self._root_json)

    def _admission(self) -> None:
        self.authority.validate()
        binding = self.root_binding
        if (
            binding.scope_hash != _authority_scope(self.authority)
            or binding.code_hash != package_hash()
            or binding.lock_hash != lock_hash()
            or binding.settings_hash != single_settings_hash(self.settings)
            or binding.profile_hash != self.authority.profile_hash(binding.arm)
            or binding.binding_hash != self.authority.binding_hash(binding.arm)
        ):
            raise ComparisonAdmissionError("comparison_root_authority_changed")

    def check_root(self, task: TaskRecord) -> None:
        self._admission()
        validate_root_metadata(self.settings, self.root_binding, task)

    def task_runtime(self, task: TaskRecord) -> dict[str, str | None]:
        self.check_root(task)
        return dict(comparison_runtime(self.root_binding))

    def before_publish(self, task: TaskRecord) -> None:
        self.check_root(task)
        BudgetLedger(Store(self.settings.data_dir / "state.sqlite3")).remaining_seconds(
            task.task_id, task.owner_id
        )

    def create_bound_task(self, request: ResearchRequest) -> TaskRecord:
        self._admission()
        binding = self.root_binding
        request = ResearchRequest.model_validate_json(canonical_json(request))
        if binding.request_hash != text_sha256(canonical_json(request)):
            raise ComparisonAdmissionError("comparison_request_changed")
        owner = "local-comparison" if binding.purpose == "comparison" else "local-comparison-check"
        store = Store(self.settings.data_dir / "state.sqlite3")
        now = datetime.now(UTC)
        if binding.purpose == "qualification":
            claim = (
                self.settings.data_dir
                / "qualifications"
                / "supported-comparison-trials"
                / binding.scope_hash
            )
            if claim.resolve() != claim.absolute():
                raise ComparisonAdmissionError("comparison_preparation_claim_path")
            try:
                claim.mkdir(parents=True, exist_ok=False)
            except FileExistsError:
                raise ComparisonAdmissionError("comparison_preparation_already_claimed") from None
            _write_atomic(
                claim / "intent.json",
                json.dumps(
                    {
                        "root_binding": json.loads(canonical_json(binding)),
                        "created_at": now.isoformat(),
                        "deadline_at": (now + timedelta(seconds=120)).isoformat(),
                    },
                    sort_keys=True,
                    separators=(",", ":"),
                ).encode(),
                immutable=True,
            )
        task = TaskRecord(
            task_id=binding.root_id,
            owner_id=owner,
            request=request,
            created_at=now,
            deadline_at=now + timedelta(seconds=120),
            configuration_hash=binding.identity_hash,
            workflow_version="fixed-v1" if request.mode == "fixed" else "single-v1",
            execution_context=ExecutionContext(
                trace_id="trace:" + text_sha256(binding.root_id)[:32],
                request_hash=binding.request_hash,
                configuration_hash=binding.identity_hash,
                code_hash=binding.code_hash,
                lock_hash=binding.lock_hash,
                corpus_hash=binding.corpus_hash,
                expected_model_tag=self.settings.model_tag,
                expected_model_digest=self.settings.expected_model_digest,
                evaluation=binding.evaluation,
            ),
        )

        def publish() -> None:
            self._admission()
            _write_atomic(
                _binding_path(self.settings, task.task_id),
                canonical_json(binding).encode(),
                immutable=True,
            )

        return store.create_task(task, publish=publish)

    def create_task(self, *args: Any, **kwargs: Any) -> TaskRecord:
        raise ComparisonAdmissionError("comparison_slot_creation_required")


class ComparisonFixedRunner(_BoundRunner, SupportedFixedWorkflow):
    def __init__(
        self,
        authority: Authority,
        binding: ComparisonRootBinding,
        transport: httpx.AsyncBaseTransport | None,
    ):
        self.authority = authority
        self._root_json = canonical_json(binding)
        counter = authority.fixed_counter
        super().__init__(
            authority.settings,
            binding=fixed_binding(),
            counter=counter,
            model=_ComparisonAdapter(
                authority, binding, counter=counter, transport=transport, qualification_mode=True
            ),
        )
        if super().configuration_hash(RootLimits()) != binding.base_configuration_hash:
            raise ComparisonAdmissionError("comparison_fixed_configuration")

    def configuration_hash(self, limits: RootLimits) -> str:
        if limits != RootLimits():
            raise ComparisonAdmissionError("comparison_root_limits")
        return self.root_binding.identity_hash

    def _assert_code(self) -> None:
        super()._assert_code()
        self._admission()

    def _assert_configuration(self, task: TaskRecord) -> None:
        super()._assert_configuration(task)
        self.check_root(task)


class ComparisonAgentRunner(_BoundRunner, InvestigationRunner):
    def __init__(
        self,
        authority: Authority,
        binding: ComparisonRootBinding,
        transport: httpx.AsyncBaseTransport | None,
    ):
        self.authority, self._root_json = authority, canonical_json(binding)
        super().__init__(
            authority.settings,
            counter=authority.counters[binding.arm],
            capability_plan=default_capability_plan(),
            policy=default_agent_policy(),
            transport=transport,
            synthesis_style="synthesis-2048-v1",
        )
        if self._base_configuration_hash(RootLimits()) != binding.base_configuration_hash:
            raise ComparisonAdmissionError("comparison_agent_configuration")

    @property
    def workflow_version(self) -> Literal["single-v1"]:
        return "single-v1"

    @property
    def qualification_directory(self) -> Path:
        from research_assistant.comparison_qualification import comparison_qualification_root

        native = (
            self.authority.qualification(self.root_binding.arm).native
            if isinstance(self.authority, ComparisonAdmission)
            else self.authority.native
        )
        if native is None:
            raise ComparisonAdmissionError("comparison_native_required")
        return comparison_qualification_root(self.settings, native.scope)

    def model_adapter(self) -> ModelAdapter:
        return _ComparisonAdapter(
            self.authority,
            self.root_binding,
            counter=self.counter,
            transport=self.transport,
            qualification_mode=True,
        )

    def configuration_hash(self, limits: RootLimits) -> str:
        if limits != RootLimits():
            raise ComparisonAdmissionError("comparison_root_limits")
        return self.root_binding.identity_hash

    def qualify(self) -> ComparisonReadiness:
        self._admission()
        return self.authority.readiness(self.root_binding.arm)

    def check(self, task: TaskRecord, *, starting: bool = False) -> ComparisonReadiness:
        self.check_root(task)
        result = super().check(task, starting=starting)
        if not isinstance(result, ComparisonReadiness):
            raise ModelError("comparison_readiness_type")
        return result

    def check_task_readiness(self, task: TaskRecord) -> None:
        self.check_root(task)

    def langchain_tools(self, service: ResearchTools) -> list[Any]:
        tools = list(super().langchain_tools(service))
        if isinstance(self.counter, ConditionalDescriptionCounter):
            tools[2].description = self.counter.tools[2]["function"]["description"]
        if [convert_to_openai_tool(tool) for tool in tools] != self.counter.tools[:5]:
            raise ModelError("comparison_framework_registry_changed")
        return tools

    def block_counter(self, counting: Any, directory: Path | None) -> None:
        if not isinstance(counting, ComparisonReadiness) or directory is None:
            raise ModelError("comparison_readiness_type")
        _write_atomic(
            directory / "revoked.json",
            canonical_json(counting).encode(),
            immutable=True,
        )


def build_comparison_runner(
    authority: Authority,
    *,
    arm: Arm,
    slot: str,
    request: ResearchRequest,
    evaluation: EvaluationBinding | None,
    transport: httpx.AsyncBaseTransport | None = None,
) -> ComparisonFixedRunner | ComparisonAgentRunner:
    if type(authority) not in (ComparisonAdmission, ComparisonPreparationAdmission):
        raise ComparisonAdmissionError("comparison_trusted_authority_required")
    if getattr(request, "paper_ids", ()):
        raise ComparisonAdmissionError("comparison_paper_selection_not_declared")
    authority.validate()
    preparation = isinstance(authority, ComparisonPreparationAdmission)
    if isinstance(authority, ComparisonPreparationAdmission):
        scope = authority.scope
        if scope.arm != arm or evaluation is not None or slot != "qualification:" + arm:
            raise ComparisonAdmissionError("comparison_preparation_slot")
        if request.question != preparation_question():
            raise ComparisonAdmissionError("comparison_preparation_question")
        identity, corpus_hash = authority.identity, scope.corpus_hash
        qualification_hash = scope.native_chain_hash
    else:
        assert isinstance(authority, ComparisonAdmission)
        manifest = authority.manifest
        identity, corpus_hash = manifest.model_identity, manifest.corpus_hash
        scheduled = next((row for row in authority.plan.schedule if row["slot"] == slot), None)
        expected = next(
            (
                row
                for row in authority.plan.body["tasks"]
                if row["task_id"] == (evaluation.development_task_id if evaluation else None)
            ),
            None,
        )
        if (
            scheduled is None
            or expected is None
            or slot != f"proposal-v1:{arm}:{expected['task_id']}:1"
            or request.question != expected["question"]
        ):
            raise ComparisonAdmissionError("comparison_slot_identity")
        expected_evaluation = EvaluationBinding(
            evaluation_id="supported-comparison:" + authority.identity_hash,
            development_task_id=expected["task_id"],
            repetition=1,
            taskset_hash=text_sha256(
                json.dumps(
                    authority.plan.body["tasks"],
                    sort_keys=True,
                    ensure_ascii=False,
                    separators=(",", ":"),
                    allow_nan=False,
                )
            ),
            source_task_file_hash=manifest.proposal.sha256,
            review_basis="human_source_review",
        )
        if evaluation != expected_evaluation:
            raise ComparisonAdmissionError("comparison_evaluation_identity")
        qualification_hash = text_sha256(canonical_json(authority.qualification(arm)))
    if (
        request.mode != ("fixed" if arm == ARMS[0] else "single")
        or request.corpus_id != public_single_recipe().corpus_id
    ):
        raise ComparisonAdmissionError("comparison_request_scope")
    scope_hash = _authority_scope(authority)
    root_id = "task:" + text_sha256(scope_hash + ":" + slot)[:32]
    # Read the exact pinned policy without following evaluation or label file references.
    from research_assistant.agent_capabilities import load_capability_plan
    from research_assistant.agent_capability_experiment import load_experiment

    policy = load_experiment(
        default_agent_policy(), load_capability_plan(default_capability_plan())
    )
    saved_lock = lock_hash()
    if saved_lock is None:
        raise ComparisonAdmissionError("comparison_lock_required")
    binding = ComparisonRootBinding(
        schema_version="supported-comparison-root-v1",
        proposal_hash=fixed_binding().proposal_hash,
        purpose="qualification" if preparation else "comparison",
        scope_hash=scope_hash,
        arm=arm,
        slot=slot,
        root_id=root_id,
        request_hash=text_sha256(canonical_json(request)),
        base_configuration_hash=base_configuration(
            authority.settings,
            authority.profile_hash(arm),
            authority.binding_hash(arm),
            text_sha256(canonical_json(policy)),
            arm,
        ),
        code_hash=package_hash(),
        lock_hash=saved_lock,
        settings_hash=single_settings_hash(authority.settings),
        corpus_hash=corpus_hash,
        profile_hash=authority.profile_hash(arm),
        model_identity=identity,
        binding_hash=authority.binding_hash(arm),
        qualification_hash=qualification_hash,
        evaluation=evaluation,
        evidence_kind="fixture" if transport is not None else "actual_local_model",
    )
    return (
        ComparisonFixedRunner(authority, binding, transport)
        if arm == ARMS[0]
        else ComparisonAgentRunner(authority, binding, transport)
    )
