"""Recovery keeps the original root; controlled crashes are not scientific evaluation."""

import asyncio
import hashlib
import json
import subprocess
import sys
from datetime import date, timedelta
from pathlib import Path

import httpx
import pytest
import pytest_asyncio

from research_assistant.acquisition import TopicConfig, collect_metadata
from research_assistant.adapters.sources import SafeFetcher
from research_assistant.budgets import BudgetError
from research_assistant.config import Settings
from research_assistant.contracts import ResearchRequest, RootLimits
from research_assistant.corpus import freeze_collection
from research_assistant.retrieval import build_index
from research_assistant.storage import StorageError
from research_assistant.workflow import FixedWorkflow, RunCheckpoint, _exclusive_task


class Crash(BaseException):
    pass


@pytest_asyncio.fixture
async def interrupted(tmp_path, monkeypatch):
    async def resolver(host):
        return ("93.184.216.34",)

    raw = {
        "meta": {"next_cursor": None},
        "results": [{"id": "https://openalex.org/W1", "title": "Synthetic evaluation methods"}],
    }
    collection = await collect_metadata(
        TopicConfig(topic="Recovery fixture", search="evaluation", cutoff_date=date(2026, 10, 26)),
        tmp_path / "raw",
        limit=1,
        fetcher=SafeFetcher(
            transport=httpx.MockTransport(lambda req: httpx.Response(200, json=raw)),
            resolver=resolver,
        ),
    )
    corpus = freeze_collection(tmp_path, collection.collection_id)
    build_index(tmp_path, corpus.corpus_id)
    service = FixedWorkflow(Settings(data_dir=tmp_path))
    task = service.create_task(
        ResearchRequest(question="evaluation", corpus_id=corpus.corpus_id),
        "local-user",
        limits=RootLimits(max_model_calls=0),
    )
    original = service._save_checkpoint

    def crash_after_search(checkpoint: RunCheckpoint, owner_id: str):
        original(checkpoint, owner_id)
        if checkpoint.next_stage == "retrieve":
            raise Crash()

    monkeypatch.setattr(service, "_save_checkpoint", crash_after_search)
    with pytest.raises(Crash):
        await service.execute(task.task_id, "local-user")
    return tmp_path, task


@pytest.mark.asyncio
async def test_resume_continues_after_saved_search_without_repeating_it(interrupted):
    data, original = interrupted
    recovered = FixedWorkflow(Settings(data_dir=data))
    before = recovered.ledger.usage(original.task_id, "local-user")
    assert before.tool_attempts == 1
    report = await recovered.resume(original.task_id, "local-user")
    assert report.status == "partial" and report.error_code == "budget_exhausted"
    assert report.citations
    assert recovered.ledger.usage(original.task_id, "local-user").tool_attempts == 2
    task = recovered.store.get_task(original.task_id, "local-user")
    assert task.created_at == original.created_at and task.deadline_at == original.deadline_at
    with pytest.raises(StorageError, match="task_inactive"):
        await recovered.resume(original.task_id, "local-user")


@pytest.mark.asyncio
@pytest.mark.parametrize("reason", ["expired", "configuration", "source", "busy", "foreign"])
async def test_recovery_denies_invalid_context_without_fresh_dispatch(interrupted, reason):
    data, original = interrupted
    settings = (
        Settings(data_dir=data, model_tag="different")
        if reason == "configuration"
        else (Settings(data_dir=data))
    )
    recovered = FixedWorkflow(settings)
    if reason == "expired":
        recovered.ledger.clock = lambda: original.deadline_at + timedelta(seconds=1)
        with pytest.raises(BudgetError, match="deadline_exhausted"):
            await recovered.resume(original.task_id, "local-user")
    elif reason == "configuration":
        with pytest.raises(StorageError, match="checkpoint_incompatible"):
            await recovered.resume(original.task_id, "local-user")
    elif reason == "source":
        next((data / "raw").glob("collection-*/objects/*.bin")).write_bytes(b"changed")
        report = await recovered.resume(original.task_id, "local-user")
        assert report.status == "failed" and not report.citations
    elif reason == "busy":
        with _exclusive_task(recovered.directory(original.task_id) / "execution.lock"):
            with pytest.raises(StorageError, match="task_busy"):
                await recovered.resume(original.task_id, "local-user")
    else:
        with pytest.raises(StorageError, match="task_unavailable"):
            await recovered.resume(original.task_id, "other-owner")
    assert recovered.ledger.usage(original.task_id, "local-user").model_calls == 0
    if reason != "source":
        assert recovered.ledger.usage(original.task_id, "local-user").tool_attempts == 1


