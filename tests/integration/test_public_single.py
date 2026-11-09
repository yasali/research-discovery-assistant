"""Guarded routing with temporary synthetic assets/HTTP and actual-format metadata.

All substitutions are test-only. No fixture is qualification or real activation evidence.
"""

import json
import shutil
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest
import pytest_asyncio
from test_agent_readiness import response_for
from test_agent_tokens import agent_files as agent_files
from test_scoped_qualifications import counter_phase
from test_scoped_qualifications import scoped as scoped
from test_synthesis_capabilities import candidate as candidate
from test_tokenizer import counter_files as counter_files

from research_assistant.agent_capabilities import run_capability_probes
from research_assistant.agent_check import load_agent_check, run_agent_check
from research_assistant.agent_readiness import load_agent_qualification, qualification_directory
from research_assistant.contracts import ResearchRequest, RootLimits, canonical_json, text_sha256
from research_assistant.corpus import CorpusOrigin, collection_path, corpus_path, source_reader
from research_assistant.execution import ResearchWorkflow, public_modes, require_single_acceptance
from research_assistant.investigate import _Session
from research_assistant.single_activation import (
    activation_path,
    load_single_activation,
    publish_single_activation,
    require_same_activation,
)
from research_assistant.single_readiness import public_single_recipe
from research_assistant.storage import StorageError, Store

ROOT = Path(__file__).resolve().parents[2]
PLAN = ROOT / "configs/agent-capability-probes.json"
pytestmark = pytest.mark.parametrize(
    "candidate", ["findings-on-synthesis-required-gaps-v1"], indirect=True
)


