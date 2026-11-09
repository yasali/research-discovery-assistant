"""Real SQLite/CAS fixture state, original budgets and no model/network qualification."""

import asyncio
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest
import pytest_asyncio
from integration.test_fixed_workflow import prepared as prepared

from research_assistant.agent_evidence import InvestigationResult
from research_assistant.budgets import BudgetLedger
from research_assistant.code_identity import lock_hash, package_hash
from research_assistant.config import Settings
from research_assistant.contracts import (
    ExecutionContext,
    RootLimits,
    TaskRecord,
    canonical_json,
    text_sha256,
)
from research_assistant.coordinate_contracts import (
    WORKFLOW,
    CoordinatePlan,
    CoordinateSubmission,
    WorkerEvidence,
)
from research_assistant.coordinate_state import CoordinateState
from research_assistant.evidence import ModelComparison
from research_assistant.single_readiness import single_settings_hash
from research_assistant.storage import StorageError, Store


@pytest_asyncio.fixture
async def state(prepared):
    data, manifest = prepared
    settings = Settings(data_dir=data)
    start = datetime.now(UTC)
    plan = CoordinatePlan(
        task_id="coordinate-task:fixture",
        owner_id="owner:fixture",
        submission=CoordinateSubmission(
            question="Inspect evaluation methods.", corpus_id=manifest.corpus_id, worker_count=2
        ),
        created_at=start,
        deadline_at=start + timedelta(seconds=120),
        corpus_hash=text_sha256(canonical_json(manifest)),
        code_hash=package_hash(),
        lock_hash=lock_hash(),
        settings_hash=single_settings_hash(settings),
        native_proof_hash="a" * 64,
        evidence_kind="fixture",
        limits=RootLimits(),
    )
    task = TaskRecord(
        task_id=plan.task_id,
        owner_id=plan.owner_id,
        request=plan.root_request,
        created_at=start,
        deadline_at=plan.deadline_at,
        configuration_hash=plan.configuration_hash,
        workflow_version=WORKFLOW,
        execution_context=ExecutionContext(
            trace_id="trace:" + text_sha256(plan.task_id)[:32],
            request_hash=plan.root_request_hash,
            configuration_hash=plan.configuration_hash,
            code_hash=plan.code_hash,
            lock_hash=plan.lock_hash,
            corpus_hash=plan.corpus_hash,
            expected_model_tag=settings.model_tag,
            expected_model_digest=settings.expected_model_digest,
        ),
    )
    store = Store(data / "state.sqlite3")
    store.create_task(task)
    store.transition_task(task.task_id, task.owner_id, "running")

    def validate(p, a, s, e, records):
        p.require_assignment(a)
        assert s.assignment_hash == a.identity_hash and e.snapshot_hash == s.identity_hash
        assert e.comparison == s.result.finish and not records

    service = CoordinateState(settings, store, task, plan, validate_evidence=validate)
    return SimpleNamespace(
        data=data,
        manifest=manifest,
        plan=plan,
        task=task,
        store=store,
        service=service,
        validate=validate,
    )


def observation(s, *, finish=None, stop=None):
    return InvestigationResult(
        evidence_kind="fixture",
        task_id=s.task.task_id,
        finish=finish,
        stop_code=stop,
        calls=(),
        tools=(),
        evidence_packets=(),
        usage=BudgetLedger(s.store).usage(s.task.task_id, s.task.owner_id),
    )


def complete(s, assignment):
    finish = ModelComparison(completeness="insufficient", gaps=("Public fixture only.",))
    snapshot = s.service.save_snapshot(assignment, observation(s, finish=finish), terminal=True)
    packet = WorkerEvidence(
        task_id=s.task.task_id,
        worker_id=assignment.worker_id,
        assignment_hash=assignment.identity_hash,
        snapshot_hash=snapshot.identity_hash,
        status="completed",
        evidence_kind="fixture",
        comparison=finish,
        passages=(),
        citations=(),
        gaps=("Public fixture only.",),
        usage=snapshot.result.usage,
    )
    s.service.complete(assignment, packet)
    return packet


