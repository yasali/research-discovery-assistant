"""A genuine child-process exit must not erase a committed reservation."""

import subprocess
import sys
from pathlib import Path

import pytest

from research_assistant.budgets import BudgetError, BudgetLedger
from research_assistant.contracts import CorpusManifest, Passage, TaskRecord
from research_assistant.storage import Store, migrate


def test_abrupt_process_exit_preserves_spend_and_original_deadline(
    tmp_path: Path,
    sample_corpus: tuple[CorpusManifest, tuple[Passage, ...], dict[str, bytes]],
    sample_task: TaskRecord,
) -> None:
    path = tmp_path / "state.sqlite3"
    migrate(path)
    store = Store(path)
    manifest, passages, data = sample_corpus
    store.publish_corpus(manifest, passages, lambda source: data[source.source_id])
    store.create_task(sample_task)
    store.transition_task("task:1", "owner:1", "running")
    script = """
import os, sys
from pathlib import Path
from research_assistant.storage import Store
from research_assistant.budgets import BudgetLedger
ledger = BudgetLedger(Store(Path(sys.argv[1])))
ledger.reserve(
    'task:1', 'owner:1', 'operation:crashed', 'model', input_tokens=150, output_tokens=60
)
os._exit(23)
"""
    result = subprocess.run(
        [sys.executable, "-c", script, str(path)], cwd=tmp_path, timeout=15, check=False
    )
    assert result.returncode == 23
    reopened = BudgetLedger(Store(path))
    usage = reopened.usage("task:1", "owner:1")
    assert (usage.model_calls, usage.input_tokens, usage.output_tokens, usage.unresolved) == (
        1,
        150,
        60,
        1,
    )
    recreated = reopened.store.create_task(sample_task)
    assert recreated.deadline_at == sample_task.deadline_at
    assert recreated.status == "running"
    with pytest.raises(BudgetError, match="operation_already_reserved"):
        reopened.reserve(
            "task:1", "owner:1", "operation:crashed", "model", input_tokens=150, output_tokens=60
        )