@pytest_asyncio.fixture
async def activated(scoped, tool_service, monkeypatch, tmp_path):
    import research_assistant.agent_capability_experiment as experiments
    import research_assistant.public_single as factory
    import research_assistant.single_activation as activation
    import research_assistant.single_readiness as readiness

    s, c = scoped, scoped.c
    # Merge only owned temporary fixture corpus files, never repository data.
    for name in ("raw", "corpora"):
        shutil.copytree(tmp_path / name, c.settings.data_dir / name, dirs_exist_ok=True)
    shutil.copy2(tmp_path / "state.sqlite3", c.settings.data_dir / "state.sqlite3")
    manifest = tool_service.store.get_manifest(tool_service.context.corpus_id)
    plan = load_agent_check(ROOT / "configs/agent-runtime-check.json").model_copy(
        update={
            "corpus_id": manifest.corpus_id,
            "corpus_hash": text_sha256(canonical_json(manifest)),
        }
    )
    plan_path = tmp_path / "agent-check.json"
    plan_path.write_text(canonical_json(plan))
    real = public_single_recipe()
    fixture = SimpleNamespace(**real.model_dump(), identity_hash=real.identity_hash)
    fixture.root_ceiling = real.root_ceiling
    fixture.binding = s.counter.synthesis_binding
    fixture.model_tag = c.settings.model_tag
    fixture.model_digest = c.settings.expected_model_digest
    fixture.runtime_version = s.counter.runtime_version
    fixture.template_hash = s.counter.template_hash
    fixture.corpus_id = manifest.corpus_id
    fixture.corpus_hash = text_sha256(canonical_json(manifest))
    fixture.agent_plan_hash = text_sha256(canonical_json(plan))
    fixture.copy_policy_hash = text_sha256(
        canonical_json(experiments.load_experiment(c.args["experiment"], c.plan))
    )
    for module in (readiness, activation, factory):
        monkeypatch.setattr(module, "public_single_recipe", lambda: fixture)
    for module in (activation, factory):
        monkeypatch.setattr(module, "default_agent_policy", lambda: c.args["experiment"])
    monkeypatch.setattr(activation, "default_agent_check_plan", lambda: plan_path)
    monkeypatch.setattr(factory, "default_model_profile", lambda: c.base)
    monkeypatch.setattr(factory, "default_required_gaps_profile", lambda: c.profile)
    await counter_phase(s)
    counting = load_agent_qualification(c.settings, s.counter)
    root = qualification_directory(c.settings, s.counter)
    loader = experiments.load_baseline
    monkeypatch.setattr(experiments, "load_baseline", lambda p, **kw: loader(p, fixture=True))
    for final in (False, True):
        result = await run_capability_probes(
            c.settings,
            c.base,
            c.profile,
            PLAN,
            synthesis_only=final,
            **(c.args | {"readiness_scope": s.scope}),
        )
        assert result["checks_passed"] and not result["native_gate_passed"]
        # Controlled actual-format envelope only; never evidence of model behavior.
        result.update(status="passed", evidence_kind="actual_local_model", native_gate_passed=True)
        Path(result["record"]).write_text(json.dumps(result, sort_keys=True, ensure_ascii=False))
        c.module._save(
            c.settings, result, counting.identity, root / "synthesis-final" if final else root
        )
    store = Store(c.settings.data_dir / "state.sqlite3")
    passage = next(
        p
        for p in store.list_passages(
            manifest.corpus_id, source_reader(c.settings.data_dir, manifest)
        )
        if p.source_type == "full_text"
    )
    replies = [
        [{"function": {"name": "read_passage", "arguments": {"passage_id": passage.passage_id}}}],
        [
            {
                "function": {
                    "name": "ModelComparison",
                    "arguments": {
                        "completeness": "partial",
                        "gaps": ["Synthetic fixture only"],
                        "findings": [
                            {
                                "claim": "Synthetic evaluation uses folds.",
                                "evidence_ids": [passage.passage_id],
                                "level": "full_text",
                            }
                        ],
                    },
                }
            }
        ],
    ]
    calls = []

    def serve(request):
        body = response_for(request.url.path)
        if request.url.path == "/api/chat":
            calls.append(json.loads(request.content))
            body["message"] = {
                "role": "assistant",
                "content": "",
                "tool_calls": replies[len(calls) - 1],
            }
        return httpx.Response(200, json=body)

    transport = httpx.MockTransport(serve)
    original_observation = _Session.observation

    def actual_format(self):
        result = original_observation(self)
        return result.model_copy(update={"evidence_kind": "actual_local_model"})

    with monkeypatch.context() as isolated:
        isolated.setattr(_Session, "observation", actual_format)
        result = await run_agent_check(
            c.settings,
            c.base,
            c.profile,
            plan_path,
            PLAN,
            c.args["experiment"],
            synthesis_style="synthesis-2048-v1",
            finish_policy=s.counter.finish_policy,
            readiness_scope=s.scope,
            transport=transport,
        )
    assert result["checks_passed"], json.dumps(result, indent=2)
    assert not result["actual_agent_check_passed"] and len(result["criteria"]) == 9
    result.update(evidence_kind="actual_local_model", actual_agent_check_passed=True)
    record = Path(result["record"])
    record.write_text(json.dumps(result, sort_keys=True, ensure_ascii=False))
    proof = publish_single_activation(c.settings, s.scope, record, text_sha256(record.read_text()))
    assert load_single_activation(c.settings) == proof
    return SimpleNamespace(
        s=s,
        c=c,
        proof=proof,
        result=result,
        record=record,
        calls=calls,
        transport=transport,
        manifest=manifest,
        passage=passage,
    )


