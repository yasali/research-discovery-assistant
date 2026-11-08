"""One-shot selected preparation trials; never comparison or public activation.

Import/help are passive. Check reads existing journals only. Execute requires an
explicit hash-bound declaration; no automatic IDs, resume, repair or replacement.
"""

import argparse
import asyncio
import hashlib
import json
import runpy
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, Literal, Self

from pydantic import AwareDatetime, Field, model_validator

from research_assistant.acquisition import _write_atomic, read_regular
from research_assistant.adapters.model import ModelAdapter
from research_assistant.budgets import BudgetLedger, _usage
from research_assistant.code_identity import lock_hash, package_hash
from research_assistant.comparison_admission import (
    fixed_binding,
    fixed_binding_hash,
    load_counters,
    verify_model,
    verify_sources,
)
from research_assistant.comparison_manifest import (
    ComparisonAdmissionError,
    ComparisonPreparationScope,
    ComparisonReference,
    ComparisonTrialEvidence,
    NativeQualificationReferences,
    checked_record,
    encoded,
    read_bound,
)
from research_assistant.comparison_runner import (
    ComparisonAgentRunner,
    ComparisonPreparationAdmission,
    _ComparisonAdapter,
    build_comparison_runner,
)
from research_assistant.config import Settings
from research_assistant.contracts import (
    ExecutionContext,
    FixedPaperRequest,
    ModelIdentity,
    NonBlank,
    Record,
    RootLimits,
    Sha256,
    TaskRecord,
    canonical_json,
    text_sha256,
)
from research_assistant.single_readiness import single_settings_hash
from research_assistant.storage import ACTIVE, Store
from research_assistant.supported_comparison import _error
from research_assistant.supported_fixed import SupportedFixedWorkflow
from research_assistant.tracing import PortableRunBundle, RunProvenance, verify_bundle

OWNER = "local-selected-preparation"
ARMS = ("selected_fixed_report2048", "single_required_gaps", "single_variant")
NATIVE_SCRIPT = "scripts/selected_preparation_native.py"
NATIVE_SCRIPT_HASH = "376214aba14c913614a9c9c5cfe9a1bf760d1be564f782b6e086deb1ed5c866e"
LEGACY_SCRIPT = "scripts/prospective_preparation_trials.py"
LEGACY_SCRIPT_HASH = "d64807b01b1a19ed54f0926d9e78fc62ac58553d7b054c4673c8a3125d18bb6c"


def workspace() -> Path:
    return Path(__file__).resolve().parents[1]


def digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def helper(path: str, expected: str) -> dict[str, Any]:
    if digest(read_regular(workspace() / path, 65536)) != expected:
        raise ComparisonAdmissionError("selected_helper_changed")
    return runpy.run_path(str(workspace() / path))


NATIVE = helper(NATIVE_SCRIPT, NATIVE_SCRIPT_HASH)
LEGACY = helper(LEGACY_SCRIPT, LEGACY_SCRIPT_HASH)


class SelectedFixedScope(Record):
    schema_version: Literal["selected-fixed-trial-scope-v1"]
    arm: Literal["selected_fixed_report2048"]
    protocol_sha256: Sha256
    attempt_id: str = Field(pattern=r"^[0-9a-f]{32}$")
    request_hash: Sha256
    code_hash: Sha256
    lock_hash: Sha256
    settings_hash: Sha256
    corpus_hash: Sha256
    index_hash: Sha256
    binding_hash: Sha256
    profile_hash: Sha256

    @property
    def identity_hash(self) -> str:
        return text_sha256(
            canonical_json(SelectedFixedScope.model_validate_json(canonical_json(self)))
        )


class AgentInput(Record):
    scope: ComparisonPreparationScope
    native: ComparisonReference

    @model_validator(mode="after")
    def agent_only(self) -> Self:
        if self.scope.arm not in ARMS[1:]:
            raise ValueError("selected_agent_arm")
        return self


