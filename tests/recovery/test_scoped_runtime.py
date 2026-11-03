"""Scope-bound restart/publication over fixture transport, not actual agent acceptance."""

import asyncio
import json
from datetime import timedelta
from types import SimpleNamespace

import pytest
from integration.test_investigate import call, finish
from integration.test_investigate import setup as setup
from test_agent_tokens import agent_files as agent_files
from test_tokenizer import counter_files as counter_files

from research_assistant.agent_state import AgentState, InvestigationCheckpoint
from research_assistant.agent_tokens import AgentCounter
from research_assistant.code_identity import lock_hash, package_hash
from research_assistant.contracts import RootLimits, TaskRecord, canonical_json, text_sha256
from research_assistant.corpus import source_reader
from research_assistant.evidence import EvidenceError
from research_assistant.finish_policies import SynthesisCounterProfile
from research_assistant.investigate import InvestigationRunner, _Session
from research_assistant.runtime_readiness import (
    SCOPED_WORKFLOW,
    load_task_readiness,
    task_readiness_path,
)
from research_assistant.single_readiness import (
    SingleReadinessScope,
    public_single_recipe,
    single_settings_hash,
)
from research_assistant.storage import StorageError
from research_assistant.tracing import RunProvenance, record_schema_hash, verify_bundle


class Crash(BaseException):
    pass


@pytest.fixture
def scoped(setup, agent_files, monkeypatch):
    import research_assistant.single_readiness as identity_module

    old, service, replies, captured, _, mutate, blocked = setup
    assets, base, baseline = agent_files
    profile = SynthesisCounterProfile.from_baseline(
        json.loads(baseline.read_bytes()), policy="findings-on-synthesis-required-gaps-v1"
    )
    path = baseline.with_name("scoped-profile.json")
    path.write_text(canonical_json(profile))
    selected = AgentCounter(assets, base, path, finish_policy=profile.policy)
    real = public_single_recipe()
    fixture = SimpleNamespace(**real.model_dump())
    fixture.binding = selected.synthesis_binding
    fixture.model_tag = old.settings.model_tag
    fixture.model_digest = old.settings.expected_model_digest
    monkeypatch.setattr(identity_module, "public_single_recipe", lambda: fixture)
    scope = SingleReadinessScope(
        schema_version="single-readiness-scope-v1",
        purpose=real.version,
        attempt_id="1" * 32,
        code_hash=package_hash(),
        lock_hash=lock_hash(),
        settings_hash=single_settings_hash(old.settings),
        recipe_hash=real.identity_hash,
    )

    def reopen(selected_scope=scope, settings=old.settings):
        counter = AgentCounter(
            assets, base, path, finish_policy=profile.policy, readiness_scope=selected_scope
        )
        return InvestigationRunner(
            settings,
            counter=counter,
            capability_plan=old.capability_plan,
            policy=old.policy_path,
            transport=old.transport,
            synthesis_style="synthesis-2048-v1",
        )

    runner = reopen()

    def configure(limits=None):
        with service.store.transaction(write=True) as connection:
            task = service.store._task(connection, "task:tools", "owner:tools")
            limits = limits or RootLimits()
            task = TaskRecord.model_validate(
                task.model_dump()
                | {
                    "limits": limits,
                    "workflow_version": runner.workflow_version,
                    "configuration_hash": runner.configuration_hash(limits),
                }
            )
            service.store._save_task(connection, task)
        return task

    task = configure()
    return SimpleNamespace(
        runner=runner,
        old=old,
        service=service,
        replies=replies,
        captured=captured,
        scope=scope,
        reopen=reopen,
        configure=configure,
        task=task,
        mutate=mutate,
        blocked=blocked,
    )


def test_scoped_configuration_version_and_checkpoint_schema_are_separate(scoped):
    s = scoped
    assert s.runner.workflow_version == SCOPED_WORKFLOW and s.old.workflow_version == "single-v1"
    assert s.runner.configuration_hash(RootLimits()) != s.old.configuration_hash(RootLimits())
    other = SingleReadinessScope.model_validate(s.scope.model_dump() | {"attempt_id": "2" * 32})
    assert s.reopen(other).configuration_hash(RootLimits()) != s.runner.configuration_hash(
        RootLimits()
    )
    assert (
        record_schema_hash(InvestigationCheckpoint)
        == "d2a173b63747e2aa3c93892809c4c0feb3362f4fd7f340c0b02d8f97e642c8dd"
    )


