"""Actual create_agent worker calls over controlled transport and one original ledger."""

import asyncio
from types import SimpleNamespace

import httpx
import pytest
from integration.test_investigate import agent_files as agent_files
from integration.test_investigate import call, finish
from integration.test_investigate import counter_files as counter_files
from integration.test_investigate import setup as setup

from research_assistant.budgets import BudgetError
from research_assistant.code_identity import lock_hash, package_hash
from research_assistant.contracts import (
    ExecutionContext,
    RootLimits,
    TaskRecord,
    canonical_json,
    text_sha256,
)
from research_assistant.coordinate_contracts import WORKFLOW, CoordinatePlan, CoordinateSubmission
from research_assistant.coordinate_state import CoordinateState
from research_assistant.coordinate_worker import CoordinateSession, WorkerHost, WorkerLedger
from research_assistant.single_readiness import single_settings_hash


@pytest.fixture
def workers(setup, request):
    runner, service, replies, captured, _, mutate, blocked = setup
    runner._synthesis_style = "synthesis-2048-v1"
    root = service.store.get_task("task:tools", "owner:tools")
    manifest = service.store.get_manifest(root.request.corpus_id)
    plan = CoordinatePlan(
        task_id=root.task_id,
        owner_id=root.owner_id,
        submission=CoordinateSubmission(
            question=root.request.question,
            corpus_id=root.request.corpus_id,
            worker_count=getattr(request, "param", 2),
        ),
        created_at=root.created_at,
        deadline_at=root.deadline_at,
        corpus_hash=text_sha256(canonical_json(manifest)),
        code_hash=package_hash(),
        lock_hash=lock_hash(),
        settings_hash=single_settings_hash(runner.settings),
        native_proof_hash="a" * 64,
        evidence_kind="fixture",
        limits=RootLimits(),
    )
    root = TaskRecord.model_validate(
        root.model_dump()
        | {
            "workflow_version": WORKFLOW,
            "configuration_hash": plan.configuration_hash,
            "execution_context": ExecutionContext(
                trace_id="trace:" + text_sha256(root.task_id)[:32],
                request_hash=plan.root_request_hash,
                configuration_hash=plan.configuration_hash,
                code_hash=plan.code_hash,
                lock_hash=plan.lock_hash,
                corpus_hash=plan.corpus_hash,
                expected_model_tag=runner.settings.model_tag,
                expected_model_digest=runner.settings.expected_model_digest,
            ),
        }
    )
    with service.store.transaction(write=True) as connection:
        service.store._save_task(connection, root)
    state = CoordinateState(
        runner.settings, service.store, root, plan, validate_evidence=lambda *args: None
    )
    state.initialize()
    host = WorkerHost(runner, root, plan, state)
    return SimpleNamespace(
        host=host,
        runner=runner,
        service=service,
        plan=plan,
        replies=replies,
        captured=captured,
        mutate=mutate,
        blocked=blocked,
    )


@pytest.mark.asyncio
async def test_two_real_worker_loops_have_private_histories_and_one_root(workers):
    s = workers
    s.replies.extend([[finish()], [finish()]])
    original = s.runner.transport
    active = 0
    maximum = 0

    async def respond(request):
        nonlocal active, maximum
        if request.url.path != "/api/chat":
            return await original.handle_async_request(request)
        active += 1
        maximum = max(maximum, active)
        try:
            await asyncio.sleep(0.01)
            return await original.handle_async_request(request)
        finally:
            active -= 1

    s.runner.transport = httpx.MockTransport(respond)
    sessions = [CoordinateSession(s.host, a) for a in s.plan.assignments]
    outcomes = await asyncio.gather(*(w.run() for w in sessions))
    assert all(r.finish is not None and r.stop_code is None for r in outcomes), [
        r.stop_code for r in outcomes
    ]
    assert maximum == 1 and len(s.captured) == 2
    assert s.captured[0]["messages"][1] != s.captured[1]["messages"][1]
    assert all(len(body["messages"]) == 2 for body in s.captured)
    assert all(r.usage.model_calls == 1 for r in outcomes)
    assert s.host.book.usage(s.plan.task_id, s.plan.owner_id).model_calls == 2
    assert not s.blocked
    for assignment, result in zip(s.plan.assignments, outcomes, strict=True):
        assert all(p.request == assignment.request for p in result.evidence_packets)
        assert all(
            c["operation_id"].startswith(assignment.operation_prefix("model")) for c in result.calls
        )
    assert s.service.store.get_task(s.plan.task_id, s.plan.owner_id).request == s.plan.root_request