class TrialRun(Record):
    schema_version: Literal["selected-preparation-trials-run-v1"]
    envelope: Literal["selected-fixed-two-agents-original-ceilings-v1"]
    invocation_id: str = Field(pattern=r"^[0-9a-f]{32}$")
    operator_sha256: Sha256
    protocol: ComparisonReference
    native_run: ComparisonReference
    database_preimage: ComparisonReference
    requested_by: NonBlank
    settings: Settings
    model_identity: ModelIdentity
    fixed_scope: SelectedFixedScope
    agents: tuple[AgentInput, AgentInput]

    @model_validator(mode="after")
    def inventory(self) -> Self:
        if (
            tuple(a.scope.arm for a in self.agents) != ARMS[1:]
            or self.fixed_scope.protocol_sha256 != self.protocol.sha256
            or len(
                {
                    self.invocation_id,
                    self.fixed_scope.attempt_id,
                    *(a.scope.attempt_id for a in self.agents),
                }
            )
            != 4
        ):
            raise ValueError("selected_trial_inventory")
        return self


class SelectedRoot(Record):
    schema_version: Literal["selected-fixed-root-v1"]
    scope: SelectedFixedScope
    root_id: str = Field(pattern=r"^task:[0-9a-f]{32}$")
    base_configuration_hash: Sha256
    model_identity: ModelIdentity
    evidence_kind: Literal["fixture", "actual_local_model"]

    @property
    def identity_hash(self) -> str:
        return text_sha256(canonical_json(SelectedRoot.model_validate_json(canonical_json(self))))


class SelectedIntent(Record):
    root: SelectedRoot
    created_at: AwareDatetime
    deadline_at: AwareDatetime

    @model_validator(mode="after")
    def original_deadline(self) -> Self:
        if self.deadline_at != self.created_at + timedelta(seconds=120):
            raise ValueError("selected_original_deadline")
        return self


class SelectedEvidence(Record):
    schema_version: Literal["selected-fixed-trial-evidence-v1"]
    scope: SelectedFixedScope
    bundle: ComparisonReference


def root_id(scope: SelectedFixedScope) -> str:
    return "task:" + text_sha256(scope.identity_hash + ":selected-fixed")[:32]


def verify_selected_root(binding: SelectedRoot, task: TaskRecord, profile: str | None) -> None:
    context = task.execution_context
    scope = binding.scope
    if (
        task.task_id != root_id(scope)
        or task.task_id != binding.root_id
        or task.owner_id != OWNER
        or task.workflow_version != "fixed-v1"
        or not isinstance(task.request, FixedPaperRequest)
        or task.configuration_hash != binding.identity_hash
        or task.limits != RootLimits()
        or task.deadline_at != task.created_at + timedelta(seconds=120)
        or text_sha256(canonical_json(task.request)) != scope.request_hash
        or context is None
        or context.evaluation is not None
        or context.configuration_hash != binding.identity_hash
        or context.request_hash != scope.request_hash
        or context.code_hash != scope.code_hash
        or context.lock_hash != scope.lock_hash
        or context.corpus_hash != scope.corpus_hash
        or context.expected_model_tag != binding.model_identity.model_tag
        or context.expected_model_digest != binding.model_identity.digest
        or (profile is not None and profile != scope.profile_hash)
    ):
        raise ComparisonAdmissionError("selected_root_identity")


