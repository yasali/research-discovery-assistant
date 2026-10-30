"""Single-root contention and explicit retry eligibility; no model or source IO."""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from test_budgets import ledger

from research_assistant.budgets import BudgetError, BudgetLedger
from research_assistant.contracts import RootLimits, TaskRecord
from research_assistant.storage import Store


def single(sample_task):
    return TaskRecord.model_validate(
        sample_task.model_dump()
        | {
            "request": sample_task.request.model_copy(update={"mode": "single"}),
            "workflow_version": "single-v1",
        }
    )


@pytest.mark.parametrize("axis", ["model", "tool", "input", "output"])
def test_competing_single_root_connections_cannot_spend_the_last_unit_twice(
    tmp_path, sample_corpus, sample_task, axis
):
    limits = RootLimits(
        **{
            "model": {"max_model_calls": 1},
            "tool": {"max_tool_attempts": 1},
            "input": {"max_input_tokens": 10},
            "output": {"max_output_tokens": 10},
        }[axis]
    )
    book = ledger(tmp_path / "state.sqlite3", sample_corpus, single(sample_task), limits)
    barrier = Barrier(8)

    def compete(i):
        independent = BudgetLedger(Store(book.store.path))
        barrier.wait(timeout=3)
        try:
            independent.reserve(
                "task:1",
                "owner:1",
                f"op:{i}",
                "tool" if axis == "tool" else "model",
                input_tokens=0 if axis == "tool" else 10,
                output_tokens=0 if axis == "tool" else 10,
            )
            return "accepted"
        except BudgetError as error:
            return error.code

    with ThreadPoolExecutor(max_workers=8) as workers:
        results = list(workers.map(compete, range(8)))
    assert results.count("accepted") == 1 and results.count("budget_exhausted") == 7
    usage = book.usage("task:1", "owner:1")
    assert usage.tool_attempts + usage.model_calls == 1 and usage.unresolved == 1


@pytest.mark.parametrize("kind", ["tool", "model"])
def test_only_one_explicit_retry_child_can_win_and_it_remains_charged(
    tmp_path, sample_corpus, sample_task, kind
):
    book = ledger(tmp_path / "state.sqlite3", sample_corpus, single(sample_task))
    book.reserve(
        "task:1",
        "owner:1",
        "op:parent",
        kind,
        input_tokens=0 if kind == "tool" else 10,
        output_tokens=0 if kind == "tool" else 10,
    )
    book.reconcile(
        "task:1",
        "owner:1",
        "op:parent",
        actual_input=0 if kind == "tool" else 5,
        actual_output=0 if kind == "tool" else 5,
        outcome="retryable_error",
    )
    barrier = Barrier(8)

    def compete(i):
        independent = BudgetLedger(Store(book.store.path))
        barrier.wait(timeout=3)
        try:
            independent.reserve(
                "task:1",
                "owner:1",
                f"op:child:{i}",
                kind,
                retry_of="op:parent",
                input_tokens=0 if kind == "tool" else 10,
                output_tokens=0 if kind == "tool" else 10,
            )
            return f"op:child:{i}"
        except BudgetError as error:
            return error.code

    with ThreadPoolExecutor(max_workers=8) as workers:
        results = list(workers.map(compete, range(8)))
    children = [r for r in results if r.startswith("op:child:")]
    assert len(children) == 1 and results.count("retry_not_permitted") == 7
    book.reconcile(
        "task:1", "owner:1", children[0], actual_input=0, actual_output=0, outcome="retryable_error"
    )
    with pytest.raises(BudgetError, match="retry_not_permitted"):
        book.reserve("task:1", "owner:1", "op:grandchild", kind, retry_of=children[0])
    usage = book.usage("task:1", "owner:1")
    assert usage.tool_attempts + usage.model_calls == 2