@pytest.mark.asyncio
async def test_worker_tools_charge_original_root_and_are_namespaced(workers):
    s = workers
    paper = s.service.store.get_manifest(s.plan.submission.corpus_id).papers[0]
    s.replies.extend([[call("get_paper", {"paper_id": paper.paper_id})], [finish()]])
    a = s.plan.assignments[0]
    result = await CoordinateSession(s.host, a).run()
    assert result.finish is not None and result.stop_code is None, result.stop_code
    assert result.usage.model_calls == 2 and result.usage.tool_attempts == 1
    assert result.tools[0]["result"]["operation_id"].startswith(a.operation_prefix("tool"))
    assert len(s.captured[1]["messages"]) == 4
    assert not s.blocked


@pytest.mark.asyncio
async def test_global_remaining_forces_original_2048_synthesis(workers):
    s = workers
    a, b = s.plan.assignments
    for i in range(9):
        op = b.operation_prefix("model") + str(i)
        s.host.book.reserve(
            s.plan.task_id, s.plan.owner_id, op, "model", input_tokens=0, output_tokens=0
        )
        s.host.book.reconcile(
            s.plan.task_id, s.plan.owner_id, op, actual_input=0, actual_output=0, outcome="ok"
        )
    s.replies.append([finish()])
    result = await CoordinateSession(s.host, a).run()
    assert result.finish is not None, result.stop_code
    assert s.captured[0]["options"]["num_predict"] == 2048
    assert len(s.captured[0]["tools"]) == 1
    assert result.usage.model_calls == 1
    assert s.host.book.usage(s.plan.task_id, s.plan.owner_id).model_calls == 10


@pytest.mark.asyncio
async def test_uncertain_sibling_blocks_new_worker_io(workers):
    s = workers
    a, b = s.plan.assignments
    op = b.operation_prefix("model") + "unknown"
    s.host.book.reserve(
        s.plan.task_id, s.plan.owner_id, op, "model", input_tokens=100, output_tokens=512
    )
    s.host.book.reconcile(
        s.plan.task_id,
        s.plan.owner_id,
        op,
        actual_input=None,
        actual_output=None,
        outcome="fatal_error",
    )
    with pytest.raises((BudgetError, RuntimeError)):
        await CoordinateSession(s.host, a).run()
    assert not s.captured
    assert s.host.book.usage(s.plan.task_id, s.plan.owner_id).unresolved == 1


def test_worker_cancel_does_not_cancel_parent_or_sibling(workers):
    s = workers
    a, b = s.plan.assignments
    one, two = CoordinateSession(s.host, a), CoordinateSession(s.host, b)
    one.cancel()
    assert one.cancelled and not two.cancelled
    assert s.service.store.get_task(s.plan.task_id, s.plan.owner_id).status == "running"


def test_worker_ledger_never_accepts_sibling_or_retry_operation(workers):
    s = workers
    a, b = s.plan.assignments
    book = WorkerLedger(s.host.book, a)
    with pytest.raises(BudgetError):
        book.reserve(s.plan.task_id, s.plan.owner_id, b.operation_prefix("model") + "x", "model")
    with pytest.raises(BudgetError):
        book.reserve(
            s.plan.task_id,
            s.plan.owner_id,
            a.operation_prefix("model") + "x",
            "model",
            retry_of="x",
        )
    assert s.host.book.usage(s.plan.task_id, s.plan.owner_id).model_calls == 0


@pytest.mark.asyncio
async def test_known_history_resumes_without_repeating_completed_tool(workers):
    from contextlib import asynccontextmanager

    s = workers
    a = s.plan.assignments[0]
    paper = s.service.store.get_manifest(s.plan.submission.corpus_id).papers[0]
    s.replies.extend([[call("get_paper", {"paper_id": paper.paper_id})], [finish()]])

    class Crash(BaseException):
        pass

    class Interrupted(CoordinateSession):
        turns = 0

        @asynccontextmanager
        async def model_turn(self):
            self.turns += 1
            if self.turns == 2:
                raise Crash()
            async with super().model_turn():
                yield

    first = Interrupted(s.host, a)
    with pytest.raises(Crash):
        await first.run()
    snapshot = first.worker_state.latest
    assert snapshot is not None and not snapshot.terminal
    assert len(s.captured) == 1 and snapshot.result.usage.tool_attempts == 1
    result = await CoordinateSession(s.host, a, snapshot=snapshot).run()
    assert result.finish is not None and result.stop_code is None, result.stop_code
    assert result.usage.tool_attempts == 1 and result.usage.model_calls == 2
    assert len(s.captured) == 2 and len(s.captured[1]["messages"]) == 4
    assert not s.blocked


