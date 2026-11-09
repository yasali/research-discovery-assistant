"""Independent Coordinate contracts and byte-compatible legacy schema boundaries."""

import hashlib
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from pydantic import TypeAdapter, ValidationError

from research_assistant.agent_evidence import InvestigationResult
from research_assistant.agent_state import InvestigationCheckpoint
from research_assistant.contracts import (
    ResearchInput,
    ResearchReport,
    ResearchRequest,
    RootLimits,
    TaskRecord,
    canonical_json,
)
from research_assistant.coordinate_contracts import (
    CoordinateCheckpoint,
    CoordinatePlan,
    CoordinateSubmission,
    WorkerSlot,
    WorkerSnapshot,
    owns_operation,
)
from research_assistant.tracing import PortableRunBundle, RunProvenance


@pytest.fixture
def plan():
    return CoordinatePlan(
        submission=CoordinateSubmission(
            question="Compare registered evaluation methods.",
            corpus_id="corpus:fixture",
            worker_count=3,
        ),
        task_id="coordinate-task:fixture",
        owner_id="owner:fixture",
        created_at=datetime(2026, 11, 9, tzinfo=UTC),
        deadline_at=datetime(2026, 11, 9, tzinfo=UTC) + timedelta(seconds=120),
        corpus_hash="a" * 64,
        code_hash="b" * 64,
        lock_hash="c" * 64,
        settings_hash="d" * 64,
        native_proof_hash="e" * 64,
        evidence_kind="fixture",
        limits=RootLimits(),
    )


