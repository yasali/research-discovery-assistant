"""Root-resource contention and conservative failure/recovery checks."""

from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from pathlib import Path

import pytest

from research_assistant.budgets import BudgetError, BudgetLedger
from research_assistant.contracts import CorpusManifest, Passage, RootLimits, TaskRecord
from research_assistant.storage import Store, migrate

CorpusFixture = tuple[CorpusManifest, tuple[Passage, ...], dict[str, bytes]]


def ledger(
    path: Path, fixture: CorpusFixture, task: TaskRecord, limits: RootLimits | None = None
) -> BudgetLedger:
    migrate(path)
    store = Store(path)
    manifest, passages, sources = fixture
    store.publish_corpus(manifest, passages, lambda item: sources[item.source_id])
    if limits is not None:
        task = TaskRecord.model_validate(task.model_dump() | {"limits": limits})
    store.create_task(task)
    store.transition_task(task.task_id, task.owner_id, "running")
    return BudgetLedger(store)


def test_only_one_caller_can_reserve_the_last_unit(
    tmp_path: Path, sample_corpus: CorpusFixture, sample_task: TaskRecord
) -> None:
    book = ledger(
        tmp_path / "state.sqlite3", sample_corpus, sample_task, RootLimits(max_tool_attempts=1)
    )

    def compete(index: int) -> str:
        independent = BudgetLedger(Store(book.store.path))
        try:
            independent.reserve("task:1", "owner:1", f"operation:{index}", "tool")
            return "accepted"
        except BudgetError as error:
            return error.code

    with ThreadPoolExecutor(max_workers=8) as workers:
        results = list(workers.map(compete, range(8)))
    assert results.count("accepted") == 1
    assert results.count("budget_exhausted") == 7
    assert book.usage("task:1", "owner:1").tool_attempts == 1


def test_model_identity_observation_preserves_usage_and_cannot_reopen_cancelled_task(
    tmp_path: Path, sample_corpus: CorpusFixture, sample_task: TaskRecord
) -> None:
    from research_assistant.contracts import ModelIdentity

    book = ledger(tmp_path / "state.sqlite3", sample_corpus, sample_task)
    book.reserve("task:1", "owner:1", "model:1", "model", input_tokens=100, output_tokens=50)
    usage = book.usage("task:1", "owner:1")
    identity = ModelIdentity(
        model_tag="fixture-model",
        digest="0" * 64,
        runtime_version="fixture",
        template_hash="1" * 64,
        template_source="fixture",
        context_tokens=24000,
        tokenizer_model="fixture",
    )
    with pytest.raises(BudgetError, match="invalid_model_observation"):
        book.observe_model_identity("task:1", "owner:1", "missing", identity)
    book.observe_model_identity("task:1", "owner:1", "model:1", identity)
    assert book.usage("task:1", "owner:1") == usage
    book.store.transition_task("task:1", "owner:1", "cancelled")
    book.observe_model_identity("task:1", "owner:1", "model:1", identity)
    with pytest.raises(BudgetError, match="model_observation_conflict"):
        book.observe_model_identity(
            "task:1", "owner:1", "model:1", identity.model_copy(update={"digest": "2" * 64})
        )
    with pytest.raises(BudgetError, match="task_inactive"):
        book.reserve("task:1", "owner:1", "model:2", "model")
    assert book.usage("task:1", "owner:1") == usage


def test_unknown_usage_survives_restart_then_reconciles_once(
    tmp_path: Path, sample_corpus: CorpusFixture, sample_task: TaskRecord
) -> None:
    book = ledger(tmp_path / "state.sqlite3", sample_corpus, sample_task)
    book.reserve("task:1", "owner:1", "operation:1", "model", input_tokens=100, output_tokens=50)
    book = BudgetLedger(Store(book.store.path))
    usage = book.usage("task:1", "owner:1")
    assert (usage.model_calls, usage.input_tokens, usage.output_tokens) == (1, 100, 50)
    book.reconcile("task:1", "owner:1", "operation:1", outcome="fatal_error")
    assert book.usage("task:1", "owner:1").unresolved == 1
    book.reconcile(
        "task:1", "owner:1", "operation:1", actual_input=80, actual_output=20, outcome="fatal_error"
    )
    book.reconcile(
        "task:1", "owner:1", "operation:1", actual_input=80, actual_output=20, outcome="fatal_error"
    )
    usage = book.usage("task:1", "owner:1")
    assert (usage.model_calls, usage.input_tokens, usage.output_tokens, usage.unresolved) == (
        1,
        80,
        20,
        0,
    )
    with pytest.raises(BudgetError, match="operation_already_reserved"):
        book.reserve(
            "task:1", "owner:1", "operation:1", "model", input_tokens=100, output_tokens=50
        )


def test_retry_is_counted_and_cannot_be_forked_or_repeated(
    tmp_path: Path, sample_corpus: CorpusFixture, sample_task: TaskRecord
) -> None:
    book = ledger(tmp_path / "state.sqlite3", sample_corpus, sample_task)
    book.reserve("task:1", "owner:1", "operation:1", "tool")
    with pytest.raises(BudgetError, match="retry_not_permitted"):
        book.reserve("task:1", "owner:1", "operation:2", "tool", retry_of="operation:1")
    book.reconcile("task:1", "owner:1", "operation:1", outcome="retryable_error")
    book.reserve("task:1", "owner:1", "operation:2", "tool", retry_of="operation:1")
    book.reconcile("task:1", "owner:1", "operation:2", outcome="retryable_error")
    for parent in ["operation:1", "operation:2"]:
        with pytest.raises(BudgetError, match="retry_not_permitted"):
            book.reserve("task:1", "owner:1", "operation:3", "tool", retry_of=parent)
    assert book.usage("task:1", "owner:1").tool_attempts == 2