@pytest.mark.asyncio
async def test_cross_worker_or_terminal_history_cannot_be_replayed(workers):
    s = workers
    a, b = s.plan.assignments
    s.replies.append([finish()])
    worker = CoordinateSession(s.host, a)
    await worker.run()
    snapshot = worker.worker_state.latest
    assert snapshot is not None
    with pytest.raises(RuntimeError):
        CoordinateSession(s.host, a, snapshot=snapshot)
    with pytest.raises(RuntimeError):
        CoordinateSession(s.host, b, snapshot=snapshot.model_copy(update={"terminal": False}))
    assert len(s.captured) == 1


def test_worker_action_cap_does_not_spend_sibling_allocation(workers):
    s = workers
    a, b = s.plan.assignments
    one, two = WorkerLedger(s.host.book, a), WorkerLedger(s.host.book, b)
    for i in range(a.max_model_calls):
        op = a.operation_prefix("model") + str(i)
        one.reserve(s.plan.task_id, s.plan.owner_id, op, "model")
        one.reconcile(s.plan.task_id, s.plan.owner_id, op, actual_input=0, actual_output=0)
    with pytest.raises(BudgetError, match="budget_exhausted"):
        one.reserve(
            s.plan.task_id, s.plan.owner_id, a.operation_prefix("model") + "excess", "model"
        )
    two.reserve(s.plan.task_id, s.plan.owner_id, b.operation_prefix("model") + "first", "model")
    assert s.host.book.usage(s.plan.task_id, s.plan.owner_id).model_calls == a.max_model_calls + 1


@pytest.mark.asyncio
async def test_parent_cancellation_stops_already_constructed_worker_before_io(workers):
    s = workers
    worker = CoordinateSession(s.host, s.plan.assignments[0])
    s.service.store.transition_task(s.plan.task_id, s.plan.owner_id, "cancelled")
    with pytest.raises(asyncio.CancelledError):
        await worker.run()
    assert not s.captured
    assert s.host.book.usage(s.plan.task_id, s.plan.owner_id).model_calls == 0


def test_fixture_plan_cannot_dispatch_actual_provider(workers):
    s = workers
    s.runner.transport = None
    with pytest.raises(RuntimeError, match="coordinate_evidence_kind_mismatch"):
        CoordinateSession(s.host, s.plan.assignments[0])
    assert not s.captured


@pytest.mark.asyncio
async def test_resume_rechecks_stored_source_before_any_new_dispatch(workers, monkeypatch):
    from contextlib import asynccontextmanager

    from contracts.test_agent_evidence import passages

    from research_assistant.evidence import EvidenceError
    from research_assistant.storage import StorageError

    s = workers
    a = s.plan.assignments[0]
    passage = next(p for p in passages(s.service) if p.source_type == "full_text")
    s.replies.extend([[call("read_passage", {"passage_id": passage.passage_id})], [finish()]])

    class Crash(BaseException):
        pass

    class Interrupted(CoordinateSession):
        turns = 0

        @asynccontextmanager
        async def model_turn(self):
            self.turns += 1
            if self.turns == 2:
                raise Crash()
            async with super().model_turn():
                yield

    worker = Interrupted(s.host, a)
    with pytest.raises(Crash):
        await worker.run()
    snapshot = worker.worker_state.latest
    assert snapshot is not None and not snapshot.terminal

    def missing(*args, **kwargs):
        raise StorageError("source_integrity")

    monkeypatch.setattr(s.runner.store, "get_passage", missing)
    with pytest.raises(EvidenceError, match="coordinate_source_changed"):
        CoordinateSession(s.host, a, snapshot=snapshot)
    assert len(s.captured) == 1
    assert s.host.book.usage(s.plan.task_id, s.plan.owner_id).tool_attempts == 1
