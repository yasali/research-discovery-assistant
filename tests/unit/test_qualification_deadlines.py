"""Controlled wall-clock discontinuities; no actual model or qualification evidence."""

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx
import pytest
from test_agent_readiness import response_for
from test_scoped_qualifications import (
    agent_files as agent_files,
)
from test_scoped_qualifications import (
    candidate as candidate,
)
from test_scoped_qualifications import (
    counter_files as counter_files,
)
from test_scoped_qualifications import (
    counter_phase,
)
from test_scoped_qualifications import (
    scoped as scoped,
)

from research_assistant.agent_capabilities import run_capability_probes
from research_assistant.agent_readiness import smoke_agent_counter
from research_assistant.budgets import BudgetLedger

ROOT = Path(__file__).resolve().parents[2]


def wall_clock(monkeypatch):
    delta = [0]
    original = BudgetLedger.__init__

    def initialize(self, store, **kwargs):
        kwargs.update(
            clock=lambda: datetime.now(UTC) + timedelta(seconds=delta[0]), monotonic=lambda: 0.0
        )
        original(self, store, **kwargs)

    monkeypatch.setattr(BudgetLedger, "__init__", initialize)
    return delta


@pytest.mark.asyncio
@pytest.mark.parametrize("candidate", ["findings-on-synthesis-required-gaps-v1"], indirect=True)
@pytest.mark.parametrize("last", [1, 5])
async def test_counter_expiry_after_final_identity_retains_charge_and_stops(
    scoped, monkeypatch, last
):
    delta = wall_clock(monkeypatch)
    chats = []

    def serve(request):
        if request.url.path == "/api/chat":
            chats.append(request)
        elif request.url.path == "/api/tags" and len(chats) == last:
            delta[0] = 121
        return httpx.Response(200, json=response_for(request.url.path))

    c = scoped.c
    result = await smoke_agent_counter(
        c.settings,
        c.base,
        c.profile,
        qualify=True,
        finish_policy=scoped.counter.finish_policy,
        readiness_scope=scoped.scope,
        transport=httpx.MockTransport(serve),
    )
    assert result["status"] == "failed"
    assert len(chats) == result["usage"]["model_calls"] == last
    assert result["usage"]["input_tokens"] == 20 * last
    assert result["usage"]["output_tokens"] == 20 * last and result["usage"]["unresolved"] == 0
    assert result["probes"][last - 1]["error"] == "deadline_exhausted"
    assert all(p["status"] == "not_started" for p in result["probes"][last:])
    assert not result["qualification_saved"]


@pytest.mark.asyncio
@pytest.mark.parametrize("candidate", ["findings-on-synthesis-required-gaps-v1"], indirect=True)
async def test_native_expiry_after_identity_cannot_become_a_passed_qualifier(scoped, monkeypatch):
    import research_assistant.agent_capabilities as probes

    s, c = scoped, scoped.c
    await counter_phase(s)
    delta = wall_clock(monkeypatch)
    original = probes.ModelAdapter._json
    chats = []

    async def advance(self, client, method, path, **kwargs):
        result = await original(self, client, method, path, **kwargs)
        if path == "/api/chat":
            chats.append(path)
        elif path == "/api/tags" and chats:
            delta[0] = 121
        return result

    monkeypatch.setattr(probes.ModelAdapter, "_json", advance)
    result = await run_capability_probes(
        c.settings,
        c.base,
        c.profile,
        ROOT / "configs/agent-capability-probes.json",
        **(c.args | {"readiness_scope": s.scope}),
    )
    assert result["stop_code"] == "deadline_exhausted"
    assert not result["checks_passed"] and not result["native_gate_passed"]
    assert (
        result["probes"][0]["status"] == "failed"
        and result["probes"][0]["error"] == "deadline_exhausted"
    )
    assert result["usage"]["model_calls"] == len(chats) == 1 and result["usage"]["unresolved"] == 0
    assert all(p["status"] == "not_started" for p in result["probes"][1:])


