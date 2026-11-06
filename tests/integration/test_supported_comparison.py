"""Controlled authorities/providers exercise runtime only; never actual-model evidence."""

import asyncio
import json
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest
import pytest_asyncio
from contracts.test_conditional_description import agent_files as agent_files
from contracts.test_conditional_description import counter_files as counter_files
from contracts.test_conditional_description import counters as counters
from integration.test_investigate import call, finish
from test_agent_readiness import response_for

from research_assistant import comparison_runner as runner_module
from research_assistant import supported_comparison as coordinator
from research_assistant.adapters.model import ModelAdapter
from research_assistant.comparison_admission import ComparisonAdmission
from research_assistant.comparison_manifest import (
    ARMS,
    ComparisonAdmissionError,
    ComparisonArmQualifications,
    ComparisonExecutionManifest,
    ComparisonReference,
    NativeQualificationReferences,
    SupportedComparisonPlan,
)
from research_assistant.comparison_qualification import ComparisonQualificationScope
from research_assistant.comparison_runtime import ComparisonReadiness, verify_comparison_runtime
from research_assistant.config import Settings
from research_assistant.contracts import canonical_json, text_sha256
from research_assistant.single_readiness import single_settings_hash
from research_assistant.storage import Store

ROOT = Path(__file__).resolve().parents[2]


@pytest_asyncio.fixture
async def prepared(tmp_path):
    # Author one synthetic metadata record containing the public workload vocabulary.
    # This makes retrieval deterministic without changing any workload expectations.
    import re
    from datetime import date

    from research_assistant.acquisition import TopicConfig, collect_metadata
    from research_assistant.adapters.sources import SafeFetcher
    from research_assistant.corpus import freeze_collection
    from research_assistant.retrieval import build_index

    proposal = json.loads(
        (ROOT / "experiments/supported-comparison-proposals/20261105-v1/proposal.json").read_bytes()
    )
    vocabulary = sorted(
        set(re.findall(r"[a-z]+", " ".join(t["question"] for t in proposal["tasks"]).lower()))
    )
    payload = {
        "meta": {"next_cursor": None},
        "results": [
            {
                "id": "https://openalex.org/W1",
                "title": "Synthetic fixture only " + " ".join(vocabulary),
                "abstract_inverted_index": None,
            }
        ],
    }

    async def resolver(host):
        return ("93.184.216.34",)

    state = await collect_metadata(
        TopicConfig(topic="Synthetic", search="evaluation", cutoff_date=date(2026, 10, 26)),
        tmp_path / "raw",
        limit=1,
        fetcher=SafeFetcher(
            transport=httpx.MockTransport(lambda req: httpx.Response(200, json=payload)),
            resolver=resolver,
        ),
    )
    corpus = freeze_collection(tmp_path, state.collection_id)
    build_index(tmp_path, corpus.corpus_id)
    return tmp_path, corpus


