"""Offline restart drills; fixture decisions never establish actual-agent readiness."""

import asyncio
import json
import subprocess
import sys
import threading
from datetime import timedelta
from pathlib import Path

import httpx
import pytest
import pytest_asyncio
from integration.test_investigate import call, finish
from integration.test_investigate import setup as setup
from test_agent_readiness import response_for
from test_agent_tokens import agent_files as agent_files
from test_tokenizer import counter_files as counter_files

from research_assistant.budgets import BudgetError, BudgetLedger
from research_assistant.contracts import text_sha256
from research_assistant.corpus import source_reader
from research_assistant.storage import StorageError


class Crash(BaseException):
    pass


@pytest.mark.asyncio
async def test_runtime_caller_cannot_inject_an_explicit_tool_retry(setup):
    from research_assistant.adapters.model import ModelError
    from research_assistant.investigate import _arguments, _Permit, _Tools

    runner, service, _, captured, _, _, _ = setup
    paper = service.store.get_manifest(service.context.corpus_id).papers[0].paper_id
    tool = _Tools(service.data_dir, service.context, ledger=service.ledger)
    args = {"paper_id": paper}
    tool.permit = _Permit("get_paper", _arguments("get_paper", args))
    with pytest.raises(ModelError, match="agent_tool_not_admitted"):
        await tool.execute("get_paper", args, operation_id="tool:resend", retry_of="tool:parent")
    assert not captured and service.ledger.usage("task:tools", "owner:tools").tool_attempts == 0