def validate_document(
    raw: bytes, expected: str, protocol: Any, baseline: dict[str, Any], native_run: Any
) -> TrialRun:
    if digest(raw) != expected:
        raise ComparisonAdmissionError("selected_declaration_changed")
    run = checked_record(TrialRun, raw)
    if (
        run.settings != protocol.settings
        or run.protocol != native_run.protocol
        or run.settings != native_run.settings
    ):
        raise ComparisonAdmissionError("selected_settings_protocol_changed")
    fixed = run.fixed_scope
    arm = baseline["arms"][0]
    if (
        fixed.request_hash != text_sha256(canonical_json(protocol.fixed_request))
        or (fixed.code_hash, fixed.lock_hash, fixed.settings_hash)
        != (protocol.code_hash, protocol.lock_hash, protocol.settings_hash)
        or (fixed.corpus_hash, fixed.index_hash)
        != (baseline["pilot"]["corpus_hash"], baseline["pilot"]["index_hash"])
        or (fixed.binding_hash, fixed.profile_hash) != (arm["binding_hash"], arm["profile_hash"])
    ):
        raise ComparisonAdmissionError("selected_fixed_scope_changed")
    for agent, arm in zip(run.agents, baseline["arms"][1:], strict=True):
        template = dict(arm["preparation_scope_template"])
        template.update(
            attempt_id=agent.scope.attempt_id,
            code_hash=protocol.code_hash,
            native_chain_hash=agent.scope.native_chain_hash,
        )
        if agent.scope.model_dump(mode="json") != template:
            raise ComparisonAdmissionError("selected_agent_scope_changed")
    return run


class FrozenInputs:
    def __init__(self, path: Path, expected: str, run: TrialRun, protocol: Any):
        self.path, self.expected, self.run = path, expected, run
        self._protocol_json = canonical_json(protocol)

    @property
    def protocol(self) -> Any:
        return checked_record(NATIVE["PreparationProtocol"], self._protocol_json.encode())

    @property
    def scopes(self) -> list[Any]:
        return [self.run.fixed_scope, *(a.scope for a in self.run.agents)]

    def require(self) -> None:
        run = self.run
        if (
            digest(read_regular(self.path, 131072)) != self.expected
            or digest(read_regular(Path(__file__), 65536)) != run.operator_sha256
            or digest(read_regular(workspace() / NATIVE_SCRIPT, 65536)) != NATIVE_SCRIPT_HASH
            or digest(read_regular(workspace() / LEGACY_SCRIPT, 65536)) != LEGACY_SCRIPT_HASH
            or read_bound(workspace(), run.protocol, 131072).decode() != self._protocol_json
            or any(
                (s.code_hash, s.lock_hash, s.settings_hash)
                != (package_hash(), lock_hash(), single_settings_hash(run.settings))
                for s in self.scopes
            )
        ):
            raise ComparisonAdmissionError("selected_inputs_changed")
        native = checked_record(
            NATIVE["NativeRun"], read_bound(workspace(), run.native_run, 131072)
        )
        if native.protocol != run.protocol or native.operator_sha256 != NATIVE_SCRIPT_HASH:
            raise ComparisonAdmissionError("selected_native_declaration_changed")
        if (
            digest(read_regular(workspace() / NATIVE["PREREQUISITES"], 131072))
            != NATIVE["PREREQUISITES_HASH"]
        ):
            raise ComparisonAdmissionError("selected_baseline_changed")
        read_bound(workspace(), run.database_preimage, 134217728)
        for agent, scope in zip(run.agents, native.scopes, strict=True):
            refs = checked_record(
                NativeQualificationReferences, read_bound(workspace(), agent.native)
            )
            if refs.scope != scope or refs.identity_hash != agent.scope.native_chain_hash:
                raise ComparisonAdmissionError("selected_native_chain_changed")


def output_directory(run: Any) -> Path:
    return workspace() / "experiments/selected-preparation-trials" / run.invocation_id


def trial_directory(settings: Settings, scope: Any) -> Path:
    kind = (
        "selected-preparation-trials"
        if isinstance(scope, SelectedFixedScope)
        else "supported-comparison-trials"
    )
    return settings.data_dir / "qualifications" / kind / scope.identity_hash