@pytest_asyncio.fixture
async def runtime(prepared, counters, monkeypatch):
    data, corpus = prepared
    base, variant = counters
    settings = Settings(
        data_dir=data, model_tag=base.model_tag, expected_model_digest=base.expected_digest
    )
    probe = ModelAdapter(
        settings,
        counter=base,
        transport=httpx.MockTransport(lambda r: httpx.Response(200, json=response_for(r.url.path))),
    )
    async with probe.client(10) as client:
        identity = await probe.inspect_identity(client)
    proposal = (
        ROOT / "experiments/supported-comparison-proposals/20261105-v1/proposal.json"
    ).read_bytes()
    plan = SupportedComparisonPlan(proposal)
    from research_assistant.code_identity import lock_hash, package_hash

    code, lock, normalized = package_hash(), lock_hash(), single_settings_hash(settings)
    qualifications = []
    for arm in ARMS:
        native = None
        if arm != ARMS[0]:
            selected = base if arm == ARMS[1] else variant
            native = NativeQualificationReferences(
                scope=ComparisonQualificationScope(
                    schema_version="supported-comparison-qualification-v1",
                    proposal_hash=runner_module.fixed_binding().proposal_hash,
                    attempt_id=("a" if arm == ARMS[1] else "b") * 32,
                    arm=arm,
                    binding_hash=selected.synthesis_binding.identity_hash,
                    profile_hash=selected.profile_hash,
                    code_hash=code,
                    lock_hash=lock,
                    settings_hash=normalized,
                ),
                counter="1" * 64,
                research="2" * 64,
                synthesis="3" * 64,
            )
        qualifications.append(
            ComparisonArmQualifications(
                arm=arm,
                native=native,
                trial=ComparisonReference(path=arm + ".json", sha256="0" * 64),
            )
        )
    manifest = ComparisonExecutionManifest(
        schema_version="supported-comparison-execution-v1",
        proposal=ComparisonReference(
            path="proposal.json", sha256=runner_module.fixed_binding().proposal_hash
        ),
        attempt_id="c" * 32,
        frozen_at=datetime.now(UTC),
        code_hash=code,
        lock_hash=lock,
        settings_hash=normalized,
        corpus_hash=text_sha256(canonical_json(corpus)),
        index_hash="4" * 64,
        model_identity=identity,
        prediction=ComparisonReference(path="prediction.json", sha256="5" * 64),
        source_review=ComparisonReference(path="source.json", sha256="6" * 64),
        cache_backend=ComparisonReference(path="cache.json", sha256="7" * 64),
        qualifications=tuple(qualifications),
    )
    # The expensive actual qualification boundary is replaced only in this fixture.
    # Production has no fixture flag or caller-supplied 'approved' callback.
    authority = object.__new__(ComparisonAdmission)
    authority.settings = settings.model_copy(update={"data_dir": data.resolve()})
    authority.root = data
    authority._manifest_json = canonical_json(manifest)
    authority.fixed_counter = base.base
    authority.counters = {ARMS[1]: base, ARMS[2]: variant}
    gate = {"error": None, "checks": 0}

    def validate(self):
        gate["checks"] += 1
        if gate["error"]:
            raise ComparisonAdmissionError(gate["error"])
        for counter in [self.fixed_counter, *self.counters.values()]:
            counter.validate_assets()

    def readiness(self, arm):
        q = self.qualification(arm).native
        return ComparisonReadiness(
            scope_hash=q.scope.identity_hash,
            chain_hash=q.identity_hash,
            counter_profile_hash=self.counters[arm].profile_hash,
            identity=identity,
        )

    monkeypatch.setattr(ComparisonAdmission, "validate", validate)
    monkeypatch.setattr(ComparisonAdmission, "readiness", readiness)
    monkeypatch.setattr(ComparisonAdmission, "plan", property(lambda self: plan))
    recipe = SimpleNamespace(corpus_id=corpus.corpus_id, corpus_hash=manifest.corpus_hash)
    monkeypatch.setattr(runner_module, "public_single_recipe", lambda: recipe)
    monkeypatch.setattr(coordinator, "public_single_recipe", lambda: recipe)
    chats = []
    modes = {"fault": None, "forced": False}

    def respond(request):
        body = response_for(request.url.path)
        if request.url.path == "/api/chat":
            wire = json.loads(request.content)
            chats.append(wire)
            if modes["fault"] == "unknown":
                return httpx.Response(500, json={"error": "fixture"})
            if modes["fault"] == "cancel":
                raise asyncio.CancelledError
            if "tools" in wire:
                decisions = (
                    [call("get_paper", {"paper_id": corpus.papers[0].paper_id})]
                    if modes["forced"] and wire["options"]["num_predict"] == 512
                    else [finish()]
                )
                body["message"] = {"role": "assistant", "content": "", "tool_calls": decisions}
            else:
                body["message"] = {
                    "role": "assistant",
                    "content": json.dumps(
                        {"completeness": "insufficient", "gaps": ["Controlled fixture only."]}
                    ),
                }
            body.update(
                prompt_eval_count=1000 if modes["forced"] and "tools" in wire else 20,
                eval_count=700
                if modes["forced"] and wire["options"]["num_predict"] == 2048
                else 20,
            )
            if modes["fault"] == "drift":
                gate["error"] = "comparison_source_changed"
        return httpx.Response(200, json=body)

    return SimpleNamespace(
        authority=authority,
        settings=settings,
        corpus=corpus,
        manifest=manifest,
        transport=httpx.MockTransport(respond),
        chats=chats,
        modes=modes,
        gate=gate,
    )


