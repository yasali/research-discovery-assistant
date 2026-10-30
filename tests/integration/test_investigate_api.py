"""Public controls over fixture HTTP; gates are stubbed only where explicitly stated."""

import asyncio
import json

import httpx
import pytest
from integration.test_investigate import finish
from integration.test_investigate import setup as setup
from test_agent_readiness import response_for
from test_agent_tokens import agent_files as agent_files
from test_tokenizer import counter_files as counter_files

from research_assistant.api import LOCAL_OWNER, create_app
from research_assistant.cli import main, parser
from research_assistant.config import Settings
from research_assistant.contracts import ResearchRequest


def public_fixture(setup, monkeypatch):
    from research_assistant import execution

    single, service, *_ = setup
    # Offline execution exercises routing, not real-model acceptance or qualification.
    monkeypatch.setattr(execution, "require_single_acceptance", lambda: None)
    captured = []

    def serve(request):
        raw = response_for(request.url.path)
        if request.url.path == "/api/chat":
            captured.append(json.loads(request.content))
            raw.update(prompt_eval_count=100, eval_count=20)
            raw["message"] = {"role": "assistant", "content": "", "tool_calls": [finish()]}
        return httpx.Response(200, json=raw)

    single.transport = httpx.MockTransport(serve)
    workflow = execution.ResearchWorkflow(single.settings, investigation=single)
    return workflow, service, captured


def test_cli_selection_defaults_to_fixed_and_accepts_explicit_single():
    base = ["run", "--query", "evaluation", "--corpus", "corpus:fixture"]
    assert parser().parse_args(base).mode == "fixed"
    assert parser().parse_args(base + ["--mode", "single"]).mode == "single"


def test_cli_single_rejection_creates_no_storage(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    assert main(["run", "--query", "evaluation", "--corpus", "missing", "--mode", "single"]) == 1
    assert json.loads(capsys.readouterr().err)["error"] == "single_mode_not_ready"
    assert not (tmp_path / "data").exists()


@pytest.mark.asyncio
async def test_modes_and_blocked_single_admission_are_passive(tmp_path, monkeypatch):
    import socket
    import subprocess

    def denied(*a, **k):
        pytest.fail("Passive controls attempted network/process")

    monkeypatch.setattr(socket.socket, "connect", denied)
    monkeypatch.setattr(subprocess, "Popen", denied)
    data = tmp_path / "absent"
    app = create_app(Settings(data_dir=data))
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://localhost"
    ) as c:
        modes = (await c.get("/api/modes")).json()
        assert modes["default"] == "fixed" and not modes["single"]["enabled"]
        response = await c.post(
            "/api/tasks", json={"question": "evaluation", "corpus_id": "missing", "mode": "single"}
        )
        assert response.status_code == 409 and response.json()["error"] == "single_mode_not_ready"
        assert not app.state.jobs
    assert not data.exists()


@pytest.mark.asyncio
async def test_public_single_execution_and_all_saved_reads_route_without_current_assets(
    setup, monkeypatch
):
    from research_assistant import execution

    workflow, service, captured = public_fixture(setup, monkeypatch)
    app = create_app(workflow.settings, workflow=workflow)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://localhost"
    ) as c:
        response = await c.post(
            "/api/tasks",
            json={
                "question": "evaluation",
                "corpus_id": service.context.corpus_id,
                "mode": "single",
            },
        )
        assert response.status_code == 202
        task_id = response.json()["task_id"]
        job = app.state.jobs[task_id]
        await job
        assert len(captured) == 1
        task = workflow.store.get_task(task_id, LOCAL_OWNER)
        assert task.request.mode == "single" and task.workflow_version == "single-v1"
        assert task.execution_context and task.execution_context.request_hash

        def no_runtime(*a, **k):
            pytest.fail("Saved read loaded current model/runtime")

        monkeypatch.setattr(workflow, "_single", no_runtime)
        monkeypatch.setattr(execution, "require_single_acceptance", no_runtime)
        status = (await c.get(f"/api/tasks/{task_id}")).json()
        assert status["request"]["mode"] == "single" and status["report"]["status"] == "partial"
        trace = await c.get(f"/api/tasks/{task_id}/trace")
        assert trace.status_code == 200 and trace.json()["evidence_kind"] == "fixture"
        assert len(trace.json()["calls"]) == 1
        bundle = await c.get(f"/api/tasks/{task_id}/export?format=bundle")
        assert bundle.status_code == 200 and bundle.json()["journal_usage"]["model_calls"] == 1
        markdown = await c.get(f"/api/tasks/{task_id}/export")
        assert markdown.status_code == 200 and "Fixture only" in markdown.text
        assert (await c.get(f"/api/tasks/{task_id}/reviews")).status_code == 200
        before = workflow.ledger.usage(task_id, LOCAL_OWNER)
        assert workflow.read_report(task_id, LOCAL_OWNER).semantic_review == "unreviewed"
        assert workflow.ledger.usage(task_id, LOCAL_OWNER) == before