def preflight(path: Path, expected: str) -> tuple[FrozenInputs, list[Any]]:
    if Path.cwd().resolve() != workspace():
        raise ComparisonAdmissionError("selected_workspace")
    raw = read_regular(path, 131072)
    candidate = checked_record(TrialRun, raw)
    native = checked_record(
        NATIVE["NativeRun"], read_bound(workspace(), candidate.native_run, 131072)
    )
    baseline_raw = read_regular(workspace() / NATIVE["PREREQUISITES"], 131072)
    if digest(baseline_raw) != NATIVE["PREREQUISITES_HASH"]:
        raise ComparisonAdmissionError("selected_baseline_changed")
    baseline = json.loads(baseline_raw)
    protocol = NATIVE["validate_protocol"](
        read_bound(workspace(), candidate.protocol, 131072), candidate.protocol.sha256, baseline
    )
    run = validate_document(raw, expected, protocol, baseline, native)
    frozen = FrozenInputs(path, expected, run, protocol)
    frozen.require()
    if output_directory(run).exists() or any(
        trial_directory(run.settings, s).exists() for s in frozen.scopes
    ):
        raise ComparisonAdmissionError("selected_consumed_no_resume")
    if (
        digest(read_regular(run.settings.data_dir / "state.sqlite3", 134217728))
        != run.database_preimage.sha256
    ):
        raise ComparisonAdmissionError("selected_database_preimage_changed")
    verify_model(run.model_identity)
    fixed_counter, _ = load_counters(run.settings)
    if (
        fixed_counter.profile_hash != run.fixed_scope.profile_hash
        or fixed_binding_hash() != run.fixed_scope.binding_hash
    ):
        raise ComparisonAdmissionError("selected_fixed_profile_binding")
    fixed_counter.validate_assets()
    verify_sources(run.settings, run.fixed_scope.corpus_hash, run.fixed_scope.index_hash)
    manifest = Store(run.settings.data_dir / "state.sqlite3").get_manifest(
        protocol.fixed_request.corpus_id
    )
    if not set(protocol.fixed_request.paper_ids) <= {p.paper_id for p in manifest.papers}:
        raise ComparisonAdmissionError("selected_paper_not_registered")
    runners = [SelectedFixedRunner(frozen, fixed_counter)]
    for agent in run.agents:
        refs = checked_record(NativeQualificationReferences, read_bound(workspace(), agent.native))
        authority = ComparisonPreparationAdmission(
            run.settings, agent.scope, run.model_identity, refs
        )
        original = build_comparison_runner(
            authority,
            arm=agent.scope.arm,
            slot="qualification:" + agent.scope.arm,
            request=protocol.agent_request,
            evaluation=None,
        )
        runners.append(FrozenAgentRunner(authority, original.root_binding, None, frozen=frozen))
    frozen.require()
    return frozen, runners


class SelectedAdapter(ModelAdapter):
    def __init__(self, runner: Any, **kwargs: Any):
        self.runner = runner
        super().__init__(runner.settings, **kwargs)

    async def _json(self, *args: Any, **kwargs: Any) -> dict[str, Any]:
        runner = self.runner
        task = runner.store.get_task(runner.root_binding.root_id, OWNER)
        runner.check_root(task)
        runner.ledger.remaining_seconds(task.task_id, OWNER)
        response = await super()._json(*args, **kwargs)
        if args[2] == "/api/chat":
            observe_response(runner, kwargs["wire"], response)
        return response