@pytest.mark.asyncio
async def test_status_inspection_does_not_resume_an_interrupted_task(interrupted):
    from research_assistant.cli import main

    data, task = interrupted
    config = Path(data) / "settings.toml"
    config.write_text(f'data_dir = "{data}"\n')
    assert main(["status", "--run", task.task_id, "--settings", str(config)]) == 0
    reopened = FixedWorkflow(Settings(data_dir=data))
    assert reopened.ledger.usage(task.task_id, "local-user").tool_attempts == 1


@pytest.mark.asyncio
@pytest.mark.parametrize("point", ["dispatch", "after_response", "after_checkpoint"])
async def test_real_process_exit_keeps_model_spend_and_never_redispatches(interrupted, point):
    data, previous = interrupted
    settings = Settings(data_dir=data, model_tag="fixture-model", expected_model_digest="0" * 64)
    parent = FixedWorkflow(settings)
    task = parent.create_task(previous.request, "local-user")
    script = """
import asyncio, hashlib, json, os, sys
from pathlib import Path
import httpx
from research_assistant.adapters.model import ModelAdapter
from research_assistant.config import Settings
from research_assistant.evidence import ByteCounter
from research_assistant.workflow import FixedWorkflow
class Counter(ByteCounter):
    name = "fixture-counter"
    model_tag = "fixture-model"
    expected_digest = "0" * 64
    profile_hash = "1" * 64
    runtime_version = "0.40.11"
    template_hash = hashlib.sha256(b"fixture-template").hexdigest()
    def validate_assets(self):
        pass
def respond(req):
    if req.url.path == "/api/version":
        body = {"version": "0.40.11"}
    elif req.url.path == "/api/tags":
        body = {"models": [{"name": "fixture-model", "digest": "0" * 64}]}
    elif req.url.path == "/api/show":
        body = {"template": "fixture-template", "template_source": "gguf_chat_template",
                "capabilities": ["completion"],
                "model_info": {"tokenizer.ggml.model":"gpt2", "qwen3.context_length":262144}}
    else:
        if sys.argv[3] == "dispatch":
            os._exit(23)
        packed = json.loads(json.loads(req.content)["messages"][1]["content"])
        content = {"completeness":"partial", "gaps":["No full-text methods supplied."],
                   "findings":[{"claim":"Synthetic evaluation methods is the supplied title.",
                    "evidence_ids":[packed["passages"][0]["passage_id"]], "level":"metadata"}]}
        body = {"model":"fixture-model", "done":True, "done_reason":"stop",
                "message":{"role":"assistant", "content":json.dumps(content)},
                "prompt_eval_count":100, "eval_count":40}
    return httpx.Response(200, json=body)
settings = Settings(data_dir=Path(sys.argv[1]), model_tag="fixture-model",
                    expected_model_digest="0" * 64)
counter = Counter()
model = ModelAdapter(settings, counter=counter, transport=httpx.MockTransport(respond),
                     qualification_mode=True)
service = FixedWorkflow(settings, counter=counter, model=model)
original = service._save_checkpoint
def save(checkpoint, owner):
    if checkpoint.next_stage == "check" and sys.argv[3] == "after_response":
        os._exit(24)
    original(checkpoint, owner)
    if checkpoint.next_stage == "check" and sys.argv[3] == "after_checkpoint":
        os._exit(25)
service._save_checkpoint = save
asyncio.run(service.execute(sys.argv[2], "local-user"))
"""
    result = subprocess.run(
        [sys.executable, "-c", script, str(data), task.task_id, point],
        cwd=data,
        timeout=15,
        capture_output=True,
        check=False,
    )
    assert (
        result.returncode == {"dispatch": 23, "after_response": 24, "after_checkpoint": 25}[point]
    ), result.stderr.decode()
    recovered = FixedWorkflow(settings)
    assert not recovered.execution_active(task.task_id, "local-user")
    before = recovered.ledger.usage(task.task_id, "local-user")
    assert before.model_calls == 1 and before.tool_attempts == 2
    assert before.unresolved == (1 if point == "dispatch" else 0)
    report = await recovered.resume(task.task_id, "local-user")
    assert report.status == "partial"
    if point == "after_checkpoint":
        assert report.findings and report.error_code is None
    else:
        assert not report.findings and report.error_code == "interrupted_operation"
    assert recovered.ledger.usage(task.task_id, "local-user") == before
    assert recovered.store.get_task(task.task_id, "local-user").deadline_at == task.deadline_at