@pytest.mark.asyncio
async def test_cancellation_after_admission_prevents_even_identity_or_chat_io(setup, monkeypatch):
    runner, service, _, _, _, _, _ = setup
    paths = []
    runner.transport = httpx.MockTransport(lambda request: paths.append(request.url.path))
    original = BudgetLedger.reserve

    def cancel(book, *args, **kwargs):
        value = original(book, *args, **kwargs)
        if value.kind == "model":
            service.store.transition_task("task:tools", "owner:tools", "cancelled")
        return value

    monkeypatch.setattr(BudgetLedger, "reserve", cancel)
    result = await runner.propose("task:tools", "owner:tools")
    assert not paths and result.stop_code == "task_inactive"
    assert (
        result.usage.model_calls == 1
        and result.usage.input_tokens == 0
        and result.usage.unresolved == 0
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("behavior", ["cooperative", "late"])
async def test_inflight_model_cancellation_preserves_usage_and_discards_late_finish(
    setup, behavior
):
    runner, service, _, _, _, _, _ = setup
    entered, cancel_seen, release = asyncio.Event(), asyncio.Event(), asyncio.Event()
    chats = []

    async def serve(request):
        raw = response_for(request.url.path)
        if request.url.path == "/api/chat":
            chats.append(True)
            entered.set()
            try:
                await release.wait()
            except asyncio.CancelledError:
                cancel_seen.set()
                if behavior == "cooperative":
                    raise
                await release.wait()
            raw.update(prompt_eval_count=100, eval_count=20)
            raw["message"] = {"role": "assistant", "content": "", "tool_calls": [finish()]}
        return httpx.Response(200, json=raw)

    runner.transport = httpx.MockTransport(serve)
    job = asyncio.create_task(runner.execute("task:tools", "owner:tools"))
    try:
        await asyncio.wait_for(entered.wait(), 3)
        service.store.transition_task("task:tools", "owner:tools", "cancelled")
        job.cancel()
        await asyncio.wait_for(cancel_seen.wait(), 3)
        release.set()
        with pytest.raises((asyncio.CancelledError, StorageError)):
            await asyncio.wait_for(job, 3)
    finally:
        release.set()
        if not job.done():
            job.cancel()
    task = service.store.get_task("task:tools", "owner:tools")
    usage = service.ledger.usage(task.task_id, task.owner_id)
    assert task.status == "cancelled" and task.report_hash is None and len(chats) == 1
    assert usage.tool_attempts == 0 and usage.model_calls == 1
    assert usage.unresolved == (1 if behavior == "cooperative" else 0)
    assert usage.output_tokens == (512 if behavior == "cooperative" else 20)
    checkpoint = json.loads(runner._read_object(task.task_id, task.checkpoint_hash))
    assert not checkpoint["result"]["calls"] and checkpoint["result"]["finish"] is None


@pytest.mark.asyncio
@pytest.mark.parametrize("behavior", ["cancel", "timeout"])
async def test_inflight_tool_late_thread_result_cannot_publish_or_schedule_followup(
    setup, monkeypatch, behavior
):
    from research_assistant.contracts import RootLimits
    from research_assistant.research_tools import ResearchTools

    runner, service, replies, captured, configure, _, _ = setup
    if behavior == "timeout":
        configure(RootLimits(tool_timeout_seconds=0.5))
    paper = service.store.get_manifest(service.context.corpus_id).papers[0].paper_id
    replies.extend([[call("get_paper", {"paper_id": paper})], [finish()]])
    entered, release, finished = threading.Event(), threading.Event(), threading.Event()
    original = ResearchTools._run

    def work(self, *args):
        value = original(self, *args)
        entered.set()
        try:
            assert release.wait(timeout=5)
            return value
        finally:
            finished.set()

    monkeypatch.setattr(ResearchTools, "_run", work)
    job = asyncio.create_task(runner.execute("task:tools", "owner:tools"))
    try:
        assert await asyncio.to_thread(entered.wait, 3)
        if behavior == "cancel":
            service.store.transition_task("task:tools", "owner:tools", "cancelled")
            job.cancel()
            with pytest.raises(asyncio.CancelledError):
                await asyncio.wait_for(job, 3)
            assert service.store.get_task("task:tools", "owner:tools").report_hash is None
        else:
            report = await asyncio.wait_for(job, 3)
            assert (
                report.error_code == "tool_timeout" and not report.findings and not report.citations
            )
        usage = service.ledger.usage("task:tools", "owner:tools")
        assert (
            len(captured) == 1
            and usage.model_calls == 1
            and usage.tool_attempts == 1
            and usage.unresolved == 0
        )
        stopped = service.store.get_task("task:tools", "owner:tools")
    finally:
        release.set()
        assert await asyncio.to_thread(finished.wait, 3)
        if not job.done():
            job.cancel()

    assert service.store.get_task("task:tools", "owner:tools") == stopped
    assert service.ledger.usage("task:tools", "owner:tools") == usage and len(captured) == 1


@pytest.mark.asyncio
@pytest.mark.parametrize("second", ["execute", "resume"])
async def test_concurrent_execution_attempt_cannot_enter_owned_inflight_root(setup, second):
    runner, service, _, _, _, _, _ = setup
    entered, release = asyncio.Event(), asyncio.Event()
    chats = []

    async def serve(request):
        raw = response_for(request.url.path)
        if request.url.path == "/api/chat":
            chats.append(True)
            entered.set()
            await release.wait()
            raw.update(prompt_eval_count=100, eval_count=20)
            raw["message"] = {"role": "assistant", "content": "", "tool_calls": [finish()]}
        return httpx.Response(200, json=raw)

    runner.transport = httpx.MockTransport(serve)
    job = asyncio.create_task(runner.execute("task:tools", "owner:tools"))
    try:
        await asyncio.wait_for(entered.wait(), 3)
        before = service.ledger.usage("task:tools", "owner:tools")
        with pytest.raises(StorageError, match="task_busy"):
            await getattr(reopened(runner), second)("task:tools", "owner:tools")
        assert service.ledger.usage("task:tools", "owner:tools") == before
        release.set()
        report = await asyncio.wait_for(job, 3)
        assert report.error_code is None and len(chats) == 1
    finally:
        release.set()
        if not job.done():
            job.cancel()


@pytest.mark.asyncio
@pytest.mark.parametrize("fault", ["http", "schema"])
@pytest.mark.parametrize("retry_limit", [0, 1])
async def test_runtime_retryable_failure_or_invalid_finish_never_auto_retries(
    setup, fault, retry_limit
):
    from research_assistant.contracts import RootLimits

    runner, service, _, _, configure, _, _ = setup
    configure(RootLimits(max_retries_per_operation=retry_limit))
    chats = []

    def serve(request):
        raw = response_for(request.url.path)
        if request.url.path == "/api/chat":
            chats.append(True)
            if fault == "http":
                return httpx.Response(503, json={"error": "synthetic retryable failure"})
            raw.update(prompt_eval_count=100, eval_count=20)
            raw["message"] = {
                "role": "assistant",
                "content": "",
                "tool_calls": [call("ModelComparison", {"completeness": "invalid"})],
            }
        return httpx.Response(200, json=raw)

    runner.transport = httpx.MockTransport(serve)
    result = await runner.propose("task:tools", "owner:tools")
    assert result.finish is None and result.stop_code is not None and len(chats) == 1
    assert result.usage.model_calls == 1 and result.usage.tool_attempts == 0
    assert result.usage.unresolved == (1 if fault == "http" else 0)


@pytest.mark.asyncio
async def test_rehashed_portable_checkpoint_cannot_relabel_the_reservation_snapshot(setup):
    from research_assistant.tracing import PortableObject, verify_bundle

    runner, service, replies, _, _, _, _ = setup
    replies.append([finish()])
    await runner.execute("task:tools", "owner:tools")
    bundle = runner.export_bundle("task:tools", "owner:tools")
    objects = {o.digest: o.text for o in bundle.objects}
    data = json.loads(objects.pop(bundle.task.checkpoint_hash))
    data["reservations_hash"] = "0" * 64
    body = json.dumps(data, sort_keys=True, separators=(",", ":"))
    digest = text_sha256(body)
    objects[digest] = body
    changed = bundle.model_copy(
        update={
            "task": bundle.task.model_copy(update={"checkpoint_hash": digest}),
            "objects": tuple(PortableObject(digest=k, text=v) for k, v in objects.items()),
        }
    )
    with pytest.raises(StorageError, match="bundle_integrity"):
        verify_bundle(changed)


def reopened(runner):
    return type(runner)(
        runner.settings,
        counter=runner.counter,
        capability_plan=runner.capability_plan,
        policy=runner.policy_path,
        transport=runner.transport,
    )


@pytest.mark.asyncio
async def test_empty_checkpoint_cannot_invent_an_accepted_model_decision(setup):
    from langchain_core.messages import HumanMessage

    from research_assistant.acquisition import _write_atomic
    from research_assistant.investigate import SYSTEM, _Session

    runner, service, _, captured, _, _, _ = setup
    task = service.store.get_task("task:tools", "owner:tools")
    session = _Session(runner, task, runner.check(task))
    session.persist()
    task = service.store.get_task(task.task_id, task.owner_id)
    data = json.loads(runner._read_object(task.task_id, task.checkpoint_hash))
    paper = service.store.get_manifest(task.request.corpus_id).papers[0].paper_id
    from research_assistant.agent_evidence import user_content

    wire = session.wire([HumanMessage(content=user_content(task.request))], SYSTEM)
    data["result"]["calls"] = [
        {
            "operation_id": None,
            "chat_started": False,
            "wire_json": wire,
            "estimate": runner.counter.estimate(wire).model_dump(mode="json"),
            "synthesis_only": False,
            "actual_input": 0,
            "actual_output": 0,
            "sdk_request_hash": None,
            "sdk_matches": True,
            "public_response": {
                "role": "assistant",
                "content": "",
                "tool_calls": [
                    {"function": {"name": "get_paper", "arguments": {"paper_id": paper}}}
                ],
            },
            "decision": [
                {
                    "name": "get_paper",
                    "args": {"paper_id": paper},
                    "id": "fake:call",
                    "type": "tool_call",
                }
            ],
        }
    ]
    body = json.dumps(data)
    digest = text_sha256(body)
    service.store.save_checkpoint(
        task.task_id,
        task.owner_id,
        digest,
        lambda: _write_atomic(runner._object(task.task_id, digest), body.encode(), immutable=True),
    )
    with pytest.raises(StorageError, match="agent_checkpoint_integrity"):
        await reopened(runner).resume(task.task_id, task.owner_id)
    assert not captured and service.ledger.usage(task.task_id, task.owner_id).tool_attempts == 0


def test_state_construction_does_not_provision_or_open_missing_storage(setup, tmp_path):
    from research_assistant.agent_state import AgentState

    runner, *_ = setup
    target = type(runner)(
        runner.settings.model_copy(update={"data_dir": tmp_path / "absent"}),
        counter=runner.counter,
        capability_plan=runner.capability_plan,
        policy=runner.policy_path,
    )
    AgentState(target)
    assert not (tmp_path / "absent").exists()


@pytest.mark.asyncio
async def test_even_empty_saved_checkpoint_requires_explicit_compatible_resume(setup, monkeypatch):
    from research_assistant.adapters.model import ModelError
    from research_assistant.agent_state import AgentState

    runner, service, replies, captured, _, _, _ = setup
    original = AgentState.save

    def stop(self, task, result, *, terminal=False):
        original(self, task, result, terminal=terminal)
        if not result.calls:
            raise Crash()

    monkeypatch.setattr(AgentState, "save", stop)
    with pytest.raises(Crash):
        await runner.execute("task:tools", "owner:tools")
    monkeypatch.setattr(AgentState, "save", original)
    with pytest.raises(ModelError, match="agent_replay_requires_checkpoint"):
        await reopened(runner).execute("task:tools", "owner:tools")
    assert not captured
    replies.append([finish()])
    report = await reopened(runner).resume("task:tools", "owner:tools")
    assert report.error_code is None and len(captured) == 1


@pytest.mark.asyncio
@pytest.mark.parametrize("point", ["decision", "tool", "finish"])
async def test_verified_checkpoint_survives_restart_without_repeating_spent_operations(
    setup, monkeypatch, point
):
    from research_assistant.agent_state import AgentState

    runner, service, replies, captured, _, _, _ = setup
    paper = service.store.get_manifest(service.context.corpus_id).papers[0].paper_id
    replies.extend([[call("get_paper", {"paper_id": paper})], [finish()]])
    before = service.store.get_task("task:tools", "owner:tools")
    original = AgentState.save

    def crash(self, task, result, *, terminal=False):
        original(self, task, result, terminal=terminal)
        if (
            (point == "decision" and len(result.calls) == 1 and not result.tools)
            or (point == "tool" and len(result.calls) == 1 and len(result.tools) == 1)
            or (point == "finish" and result.finish is not None)
        ):
            raise Crash()

    monkeypatch.setattr(AgentState, "save", crash)
    try:
        report = await runner.execute("task:tools", "owner:tools")
    except Crash:
        pass
    else:
        pytest.fail(f"Crash not reached: {report.error_code}; chats={len(captured)}")
    monkeypatch.setattr(AgentState, "save", original)
    report = await reopened(runner).resume("task:tools", "owner:tools")
    assert report.status == "partial" and report.error_code is None
    usage = service.ledger.usage("task:tools", "owner:tools")
    assert (usage.model_calls, usage.tool_attempts, usage.unresolved) == (2, 1, 0)
    assert len(captured) == 2
    after = service.store.get_task("task:tools", "owner:tools")
    assert (before.created_at, before.deadline_at, before.limits) == (
        after.created_at,
        after.deadline_at,
        after.limits,
    )
    assert reopened(runner).read_report(after.task_id, after.owner_id) == report


@pytest.mark.asyncio
@pytest.mark.parametrize("point", ["settled_without_output"])
async def test_unmatched_dispatch_never_resends_even_when_usage_is_known(setup, monkeypatch, point):
    from research_assistant.agent_state import AgentState

    runner, service, replies, captured, _, mutate, _ = setup
    replies.append([finish()])
    if point == "dispatch":
        mutate[0] = lambda raw: (_ for _ in ()).throw(Crash())
    else:
        original = AgentState.save

        def missing(self, task, result, *, terminal=False):
            if result.calls:
                raise Crash()
            return original(self, task, result, terminal=terminal)

        monkeypatch.setattr(AgentState, "save", missing)
    try:
        report = await runner.execute("task:tools", "owner:tools")
    except Crash:
        pass
    else:
        pytest.fail(f"Crash not reached: {report.error_code}; chats={len(captured)}")
    before = service.ledger.usage("task:tools", "owner:tools")
    with pytest.raises(StorageError, match="agent_checkpoint_unmatched_usage"):
        await reopened(runner).resume("task:tools", "owner:tools")
    assert service.ledger.usage("task:tools", "owner:tools") == before and len(captured) == 1


@pytest.mark.asyncio
async def test_plain_spent_root_cannot_be_promoted_to_a_checkpoint(setup):
    runner, service, _, captured, _, _, _ = setup
    service.ledger.reserve(
        "task:tools", "owner:tools", "model:lost", "model", input_tokens=100, output_tokens=512
    )
    with pytest.raises(StorageError, match="checkpoint_unavailable"):
        await reopened(runner).resume("task:tools", "owner:tools")
    assert not captured and service.ledger.usage("task:tools", "owner:tools").unresolved == 1


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "point", ["dispatch", "after_response", "after_checkpoint", "publication_window"]
)
async def test_hard_process_exit_never_silently_resends_a_model_call(
    setup, agent_files, tmp_path, point
):
    runner, service, replies, captured, _, _, _ = setup
    assets, base, profile = agent_files
    config = tmp_path / "worker.json"
    config.write_text(
        json.dumps(
            {
                "assets": str(assets),
                "base": str(base),
                "profile": str(profile),
                "data": str(service.data_dir),
                "plan": str(runner.capability_plan),
                "policy": str(runner.policy_path),
            }
        )
    )
    process = subprocess.run(
        [
            sys.executable,
            str(Path(__file__).with_name("agent_crash_worker.py")),
            str(config),
            point,
        ],
        capture_output=True,
        timeout=20,
        check=False,
    )
    assert (
        process.returncode
        == {"dispatch": 23, "after_response": 24, "after_checkpoint": 25, "publication_window": 27}[
            point
        ]
    ), process.stderr.decode()
    before = service.ledger.usage("task:tools", "owner:tools")
    assert before.model_calls == 1 and before.unresolved == (1 if point == "dispatch" else 0)
    if point == "after_checkpoint":
        report = await reopened(runner).resume("task:tools", "owner:tools")
        assert report.error_code is None
    else:
        with pytest.raises(StorageError, match="agent_checkpoint_unmatched_usage"):
            await reopened(runner).resume("task:tools", "owner:tools")
    assert service.ledger.usage("task:tools", "owner:tools") == before and not captured