class SelectedFixedRunner(SupportedFixedWorkflow):
    def __init__(self, frozen: FrozenInputs, counter: Any, transport: Any = None):
        self.frozen = frozen
        super().__init__(frozen.run.settings, binding=fixed_binding(), counter=counter)
        root = SelectedRoot(
            schema_version="selected-fixed-root-v1",
            scope=frozen.run.fixed_scope,
            root_id=root_id(frozen.run.fixed_scope),
            base_configuration_hash=super().configuration_hash(RootLimits()),
            model_identity=frozen.run.model_identity,
            evidence_kind="fixture" if transport is not None else "actual_local_model",
        )
        self._root_json = canonical_json(root)
        self.model = SelectedAdapter(
            self, counter=counter, transport=transport, qualification_mode=True
        )

    @property
    def root_binding(self) -> SelectedRoot:
        return checked_record(SelectedRoot, self._root_json.encode())

    @property
    def scope(self) -> SelectedFixedScope:
        return self.root_binding.scope

    def configuration_hash(self, limits: RootLimits) -> str:
        if limits != RootLimits():
            raise ComparisonAdmissionError("selected_root_limits")
        return self.root_binding.identity_hash

    def _admission(self) -> None:
        self.frozen.require()
        root = self.root_binding
        if (
            root.scope != self.frozen.run.fixed_scope
            or root.model_identity != self.frozen.run.model_identity
            or root.scope.request_hash
            != text_sha256(canonical_json(self.frozen.protocol.fixed_request))
            or root.scope.binding_hash != fixed_binding_hash()
            or root.scope.profile_hash != self.counter.profile_hash
            or root.base_configuration_hash != super().configuration_hash(RootLimits())
        ):
            raise ComparisonAdmissionError("selected_root_authority_changed")

    def check_root(self, task: TaskRecord) -> None:
        self._admission()
        verify_selected_root(self.root_binding, task, self.counter.profile_hash)
        directory = trial_directory(self.settings, self.scope)
        intent = checked_record(SelectedIntent, read_regular(directory / "intent.json", 131072))
        saved = checked_record(SelectedRoot, read_regular(directory / "root.json", 131072))
        if (
            saved != self.root_binding
            or intent.root != saved
            or (intent.created_at, intent.deadline_at) != (task.created_at, task.deadline_at)
        ):
            raise ComparisonAdmissionError("selected_intent_changed")

    async def _tool(self, task: TaskRecord, *args: Any, **kwargs: Any) -> Any:
        self.check_root(task)
        return await super()._tool(task, *args, **kwargs)

    def _assert_code(self) -> None:
        super()._assert_code()
        self._admission()

    def _assert_configuration(self, task: TaskRecord) -> None:
        super()._assert_configuration(task)
        self.check_root(task)

    def task_runtime(self, task: TaskRecord) -> dict[str, str]:
        self.check_root(task)
        return {
            "selected_preparation_root": self._root_json,
            "selected_preparation_root_hash": self.root_binding.identity_hash,
        }

    def before_publish(self, task: TaskRecord) -> None:
        self.check_root(task)
        self.ledger.remaining_seconds(task.task_id, task.owner_id)

    def create_bound_task(self) -> TaskRecord:
        self._admission()
        root = self.root_binding
        request = self.frozen.protocol.fixed_request
        manifest = self.store.get_manifest(request.corpus_id)
        if text_sha256(canonical_json(manifest)) != self.scope.corpus_hash:
            raise ComparisonAdmissionError("selected_corpus_changed")
        directory = trial_directory(self.settings, self.scope)
        if directory.resolve() != directory.absolute():
            raise ComparisonAdmissionError("selected_claim_path")
        try:
            directory.mkdir(parents=True, exist_ok=False)
        except FileExistsError:
            raise ComparisonAdmissionError("selected_consumed_no_resume") from None
        now = datetime.now(UTC)
        intent = SelectedIntent(root=root, created_at=now, deadline_at=now + timedelta(seconds=120))
        save(directory / "intent.json", intent.model_dump(mode="json"))
        task = TaskRecord(
            task_id=root.root_id,
            owner_id=OWNER,
            request=request,
            created_at=now,
            deadline_at=intent.deadline_at,
            configuration_hash=root.identity_hash,
            execution_context=ExecutionContext(
                trace_id="trace:" + text_sha256(root.root_id)[:32],
                request_hash=self.scope.request_hash,
                configuration_hash=root.identity_hash,
                code_hash=self.scope.code_hash,
                lock_hash=self.scope.lock_hash,
                corpus_hash=self.scope.corpus_hash,
                expected_model_tag=self.settings.model_tag,
                expected_model_digest=self.settings.expected_model_digest,
            ),
        )

        def publish() -> None:
            self._admission()
            save(directory / "root.json", root.model_dump(mode="json"))

        return self.store.create_task(task, publish=publish)

    def create_task(self, *args: Any, **kwargs: Any) -> TaskRecord:
        raise ComparisonAdmissionError("selected_bound_creation_required")

    async def resume(self, *args: Any, **kwargs: Any) -> Any:
        raise ComparisonAdmissionError("selected_resume_forbidden")


