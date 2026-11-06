"""Explicit finite qualification producer; imports/checking never dispatch or provision.

This library has no automatic caller. Future actual use requires its separately declared
preparation envelope; controlled transports always produce fixture evidence.
"""

import asyncio
import hashlib
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Literal

import httpx

from research_assistant import IMPORTED_CODE_HASH, IMPORTED_LOCK_HASH
from research_assistant.acquisition import _write_atomic, read_regular, write_raw
from research_assistant.adapters.model import ModelAdapter, ModelError, _count, _known_count
from research_assistant.agent_capabilities import (
    CapabilityProbe,
    _public,
    assess_decision,
    load_capability_plan,
)
from research_assistant.agent_capability_experiment import load_baseline, load_experiment
from research_assistant.budgets import BudgetLedger, Outcome
from research_assistant.code_identity import default_agent_policy, default_capability_plan
from research_assistant.comparison_manifest import ComparisonAdmissionError, checked_record, encoded
from research_assistant.comparison_qualification import (
    PHASES,
    ComparisonJournalReference,
    ComparisonPhaseEvidence,
    ComparisonPhaseIntent,
    ComparisonProbeEvidence,
    ComparisonQualificationClaim,
    ComparisonQualificationScope,
    ComparisonToolObservation,
    Counter,
    Phase,
    comparison_probe_limits,
    comparison_probe_wires,
    comparison_qualification_root,
    comparison_task_id,
    require_current_comparison_scope,
    verify_comparison_phase,
)
from research_assistant.config import Settings
from research_assistant.contracts import (
    CorpusManifest,
    ExecutionContext,
    PaperRecord,
    ResearchRequest,
    SourceSnapshot,
    TaskRecord,
    canonical_json,
    text_sha256,
)
from research_assistant.corpus import CorpusOrigin, collection_path, corpus_path, source_reader
from research_assistant.research_tools import ResearchTools, ToolContext, normalized_result
from research_assistant.storage import ACTIVE, Store, migrate


def _claim_directory(path: Path) -> None:
    if path.resolve() != path.absolute():
        raise ComparisonAdmissionError("comparison_qualification_path")
    try:
        path.mkdir(parents=True, exist_ok=False)
    except FileExistsError:
        raise ComparisonAdmissionError("comparison_qualification_consumed") from None


def _counter_manifest(directory: Path, scope: ComparisonQualificationScope) -> CorpusManifest:
    now = datetime.now(UTC)
    text = "Public synthetic comparison counter only; not research evidence."
    source = SourceSnapshot(
        source_id="comparison-counter-source:1",
        paper_id="comparison-counter-paper:1",
        version_id="v1",
        source_type="metadata",
        acquired_at=now,
        status="stored",
        content_hash=text_sha256(text),
        byte_count=len(text.encode()),
        parser_version="public-counter-v1",
        section_coverage=("metadata",),
    )
    manifest = CorpusManifest(
        corpus_id="comparison-counter-corpus:" + scope.identity_hash[:32],
        created_at=now,
        cutoff_date=now.date(),
        topic=text,
        papers=(
            PaperRecord(
                paper_id=source.paper_id,
                version_id="v1",
                title=text,
                source_ids=(source.source_id,),
            ),
        ),
        sources=(source,),
        parser_versions=("public-counter-v1",),
        configuration_hash=scope.configuration_hash("counter"),
    )
    migrate(directory / "state.sqlite3")
    Store(directory / "state.sqlite3").publish_corpus(manifest, (), lambda _: text.encode())
    return manifest