@pytest.mark.asyncio
@pytest.mark.parametrize("candidate", ["findings-on-synthesis-required-gaps-v1"], indirect=True)
@pytest.mark.parametrize("last", [1, 3])
async def test_last_synthesis_probe_cannot_pass_after_post_identity_expiry(
    scoped, monkeypatch, last
):
    import research_assistant.agent_capabilities as probes
    import research_assistant.agent_capability_experiment as experiments
    from research_assistant.agent_readiness import load_agent_qualification, qualification_directory

    s, c = scoped, scoped.c
    await counter_phase(s)
    research = await run_capability_probes(
        c.settings,
        c.base,
        c.profile,
        ROOT / "configs/agent-capability-probes.json",
        **(c.args | {"readiness_scope": s.scope}),
    )
    assert research["checks_passed"]
    research.update(status="passed", evidence_kind="actual_local_model", native_gate_passed=True)
    Path(research["record"]).write_text(json.dumps(research, sort_keys=True, ensure_ascii=False))
    c.module._save(
        c.settings,
        research,
        load_agent_qualification(c.settings, s.counter).identity,
        qualification_directory(c.settings, s.counter),
    )
    loader = experiments.load_baseline
    monkeypatch.setattr(experiments, "load_baseline", lambda p, **kw: loader(p, fixture=True))
    delta = wall_clock(monkeypatch)
    original = probes.ModelAdapter._json
    chats = []

    async def advance(self, client, method, path, **kwargs):
        response = await original(self, client, method, path, **kwargs)
        if path == "/api/chat":
            chats.append(path)
        elif path == "/api/tags" and len(chats) == last:
            delta[0] = 121
        return response

    monkeypatch.setattr(probes.ModelAdapter, "_json", advance)
    result = await run_capability_probes(
        c.settings,
        c.base,
        c.profile,
        ROOT / "configs/agent-capability-probes.json",
        synthesis_only=True,
        **(c.args | {"readiness_scope": s.scope}),
    )
    assert result["stop_code"] == "deadline_exhausted" and not result["checks_passed"]
    assert (
        result["probes"][last - 1]["status"] == "failed"
        and result["probes"][last - 1]["error"] == "deadline_exhausted"
    )
    assert (
        result["usage"]["model_calls"] == len(chats) == last and result["usage"]["unresolved"] == 0
    )
    assert all(p["status"] == "not_started" for p in result["probes"][last:])


@pytest.mark.parametrize("status", ["partial", "completed"])
def test_terminal_transition_rechecks_deadline_atomically(
    tmp_path, sample_corpus, sample_task, monkeypatch, status
):
    from test_budgets import ledger

    import research_assistant.storage as storage

    book = ledger(tmp_path / "state.sqlite3", sample_corpus, sample_task)
    book.reserve(
        sample_task.task_id,
        sample_task.owner_id,
        "model:1",
        "model",
        input_tokens=30,
        output_tokens=20,
    )
    book.reconcile(
        sample_task.task_id,
        sample_task.owner_id,
        "model:1",
        actual_input=10,
        actual_output=5,
        outcome="ok",
    )
    before = book.usage(sample_task.task_id, sample_task.owner_id)
    events = book.store.task_events(sample_task.task_id, sample_task.owner_id)

    class Expired(datetime):
        @classmethod
        def now(cls, tz=None):
            return sample_task.deadline_at

    monkeypatch.setattr(storage, "datetime", Expired)
    with pytest.raises(storage.StorageError, match="deadline_exhausted"):
        book.store.transition_task(
            sample_task.task_id,
            sample_task.owner_id,
            status,
            code="counter_probe_only",
            requires_active_deadline=True,
        )
    assert book.store.get_task(sample_task.task_id, sample_task.owner_id).status == "running"
    assert book.usage(sample_task.task_id, sample_task.owner_id) == before
    assert book.store.task_events(sample_task.task_id, sample_task.owner_id) == events