class FrozenAgentAdapter(_ComparisonAdapter):
    def __init__(self, *args: Any, frozen: FrozenInputs, **kwargs: Any):
        self.frozen = frozen
        super().__init__(*args, **kwargs)

    async def _json(self, *args: Any, **kwargs: Any) -> dict[str, Any]:
        self.frozen.require()
        response = await super()._json(*args, **kwargs)
        if args[2] == "/api/chat":
            observe_response(self, kwargs["wire"], response)
        return response


class FrozenAgentRunner(ComparisonAgentRunner):
    def __init__(self, *args: Any, frozen: FrozenInputs, **kwargs: Any):
        self.frozen = frozen
        super().__init__(*args, **kwargs)

    @property
    def scope(self) -> ComparisonPreparationScope:
        return self.authority.scope

    def _admission(self) -> None:
        self.frozen.require()
        super()._admission()
        if self.scope not in [a.scope for a in self.frozen.run.agents]:
            raise ComparisonAdmissionError("selected_agent_authority_changed")

    def model_adapter(self) -> ModelAdapter:
        return FrozenAgentAdapter(
            self.authority,
            self.root_binding,
            counter=self.counter,
            transport=self.transport,
            qualification_mode=True,
            frozen=self.frozen,
        )

    async def resume(self, *args: Any, **kwargs: Any) -> Any:
        raise ComparisonAdmissionError("selected_resume_forbidden")


def observe_response(context: Any, wire: str, response: dict[str, Any]) -> None:
    """Retain bounded public fields before later schema/decision checks can reject them."""
    agent = isinstance(context, FrozenAgentAdapter)
    binding = context.binding if agent else context.root_binding
    settings = context.settings
    scope = context.authority.scope if agent else context.scope
    owner = "local-comparison-check" if agent else OWNER
    usage = BudgetLedger(Store(settings.data_dir / "state.sqlite3")).usage(binding.root_id, owner)
    message = response.get("message")
    public = (
        {key: value for key, value in message.items() if key in {"role", "content", "tool_calls"}}
        if isinstance(message, dict)
        else None
    )
    counts = {
        name: response.get(name)
        if type(response.get(name)) is int and response[name] >= 0
        else None
        for name in ("prompt_eval_count", "eval_count")
    }
    save(
        trial_directory(settings, scope)
        / "model-observations"
        / (f"{usage.model_calls:02d}-" + text_sha256(wire) + ".json"),
        {
            "root_id": binding.root_id,
            "scope_hash": scope.identity_hash,
            "evidence_kind": binding.evidence_kind,
            "wire_sha256": text_sha256(wire),
            "public_message": public,
            "reported_counts": counts,
            "validation_or_acceptance_claimed": False,
        },
    )


def save(path: Path, body: Any) -> None:
    _write_atomic(path, encoded(body).encode(), immutable=True)