@pytest.mark.asyncio
async def test_public_single_gate_and_qualification_fail_before_root_creation(setup, monkeypatch):
    from research_assistant.adapters.model import ModelError

    workflow, service, captured = public_fixture(setup, monkeypatch)

    def rejected():
        raise ModelError("agent_counter_not_qualified")

    monkeypatch.setattr(workflow._single(), "qualify", rejected)
    app = create_app(workflow.settings, workflow=workflow)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://localhost"
    ) as c:
        response = await c.post(
            "/api/tasks",
            json={
                "question": "evaluation",
                "corpus_id": service.context.corpus_id,
                "mode": "single",
            },
        )
        assert (
            response.status_code == 409
            and response.json()["error"] == "agent_counter_not_qualified"
        )
        assert not app.state.jobs and not captured


@pytest.mark.asyncio
async def test_single_cancel_commits_root_before_signalling_job(setup, monkeypatch):
    workflow, service, captured = public_fixture(setup, monkeypatch)
    entered = asyncio.Event()
    observed = []

    async def waiting(task_id, owner):
        entered.set()
        try:
            await asyncio.Event().wait()
        except asyncio.CancelledError:
            observed.append(workflow.store.get_task(task_id, owner).status)
            raise

    monkeypatch.setattr(workflow, "execute", waiting)
    app = create_app(workflow.settings, workflow=workflow)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://localhost"
    ) as c:
        r = await c.post(
            "/api/tasks",
            json={
                "question": "evaluation",
                "corpus_id": service.context.corpus_id,
                "mode": "single",
            },
        )
        task_id = r.json()["task_id"]
        job = app.state.jobs[task_id]
        await asyncio.wait_for(entered.wait(), 3)
        assert (await c.post(f"/api/tasks/{task_id}/cancel", json={})).json()[
            "status"
        ] == "cancelled"
        with pytest.raises(asyncio.CancelledError):
            await job
        assert observed == ["cancelled"] and not captured


@pytest.mark.asyncio
async def test_interrupted_single_read_is_diagnostic_and_resume_gate_never_schedules(
    setup, monkeypatch
):
    from research_assistant import execution
    from research_assistant.storage import StorageError

    workflow, service, _ = public_fixture(setup, monkeypatch)
    task = workflow.create_task(
        ResearchRequest(question="evaluation", corpus_id=service.context.corpus_id, mode="single"),
        LOCAL_OWNER,
    )
    workflow.store.claim_task(task.task_id, LOCAL_OWNER)

    def blocked():
        raise StorageError("single_mode_not_ready")

    monkeypatch.setattr(execution, "require_single_acceptance", blocked)
    app = create_app(workflow.settings, workflow=workflow)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://localhost"
    ) as c:
        trace = (await c.get(f"/api/tasks/{task.task_id}/trace")).json()
        assert (
            trace["schema_version"] == "task-diagnostic-v1" and trace["usage"]["model_calls"] == 0
        )
        assert (await c.post(f"/api/tasks/{task.task_id}/resume", json={})).status_code == 409
        assert not app.state.jobs
        assert workflow.store.get_task(task.task_id, LOCAL_OWNER).status == "running"


@pytest.mark.asyncio
async def test_foreign_single_task_cannot_be_read_exported_cancelled_or_resumed(setup, monkeypatch):
    workflow, service, _ = public_fixture(setup, monkeypatch)
    task = workflow.create_task(
        ResearchRequest(question="evaluation", corpus_id=service.context.corpus_id, mode="single"),
        "foreign",
    )
    app = create_app(workflow.settings, workflow=workflow)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://localhost"
    ) as c:
        for suffix in ["", "/trace", "/export", "/reviews"]:
            assert (await c.get(f"/api/tasks/{task.task_id}{suffix}")).status_code == 404
        for suffix in ["/cancel", "/resume"]:
            assert (await c.post(f"/api/tasks/{task.task_id}{suffix}", json={})).status_code == 404
    assert workflow.store.get_task(task.task_id, "foreign") == task