@pytest.mark.asyncio
async def test_complete_temporary_publication_is_deterministic_passive_and_candidate_only(
    activated, monkeypatch
):
    a = activated
    settings, proof = a.c.settings, a.proof
    assert (
        publish_single_activation(settings, a.s.scope, a.record, text_sha256(a.record.read_text()))
        == proof
    )
    assert len(proof.references) == 22
    from research_assistant.api import create_app
    from research_assistant.cli import main

    config_path = Path.cwd() / "passive-settings.toml"
    config_path.write_text(
        "\n".join(
            [
                "data_dir = " + json.dumps(str(settings.data_dir)),
                "model_tag = " + json.dumps(settings.model_tag),
                "expected_model_digest = " + json.dumps(settings.expected_model_digest),
            ]
        )
    )
    before = {p: p.read_bytes() for p in Path.cwd().rglob("*") if p.is_file()}

    def denied(*args, **kwargs):
        pytest.fail("passive availability touched model assets, database or provisioning")

    with monkeypatch.context() as m:
        m.setattr("research_assistant.agent_tokens.AgentCounter.__init__", denied)
        m.setattr(Store, "transaction", denied)
        m.setattr(Path, "mkdir", denied)
        assert public_modes(settings) == {
            "default": "fixed",
            "fixed": {"enabled": True},
            "single": {"enabled": True},
        }
        assert load_single_activation(settings) == proof
        require_same_activation(settings, proof)
        assert main(["modes", "--settings", str(config_path), "--json"]) == 0
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=create_app(settings)), base_url="http://localhost"
        ) as client:
            response = await client.get("/api/modes")
            assert response.status_code == 200 and response.json()["single"]["enabled"]
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=create_app(settings)), base_url="http://localhost"
    ) as client:
        diagnostic = await client.get("/api/tasks/" + a.result["task_id"])
        assert diagnostic.status_code == 404
    with pytest.raises(StorageError, match="single_mode_not_ready"):
        require_single_acceptance()
    assert not public_modes()["single"]["enabled"]
    assert all(p.read_bytes() == raw for p, raw in before.items())


@pytest.mark.asyncio
async def test_each_pinned_record_damage_revokes_without_writes_or_dispatch(activated, monkeypatch):
    from research_assistant.single_activation import _path

    a = activated
    for ref in a.proof.references:
        path = _path(a.c.settings, a.proof, ref)
        original = path.read_bytes()
        path.write_bytes(original + b" ")
        try:
            assert not public_modes(a.c.settings)["single"]["enabled"], ref.name
            with pytest.raises(StorageError):
                publish_single_activation(
                    a.c.settings, a.s.scope, a.record, text_sha256(a.record.read_text())
                )
        finally:
            path.write_bytes(original)
    assert load_single_activation(a.c.settings) == a.proof
    import research_assistant.single_artifacts as artifacts

    original_export = artifacts.export_bundle
    active = next(r for r in a.proof.references if r.name == "counter_active")
    active_path = _path(a.c.settings, a.proof, active)
    old_active = active_path.read_bytes()
    old_pointer = activation_path(a.c.settings).read_bytes()

    def changed_during_verification(*args, **kwargs):
        bundle = original_export(*args, **kwargs)
        active_path.write_bytes(old_active + b" ")
        return bundle

    with monkeypatch.context() as m:
        m.setattr(artifacts, "export_bundle", changed_during_verification)
        try:
            with pytest.raises(StorageError):
                publish_single_activation(
                    a.c.settings, a.s.scope, a.record, text_sha256(a.record.read_text())
                )
            assert activation_path(a.c.settings).read_bytes() == old_pointer
        finally:
            active_path.write_bytes(old_active)
    assert len(a.calls) == 2