async def run_trial(frozen: FrozenInputs, runner: Any) -> Any:
    frozen.require()
    task = None
    failure = None
    directory = trial_directory(runner.settings, runner.scope)
    try:
        task = (
            runner.create_bound_task()
            if isinstance(runner, SelectedFixedRunner)
            else runner.create_bound_task(frozen.protocol.agent_request)
        )
        await runner.execute(task.task_id, task.owner_id)
    except BaseException as error:
        if not isinstance(error, (Exception, asyncio.CancelledError)):
            raise
        failure = _error(error)
        if task is None:
            raise ComparisonAdmissionError(failure) from None
        current = runner.store.get_task(task.task_id, task.owner_id)
        if current.status in ACTIVE:
            runner.store.transition_task(
                task.task_id,
                task.owner_id,
                "cancelled" if isinstance(error, asyncio.CancelledError) else "failed",
                code=failure,
            )
    current = runner.store.get_task(task.task_id, task.owner_id)
    status = {
        "root_id": task.task_id,
        "scope_hash": runner.scope.identity_hash,
        "status": current.status,
        "error": failure or current.last_error_code,
        "usage": runner.ledger.usage(task.task_id, task.owner_id).model_dump(mode="json"),
        "original_created_at": task.created_at.isoformat(),
        "original_deadline_at": task.deadline_at.isoformat(),
    }
    body = encoded(status).encode()
    save(directory / "observations" / (digest(body) + ".json"), status)
    if current.report_hash is None:
        return None
    bundle = runner.export_bundle(task.task_id, task.owner_id)
    verify_bundle(bundle)
    raw = canonical_json(bundle).encode()
    _write_atomic(directory / "bundle.json", raw, immutable=True)
    reference = ComparisonReference(
        path=(directory / "bundle.json").relative_to(workspace()).as_posix(), sha256=digest(raw)
    )
    evidence = (
        SelectedEvidence(
            schema_version="selected-fixed-trial-evidence-v1", scope=runner.scope, bundle=reference
        )
        if isinstance(runner, SelectedFixedRunner)
        else ComparisonTrialEvidence(
            schema_version="comparison-trial-evidence-v1", scope=runner.scope, bundle=reference
        )
    )
    save(directory / "trial.json", evidence.model_dump(mode="json"))
    return evidence


def verify_trial(runner: Any, trial: Any) -> dict[str, Any]:
    if not isinstance(runner, SelectedFixedRunner):
        return LEGACY["verify_trial"](runner.authority, trial)
    if type(trial) is not SelectedEvidence or trial.scope != runner.scope:
        raise ComparisonAdmissionError("selected_trial_scope")
    bundle = checked_record(PortableRunBundle, read_bound(workspace(), trial.bundle, 16777216))
    task = bundle.task
    runner.check_root(task)
    with runner.store.transaction() as connection:
        connection.exec_driver_sql("PRAGMA query_only=ON")
        original = runner.store._task(connection, task.task_id, OWNER)
        rows = runner.ledger._reservations(connection, task.task_id)
    if original != task or rows != bundle.reservations or _usage(rows) != bundle.journal_usage:
        raise ComparisonAdmissionError("selected_original_journal")
    objects = {o.digest: o.text for o in bundle.objects}
    provenance = checked_record(RunProvenance, objects[task.manifest_hash].encode())
    runtime = provenance.host_runtime
    if "supported_comparison_root" in runtime or "supported_comparison_root_hash" in runtime:
        raise ComparisonAdmissionError("selected_comparison_impersonation")
    binding = checked_record(
        SelectedRoot, (runtime.get("selected_preparation_root") or "").encode()
    )
    verify_selected_root(binding, task, provenance.counter_profile_hash)
    if (
        binding != runner.root_binding
        or runtime.get("selected_preparation_root_hash") != binding.identity_hash
    ):
        raise ComparisonAdmissionError("selected_runtime_changed")
    report = verify_bundle(bundle)
    if (
        binding.evidence_kind != "actual_local_model"
        or report.error_code is not None
        or not report.citations
        or bundle.journal_usage.unresolved
        or bundle.journal_usage.model_calls != 1
        or not rows
        or provenance.model_identity != runner.frozen.run.model_identity.model_dump(mode="json")
        or provenance.published_at is None
        or not task.created_at <= provenance.published_at < task.deadline_at
        or provenance.published_at > datetime.now(UTC)
        or provenance.model_options
        != {"temperature": 0, "seed": 0, "num_ctx": 24000, "num_predict": 2048}
    ):
        raise ComparisonAdmissionError("selected_actual_trial_required")
    for row in rows:
        if (
            row.state != "settled"
            or row.outcome != "ok"
            or row.overrun
            or row.retry_of is not None
            or row.created_at is None
            or row.reconciled_at is None
            or not task.created_at <= row.created_at <= row.reconciled_at < task.deadline_at
            or (row.kind == "model" and row.model_identity != runner.frozen.run.model_identity)
        ):
            raise ComparisonAdmissionError("selected_original_reservation")
    return {
        "root_id": task.task_id,
        "owner": OWNER,
        "usage": bundle.journal_usage.model_dump(mode="json"),
        "criteria": None,
        "published_at": provenance.published_at.isoformat(),
        "original_deadline_at": task.deadline_at.isoformat(),
    }


