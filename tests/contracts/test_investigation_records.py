"""Single-mode foundations retain original root authority; no agent inference occurs."""

from datetime import timedelta

import pytest

from research_assistant.budgets import BudgetError, BudgetLedger, BudgetUsage
from research_assistant.config import Settings
from research_assistant.contracts import ResearchRequest, RootLimits, TaskRecord, canonical_json
from research_assistant.storage import StorageError, Store, migrate
from research_assistant.tracing import RunProvenance
from research_assistant.workflow import FixedWorkflow


def single_task(task):
    values = task.model_dump()
    values["request"]["mode"] = "single"
    values["workflow_version"] = "single-v1"
    return TaskRecord.model_validate(values)


def book_for(tmp_path, sample_corpus, task):
    path = tmp_path / "state.sqlite3"
    migrate(path)
    store = Store(path)
    manifest, passages, raw = sample_corpus
    store.publish_corpus(manifest, passages, lambda item: raw[item.source_id])
    store.create_task(task)
    store.claim_task(task.task_id, task.owner_id)
    return BudgetLedger(store)


def test_fixed_request_default_bytes_and_single_requires_explicit_selection():
    values = dict(question="Compare evaluation", corpus_id="corpus:1")
    fixed = ResearchRequest(**values)
    assert fixed.mode == "fixed"
    assert canonical_json(fixed) == (
        '{"corpus_id":"corpus:1","filters":{"article_types":[],"full_text_only":false,'
        '"year_from":null,"year_to":null},"mode":"fixed","question":"Compare evaluation"}'
    )
    selected = ResearchRequest(**values, mode="single")
    assert ResearchRequest.model_validate_json(canonical_json(selected)) == selected
    with pytest.raises(ValueError):
        ResearchRequest(**values, mode="coordinate")


@pytest.mark.parametrize(
    "mode,version", [("single", "fixed-v1"), ("single", "future-v2"), ("fixed", "single-v1")]
)
def test_single_workflow_cannot_be_confused_with_fixed_or_future(sample_task, mode, version):
    values = sample_task.model_dump()
    values["request"]["mode"] = mode
    values["workflow_version"] = version
    with pytest.raises(ValueError):
        TaskRecord.model_validate(values)


def test_both_supported_roots_are_explicit_and_unknown_fixed_stays_readable(sample_task):
    assert sample_task.workflow_supported
    single = single_task(sample_task)
    assert single.workflow_supported
    legacy = TaskRecord.model_validate(sample_task.model_dump() | {"workflow_version": "future-v2"})
    assert not legacy.workflow_supported


def test_single_restart_preserves_shared_spent_unknown_usage_and_ceiling(
    tmp_path, sample_corpus, sample_task
):
    values = single_task(sample_task).model_dump()
    values["limits"] = RootLimits(max_model_calls=1, max_tool_attempts=1)
    task = TaskRecord.model_validate(values)
    book = book_for(tmp_path, sample_corpus, task)
    book.reserve(
        task.task_id, task.owner_id, "model:1", "model", input_tokens=100, output_tokens=50
    )
    book.reserve(task.task_id, task.owner_id, "tool:1", "tool")
    book.reconcile(task.task_id, task.owner_id, "tool:1", outcome="ok")
    before = book.usage(task.task_id, task.owner_id)
    restarted = BudgetLedger(Store(book.store.path))
    recovered = restarted.store.recover_task(task.task_id, task.owner_id)
    assert recovered.request == task.request and recovered.workflow_version == "single-v1"
    assert (
        recovered.task_id,
        recovered.owner_id,
        recovered.created_at,
        recovered.deadline_at,
        recovered.limits,
    ) == (task.task_id, task.owner_id, task.created_at, task.deadline_at, task.limits)
    assert restarted.usage(task.task_id, task.owner_id) == before
    assert before.model_calls == 1 and before.tool_attempts == 1 and before.unresolved == 1
    with pytest.raises(BudgetError, match="budget_exhausted"):
        restarted.reserve(
            task.task_id, task.owner_id, "model:2", "model", input_tokens=1, output_tokens=1
        )
    with pytest.raises(BudgetError, match="budget_exhausted"):
        restarted.reserve(task.task_id, task.owner_id, "tool:2", "tool")
    assert restarted.usage(task.task_id, task.owner_id) == before