@pytest.mark.asyncio
async def test_fifteen_slots_all_arms_preserve_denominators_and_private_binding(runtime):
    r = runtime
    result = await coordinator.run_supported_comparison(r.authority, transport=r.transport)
    assert result["state"] == "completed", (
        result["stop"],
        [
            (row["status"], row.get("error"), row.get("execution_error"))
            for row in result["outcomes"][:1]
        ],
    )
    assert result["planned"] == result["creation_intents"] == result["linked_roots"] == 15
    assert result["unstarted"] == 0 and result["usage"]["model_calls"] == 15
    assert result["usage"]["unresolved"] == 0
    assert result["claim_reviews"] == result["task_semantic_reviews"] == 0
    assert len({row["root_id"] for row in result["outcomes"]}) == 15
    assert [w["options"]["num_predict"] for w in r.chats[:2]] == [2048, 512]
    assert (
        r.chats[1]["tools"][2]["function"]["description"]
        != r.chats[-1]["tools"][2]["function"]["description"]
    )
    for row in result["outcomes"]:
        assert row["status"] == "partial" and row["semantic_review"] == "unreviewed"
        assert row["latency_seconds"] >= 0
        store = Store(r.settings.data_dir / "state.sqlite3")
        task = store.get_task(row["root_id"], "local-comparison")
        assert task.execution_context.evaluation is not None
    with pytest.raises(ComparisonAdmissionError, match="already_claimed"):
        await coordinator.run_supported_comparison(r.authority, transport=r.transport)
    assert len(r.chats) == 15


@pytest.mark.asyncio
@pytest.mark.parametrize("fault", ["unknown", "cancel", "drift"])
async def test_failed_first_slot_stops_later_slots_and_keeps_charges(runtime, fault):
    r = runtime
    r.modes["fault"] = fault
    result = await coordinator.run_supported_comparison(r.authority, transport=r.transport)
    assert result["state"] == "stopped" and result["planned"] == 15
    assert len(r.chats) == 1 and result["creation_intents"] == 1 and result["unstarted"] == 14
    assert result["usage"]["model_calls"] == 1
    if fault in {"unknown", "cancel"}:
        assert result["usage"]["unresolved"] == 1 and result["usage"]["output_tokens"] == 2048
    else:
        assert result["usage"]["input_tokens"] == 20
    with pytest.raises(ComparisonAdmissionError):
        await coordinator.run_supported_comparison(r.authority, transport=r.transport, resume=True)
    assert len(r.chats) == 1


@pytest.mark.asyncio
async def test_failed_admission_creates_no_run_or_slot(runtime):
    r = runtime
    r.gate["error"] = "comparison_qualification_replaced"
    path = coordinator._directory(r.settings, r.authority.identity_hash)
    with pytest.raises(ComparisonAdmissionError):
        await coordinator.run_supported_comparison(r.authority, transport=r.transport)
    assert not path.exists() and not r.chats


@pytest.mark.asyncio
async def test_forced_variant_synthesis_uses_2048_and_distinct_trace_binding(runtime):
    r = runtime
    r.modes["forced"] = True
    arm = "single_variant"
    slot = "proposal-v1:single_variant:dev-01:1"
    _, request, evaluation = coordinator._inputs(r.authority, slot)
    runner = runner_module.build_comparison_runner(
        r.authority,
        arm=arm,
        slot=slot,
        request=request,
        evaluation=evaluation,
        transport=r.transport,
    )
    task = runner.create_bound_task(request)
    report = await runner.execute(task.task_id, task.owner_id)
    assert report.error_code is None
    assert r.chats[-1]["options"]["num_predict"] == 2048
    assert all(w["options"]["num_predict"] == 512 for w in r.chats[:-1])
    bundle = runner.export_bundle(task.task_id, task.owner_id)
    objects = {o.digest: o.text for o in bundle.objects}
    from research_assistant.tracing import RunProvenance

    prov = RunProvenance.model_validate_json(objects[bundle.task.manifest_hash])
    assert "conditional_description_binding" in prov.host_runtime
    assert "synthesis_finish_binding" not in prov.host_runtime
    assert (
        verify_comparison_runtime(prov.host_runtime, bundle.task, prov.counter_profile_hash).arm
        == arm
    )
    result = json.loads(objects[prov.agent_trace_hash])
    assert (
        result["calls"][-1]["estimate"]["counter_profile_hash"]
        == r.authority.counters[arm].profile_hash
    )
    assert all(
        "conditional_description_binding" in call and "synthesis_finish_binding" not in call
        for call in result["calls"]
    )