@pytest.mark.asyncio
async def test_public_owner_pilot_limits_and_scope_creation_then_revocation(activated, monkeypatch):
    from research_assistant.runtime_readiness import load_task_readiness

    a = activated
    workflow = ResearchWorkflow(a.c.settings)
    request = ResearchRequest(
        question="Synthetic public fixture", corpus_id=a.manifest.corpus_id, mode="single"
    )
    before = {p for p in (a.c.settings.data_dir / "runs").glob("*")}
    for req, owner, limits in [
        (request, "local-agent-check", RootLimits()),
        (request, "foreign", RootLimits()),
        (request.model_copy(update={"corpus_id": "corpus:other"}), "local-user", RootLimits()),
        (request, "local-user", RootLimits(max_model_calls=11)),
    ]:
        with pytest.raises(StorageError):
            workflow.create_task(req, owner, limits=limits)
    assert {p for p in (a.c.settings.data_dir / "runs").glob("*")} == before
    from research_assistant.adapters.model import ModelError
    from research_assistant.adapters.sources import SourceError

    source = next(s for s in a.manifest.sources if s.status == "stored")
    origin = CorpusOrigin.model_validate_json(
        (corpus_path(a.c.settings.data_dir, a.manifest.corpus_id) / "origin.json").read_bytes()
    )
    source_path = (
        collection_path(a.c.settings.data_dir, origin.collection_id)
        / "objects"
        / (source.content_hash + ".bin")
    )
    source_bytes = source_path.read_bytes()
    source_path.write_bytes(b"Changed synthetic source")
    try:
        assert public_modes(a.c.settings)["single"]["enabled"]
        with pytest.raises(SourceError):
            workflow.create_task(request, "local-user")
        with pytest.raises(StorageError):
            publish_single_activation(
                a.c.settings, a.s.scope, a.record, text_sha256(a.record.read_text())
            )
    finally:
        source_path.write_bytes(source_bytes)
    asset = a.c.settings.data_dir / "models/fixture/tokenizer.json"
    asset_bytes = asset.read_bytes()
    asset.write_bytes(b"Changed synthetic asset")
    try:
        assert public_modes(a.c.settings)["single"]["enabled"]
        with pytest.raises(ModelError):
            workflow.create_task(request, "local-user")
    finally:
        asset.write_bytes(asset_bytes)
    assert {p for p in (a.c.settings.data_dir / "runs").glob("*")} == before
    observed = []

    def on_admit(candidate):
        assert load_task_readiness(a.c.settings.data_dir, candidate).scope == a.s.scope
        with pytest.raises(StorageError):
            workflow.store.get_task(candidate.task_id, candidate.owner_id)
        observed.append(candidate.task_id)

    task = workflow.create_task(
        request, "local-user", limits=RootLimits(max_model_calls=9), on_admit=on_admit
    )
    assert observed == [task.task_id]
    assert task.workflow_version == "single-scoped-v1"
    assert load_task_readiness(a.c.settings.data_dir, task).scope == a.s.scope
    with pytest.raises(StorageError):
        workflow.store.get_task(task.task_id, "local-agent-check")
    proof_path = activation_path(a.c.settings)
    proof_path.unlink()
    usage = workflow.ledger.usage(task.task_id, task.owner_id)
    for operation in (workflow.execute, workflow.resume):
        with pytest.raises(StorageError, match="single_mode_not_ready"):
            await operation(task.task_id, task.owner_id)
    assert workflow.ledger.usage(task.task_id, task.owner_id) == usage
    assert len(a.calls) == 2


@pytest.mark.asyncio
async def test_revocation_between_model_and_tool_dispatch_keeps_original_charge(
    activated, monkeypatch
):
    a = activated
    workflow = ResearchWorkflow(a.c.settings)
    request = ResearchRequest(
        question="Synthetic fixture", corpus_id=a.manifest.corpus_id, mode="single"
    )
    task = workflow.create_task(request, "local-user")
    original_factory = workflow._single
    dispatched = []

    def serve(request):
        body = response_for(request.url.path)
        if request.url.path == "/api/chat":
            dispatched.append(request.content)
            body["message"] = {
                "role": "assistant",
                "content": "",
                "tool_calls": [
                    {
                        "function": {
                            "name": "read_passage",
                            "arguments": {"passage_id": a.passage.passage_id},
                        }
                    }
                ],
            }
            activation_path(a.c.settings).unlink()
        return httpx.Response(200, json=body)

    def fixture_factory(*args, **kwargs):
        runner = original_factory(*args, **kwargs)
        runner.transport = httpx.MockTransport(serve)
        return runner

    monkeypatch.setattr(workflow, "_single", fixture_factory)
    report = await workflow.execute(task.task_id, task.owner_id)
    assert report.error_code == "single_mode_not_ready"
    usage = workflow.ledger.usage(task.task_id, task.owner_id)
    assert len(dispatched) == usage.model_calls == 1
    assert usage.tool_attempts == 0 and usage.unresolved == 0
    with pytest.raises(StorageError, match="single_mode_not_ready"):
        await workflow.resume(task.task_id, task.owner_id)
    assert workflow.ledger.usage(task.task_id, task.owner_id) == usage