@pytest.mark.asyncio
async def test_constructor_passive_then_initial_pointer_and_plan_saved(state):
    s = state
    assert not s.service.base.exists()
    s.service.initialize()
    loaded = s.service.load()
    assert [slot.status for slot in loaded.slots] == ["unstarted", "unstarted"]
    assert s.store.get_task(s.task.task_id, s.task.owner_id).checkpoint_hash == loaded.identity_hash
    assert s.service.read_plan() == s.plan


@pytest.mark.asyncio
async def test_committed_completed_packet_reused_without_any_dispatch(state):
    s = state
    s.service.initialize()
    a = s.plan.assignments[0]
    packet = complete(s, a)
    recovered = CoordinateState(
        s.service.settings, s.store, s.task, s.plan, validate_evidence=s.validate
    )
    saved = recovered.load()
    assert recovered.completed(saved) == {a.worker_id: packet}
    assert recovered.pending(saved) == [s.plan.assignments[1]]
    assert BudgetLedger(s.store).usage(s.task.task_id, s.task.owner_id).model_calls == 0


@pytest.mark.asyncio
async def test_sibling_snapshots_do_not_overwrite_each_other(state):
    s = state
    s.service.initialize()
    await asyncio.gather(*(asyncio.to_thread(complete, s, a) for a in s.plan.assignments))
    saved = s.service.load()
    assert len(s.service.completed(saved)) == 2
    assert all(slot.status == "completed" for slot in saved.slots)


@pytest.mark.asyncio
async def test_conflicting_parent_pointer_fails_closed(state):
    s = state
    s.service.initialize()
    other = CoordinateState(
        s.service.settings, s.store, s.task, s.plan, validate_evidence=s.validate
    )
    other.load()
    s.service.save_snapshot(s.plan.assignments[0], observation(s), terminal=False)
    with pytest.raises(StorageError, match="coordinate_checkpoint_conflict"):
        other.save_snapshot(s.plan.assignments[1], observation(s), terminal=False)


@pytest.mark.asyncio
@pytest.mark.parametrize("outcome", ["reserved", "uncertain", "settled_unmatched"])
async def test_unmatched_or_unknown_operations_never_resume(state, outcome):
    s = state
    s.service.initialize()
    a = s.plan.assignments[0]
    ledger = BudgetLedger(s.store)
    op = a.operation_prefix("model") + "one"
    ledger.reserve(
        s.task.task_id, s.task.owner_id, op, "model", input_tokens=100, output_tokens=512
    )
    if outcome != "reserved":
        ledger.reconcile(
            s.task.task_id,
            s.task.owner_id,
            op,
            actual_input=100,
            actual_output=None if outcome == "uncertain" else 10,
            outcome="fatal_error",
        )
    with pytest.raises(StorageError, match="coordinate_unmatched_dispatch"):
        s.service.load()
    assert ledger.usage(s.task.task_id, s.task.owner_id).model_calls == 1


@pytest.mark.asyncio
async def test_orphan_objects_not_auto_adopted(state):
    s = state
    s.service.initialize()
    s.service.put(s.plan.assignments[0])
    assert s.service.completed(s.service.load()) == {}
    assert [x.status for x in s.service.load().slots] == ["unstarted", "unstarted"]


@pytest.mark.asyncio
async def test_mutated_cas_object_is_rejected(state):
    s = state
    s.service.initialize()
    packet = complete(s, s.plan.assignments[0])
    s.service.object_path(packet.identity_hash).write_text("{}")
    with pytest.raises(StorageError):
        s.service.load()


@pytest.mark.asyncio
async def test_wrong_owner_assignment_or_worker_snapshot_rejected(state):
    s = state
    s.service.initialize()
    a = s.plan.assignments[0]
    with pytest.raises((StorageError, ValueError)):
        s.service.save_snapshot(
            a.model_copy(update={"root_id": "coordinate-task:other"}),
            observation(s),
            terminal=False,
        )
    wrong = CoordinateState(
        s.service.settings,
        s.store,
        s.task.model_copy(update={"owner_id": "owner:other"}),
        s.plan,
        validate_evidence=s.validate,
    )
    with pytest.raises(StorageError):
        wrong.load()