class InterruptedProcess(BaseException):
    pass


@pytest.mark.asyncio
async def test_creation_intent_interruption_never_recreates_root(runtime, monkeypatch):
    r = runtime
    original = runner_module.ComparisonFixedRunner.create_bound_task
    monkeypatch.setattr(
        runner_module.ComparisonFixedRunner,
        "create_bound_task",
        lambda *a: (_ for _ in ()).throw(InterruptedProcess()),
    )
    with pytest.raises(InterruptedProcess):
        await coordinator.run_supported_comparison(r.authority, transport=r.transport)
    monkeypatch.setattr(runner_module.ComparisonFixedRunner, "create_bound_task", original)
    result = await coordinator.run_supported_comparison(
        r.authority, transport=r.transport, resume=True
    )
    assert (
        result["creation_intents"] == 1
        and result["linked_roots"] == 0
        and result["unstarted"] == 14
    )
    assert result["outcomes"][0]["status"] == "uncertain" and not r.chats
    assert result["usage"]["model_calls"] == 0


@pytest.mark.asyncio
async def test_uncertain_dispatch_recovery_retains_original_deadline_and_never_resends(runtime):
    r = runtime

    async def crash(request):
        if request.url.path == "/api/chat":
            r.chats.append(json.loads(request.content))
            raise InterruptedProcess()
        return httpx.Response(200, json=response_for(request.url.path))

    transport = httpx.MockTransport(crash)
    with pytest.raises(InterruptedProcess):
        await coordinator.run_supported_comparison(r.authority, transport=transport)
    before = coordinator.inspect_supported_comparison(r.settings, r.authority.identity_hash)
    result = await coordinator.run_supported_comparison(
        r.authority, transport=transport, resume=True
    )
    assert len(r.chats) == 1 and result["state"] == "stopped" and result["unstarted"] == 14
    assert result["usage"]["model_calls"] == 1 and result["usage"]["unresolved"] == 1
    assert result["usage"]["output_tokens"] == 2048
    assert (
        result["outcomes"][0]["original_deadline_at"]
        == before["outcomes"][0]["original_deadline_at"]
    )
    assert result["outcomes"][0]["root_id"] == before["outcomes"][0]["root_id"]


@pytest.mark.asyncio
async def test_terminal_agent_checkpoint_recovery_does_not_generate_again(runtime, monkeypatch):
    r = runtime
    original = runner_module.ComparisonAgentRunner._publish
    monkeypatch.setattr(
        runner_module.ComparisonAgentRunner,
        "_publish",
        lambda *a, **k: (_ for _ in ()).throw(InterruptedProcess()),
    )
    with pytest.raises(InterruptedProcess):
        await coordinator.run_supported_comparison(r.authority, transport=r.transport)
    before = coordinator.inspect_supported_comparison(r.settings, r.authority.identity_hash)
    assert len(r.chats) == 2
    monkeypatch.setattr(runner_module.ComparisonAgentRunner, "_publish", original)
    result = await coordinator.run_supported_comparison(
        r.authority, transport=r.transport, resume=True
    )
    assert result["state"] == "completed" and len(r.chats) == 15
    assert result["usage"]["model_calls"] == 15 and result["planned"] == 15
    assert result["outcomes"][1]["root_id"] == before["outcomes"][1]["root_id"]
    assert (
        result["outcomes"][1]["original_deadline_at"]
        == before["outcomes"][1]["original_deadline_at"]
    )


@pytest.mark.asyncio
async def test_failure_before_stop_record_cannot_schedule_later_on_recovery(runtime, monkeypatch):
    r = runtime
    r.modes["fault"] = "unknown"
    original = coordinator._write

    def write(path, value, **kwargs):
        if path.name == "stop.json":
            raise InterruptedProcess()
        return original(path, value, **kwargs)

    monkeypatch.setattr(coordinator, "_write", write)
    with pytest.raises(InterruptedProcess):
        await coordinator.run_supported_comparison(r.authority, transport=r.transport)
    monkeypatch.setattr(coordinator, "_write", original)
    result = await coordinator.run_supported_comparison(
        r.authority, transport=r.transport, resume=True
    )
    assert result["state"] == "stopped" and len(r.chats) == 1
    assert result["unstarted"] == 14 and result["usage"]["unresolved"] == 1