@pytest.mark.asyncio
async def test_scoped_publication_is_passively_verifiable_without_active_state_or_assets(
    scoped, monkeypatch
):
    from research_assistant.execution import ResearchWorkflow

    s = scoped
    s.replies.append([finish()])
    report = await s.runner.execute(s.task.task_id, s.task.owner_id)
    bundle = s.runner.export_bundle(s.task.task_id, s.task.owner_id)
    assert verify_bundle(bundle) == report and len(s.captured) == 1
    declaration = load_task_readiness(s.runner.settings.data_dir, bundle.task)
    assert declaration.scope == s.scope
    provenance = RunProvenance.model_validate_json(
        next(o.text for o in bundle.objects if o.digest == bundle.task.manifest_hash)
    )
    assert provenance.host_runtime["single_readiness_scope"] == canonical_json(s.scope)
    assert provenance.workflow_version == SCOPED_WORKFLOW
    # Historical verification must use recorded identities, not current qualifiers/root files.
    task_readiness_path(s.runner.settings.data_dir, s.task.task_id).unlink()

    def denied(*a, **k):
        pytest.fail("passive history required current runtime/assets")

    monkeypatch.setattr("research_assistant.agent_tokens.read_regular", denied)
    monkeypatch.setattr("research_assistant.code_identity.package_hash", denied)
    assert verify_bundle(bundle) == report
    workflow = ResearchWorkflow(s.runner.settings)
    assert workflow.read_report(s.task.task_id, s.task.owner_id) == report


@pytest.mark.asyncio
@pytest.mark.parametrize("fault", ["remove", "scope_hash", "scope_body", "base_hash", "workflow"])
async def test_rehashed_portable_metadata_cannot_cross_scope_or_downgrade(scoped, fault):
    s = scoped
    s.replies.append([finish()])
    await s.runner.execute(s.task.task_id, s.task.owner_id)
    bundle = s.runner.export_bundle(s.task.task_id, s.task.owner_id)
    objects = {o.digest: o.text for o in bundle.objects}
    provenance = json.loads(objects.pop(bundle.task.manifest_hash))
    runtime = provenance["host_runtime"]
    if fault == "remove":
        for key in list(runtime):
            if key.startswith("single_readiness_"):
                runtime.pop(key)
    elif fault == "scope_hash":
        runtime["single_readiness_scope_hash"] = "f" * 64
    elif fault == "scope_body":
        body = json.loads(runtime["single_readiness_scope"])
        body["attempt_id"] = "2" * 32
        runtime["single_readiness_scope"] = json.dumps(body)
    elif fault == "base_hash":
        runtime["single_readiness_base_configuration_hash"] = "f" * 64
    else:
        provenance["workflow_version"] = "single-v1"
    body = json.dumps(provenance, sort_keys=True, separators=(",", ":"))
    manifest = text_sha256(body)
    objects[manifest] = body
    report = json.loads(objects.pop(bundle.task.report_hash))
    report["run_manifest_hash"] = manifest
    body = json.dumps(report, sort_keys=True, separators=(",", ":"))
    digest = text_sha256(body)
    objects[digest] = body
    changed = bundle.model_copy(
        update={
            "task": bundle.task.model_copy(
                update={"manifest_hash": manifest, "report_hash": digest}
            ),
            "objects": tuple(type(bundle.objects[0])(digest=k, text=v) for k, v in objects.items()),
        }
    )
    with pytest.raises((EvidenceError, StorageError)):
        verify_bundle(changed)