async def execute(path: Path, expected: str) -> dict[str, Any]:
    frozen, runners = preflight(path, expected)
    run = frozen.run
    directory = output_directory(run)
    if directory.resolve() != directory.absolute():
        raise ComparisonAdmissionError("selected_output_path")
    try:
        directory.mkdir(parents=True, exist_ok=False)
    except FileExistsError:
        raise ComparisonAdmissionError("selected_consumed_no_resume") from None
    save(
        directory / "claim.json",
        {
            "declaration_sha256": expected,
            "declaration": run.model_dump(mode="json"),
            "started_at": datetime.now(UTC).isoformat(),
            "maximum_roots": 3,
            "maximum_model_calls": 21,
            "sum_of_independent_input_ceilings": 60000,
            "sum_of_effective_output_ceilings": 10048,
            "root_limits": RootLimits().model_dump(mode="json"),
            "comparison_public_activation_authorized": False,
        },
    )
    outcomes = [
        {"arm": s.arm, "scope_hash": s.identity_hash, "status": "unstarted"} for s in frozen.scopes
    ]
    current = None
    failure = None
    try:
        for runner, current in zip(runners, outcomes, strict=True):
            frozen.require()
            current["status"] = "started"
            trial = await run_trial(frozen, runner)
            frozen.require()
            if trial is None:
                raise ComparisonAdmissionError("selected_no_report")
            current.update(verify_trial(runner, trial))
            frozen.require()
            current["status"] = "passed"
            save(directory / (runner.scope.arm + "-references.json"), trial.model_dump(mode="json"))
            save(directory / (runner.scope.arm + "-assessment.json"), current)
    except BaseException as error:
        if not isinstance(error, (Exception, asyncio.CancelledError)):
            raise
        failure = (
            "cancelled"
            if isinstance(error, asyncio.CancelledError)
            else getattr(error, "code", "selected_operator_stopped")
        )
        if current is not None:
            current.update(status="failed", error=failure)
    result = {
        "schema_version": "selected-preparation-trials-result-v1",
        "invocation_id": run.invocation_id,
        "declaration_sha256": expected,
        "status": "stopped" if failure else "selected_preparation_protocol_trials_passed",
        "error": failure,
        "trials": outcomes,
        "completed_at": datetime.now(UTC).isoformat(),
        "comparison_public_activation_executed": False,
    }
    save(directory / "result.json", result)
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("check", "execute"))
    parser.add_argument("declaration", type=Path)
    parser.add_argument("sha256")
    args = parser.parse_args(argv)
    try:
        if args.action == "check":
            frozen, _ = preflight(args.declaration, args.sha256)
            result = {
                "status": "declaration_valid_not_executed",
                "invocation_id": frozen.run.invocation_id,
            }
        else:
            result = asyncio.run(execute(args.declaration, args.sha256))
    except (ValueError, OSError, RuntimeError) as error:
        print(
            encoded(
                {"status": "blocked", "error": getattr(error, "code", "selected_operator_invalid")}
            )
        )
        return 2
    print(encoded(result))
    return 1 if result.get("error") else 0


if __name__ == "__main__":
    raise SystemExit(main())