@pytest.mark.asyncio
async def test_concurrent_coordinators_cannot_claim_second_experiment(runtime):
    r = runtime
    started = asyncio.Event()
    release = asyncio.Event()

    async def serve(request):
        if request.url.path == "/api/chat" and not started.is_set():
            started.set()
            await release.wait()
        return await r.transport.handle_async_request(request)

    transport = httpx.MockTransport(serve)
    active = asyncio.create_task(
        coordinator.run_supported_comparison(r.authority, transport=transport)
    )
    await started.wait()
    try:
        with pytest.raises(ComparisonAdmissionError, match="already_claimed"):
            await coordinator.run_supported_comparison(r.authority, transport=transport)
    finally:
        release.set()
    result = await active
    assert result["planned"] == 15 and result["linked_roots"] == 15 and len(r.chats) == 15


@pytest.mark.asyncio
async def test_new_root_file_or_scope_is_rejected_before_any_dispatch(runtime):
    r = runtime
    slot = "proposal-v1:single_variant:dev-01:1"
    arm, request, evaluation = coordinator._inputs(r.authority, slot)
    runner = runner_module.build_comparison_runner(
        r.authority,
        arm=arm,
        slot=slot,
        request=request,
        evaluation=evaluation,
        transport=r.transport,
    )
    task = runner.create_bound_task(request)
    path = runner_module._binding_path(r.settings, task.task_id)
    path.write_bytes(path.read_bytes() + b" ")
    with pytest.raises(ComparisonAdmissionError):
        await runner.execute(task.task_id, task.owner_id)
    assert not r.chats
    assert (
        coordinator.BudgetLedger(runner.store).usage(task.task_id, task.owner_id).model_calls == 0
    )


@pytest.mark.asyncio
async def test_changed_binding_after_identity_is_rejected_before_chat(runtime):
    r = runtime
    first_slot = r.authority.plan.schedule[0]["slot"]
    root_id = "task:" + text_sha256(r.authority.identity_hash + ":" + first_slot)[:32]

    async def serve(request):
        response = await r.transport.handle_async_request(request)
        if request.url.path == "/api/show":
            path = runner_module._binding_path(r.settings, root_id)
            path.write_bytes(path.read_bytes() + b" ")
        return response

    result = await coordinator.run_supported_comparison(
        r.authority, transport=httpx.MockTransport(serve)
    )
    assert not r.chats
    assert (
        result["state"] == "stopped"
        and result["creation_intents"] == 1
        and result["unstarted"] == 14
    )


@pytest.mark.asyncio
async def test_late_charge_is_retained_without_publishing_or_scheduling_next(runtime, monkeypatch):
    from datetime import timedelta

    from research_assistant.budgets import BudgetLedger

    r = runtime
    offset = [0]
    original = BudgetLedger.__init__

    def initialize(self, store, **kwargs):
        kwargs.update(
            clock=lambda: datetime.now(UTC) + timedelta(seconds=offset[0]), monotonic=lambda: 0.0
        )
        original(self, store, **kwargs)

    monkeypatch.setattr(BudgetLedger, "__init__", initialize)

    async def serve(request):
        response = await r.transport.handle_async_request(request)
        if request.url.path == "/api/chat":
            offset[0] = 121
        return response

    result = await coordinator.run_supported_comparison(
        r.authority, transport=httpx.MockTransport(serve)
    )
    assert len(r.chats) == 1 and result["state"] == "stopped" and result["unstarted"] == 14
    assert result["usage"]["model_calls"] == 1 and result["usage"]["input_tokens"] == 20
    assert result["usage"]["output_tokens"] == 20 and result["usage"]["unresolved"] == 0
    row = result["outcomes"][0]
    assert row["report_hash"] is None and row["manifest_hash"] is None
    model = next(
        reservation for reservation in row["reservations"] if reservation["kind"] == "model"
    )
    assert datetime.fromisoformat(model["reconciled_at"]) > datetime.fromisoformat(
        row["original_deadline_at"]
    )