@pytest.mark.asyncio
async def test_empty_checkpoint_denies_other_scope_and_keeps_ledger_deadline_owner(scoped):
    s = scoped
    _Session(s.runner, s.task, s.runner.check(s.task)).persist()
    task = s.service.store.get_task(s.task.task_id, s.task.owner_id)
    before = s.service.ledger.usage(task.task_id, task.owner_id)
    other = SingleReadinessScope.model_validate(s.scope.model_dump() | {"attempt_id": "2" * 32})
    with pytest.raises(StorageError, match="checkpoint_incompatible"):
        await s.reopen(other).resume(task.task_id, task.owner_id)
    with pytest.raises(StorageError):
        await s.reopen().resume(task.task_id, "foreign")
    assert not s.captured and s.service.ledger.usage(task.task_id, task.owner_id) == before
    assert s.service.store.get_task(task.task_id, task.owner_id).deadline_at == task.deadline_at
    assert load_task_readiness(s.runner.settings.data_dir, task).scope == s.scope


@pytest.mark.asyncio
async def test_scoped_restart_reuses_original_read_and_publishes_same_scope(scoped, monkeypatch):
    s = scoped
    manifest = s.service.store.get_manifest(s.task.request.corpus_id)
    passage = next(
        p
        for p in s.service.store.list_passages(
            manifest.corpus_id, source_reader(s.service.data_dir, manifest)
        )
        if p.source_type == "full_text"
    )
    s.replies.extend([[call("read_passage", {"passage_id": passage.passage_id})], [finish()]])
    saved = AgentState.save

    def stop(self, task, result, *, terminal=False):
        saved(self, task, result, terminal=terminal)
        if result.tools and not terminal:
            raise Crash()

    monkeypatch.setattr(AgentState, "save", stop)
    with pytest.raises(Crash):
        await s.runner.execute(s.task.task_id, s.task.owner_id)
    monkeypatch.setattr(AgentState, "save", saved)
    current = s.service.store.get_task(s.task.task_id, s.task.owner_id)
    before = s.service.ledger.usage(current.task_id, current.owner_id)
    assert before.model_calls == 1 and before.tool_attempts == 1 and len(s.captured) == 1
    report = await s.reopen().resume(current.task_id, current.owner_id)
    after = s.service.ledger.usage(current.task_id, current.owner_id)
    assert after.model_calls == 2 and after.tool_attempts == 1 and len(s.captured) == 2
    assert (
        s.service.store.get_task(current.task_id, current.owner_id).deadline_at
        == current.deadline_at
    )
    assert verify_bundle(s.runner.export_bundle(current.task_id, current.owner_id)) == report


@pytest.mark.asyncio
@pytest.mark.parametrize("fault", ["missing", "corrupt", "other_scope"])
async def test_scope_declaration_damage_stops_resume_before_dispatch(scoped, fault):
    s = scoped
    _Session(s.runner, s.task, s.runner.check(s.task)).persist()
    task = s.service.store.get_task(s.task.task_id, s.task.owner_id)
    path = task_readiness_path(s.runner.settings.data_dir, task.task_id)
    if fault == "missing":
        path.unlink()
    elif fault == "corrupt":
        path.write_bytes(b"{}")
    else:
        value = json.loads(path.read_bytes())
        value["scope"]["attempt_id"] = "2" * 32
        path.write_text(json.dumps(value))
    before = s.service.ledger.usage(task.task_id, task.owner_id)
    with pytest.raises(StorageError, match="agent_readiness_scope_integrity"):
        await s.reopen().resume(task.task_id, task.owner_id)
    assert not s.captured and s.service.ledger.usage(task.task_id, task.owner_id) == before


def test_unscoped_configuration_bytes_and_scoped_normalized_settings(scoped):
    from research_assistant.investigate import SYSTEM

    s = scoped
    limits = RootLimits()
    expected = text_sha256(
        s.old.settings.model_dump_json()
        + canonical_json(limits)
        + s.old.counter.profile_hash
        + s.old.policy_hash
        + text_sha256(SYSTEM)
    )
    assert s.old.configuration_hash(limits) == expected
    path = s.runner.settings.data_dir
    alias = path.parent / "missing" / ".." / path.name
    equivalent = s.runner.settings.model_copy(update={"data_dir": alias})
    assert s.reopen(settings=equivalent).configuration_hash(limits) == s.runner.configuration_hash(
        limits
    )
    assert not (path.parent / "missing").exists()