@pytest.mark.asyncio
async def test_new_active_scope_cannot_replace_original_task_scope(activated, monkeypatch):
    a = activated
    workflow = ResearchWorkflow(a.c.settings)
    task = workflow.create_task(
        ResearchRequest(question="Fixture", corpus_id=a.manifest.corpus_id, mode="single"),
        "local-user",
    )
    new_scope = a.s.scope.model_copy(update={"attempt_id": "2" * 32})
    # Isolate the original-root fence after an independently validated new activation.
    monkeypatch.setattr(
        "research_assistant.execution.require_public_single_acceptance",
        lambda _: a.proof.model_copy(update={"scope": new_scope}),
    )
    for operation in (workflow.execute, workflow.resume):
        with pytest.raises(StorageError, match="single_mode_not_ready"):
            await operation(task.task_id, task.owner_id)
    assert workflow.ledger.usage(task.task_id, task.owner_id).model_calls == 0
    assert len(a.calls) == 2


@pytest.mark.asyncio
async def test_rehashed_agent_flags_cannot_replace_exact_actual_linkage(activated):
    a = activated
    original = a.record.read_bytes()
    pointer = activation_path(a.c.settings)
    original_pointer = pointer.read_bytes()
    immutable_dir = pointer.parent / "public-single"
    faults = [
        {"evidence_kind": "fixture"},
        {"actual_agent_check_passed": False},
        {"criteria": {"approved": True}},
        {"criteria": a.result["criteria"] | {"blanket_approval": True}},
        {"criteria": {key: 1 for key in a.result["criteria"]}},
        {"owner_id": "local-user"},
        {"counter_receipt_hash": "0" * 64},
        {"synthesis_result_hash": "0" * 64},
        {"plan_hash": "0" * 64},
        {"policy_hash": "0" * 64},
        {"synthesis_output_limit": 4096},
        {"usage": a.result["usage"] | {"unresolved": 1}},
    ]
    for fault in faults:
        raw = json.dumps(a.result | fault, sort_keys=True, ensure_ascii=False).encode()
        a.record.write_bytes(raw)
        refs = tuple(
            r.model_copy(update={"sha256": text_sha256(raw.decode())})
            if r.name == "agent_result"
            else r
            for r in a.proof.references
        )
        changed = a.proof.model_copy(update={"references": refs})
        body = canonical_json(changed).encode()
        immutable = immutable_dir / (changed.identity_hash + ".json")
        immutable.write_bytes(body)
        pointer.write_bytes(body)
        try:
            assert not public_modes(a.c.settings)["single"]["enabled"], fault
            with pytest.raises(StorageError):
                publish_single_activation(
                    a.c.settings, a.s.scope, a.record, text_sha256(raw.decode())
                )
            assert pointer.read_bytes() == body
        finally:
            a.record.write_bytes(original)
            pointer.write_bytes(original_pointer)
            immutable.unlink()
    assert load_single_activation(a.c.settings) == a.proof


@pytest.mark.asyncio
async def test_symlinked_pointer_stale_scope_and_missing_immutable_are_disabled(
    activated, monkeypatch
):
    a = activated
    path = activation_path(a.c.settings)
    raw = path.read_bytes()
    immutable = path.parent / "public-single" / (a.proof.identity_hash + ".json")
    path.unlink()
    path.symlink_to(immutable)
    assert not public_modes(a.c.settings)["single"]["enabled"]
    with pytest.raises(StorageError):
        require_same_activation(a.c.settings, a.proof)
    path.unlink()
    path.write_bytes(raw)
    immutable.unlink()
    assert not public_modes(a.c.settings)["single"]["enabled"]
    immutable.write_bytes(raw)
    with monkeypatch.context() as m:
        m.setattr("research_assistant.single_readiness.package_hash", lambda: "f" * 64)
        assert not public_modes(a.c.settings)["single"]["enabled"]
        with pytest.raises(StorageError):
            require_same_activation(a.c.settings, a.proof)
    assert load_single_activation(a.c.settings) == a.proof
    directory = immutable.parent
    backup = directory.with_name("public-single-original")
    directory.rename(backup)
    directory.symlink_to(backup, target_is_directory=True)
    try:
        with pytest.raises(StorageError):
            publish_single_activation(
                a.c.settings, a.s.scope, a.record, text_sha256(a.record.read_text())
            )
        assert path.read_bytes() == raw
    finally:
        directory.unlink()
        backup.rename(directory)


