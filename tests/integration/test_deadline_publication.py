"""Explicit publication rechecks owned fixture journals; no real proof or model work."""

from datetime import timedelta
from pathlib import Path

import pytest
from sqlalchemy import text
from test_public_single import (
    activated as activated,
)
from test_public_single import (
    agent_files as agent_files,
)
from test_public_single import (
    candidate as candidate,
)
from test_public_single import (
    counter_files as counter_files,
)
from test_public_single import (
    scoped as scoped,
)

from research_assistant.agent_readiness import qualification_directory
from research_assistant.budgets import BudgetLedger
from research_assistant.contracts import text_sha256
from research_assistant.single_activation import activation_path, publish_single_activation
from research_assistant.storage import StorageError, Store, _encoded

pytestmark = pytest.mark.parametrize(
    "candidate", ["findings-on-synthesis-required-gaps-v1"], indirect=True
)


@pytest.mark.asyncio
@pytest.mark.parametrize("when", ["before", "last_read"])
async def test_publication_rejects_late_journal_without_rewriting_pointer(
    activated, monkeypatch, when
):
    import research_assistant.single_activation as activation

    a = activated
    pointer = activation_path(a.c.settings)
    before = pointer.read_bytes()
    q = qualification_directory(a.c.settings, a.s.counter)
    import json

    receipt = json.loads((q / "agent-counter-active.json").read_bytes())
    result = json.loads(
        (q / "agent-counter-results" / (receipt["result_hash"] + ".json")).read_bytes()
    )
    store = Store(Path(result["record"]).parent / "state.sqlite3")
    task = store.get_task(result["task_id"], "local-agent-counter")

    def corrupt():
        with store.transaction(write=True) as con:
            row = BudgetLedger(store)._reservations(con, task.task_id)[0]
            body, digest = _encoded(
                row.model_copy(update={"reconciled_at": task.deadline_at + timedelta(seconds=1)})
            )
            con.execute(
                text(
                    "UPDATE reservations SET record=:body,record_hash=:digest "
                    "WHERE task_id=:task AND operation_id=:op"
                ),
                dict(body=body, digest=digest, task=task.task_id, op=row.operation_id),
            )

    if when == "before":
        corrupt()
    else:
        original = activation._read_refs
        reads = []

        def last_read(*args):
            raw = original(*args)
            reads.append(1)
            if len(reads) == 2:
                corrupt()
            return raw

        monkeypatch.setattr(activation, "_read_refs", last_read)
    with pytest.raises(StorageError, match="single_mode_not_ready"):
        publish_single_activation(
            a.c.settings, a.s.scope, a.record, text_sha256(a.record.read_text())
        )
    assert pointer.read_bytes() == before
    assert BudgetLedger(store).usage(task.task_id, task.owner_id).unresolved == 0