@pytest.mark.parametrize("state", ["cancelled", "expired", "unknown", "foreign"])
def test_single_and_unknown_recovery_gates_do_not_create_fresh_authority(
    tmp_path, sample_corpus, sample_task, state
):
    task = single_task(sample_task)
    book = book_for(tmp_path, sample_corpus, task)
    if state == "cancelled":
        book.store.transition_task(task.task_id, task.owner_id, "cancelled")
        code = "task_inactive"
    elif state == "expired":
        with book.store.transaction(write=True) as connection:
            current = book.store._task(connection, task.task_id, task.owner_id)
            expired = current.model_dump() | {
                "created_at": current.created_at - timedelta(seconds=121),
                "deadline_at": current.deadline_at - timedelta(seconds=121),
            }
            book.store._save_task(connection, TaskRecord.model_validate(expired))
        code = "deadline_exhausted"
    elif state == "unknown":
        with book.store.transaction(write=True) as connection:
            current = book.store._task(connection, task.task_id, task.owner_id)
            values = current.model_dump()
            values["request"]["mode"] = "fixed"
            values["workflow_version"] = "future-v2"
            book.store._save_task(connection, TaskRecord.model_validate(values))
        code = "checkpoint_incompatible"
    else:
        code = "task_unavailable"
    owner = "foreign" if state == "foreign" else task.owner_id
    with pytest.raises(StorageError, match=code):
        book.store.recover_task(task.task_id, owner)
    if state != "foreign":
        with pytest.raises(
            BudgetError, match="workflow_incompatible" if state == "unknown" else code
        ):
            book.reserve(task.task_id, task.owner_id, "denied", "tool")
    assert book.usage(task.task_id, task.owner_id).tool_attempts == 0


def test_fixed_runner_refuses_single_before_creating_any_storage(tmp_path):
    data = tmp_path / "absent"
    runner = FixedWorkflow(Settings(data_dir=data))
    request = ResearchRequest(question="Compare", corpus_id="corpus:missing", mode="single")
    with pytest.raises(StorageError, match="mode_not_available"):
        runner.create_task(request, "owner:1")
    assert not data.exists()


def provenance(schema, workflow):
    return RunProvenance(
        schema_version=schema,
        workflow_version=workflow,
        task_id="task:1",
        trace_id="trace:1",
        request_hash="1" * 64,
        corpus_id="corpus:1",
        corpus_hash="2" * 64,
        index_hash=None,
        code_hash="3" * 64,
        code_revision=None,
        lock_hash=None,
        configuration_hash="4" * 64,
        prompt_hash=None,
        packet_object_hash=None,
        model_response_hash=None,
        model_identity=None,
        producer_id="host:fixture",
        supplied_evidence_ids=(),
        status="partial",
        usage=BudgetUsage(
            tool_attempts=0, model_calls=0, input_tokens=0, output_tokens=0, unresolved=0
        ),
        events=(),
        errors=(),
    )


@pytest.mark.parametrize(
    "schema,workflow,valid",
    [
        ("fixed-run-v1", "fixed-v1", True),
        ("fixed-run-v2", "fixed-v1", True),
        ("single-run-v1", "single-v1", True),
        ("fixed-run-v2", "single-v1", False),
        ("single-run-v1", "fixed-v1", False),
        ("single-run-v1", "future-v2", False),
    ],
)
def test_provenance_schema_and_workflow_pairs_are_explicit(schema, workflow, valid):
    if valid:
        record = provenance(schema, workflow)
        assert RunProvenance.model_validate_json(canonical_json(record)) == record
    else:
        with pytest.raises(ValueError):
            provenance(schema, workflow)


@pytest.mark.asyncio
async def test_explicit_fixed_only_api_cannot_schedule_single(tmp_path):
    import httpx

    from research_assistant.api import create_app

    data = tmp_path / "absent"
    settings = Settings(data_dir=data)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=create_app(settings, workflow=FixedWorkflow(settings))),
        base_url="http://127.0.0.1:8002",
    ) as client:
        response = await client.post(
            "/api/tasks",
            json={"question": "Compare", "corpus_id": "corpus:missing", "mode": "single"},
        )
        assert response.status_code == 503
        assert response.json() == {"error": "mode_not_available"}
    assert not data.exists()


@pytest.mark.asyncio
async def test_fixed_runner_cannot_claim_an_explicitly_stored_single_task(
    tmp_path, sample_corpus, sample_task
):
    migrate(tmp_path / "state.sqlite3")
    store = Store(tmp_path / "state.sqlite3")
    manifest, passages, raw = sample_corpus
    store.publish_corpus(manifest, passages, lambda item: raw[item.source_id])
    task = single_task(sample_task)
    store.create_task(task)
    runner = FixedWorkflow(Settings(data_dir=tmp_path))
    with pytest.raises(StorageError, match="mode_not_available"):
        await runner.execute(task.task_id, task.owner_id)
    assert store.get_task(task.task_id, task.owner_id).status == "queued"
    assert runner.ledger.usage(task.task_id, task.owner_id).tool_attempts == 0
    assert not (tmp_path / "runs").exists()