@pytest.mark.parametrize("state", ["reserved", "uncertain", "partially_known"])
def test_unknown_model_consumption_is_not_an_eligible_retry(
    tmp_path, sample_corpus, sample_task, state
):
    book = ledger(tmp_path / "state.sqlite3", sample_corpus, single(sample_task))
    book.reserve("task:1", "owner:1", "op:unknown", "model", input_tokens=100, output_tokens=50)
    if state != "reserved":
        book.reconcile(
            "task:1",
            "owner:1",
            "op:unknown",
            actual_input=25 if state == "partially_known" else None,
            outcome="retryable_error",
        )
    before = book.usage("task:1", "owner:1")
    with pytest.raises(BudgetError, match="retry_not_permitted"):
        BudgetLedger(Store(book.store.path)).reserve(
            "task:1",
            "owner:1",
            "op:resend",
            "model",
            input_tokens=100,
            output_tokens=50,
            retry_of="op:unknown",
        )
    assert book.usage("task:1", "owner:1") == before


def test_cancelled_root_denies_all_contenders_before_new_reservations(
    tmp_path, sample_corpus, sample_task
):
    book = ledger(tmp_path / "state.sqlite3", sample_corpus, single(sample_task))
    book.store.transition_task("task:1", "owner:1", "cancelled")
    barrier = Barrier(8)

    def compete(i):
        barrier.wait(timeout=3)
        with pytest.raises(BudgetError, match="task_inactive"):
            BudgetLedger(Store(book.store.path)).reserve(
                "task:1", "owner:1", f"op:{i}", "model", input_tokens=10, output_tokens=10
            )

    with ThreadPoolExecutor(max_workers=8) as workers:
        list(workers.map(compete, range(8)))
    assert book.usage("task:1", "owner:1").model_calls == 0


@pytest.mark.parametrize("kind", ["tool", "model"])
@pytest.mark.parametrize("reason", ["zero_retry", "success", "fatal", "root_cap"])
def test_explicit_retry_cannot_bypass_outcome_policy_or_root_cap(
    tmp_path, sample_corpus, sample_task, kind, reason
):
    limits = RootLimits(
        max_retries_per_operation=0 if reason == "zero_retry" else 1,
        max_tool_attempts=1 if reason == "root_cap" and kind == "tool" else 12,
        max_model_calls=1 if reason == "root_cap" and kind == "model" else 10,
    )
    book = ledger(tmp_path / "state.sqlite3", sample_corpus, single(sample_task), limits)
    book.reserve(
        "task:1",
        "owner:1",
        "op:parent",
        kind,
        input_tokens=0 if kind == "tool" else 10,
        output_tokens=0 if kind == "tool" else 10,
    )
    book.reconcile(
        "task:1",
        "owner:1",
        "op:parent",
        actual_input=0,
        actual_output=0,
        outcome="ok"
        if reason == "success"
        else "fatal_error"
        if reason == "fatal"
        else "retryable_error",
    )
    before = book.usage("task:1", "owner:1")
    with pytest.raises(
        BudgetError, match="budget_exhausted" if reason == "root_cap" else "retry_not_permitted"
    ):
        BudgetLedger(Store(book.store.path)).reserve(
            "task:1", "owner:1", "op:child", kind, retry_of="op:parent"
        )
    assert book.usage("task:1", "owner:1") == before


def test_cancellation_and_admission_have_one_atomic_journal_order(
    tmp_path, sample_corpus, sample_task
):
    from sqlalchemy import text

    book = ledger(tmp_path / "state.sqlite3", sample_corpus, single(sample_task))
    barrier = Barrier(2)

    def compete(cancel):
        local = Store(book.store.path)
        barrier.wait(timeout=3)
        if cancel:
            local.transition_task("task:1", "owner:1", "cancelled")
            return "cancelled"
        try:
            BudgetLedger(local).reserve(
                "task:1", "owner:1", "op:race", "model", input_tokens=10, output_tokens=10
            )
            return "accepted"
        except BudgetError as error:
            return error.code

    with ThreadPoolExecutor(max_workers=2) as workers:
        results = list(workers.map(compete, [False, True]))
    assert "cancelled" in results and any(r in results for r in ["accepted", "task_inactive"])
    with book.store.transaction() as connection:
        events = (
            connection.execute(
                text("SELECT kind FROM task_events WHERE task_id='task:1' ORDER BY event_id")
            )
            .scalars()
            .all()
        )
    if "accepted" in results:
        assert events.index("reserved:model") < events.index("cancelled")
    else:
        assert "reserved:model" not in events
    assert book.store.get_task("task:1", "owner:1").status == "cancelled"