@pytest.mark.asyncio
@pytest.mark.parametrize("candidate", ["findings-on-synthesis-required-gaps-v1"], indirect=True)
@pytest.mark.parametrize(
    "fault",
    [
        "none",
        "at_deadline",
        "after_deadline",
        "missing_time",
        "usage",
        "identity",
        "extended_deadline",
        "owner",
        "missing_database",
    ],
)
async def test_scoped_reader_independently_checks_owned_original_journal(scoped, fault):
    from sqlalchemy import text

    from research_assistant.adapters.model import ModelError
    from research_assistant.agent_readiness import load_agent_qualification
    from research_assistant.contracts import canonical_json, text_sha256
    from research_assistant.storage import Store, _encoded

    s = scoped
    result = await counter_phase(s)
    directory = Path(result["record"]).parent
    store = Store(directory / "state.sqlite3")
    task = store.get_task(result["task_id"], "local-agent-counter")
    if fault == "missing_database":
        store.path.unlink()
    elif fault in ("extended_deadline", "owner"):
        with store.transaction(write=True) as con:
            changed = task.model_copy(
                update={"deadline_at": task.deadline_at + timedelta(seconds=120)}
                if fault == "extended_deadline"
                else {"owner_id": "other-owner"}
            )
            body = canonical_json(changed)
            digest = text_sha256(body)
            con.execute(
                text("UPDATE tasks SET record=:body,record_hash=:digest WHERE task_id=:task"),
                dict(body=body, digest=digest, task=task.task_id),
            )
    elif fault != "none":
        with store.transaction(write=True) as con:
            row = BudgetLedger(store)._reservations(con, task.task_id)[0]
            updates = (
                {"reconciled_at": task.deadline_at + timedelta(seconds=fault == "after_deadline")}
                if fault in ("at_deadline", "after_deadline")
                else {"reconciled_at": None}
                if fault == "missing_time"
                else {"actual_input": row.actual_input + 1}
                if fault == "usage"
                else {"model_identity": row.model_identity.model_copy(update={"digest": "1" * 64})}
            )
            body, digest = _encoded(row.model_copy(update=updates))
            con.execute(
                text(
                    "UPDATE reservations SET record=:body,record_hash=:digest "
                    "WHERE task_id=:task AND operation_id=:op"
                ),
                dict(body=body, digest=digest, task=task.task_id, op=row.operation_id),
            )
    if fault == "none":
        assert load_agent_qualification(s.c.settings, s.counter).passed
    else:
        with pytest.raises(ModelError, match="agent_counter_not_qualified"):
            load_agent_qualification(s.c.settings, s.counter)
    if fault == "missing_database":
        assert not store.path.exists()


@pytest.mark.asyncio
@pytest.mark.parametrize("candidate", ["findings-on-synthesis-required-gaps-v1"], indirect=True)
@pytest.mark.parametrize("fault", ["unknown", "cancelled"])
async def test_expiry_retains_uncertain_charge_and_cancellation(scoped, monkeypatch, fault):
    import asyncio

    s, c = scoped, scoped.c
    delta = wall_clock(monkeypatch)
    chats = []

    def serve(request):
        body = response_for(request.url.path)
        if request.url.path == "/api/chat":
            chats.append(request)
            delta[0] = 121
            if fault == "cancelled":
                raise asyncio.CancelledError()
            body.pop("eval_count")
        return httpx.Response(200, json=body)

    result = await smoke_agent_counter(
        c.settings,
        c.base,
        c.profile,
        qualify=True,
        finish_policy=s.counter.finish_policy,
        readiness_scope=s.scope,
        transport=httpx.MockTransport(serve),
    )
    assert len(chats) == result["usage"]["model_calls"] == 1 and result["usage"]["unresolved"] == 1
    assert result["usage"]["input_tokens"] > 0 and result["usage"]["output_tokens"] == 128
    assert result["status"] == ("cancelled" if fault == "cancelled" else "failed")
    assert not result["qualification_saved"] and all(
        p["status"] == "not_started" for p in result["probes"][1:]
    )