def _clone_native(directory: Path, probe: CapabilityProbe) -> CorpusManifest:
    plan = load_capability_plan(default_capability_plan())
    policy = load_experiment(default_agent_policy(), plan)
    baseline = load_baseline(policy)
    row = next(row for row in baseline["probes"] if row["probe_id"] == probe.probe_id)
    old_dir = Path(row["data_dir"])
    old = Store(old_dir / "state.sqlite3")
    task = old.get_task(row["task_id"], "local-capability")
    manifest = old.get_manifest(task.request.corpus_id)
    if (
        task.request.question != probe.prompt
        or len(manifest.papers) != 2
        or len(manifest.sources) != 2
        or {p.paper_id for p in manifest.papers} != {"paper:capability-1", "paper:capability-2"}
        or any(
            s.source_type != "metadata"
            or s.status != "stored"
            or s.parser_version != "public-capability-v1"
            or s.byte_count is None
            or s.byte_count > 4096
            for s in manifest.sources
        )
    ):
        raise ComparisonAdmissionError("comparison_public_fixture_identity")
    from research_assistant.comparison_sources import public_fixture

    frozen = public_fixture(probe.probe_id)
    if text_sha256(canonical_json(manifest)) != frozen["corpus_hash"]:
        raise ComparisonAdmissionError("comparison_public_fixture_source_drift")
    reader = source_reader(old_dir, manifest)
    passages = old.list_passages(manifest.corpus_id, reader)
    origin = CorpusOrigin.model_validate_json(
        read_regular(corpus_path(old_dir, manifest.corpus_id) / "origin.json", 65_536)
    )
    objects = {source.source_id: reader(source) for source in manifest.sources}
    if {key: hashlib.sha256(raw).hexdigest() for key, raw in objects.items()} != frozen["sources"]:
        raise ComparisonAdmissionError("comparison_public_fixture_source_drift")
    for raw in objects.values():
        write_raw(collection_path(directory, origin.collection_id), raw)
    migrate(directory / "state.sqlite3")
    Store(directory / "state.sqlite3").publish_corpus(
        manifest, passages, lambda source: objects[source.source_id]
    )
    for name in ("origin.json", "manifest.json", "index.json", "index.sqlite3"):
        raw = read_regular(corpus_path(old_dir, manifest.corpus_id) / name, 20 * 1024 * 1024)
        if hashlib.sha256(raw).hexdigest() != frozen["files"][name]:
            raise ComparisonAdmissionError("comparison_public_fixture_source_drift")
        _write_atomic(corpus_path(directory, manifest.corpus_id) / name, raw, immutable=True)
    return manifest