@pytest_asyncio.fixture
async def paused(setup, monkeypatch):
    from research_assistant.agent_state import AgentState

    runner, service, replies, _, _, _, _ = setup
    manifest = service.store.get_manifest(service.context.corpus_id)
    passage = next(
        p
        for p in service.store.list_passages(
            manifest.corpus_id, source_reader(service.data_dir, manifest)
        )
        if p.source_type == "full_text"
    )
    replies.extend([[call("read_passage", {"passage_id": passage.passage_id})], [finish()]])
    save = AgentState.save

    def stop(self, task, result, *, terminal=False):
        save(self, task, result, terminal=terminal)
        if result.tools and not terminal:
            raise Crash()

    monkeypatch.setattr(AgentState, "save", stop)
    with pytest.raises(Crash):
        await runner.execute("task:tools", "owner:tools")
    monkeypatch.setattr(AgentState, "save", save)
    return setup


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "field",
    [
        "root_hash",
        "code_hash",
        "lock_hash",
        "schema_hash",
        "runtime_hash",
        "profile_hash",
        "policy_hash",
        "corpus_hash",
    ],
)
async def test_incompatible_checkpoint_identity_never_dispatches(paused, field):
    runner, service, _, captured, _, _, _ = paused
    task = service.store.get_task("task:tools", "owner:tools")
    data = json.loads(runner._read_object(task.task_id, task.checkpoint_hash))
    data[field] = "0" * 64
    body = json.dumps(data, sort_keys=True, separators=(",", ":"))
    digest = text_sha256(body)
    from research_assistant.acquisition import _write_atomic

    service.store.save_checkpoint(
        task.task_id,
        task.owner_id,
        digest,
        lambda: _write_atomic(runner._object(task.task_id, digest), body.encode(), immutable=True),
    )
    before = service.ledger.usage(task.task_id, task.owner_id)
    with pytest.raises(StorageError, match="checkpoint_incompatible"):
        await reopened(runner).resume(task.task_id, task.owner_id)
    assert len(captured) == 1 and service.ledger.usage(task.task_id, task.owner_id) == before


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "reason",
    [
        "foreign",
        "busy",
        "expired",
        "configuration",
        "cancelled",
        "source",
        "corrupt_cas",
        "private_channel",
    ],
)
async def test_resume_denies_unsafe_context_without_replay(paused, monkeypatch, reason):
    from research_assistant.workflow import _exclusive_task

    runner, service, _, captured, _, _, _ = paused
    task = service.store.get_task("task:tools", "owner:tools")
    before = service.ledger.usage(task.task_id, task.owner_id)
    target = reopened(runner)
    if reason == "foreign":
        with pytest.raises(StorageError, match="task_unavailable"):
            await target.resume(task.task_id, "foreign")
    elif reason == "busy":
        with _exclusive_task(
            service.data_dir / "runs" / text_sha256(task.task_id) / "execution.lock"
        ):
            with pytest.raises(StorageError, match="task_busy"):
                await target.resume(task.task_id, task.owner_id)
    elif reason == "expired":
        monkeypatch.setattr(
            BudgetLedger, "_now", lambda self: task.deadline_at + timedelta(seconds=1)
        )
        with pytest.raises(BudgetError, match="deadline_exhausted"):
            await target.resume(task.task_id, task.owner_id)
    elif reason == "configuration":
        with service.store.transaction(write=True) as connection:
            service.store._save_task(
                connection, task.model_copy(update={"configuration_hash": "0" * 64})
            )
        with pytest.raises(StorageError, match="checkpoint_incompatible"):
            await target.resume(task.task_id, task.owner_id)
    elif reason == "cancelled":
        service.store.transition_task(task.task_id, task.owner_id, "cancelled")
        with pytest.raises(StorageError, match="task_inactive"):
            await target.resume(task.task_id, task.owner_id)
    elif reason == "source":
        cp = json.loads(runner._read_object(task.task_id, task.checkpoint_hash))
        p = cp["result"]["tools"][0]["result"]["payload"]["passage"]
        digest = next(
            s.content_hash
            for s in service.store.get_manifest(task.request.corpus_id).sources
            if s.source_id == p["source_id"]
        )
        path = next((service.data_dir / "raw").glob(f"collection-*/objects/{digest}.bin"))
        path.write_bytes(b"corrupted")
        with pytest.raises((StorageError, RuntimeError)):
            await target.resume(task.task_id, task.owner_id)
    elif reason == "corrupt_cas":
        runner._object(task.task_id, task.checkpoint_hash).write_bytes(b"{}")
        with pytest.raises(StorageError, match="artifact_integrity"):
            await target.resume(task.task_id, task.owner_id)
    else:
        cp = json.loads(runner._read_object(task.task_id, task.checkpoint_hash))
        cp["result"]["calls"][0]["public_response"]["thinking"] = "PRIVATE-CHECKPOINT-CANARY"
        body = json.dumps(cp)
        digest = text_sha256(body)
        from research_assistant.acquisition import _write_atomic

        service.store.save_checkpoint(
            task.task_id,
            task.owner_id,
            digest,
            lambda: _write_atomic(
                runner._object(task.task_id, digest), body.encode(), immutable=True
            ),
        )
        with pytest.raises(StorageError, match="agent_checkpoint_integrity") as error:
            await target.resume(task.task_id, task.owner_id)
        assert "PRIVATE-CHECKPOINT-CANARY" not in str(error.value)
    assert len(captured) == 1 and service.ledger.usage(task.task_id, task.owner_id) == before