def test_cli_run_and_passive_commands_dispatch_single_without_current_assets(
    setup, monkeypatch, capsys
):
    from research_assistant import cli, execution

    workflow, service, captured = public_fixture(setup, monkeypatch)
    monkeypatch.setattr(execution, "ResearchWorkflow", lambda settings: workflow)
    monkeypatch.setattr(cli, "load_settings", lambda path: workflow.settings)
    assert (
        main(
            [
                "run",
                "--query",
                "evaluation",
                "--corpus",
                service.context.corpus_id,
                "--mode",
                "single",
            ]
        )
        == 0
    )
    report = json.loads(capsys.readouterr().out)
    task_id = report["task_id"]
    monkeypatch.setattr(workflow, "_single", lambda: pytest.fail("Passive CLI loaded runtime"))
    for command in ["status", "trace", "claims", "reviews"]:
        assert main([command, "--run", task_id]) == 0
        assert isinstance(json.loads(capsys.readouterr().out), dict)
    assert main(["export", "--run", task_id, "--format", "bundle"]) == 0
    assert json.loads(capsys.readouterr().out)["task"]["request"]["mode"] == "single"
    assert main(["export", "--run", task_id]) == 0
    assert "Fixture only" in capsys.readouterr().out and len(captured) == 1


@pytest.mark.asyncio
async def test_single_resume_validates_before_schedule_and_reuses_terminal_output(
    setup, monkeypatch
):
    from research_assistant.storage import StorageError

    workflow, service, captured = public_fixture(setup, monkeypatch)
    runner = workflow._single()
    original = runner._publish

    def interrupted(*a, **k):
        raise StorageError("injected_interrupt_before_publication")

    monkeypatch.setattr(runner, "_publish", interrupted)
    app = create_app(workflow.settings, workflow=workflow)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://localhost"
    ) as c:
        r = await c.post(
            "/api/tasks",
            json={
                "question": "evaluation",
                "corpus_id": service.context.corpus_id,
                "mode": "single",
            },
        )
        task_id = r.json()["task_id"]
        await app.state.jobs[task_id]
        await asyncio.sleep(0)
        before = workflow.store.get_task(task_id, LOCAL_OWNER)
        usage = workflow.ledger.usage(task_id, LOCAL_OWNER)
        assert before.checkpoint_hash and not before.report_hash
        monkeypatch.setattr(runner, "_publish", original)
        response = await c.post(f"/api/tasks/{task_id}/resume", json={})
        assert response.status_code == 202
        await app.state.jobs[task_id]
        after = workflow.store.get_task(task_id, LOCAL_OWNER)
        assert after.report_hash and after.deadline_at == before.deadline_at
        assert after.request == before.request and after.limits == before.limits
        assert workflow.ledger.usage(task_id, LOCAL_OWNER) == usage and len(captured) == 1


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "extra",
    [{"mode": "coordinate"}, {"owner_id": "foreign"}, {"limits": {}}, {"provider": "other"}],
)
async def test_single_controls_do_not_accept_host_authority_fields(tmp_path, extra):
    app = create_app(Settings(data_dir=tmp_path / "absent"))
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://localhost"
    ) as c:
        response = await c.post(
            "/api/tasks",
            json={"question": "evaluation", "corpus_id": "missing", "mode": "single"} | extra,
        )
        assert response.status_code == 422 and not app.state.jobs
    assert not (tmp_path / "absent").exists()


@pytest.mark.asyncio
async def test_code_change_rejects_resume_before_background_scheduling(setup, monkeypatch):
    import research_assistant.workflow as fixed
    from research_assistant.investigate import _Session

    workflow, service, captured = public_fixture(setup, monkeypatch)
    task = workflow.create_task(
        ResearchRequest(question="evaluation", corpus_id=service.context.corpus_id, mode="single"),
        LOCAL_OWNER,
    )
    task = workflow.store.claim_task(task.task_id, LOCAL_OWNER)
    runner = workflow._single()
    _Session(runner, task, runner.check(task)).persist()
    monkeypatch.setattr(fixed, "package_hash", lambda: "0" * 64)
    app = create_app(workflow.settings, workflow=workflow)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://localhost"
    ) as c:
        response = await c.post(f"/api/tasks/{task.task_id}/resume", json={})
        assert response.status_code != 202
        assert response.json()["error"] == "code_changed_restart_required"
        assert not app.state.jobs and not captured


def test_unknown_fixed_version_retains_passive_diagnostics(tmp_path, sample_corpus, sample_task):
    from research_assistant.contracts import TaskRecord
    from research_assistant.execution import ResearchWorkflow
    from research_assistant.storage import Store, migrate

    path = tmp_path / "state.sqlite3"
    migrate(path)
    store = Store(path)
    manifest, passages, raw = sample_corpus
    store.publish_corpus(manifest, passages, lambda item: raw[item.source_id])
    task = TaskRecord.model_validate(sample_task.model_dump() | {"workflow_version": "future-v2"})
    store.create_task(task)
    workflow = ResearchWorkflow(Settings(data_dir=tmp_path))
    assert workflow.inspect(task.task_id, task.owner_id)["status"] == "queued"
    _, body = workflow.read_trace_document(task.task_id, task.owner_id)
    assert json.loads(body)["schema_version"] == "task-diagnostic-v1"