@pytest.mark.asyncio
async def test_counter_cannot_rebind_an_existing_runner_to_another_scope(scoped):
    from research_assistant.adapters.model import ModelError

    s = scoped
    other = SingleReadinessScope.model_validate(s.scope.model_dump() | {"attempt_id": "2" * 32})
    s.runner.counter = s.reopen(other).counter
    with pytest.raises(ModelError, match="agent_root_incompatible"):
        await s.runner.execute(s.task.task_id, s.task.owner_id)
    assert (
        not s.captured and s.service.ledger.usage(s.task.task_id, s.task.owner_id).model_calls == 0
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("fault", ["limits", "deadline", "code"])
async def test_scoped_recovery_never_accepts_changed_root_or_code(scoped, fault, monkeypatch):
    s = scoped
    _Session(s.runner, s.task, s.runner.check(s.task)).persist()
    task = s.service.store.get_task(s.task.task_id, s.task.owner_id)
    before = s.service.ledger.usage(task.task_id, task.owner_id)
    reopened = s.reopen()
    if fault == "code":
        monkeypatch.setattr("research_assistant.investigate.package_hash", lambda: "f" * 64)
    else:
        update = (
            {"limits": RootLimits(max_model_calls=9)}
            if fault == "limits"
            else {"deadline_at": task.deadline_at - timedelta(seconds=1)}
        )
        with s.service.store.transaction(write=True) as conn:
            s.service.store._save_task(conn, TaskRecord.model_validate(task.model_dump() | update))
    with pytest.raises(StorageError):
        await reopened.resume(task.task_id, task.owner_id)
    assert not s.captured and s.service.ledger.usage(task.task_id, task.owner_id) == before


@pytest.mark.asyncio
async def test_scoped_unknown_usage_remains_charged_and_scope_bound(scoped):
    s = scoped
    s.replies.append([finish()])
    s.mutate[0] = lambda raw: raw.pop("eval_count")
    report = await s.runner.execute(s.task.task_id, s.task.owner_id)
    usage = s.service.ledger.usage(s.task.task_id, s.task.owner_id)
    assert usage.model_calls == 1 and usage.unresolved == 1 and len(s.captured) == 1
    assert s.blocked and report.error_code is not None
    bundle = s.runner.export_bundle(s.task.task_id, s.task.owner_id)
    assert verify_bundle(bundle) == report and bundle.journal_usage == usage
    assert load_task_readiness(s.runner.settings.data_dir, bundle.task).scope == s.scope


@pytest.mark.asyncio
async def test_scoped_inflight_cancel_keeps_declaration_and_original_usage(scoped):
    import httpx
    from test_agent_readiness import response_for

    s = scoped
    entered = asyncio.Event()

    async def serve(request):
        if request.url.path == "/api/chat":
            entered.set()
            await asyncio.Event().wait()
        return httpx.Response(200, json=response_for(request.url.path))

    s.runner.transport = httpx.MockTransport(serve)
    job = asyncio.create_task(s.runner.execute(s.task.task_id, s.task.owner_id))
    try:
        await asyncio.wait_for(entered.wait(), 5)
        s.service.store.transition_task(s.task.task_id, s.task.owner_id, "cancelled")
        job.cancel()
        with pytest.raises((asyncio.CancelledError, StorageError)):
            await asyncio.wait_for(job, 5)
    finally:
        if not job.done():
            job.cancel()
    current = s.service.store.get_task(s.task.task_id, s.task.owner_id)
    usage = s.service.ledger.usage(current.task_id, current.owner_id)
    assert current.status == "cancelled" and current.report_hash is None
    assert usage.model_calls == 1 and usage.unresolved == 1
    assert load_task_readiness(s.runner.settings.data_dir, current).scope == s.scope
    assert current.deadline_at == s.task.deadline_at


@pytest.mark.asyncio
async def test_terminal_recovery_cannot_use_a_rebound_counter_scope(scoped):
    s = scoped
    s.replies.append([finish()])
    result = await s.runner.propose(s.task.task_id, s.task.owner_id)
    assert result.finish is not None and len(s.captured) == 1
    other = SingleReadinessScope.model_validate(s.scope.model_dump() | {"attempt_id": "2" * 32})
    s.runner.counter = s.reopen(other).counter
    with pytest.raises(StorageError, match="agent_readiness_scope_integrity"):
        await s.runner.resume(s.task.task_id, s.task.owner_id)
    assert len(s.captured) == 1