@pytest.mark.asyncio
@pytest.mark.parametrize("settled", [False, True])
async def test_unrecorded_tool_attempt_remains_spent_and_cannot_replay(paused, settled):
    runner, service, _, captured, _, _, _ = paused
    service.ledger.reserve("task:tools", "owner:tools", "tool:unrecorded", "tool")
    if settled:
        service.ledger.reconcile("task:tools", "owner:tools", "tool:unrecorded")
    before = service.ledger.usage("task:tools", "owner:tools")
    with pytest.raises(StorageError, match="agent_checkpoint_unmatched_usage"):
        await reopened(runner).resume("task:tools", "owner:tools")
    assert len(captured) == 1 and service.ledger.usage("task:tools", "owner:tools") == before


@pytest.mark.asyncio
async def test_process_exit_after_first_parallel_tool_reuses_that_result_only(
    setup, agent_files, tmp_path
):
    runner, service, replies, captured, _, _, _ = setup
    assets, base, profile = agent_files
    config = tmp_path / "worker.json"
    config.write_text(
        json.dumps(
            {
                "assets": str(assets),
                "base": str(base),
                "profile": str(profile),
                "data": str(service.data_dir),
                "plan": str(runner.capability_plan),
                "policy": str(runner.policy_path),
            }
        )
    )
    process = subprocess.run(
        [
            sys.executable,
            str(Path(__file__).with_name("agent_crash_worker.py")),
            str(config),
            "after_first_tool",
        ],
        capture_output=True,
        timeout=20,
        check=False,
    )
    assert process.returncode == 26, process.stderr.decode()
    before = service.ledger.usage("task:tools", "owner:tools")
    assert before.model_calls == 1 and before.tool_attempts == 1
    replies.append([finish()])
    report = await reopened(runner).resume("task:tools", "owner:tools")
    assert report.error_code is None and len(captured) == 1
    after = service.ledger.usage("task:tools", "owner:tools")
    assert after.model_calls == 2 and after.tool_attempts == 2 and after.unresolved == 0