def test_legacy_schemas_unchanged():
    items = {
        c.__name__: c.model_json_schema()
        for c in [
            ResearchRequest,
            TaskRecord,
            ResearchReport,
            RunProvenance,
            PortableRunBundle,
            InvestigationResult,
            InvestigationCheckpoint,
        ]
    }
    items["ResearchInput"] = TypeAdapter(ResearchInput).json_schema()
    observed = {
        n: hashlib.sha256(json.dumps(s, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        for n, s in items.items()
    }
    expected = json.loads(
        (Path(__file__).parents[1] / "fixtures/coordinate_legacy_schemas.json").read_text()
    )
    assert observed == expected


@pytest.mark.parametrize("count", [0, 4, True, "2", 2.5])
def test_invalid_worker_count_rejected(count):
    with pytest.raises(ValidationError):
        CoordinateSubmission(question="q", corpus_id="corpus:x", worker_count=count)


@pytest.mark.parametrize(
    "field", ["owner_id", "limits", "permission", "delegate", "native_proof_hash"]
)
def test_public_input_cannot_supply_authority(field):
    with pytest.raises(ValidationError):
        CoordinateSubmission.model_validate(
            {"question": "q", "corpus_id": "corpus:x", "worker_count": 2, field: "forged"}
        )


def test_distinct_assignments_bound_to_original_root(plan):
    assert plan.root_request.mode == "single"
    assert plan.root_request.question == plan.submission.question
    jobs = plan.assignments
    assert [j.role for j in jobs] == ["methods", "results", "limitations"]
    assert len({j.request.question for j in jobs}) == 3
    for job in jobs:
        assert job.root_id == plan.task_id and job.root_request_hash == plan.root_request_hash
        assert (
            job.configuration_hash == plan.configuration_hash
            and job.corpus_hash == plan.corpus_hash
        )
        assert job.request.corpus_id == plan.root_request.corpus_id
        assert job.max_model_calls == 3 and job.max_tool_attempts == 4
        assert job.deadline_at == plan.deadline_at
        assert len(job.request.question) <= 2000
        assert job.exclusions


@pytest.mark.parametrize(
    "count,roles",
    [(1, ["overview"]), (2, ["methods", "results"]), (3, ["methods", "results", "limitations"])],
)
def test_explicit_worker_count_drives_deterministic_plan(plan, count, roles):
    plan = CoordinatePlan.model_validate(
        plan.model_dump()
        | {"submission": plan.submission.model_copy(update={"worker_count": count})}
    )
    assert [j.role for j in plan.assignments] == roles
    assert canonical_json(plan) == canonical_json(
        CoordinatePlan.model_validate_json(canonical_json(plan))
    )


@pytest.mark.parametrize(
    "change",
    [
        {"deadline_at": datetime(2026, 11, 9, tzinfo=UTC) + timedelta(seconds=121)},
        {"limits": RootLimits(max_model_calls=11)},
        {"limits": RootLimits(max_output_tokens=4096)},
    ],
)
def test_no_deadline_or_root_ceiling_widening(plan, change):
    with pytest.raises(ValidationError):
        CoordinatePlan.model_validate(plan.model_dump() | change)


def test_operation_namespace_is_private_and_preserves_producer_prefix(plan):
    a, b = plan.assignments[:2]
    operation = a.operation_prefix("model") + "unique"
    assert owns_operation(a, operation) and not owns_operation(b, operation)
    assert ("model:" + operation).startswith("model:coordinate:")
    assert not owns_operation(a, "agent:model:external")
    assert not owns_operation(a, a.operation_prefix("model").removesuffix(":"))


def test_snapshot_and_slots_cannot_swap_assignment_or_terminal_state(plan):
    a, b = plan.assignments[:2]
    result = InvestigationResult(
        evidence_kind="fixture",
        task_id=plan.task_id,
        finish=None,
        stop_code=None,
        calls=(),
        tools=(),
        usage={
            "tool_attempts": 0,
            "model_calls": 0,
            "input_tokens": 0,
            "output_tokens": 0,
            "unresolved": 0,
        },
    )
    snapshot = WorkerSnapshot(
        task_id=plan.task_id,
        owner_id=plan.owner_id,
        worker_id=a.worker_id,
        assignment_hash=a.identity_hash,
        root_hash="f" * 64,
        result=result,
        operation_ids=(),
        terminal=False,
    )
    assert snapshot.assignment_hash != b.identity_hash
    with pytest.raises(ValidationError):
        WorkerSlot(
            worker_id=a.worker_id,
            status="completed",
            snapshot_hash=snapshot.identity_hash,
            evidence_hash=None,
        )
    with pytest.raises(ValidationError):
        WorkerSlot(
            worker_id=a.worker_id,
            status="unstarted",
            snapshot_hash=snapshot.identity_hash,
            evidence_hash=None,
        )


def test_checkpoint_requires_unique_slots_matching_plan_inventory(plan):
    slots = tuple(
        WorkerSlot(
            worker_id=a.worker_id, status="unstarted", snapshot_hash=None, evidence_hash=None
        )
        for a in plan.assignments
    )
    checkpoint = CoordinateCheckpoint(
        task_id=plan.task_id,
        owner_id=plan.owner_id,
        root_hash="f" * 64,
        plan_hash=plan.identity_hash,
        reservations_hash="0" * 64,
        phase="workers",
        slots=slots,
    )
    assert len(checkpoint.slots) == 3
    with pytest.raises(ValidationError):
        CoordinateCheckpoint.model_validate(
            checkpoint.model_dump() | {"slots": (slots[0], slots[0])}
        )


def test_maximum_question_preserved_without_truncating_delegation(plan):
    submission = plan.submission.model_copy(update={"question": "q" * 1600})
    changed = CoordinatePlan.model_validate(plan.model_dump() | {"submission": submission})
    for job in changed.assignments:
        assert job.request.question.startswith("q" * 1600)
        assert len(job.request.question) <= 2000


def test_assignment_cannot_inflate_limits_or_replace_role(plan):
    a = plan.assignments[0]
    with pytest.raises(ValueError):
        plan.require_assignment(a.model_copy(update={"max_model_calls": 10}))
    with pytest.raises(ValueError):
        plan.require_assignment(a.model_copy(update={"role": "results"}))