def test_cancel_stops_reservations_but_late_usage_is_still_charged(
    tmp_path: Path, sample_corpus: CorpusFixture, sample_task: TaskRecord
) -> None:
    book = ledger(tmp_path / "state.sqlite3", sample_corpus, sample_task)
    book.reserve("task:1", "owner:1", "operation:1", "model", input_tokens=100, output_tokens=20)
    book.store.transition_task("task:1", "owner:1", "cancelled")
    with pytest.raises(BudgetError, match="task_inactive"):
        book.reserve("task:1", "owner:1", "operation:2", "tool")
    book.reconcile("task:1", "owner:1", "operation:1", actual_input=90, actual_output=10)
    assert book.usage("task:1", "owner:1").model_calls == 1
    assert book.store.get_task("task:1", "owner:1").status == "cancelled"


def test_reopened_ledger_does_not_reset_deadline(
    tmp_path: Path, sample_corpus: CorpusFixture, sample_task: TaskRecord
) -> None:
    book = ledger(tmp_path / "state.sqlite3", sample_corpus, sample_task)
    restarted = BudgetLedger(
        Store(book.store.path), clock=lambda: sample_task.deadline_at + timedelta(seconds=1)
    )
    with pytest.raises(BudgetError, match="deadline_exhausted"):
        restarted.reserve("task:1", "owner:1", "operation:1", "tool")
    assert restarted.usage("task:1", "owner:1").tool_attempts == 0


def test_actual_overrun_is_persisted_before_error_and_stops_further_work(
    tmp_path: Path, sample_corpus: CorpusFixture, sample_task: TaskRecord
) -> None:
    book = ledger(tmp_path / "state.sqlite3", sample_corpus, sample_task)
    book.reserve("task:1", "owner:1", "operation:1", "model", input_tokens=10, output_tokens=10)
    with pytest.raises(BudgetError, match="usage_overrun"):
        book.reconcile("task:1", "owner:1", "operation:1", actual_input=20, actual_output=10)
    assert book.usage("task:1", "owner:1").input_tokens == 20
    assert book.store.get_task("task:1", "owner:1").status == "failed"
    with pytest.raises(BudgetError, match="task_inactive"):
        book.reserve("task:1", "owner:1", "operation:2", "tool")


def test_caps_and_reconciliation_conflicts_fail_without_rewriting_usage(
    tmp_path: Path, sample_corpus: CorpusFixture, sample_task: TaskRecord
) -> None:
    limits = RootLimits(max_model_calls=1, max_input_tokens=100, max_output_tokens=20)
    book = ledger(tmp_path / "state.sqlite3", sample_corpus, sample_task, limits)
    for inputs, outputs in [(101, 10), (10, 21)]:
        with pytest.raises(BudgetError, match="budget_exhausted"):
            book.reserve(
                "task:1",
                "owner:1",
                "operation:denied",
                "model",
                input_tokens=inputs,
                output_tokens=outputs,
            )
    book.reserve("task:1", "owner:1", "operation:1", "model", input_tokens=100, output_tokens=20)
    book.reconcile("task:1", "owner:1", "operation:1", actual_input=50, actual_output=10)
    with pytest.raises(BudgetError, match="reconciliation_conflict"):
        book.reconcile("task:1", "owner:1", "operation:1", actual_input=0, actual_output=0)
    with pytest.raises(BudgetError, match="budget_exhausted"):
        book.reserve("task:1", "owner:1", "operation:2", "model", input_tokens=1, output_tokens=1)
    assert book.usage("task:1", "owner:1").input_tokens == 50


def test_cumulative_tokens_include_every_reserved_prompt(
    tmp_path: Path, sample_corpus: CorpusFixture, sample_task: TaskRecord
) -> None:
    limits = RootLimits(max_input_tokens=100, max_output_tokens=40)
    book = ledger(tmp_path / "state.sqlite3", sample_corpus, sample_task, limits)
    book.reserve("task:1", "owner:1", "operation:1", "model", input_tokens=60, output_tokens=20)
    book.reconcile("task:1", "owner:1", "operation:1", actual_input=40, actual_output=10)
    with pytest.raises(BudgetError, match="budget_exhausted"):
        book.reserve("task:1", "owner:1", "operation:2", "model", input_tokens=61, output_tokens=20)
    book.reserve("task:1", "owner:1", "operation:2", "model", input_tokens=60, output_tokens=20)
    assert book.usage("task:1", "owner:1").input_tokens == 100


def test_monotonic_elapsed_time_cannot_be_reset_by_a_backward_wall_clock(
    tmp_path: Path, sample_corpus: CorpusFixture, sample_task: TaskRecord
) -> None:
    original = ledger(tmp_path / "state.sqlite3", sample_corpus, sample_task)
    ticks = [0.0]
    book = BudgetLedger(
        original.store, clock=lambda: sample_task.created_at, monotonic=lambda: ticks[0]
    )
    ticks[0] = 121.0
    with pytest.raises(BudgetError, match="deadline_exhausted"):
        book.reserve("task:1", "owner:1", "operation:1", "tool")