@pytest.mark.asyncio
async def test_cancelled_root_rejects_late_worker_commit(state):
    s = state
    s.service.initialize()
    s.store.transition_task(s.task.task_id, s.task.owner_id, "cancelled")
    with pytest.raises(StorageError):
        s.service.save_snapshot(s.plan.assignments[0], observation(s), terminal=False)


@pytest.mark.asyncio
async def test_expiry_during_cas_write_rolls_back_pointer(state, monkeypatch):
    s = state
    s.service.initialize()
    before = s.store.get_task(s.task.task_id, s.task.owner_id).checkpoint_hash
    original = s.service.put

    def expire(record):
        digest = original(record)
        monkeypatch.setattr(s.service.book, "clock", lambda: s.plan.deadline_at)
        return digest

    monkeypatch.setattr(s.service, "put", expire)
    with pytest.raises(StorageError, match="deadline_exhausted"):
        s.service.save_snapshot(s.plan.assignments[0], observation(s), terminal=False)
    assert s.store.get_task(s.task.task_id, s.task.owner_id).checkpoint_hash == before


@pytest.mark.asyncio
async def test_changed_source_denies_recovery_without_rewriting_state(state, monkeypatch):
    import research_assistant.coordinate_state as module

    s = state
    s.service.initialize()
    before = s.store.get_task(s.task.task_id, s.task.owner_id).checkpoint_hash
    monkeypatch.setattr(module, "package_hash", lambda: "0" * 64)
    with pytest.raises(StorageError, match="coordinate_source_changed"):
        s.service.load()
    assert s.store.get_task(s.task.task_id, s.task.owner_id).checkpoint_hash == before


@pytest.mark.asyncio
async def test_completed_slot_is_immutable(state):
    s = state
    s.service.initialize()
    a = s.plan.assignments[0]
    packet = complete(s, a)
    assert s.service.complete(a, packet).slots[0].status == "completed"
    with pytest.raises(StorageError, match="coordinate_worker_already_terminal"):
        s.service.save_snapshot(a, observation(s), terminal=False)


@pytest.mark.asyncio
async def test_join_requires_terminal_workers_and_never_regresses_phase(state):
    s = state
    s.service.initialize()
    with pytest.raises(StorageError, match="coordinate_workers_unfinished"):
        s.service.advance("aggregate")
    for assignment in s.plan.assignments:
        complete(s, assignment)
    assert s.service.advance("aggregate").phase == "aggregate"
    terminal = s.service.advance("terminal")
    assert terminal.phase == "terminal"
    with pytest.raises(StorageError, match="coordinate_parent_phase"):
        s.service.advance("aggregate")
    assert s.service.worker_snapshot(terminal, s.plan.assignments[0]).terminal


@pytest.mark.asyncio
async def test_rehashed_cross_worker_slot_swap_is_rejected(state):
    s = state
    s.service.initialize()
    for assignment in s.plan.assignments:
        complete(s, assignment)
    saved = s.service.load()
    first, second = saved.slots
    forged = saved.model_copy(
        update={
            "slots": (
                first.model_copy(
                    update={
                        "snapshot_hash": second.snapshot_hash,
                        "evidence_hash": second.evidence_hash,
                    }
                ),
                second,
            )
        }
    )
    digest = s.service.put(forged)
    with s.store.transaction(write=True) as connection:
        task = s.store._task(connection, s.task.task_id, s.task.owner_id)
        s.store._save_task(connection, task.model_copy(update={"checkpoint_hash": digest}))
    with pytest.raises(StorageError, match="coordinate_worker_snapshot_binding"):
        s.service.load()


@pytest.mark.asyncio
async def test_changed_original_deadline_rejected(state):
    s = state
    s.service.initialize()
    with s.store.transaction(write=True) as connection:
        task = s.store._task(connection, s.task.task_id, s.task.owner_id)
        changed = task.model_copy(update={"deadline_at": task.deadline_at - timedelta(seconds=1)})
        s.store._save_task(connection, changed)
    with pytest.raises(StorageError, match="coordinate_original_root_changed"):
        s.service.load()