@pytest.mark.asyncio
async def test_public_restart_uses_original_ledger_and_history_survives_revocation(
    activated, monkeypatch
):
    from research_assistant.agent_state import AgentState
    from research_assistant.tracing import verify_bundle

    class Crash(BaseException):
        pass

    a = activated
    workflow = ResearchWorkflow(a.c.settings)
    from research_assistant.personal_contracts import ReportDeletionInput
    from research_assistant.retention import ReportRetentionService, root_hash

    retention = ReportRetentionService(a.c.settings.data_dir, workflow.store)
    task = workflow.create_task(
        ResearchRequest(question="Fixture restart", corpus_id=a.manifest.corpus_id, mode="single"),
        "local-user",
        on_admit=retention.issue,
    )
    original_factory = workflow._single
    requests = []

    def serve(request):
        body = response_for(request.url.path)
        if request.url.path == "/api/chat":
            requests.append(json.loads(request.content))
            decision = (
                {"name": "read_passage", "arguments": {"passage_id": a.passage.passage_id}}
                if len(requests) == 1
                else {
                    "name": "ModelComparison",
                    "arguments": {"completeness": "insufficient", "gaps": ["Fixture only"]},
                }
            )
            body["message"] = {
                "role": "assistant",
                "content": "",
                "tool_calls": [{"function": decision}],
            }
        return httpx.Response(200, json=body)

    def fixture_factory(*args, **kwargs):
        runner = original_factory(*args, **kwargs)
        runner.transport = httpx.MockTransport(serve)
        return runner

    monkeypatch.setattr(workflow, "_single", fixture_factory)
    save = AgentState.save

    def stop(self, task, result, *, terminal=False):
        save(self, task, result, terminal=terminal)
        if result.tools and not terminal:
            raise Crash()

    monkeypatch.setattr(AgentState, "save", stop)
    with pytest.raises(Crash):
        await workflow.execute(task.task_id, task.owner_id)
    monkeypatch.setattr(AgentState, "save", save)
    before = workflow.ledger.usage(task.task_id, task.owner_id)
    assert before.model_calls == 1 and before.tool_attempts == 1
    pointer = activation_path(a.c.settings)
    raw = pointer.read_bytes()
    pointer.unlink()
    with pytest.raises(StorageError, match="single_mode_not_ready"):
        await workflow.resume(task.task_id, task.owner_id)
    assert workflow.ledger.usage(task.task_id, task.owner_id) == before
    pointer.write_bytes(raw)
    workflow.validate_resume(task.task_id, task.owner_id)
    report = await workflow.resume(task.task_id, task.owner_id)
    after = workflow.ledger.usage(task.task_id, task.owner_id)
    assert after.model_calls == 2 and after.tool_attempts == 1 and len(requests) == 2
    assert workflow.store.get_task(task.task_id, task.owner_id).deadline_at == task.deadline_at
    assert verify_bundle(workflow.export_bundle(task.task_id, task.owner_id)) == report
    pointer.unlink()
    assert workflow.read_report(task.task_id, task.owner_id) == report
    with pytest.raises(StorageError):
        workflow.read_report(task.task_id, "local-agent-check")

    original = workflow.store.get_task(task.task_id, task.owner_id)
    retention.delete(
        task.task_id, task.owner_id, ReportDeletionInput(expected_root_hash=root_hash(original))
    )
    status = workflow.inspect(task.task_id, task.owner_id)
    assert status["report"] is None and not status["checkpoint_available"]
    for read in (
        workflow.read_report,
        workflow.read_provenance,
        workflow.read_trace_document,
        workflow.export_bundle,
    ):
        with pytest.raises(StorageError, match="report_artifacts_deleted"):
            read(task.task_id, task.owner_id)
    assert workflow.store.get_task(task.task_id, task.owner_id) == original
    assert workflow.ledger.usage(task.task_id, task.owner_id) == after
    assert len(requests) == 2