@pytest.mark.asyncio
@pytest.mark.parametrize("damage", ["schema", "code", "bytes"])
async def test_incompatible_or_corrupt_checkpoints_cannot_resume(interrupted, damage):
    data, task = interrupted
    recovered = FixedWorkflow(Settings(data_dir=data))
    current = recovered.store.get_task(task.task_id, "local-user")
    original = recovered._read_object(task.task_id, current.checkpoint_hash, 8 * 1024 * 1024)
    if damage == "bytes":
        recovered._object(task.task_id, current.checkpoint_hash).write_bytes(b"changed")
        code = "artifact_integrity"
    else:
        checkpoint = RunCheckpoint.model_validate_json(original)
        values = checkpoint.model_dump(mode="json")
        values["schema_version" if damage == "schema" else "code_hash"] = (
            "future-checkpoint-v2" if damage == "schema" else "0" * 64
        )
        body = json.dumps(values, sort_keys=True).encode()
        digest = hashlib.sha256(body).hexdigest()
        recovered.store.save_checkpoint(
            task.task_id,
            "local-user",
            digest,
            lambda: recovered._object(task.task_id, digest).write_bytes(body),
        )
        code = "checkpoint_incompatible"
    with pytest.raises(StorageError, match=code):
        await recovered.resume(task.task_id, "local-user")
    assert recovered.ledger.usage(task.task_id, "local-user").tool_attempts == 1


@pytest.mark.asyncio
async def test_api_recovery_requires_explicit_post_and_keeps_root(interrupted):
    from research_assistant.api import create_app

    data, task = interrupted
    settings = Settings(data_dir=data)
    service = FixedWorkflow(settings)
    app = create_app(settings, workflow=service)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://127.0.0.1:8002"
    ) as client:
        before = (await client.get(f"/api/tasks/{task.task_id}")).json()
        assert before["checkpoint_available"] and not before["execution_active"]
        assert before["usage"]["tool_attempts"] == 1
        accepted = await client.post(f"/api/tasks/{task.task_id}/resume", json={})
        assert accepted.status_code == 202
        job = app.state.jobs.get(task.task_id)
        if job is not None:
            await job
        after = (await client.get(f"/api/tasks/{task.task_id}")).json()
        assert after["status"] == "partial" and after["task_id"] == task.task_id
        assert after["deadline_at"] == before["deadline_at"]
        assert after["usage"]["tool_attempts"] == 2
        assert (await client.post(f"/api/tasks/{task.task_id}/resume", json={})).status_code == 409
        assert (await client.post(f"/api/tasks/{task.task_id}/cancel", json={})).status_code == 409


@pytest.mark.asyncio
async def test_cli_cancel_and_resume_do_not_reset_or_reopen_terminal_root(interrupted, capsys):
    from research_assistant.cli import main

    data, task = interrupted
    config = Path(data) / "settings.toml"
    config.write_text(f'data_dir = "{data}"\n')
    args = ["--run", task.task_id, "--settings", str(config)]
    assert main(["cancel", *args]) == 0
    assert json.loads(capsys.readouterr().out)["status"] == "cancelled"
    assert await asyncio.to_thread(main, ["resume", *args]) == 1
    assert json.loads(capsys.readouterr().err)["error"] == "task_inactive"
    recovered = FixedWorkflow(Settings(data_dir=data))
    assert recovered.ledger.usage(task.task_id, "local-user").tool_attempts == 1


@pytest.mark.asyncio
async def test_cli_resume_and_export_saved_partial_report(interrupted, capsys):
    from research_assistant.cli import main

    data, task = interrupted
    config = Path(data) / "settings.toml"
    config.write_text(f'data_dir = "{data}"\n')
    args = ["--run", task.task_id, "--settings", str(config)]
    assert await asyncio.to_thread(main, ["resume", *args]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["status"] == "partial" and report["task_id"] == task.task_id
    assert main(["export", *args, "--format", "markdown"]) == 0
    assert report["run_manifest_hash"] in capsys.readouterr().out


@pytest.mark.asyncio
async def test_incompatible_workflow_is_never_rescheduled(interrupted):
    from research_assistant.contracts import TaskRecord

    data, task = interrupted
    recovered = FixedWorkflow(Settings(data_dir=data))
    with recovered.store.transaction(write=True) as connection:
        current = recovered.store._task(connection, task.task_id, "local-user")
        recovered.store._save_task(
            connection,
            TaskRecord.model_validate(current.model_dump() | {"workflow_version": "future-v2"}),
        )
    with pytest.raises(StorageError, match="checkpoint_incompatible"):
        await recovered.resume(task.task_id, "local-user")
    assert recovered.ledger.usage(task.task_id, "local-user").tool_attempts == 1