class ComparisonQualificationProducer:
    def __init__(
        self,
        settings: Settings,
        scope: ComparisonQualificationScope,
        counter: Counter,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
    ):
        self.settings = Settings.model_validate(settings.model_dump()).model_copy(
            update={"data_dir": settings.data_dir.resolve()}
        )
        self._scope_json = canonical_json(
            ComparisonQualificationScope.model_validate_json(canonical_json(scope))
        )
        self.counter, self.transport = counter, transport

    @property
    def evidence_kind(self) -> Literal["fixture", "actual_local_model"]:
        return "fixture" if self.transport is not None else "actual_local_model"

    @property
    def scope(self) -> ComparisonQualificationScope:
        return ComparisonQualificationScope.model_validate_json(self._scope_json)

    def _current(self) -> None:
        from research_assistant.comparison_sources import verify_protocol_files

        verify_protocol_files()
        require_current_comparison_scope(self.scope, self.settings, self.counter)
        if (self.scope.code_hash, self.scope.lock_hash) != (IMPORTED_CODE_HASH, IMPORTED_LOCK_HASH):
            raise ComparisonAdmissionError("comparison_qualification_restart_required")

    def _phase_intent(
        self, phase: Phase, previous: str | None
    ) -> tuple[Path, ComparisonPhaseIntent, str]:
        self._current()
        root = comparison_qualification_root(self.settings, self.scope)
        now = datetime.now(UTC)
        if phase == "counter":
            if previous is not None:
                raise ComparisonAdmissionError("comparison_qualification_linkage")
            _claim_directory(root)
            claim = ComparisonQualificationClaim(
                schema_version="comparison-qualification-claim-v1",
                scope=self.scope,
                evidence_kind=self.evidence_kind,
                created_at=now,
                deadline_at=now + timedelta(seconds=1320),
            )
            _write_atomic(root / "claim.json", canonical_json(claim).encode(), immutable=True)
        else:
            claim = checked_record(
                ComparisonQualificationClaim, read_regular(root / "claim.json", 131_072)
            )
            if claim.scope != self.scope or claim.evidence_kind != self.evidence_kind:
                raise ComparisonAdmissionError("comparison_qualification_claim_changed")
            prior = None
            for preceding in PHASES[: PHASES.index(phase)]:
                evidence = checked_record(
                    ComparisonPhaseEvidence,
                    read_regular(root / preceding / "evidence.json", 8_388_608),
                )
                if evidence.evidence_kind != self.evidence_kind:
                    raise ComparisonAdmissionError("comparison_qualification_origin_changed")
                prior = verify_comparison_phase(
                    self.settings, self.scope, self.counter, preceding, evidence, prior
                )
            if prior != previous:
                raise ComparisonAdmissionError("comparison_qualification_linkage")
        directory = root / phase
        _claim_directory(directory)
        now = datetime.now(UTC)
        if now >= claim.deadline_at:
            raise ComparisonAdmissionError("comparison_qualification_deadline")
        intent = ComparisonPhaseIntent(
            schema_version="comparison-phase-intent-v1",
            scope_hash=self.scope.identity_hash,
            claim_hash=text_sha256(canonical_json(claim)),
            phase=phase,
            prerequisite_hash=previous,
            evidence_kind=self.evidence_kind,
            created_at=now,
            deadline_at=min(
                claim.deadline_at, now + timedelta(seconds=120 if phase == "counter" else 600)
            ),
        )
        raw = canonical_json(intent)
        _write_atomic(directory / "intent.json", raw.encode(), immutable=True)
        return directory, intent, text_sha256(raw)

    def _remaining(
        self, intent: ComparisonPhaseIntent, book: BudgetLedger, task: TaskRecord
    ) -> float:
        self._current()
        left = min(
            (intent.deadline_at - datetime.now(UTC)).total_seconds(),
            book.remaining_seconds(task.task_id, task.owner_id),
        )
        if left <= 0:
            raise ComparisonAdmissionError("comparison_qualification_deadline")
        return left

    def _root(
        self, directory: Path, phase: Phase, group: str, probe: CapabilityProbe | None
    ) -> tuple[Store, TaskRecord]:
        now = datetime.now(UTC)
        manifest = (
            _counter_manifest(directory, self.scope)
            if probe is None
            else _clone_native(directory, probe)
        )
        request = ResearchRequest(
            question="Public synthetic comparison counter only" if probe is None else probe.prompt,
            corpus_id=manifest.corpus_id,
        )
        task_id = comparison_task_id(self.scope, phase, group)
        config = self.scope.configuration_hash(phase)
        task = TaskRecord(
            task_id=task_id,
            owner_id="local-agent-counter" if phase == "counter" else "local-capability",
            request=request,
            limits=comparison_probe_limits(phase),
            created_at=now,
            deadline_at=now + timedelta(seconds=120),
            configuration_hash=config,
            execution_context=ExecutionContext(
                trace_id="trace:" + text_sha256(task_id)[:32],
                request_hash=text_sha256(canonical_json(request)),
                configuration_hash=config,
                code_hash=self.scope.code_hash,
                lock_hash=self.scope.lock_hash,
                corpus_hash=text_sha256(canonical_json(manifest)),
                expected_model_tag=self.settings.model_tag,
                expected_model_digest=self.settings.expected_model_digest,
            ),
        )
        store = Store(directory / "state.sqlite3")
        store.create_task(task)
        store.claim_task(task_id, task.owner_id)
        return store, task

    async def _model(
        self,
        intent: ComparisonPhaseIntent,
        book: BudgetLedger,
        task: TaskRecord,
        probe_id: str,
        wire: str,
    ) -> ComparisonProbeEvidence:
        self._remaining(intent, book, task)
        estimate = self.counter.estimate(wire)
        operation = "comparison-probe:" + probe_id
        book.reserve(
            task.task_id,
            task.owner_id,
            operation,
            "model",
            input_tokens=estimate.estimated_input,
            output_tokens=128,
        )
        actual_input: int | None = 0
        actual_output: int | None = 0
        outcome: Outcome = "fatal_error"
        phase = "identity"
        adapter = ModelAdapter(
            self.settings, counter=self.counter, transport=self.transport, qualification_mode=True
        )
        try:
            timeout = min(90.0, self._remaining(intent, book, task))
            async with asyncio.timeout(timeout), adapter.client(timeout) as client:
                identity = await adapter.inspect_identity(client)
                self._remaining(intent, book, task)
                book.observe_model_identity(task.task_id, task.owner_id, operation, identity)
                if estimate.estimated_input + 128 > min(identity.context_tokens, 24000):
                    raise ModelError("agent_counter_context_exhausted")
                actual_input = actual_output = None
                phase = "chat"
                raw = await adapter._json(client, "POST", "/api/chat", wire=wire)
                phase = "validation"
                actual_input, actual_output = (
                    _known_count(raw.get("prompt_eval_count")),
                    _known_count(raw.get("eval_count")),
                )
                _count(raw.get("prompt_eval_count"))
                _count(raw.get("eval_count"))
                if actual_input is None or actual_input <= 0 or actual_output is None:
                    raise ModelError("model_usage_unavailable")
                if actual_input > estimate.estimated_input or actual_output > 128:
                    raise ModelError("comparison_probe_usage_overrun")
                if (
                    raw.get("model") != identity.model_tag
                    or raw.get("done") is not True
                    or raw.get("done_reason") != "stop"
                ):
                    raise ModelError("invalid_model_completion")
                public = _public(raw.get("message"))
                phase = "post_identity"
                adapter._tag(await adapter._json(client, "GET", "/api/tags", phase="post_identity"))
                self._remaining(intent, book, task)
                outcome = "ok"
                return ComparisonProbeEvidence(
                    probe_id=probe_id,
                    task_id=task.task_id,
                    operation_id=operation,
                    wire=wire,
                    estimate=estimate,
                    identity=identity,
                    actual_input=actual_input,
                    actual_output=actual_output,
                    public_message=public.model_dump(
                        mode="json", exclude={"thinking", "reasoning_content"}, exclude_none=True
                    ),
                )
        except ModelError as error:
            if error.diagnostic is not None and phase == "chat":
                actual_input = error.diagnostic.reported_input
                actual_output = error.diagnostic.reported_output
            raise
        finally:
            book.reconcile(
                task.task_id,
                task.owner_id,
                operation,
                actual_input=actual_input,
                actual_output=actual_output,
                outcome=outcome,
            )

    async def produce(self, phase: Phase, previous: str | None) -> ComparisonPhaseEvidence:
        if phase not in PHASES:
            raise ComparisonAdmissionError("comparison_qualification_phase")
        directory, intent, intent_hash = self._phase_intent(phase, previous)
        wires = comparison_probe_wires(self.counter, phase)
        plan = load_capability_plan(default_capability_plan())
        probes = {p.probe_id: p for p in plan.probes}
        groups = {"counter": tuple(wires)} if phase == "counter" else {key: (key,) for key in wires}
        rows = []
        journals = []
        current_store = None
        current_task = None
        try:
            for group, keys in groups.items():
                self._current()
                if datetime.now(UTC) >= intent.deadline_at:
                    raise ComparisonAdmissionError("comparison_qualification_deadline")
                root_dir = directory / group
                _claim_directory(root_dir)
                store, task = self._root(
                    root_dir, phase, group, None if phase == "counter" else probes[group]
                )
                current_store, current_task = store, task
                book = BudgetLedger(store)
                tool_observations: list[ComparisonToolObservation] = []
                service = ResearchTools(
                    root_dir,
                    ToolContext(
                        task_id=task.task_id,
                        owner_id=task.owner_id,
                        corpus_id=task.request.corpus_id,
                    ),
                )
                for key in keys:
                    probe = None if phase == "counter" else probes[key]
                    if probe is not None and probe.seed_paper is not None:
                        self._remaining(intent, book, task)
                        seed = await service.execute(
                            "get_paper",
                            {"paper_id": probe.seed_paper},
                            operation_id="comparison-seed:" + key,
                        )
                        tool_observations.append(
                            ComparisonToolObservation(
                                operation_id=seed.operation_id,
                                name="get_paper",
                                arguments={"paper_id": probe.seed_paper},
                                result=seed,
                            )
                        )
                        body = json.loads(wires[key])
                        seeded = [m for m in body["messages"] if m["role"] == "tool"]
                        if (
                            seed.status != "ok"
                            or len(seeded) != 1
                            or json.loads(seeded[0]["content"]) != normalized_result(seed)
                        ):
                            raise ComparisonAdmissionError("comparison_seed_source_drift")
                    row = await self._model(intent, book, task, key, wires[key])
                    public = _public(row.public_message)
                    if probe is None:
                        if public.tool_calls:
                            raise ModelError("comparison_counter_tools")
                    else:
                        if not assess_decision(
                            probe,
                            row.public_message,
                            finish_view="findings-required-gaps-v1"
                            if phase == "synthesis"
                            else "full",
                        )["passed"]:
                            raise ModelError("comparison_native_decision")
                        for number, call in enumerate(public.tool_calls):
                            if call.function.name == "ModelComparison":
                                continue
                            self._remaining(intent, book, task)
                            tool_result = await service.execute(
                                call.function.name,
                                call.function.arguments,
                                operation_id=f"comparison-tool:{key}:{number}",
                            )
                            expected = (
                                "unavailable" if probe.probe_id == "native-frozen-text" else "ok"
                            )
                            if tool_result.status != expected or tool_result.code != (
                                "frozen_text_unavailable" if expected == "unavailable" else None
                            ):
                                raise ModelError("comparison_native_tool_outcome")
                            tool_observations.append(
                                ComparisonToolObservation(
                                    operation_id=tool_result.operation_id,
                                    name=call.function.name,
                                    arguments=call.function.arguments,
                                    result=tool_result,
                                )
                            )
                    self._remaining(intent, book, task)
                    rows.append(row)
                completed = datetime.now(UTC)
                store.transition_task(
                    task.task_id,
                    task.owner_id,
                    "partial",
                    code="counter_probe_only" if phase == "counter" else "capability_probe_only",
                    requires_active_deadline=True,
                )
                journals.append(
                    ComparisonJournalReference(
                        probe_id=group,
                        sha256=hashlib.sha256(
                            read_regular(root_dir / "state.sqlite3", 4_194_304)
                        ).hexdigest(),
                        usage=book.usage(task.task_id, task.owner_id),
                        completed_at=completed,
                        tool_observations=tuple(tool_observations),
                    )
                )
                current_store = current_task = None
            result = ComparisonPhaseEvidence(
                schema_version="comparison-phase-evidence-v1",
                scope_hash=self.scope.identity_hash,
                evidence_kind=self.evidence_kind,
                producer_intent_hash=intent_hash,
                completed_at=datetime.now(UTC),
                phase=phase,
                prerequisite_hash=previous,
                plan_hash=text_sha256(encoded(wires)),
                probes=tuple(rows),
                journals=tuple(journals),
            )
            verify_comparison_phase(
                self.settings, self.scope, self.counter, phase, result, previous
            )
            _write_atomic(
                directory / "evidence.json", canonical_json(result).encode(), immutable=True
            )
            return result
        except BaseException as error:
            if not isinstance(error, (Exception, asyncio.CancelledError)):
                raise
            code = (
                "cancelled"
                if isinstance(error, asyncio.CancelledError)
                else getattr(error, "code", "comparison_qualification_failed")
            )
            usage = None
            if current_store is not None and current_task is not None:
                usage = (
                    BudgetLedger(current_store)
                    .usage(current_task.task_id, current_task.owner_id)
                    .model_dump(mode="json")
                )
                if (
                    current_store.get_task(current_task.task_id, current_task.owner_id).status
                    in ACTIVE
                ):
                    current_store.transition_task(
                        current_task.task_id,
                        current_task.owner_id,
                        "cancelled" if isinstance(error, asyncio.CancelledError) else "failed",
                        code=code,
                    )
            _write_atomic(
                directory / "failure.json",
                encoded(
                    {
                        "code": code,
                        "usage": usage,
                        "completed_probes": [r.probe_id for r in rows],
                        "evidence_kind": self.evidence_kind,
                    }
                ).encode(),
                immutable=True,
            )
            raise
