"""Candidate-only qualification fixtures; never a research or actual-model pass."""

import importlib.util
import json
import sys
from pathlib import Path

import pytest
from integration.test_fixed_policy_qualification import module as module
from integration.test_fixed_policy_qualification import responder
from integration.test_fixed_policy_qualification import setup as setup


@pytest.fixture
def candidate(setup):
    old, counter, old_decl = setup
    path = Path(__file__).resolve().parents[2] / "scripts/fixed_policy_candidate.py"
    spec = importlib.util.spec_from_file_location("candidate_policy_fixture", path)
    m = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = m
    spec.loader.exec_module(m)
    plan = m.make_plan(
        old_decl.settings,
        counter,
        old_decl.expected_identity,
        invocation="fixture-candidate",
        evidence_kind="fixture",
        user_message="finish it",
    )
    return m, plan, counter


@pytest.mark.asyncio
async def test_two_candidate_calls_pass_and_reject_replay_and_actual_proof(candidate):
    m, plan, counter = candidate
    calls, transport = responder()
    result = await m.execute(plan, counter, transport=transport)
    assert result.status == "passed" and len(calls) == 2
    assert all(
        m.LEGACY.CONTRACT.PROPOSER.POLICY_ADDITION
        in json.loads(r.content)["messages"][0]["content"]
        for r in calls
    )
    assert m.audit(plan, counter)["model_calls"] == 2
    with pytest.raises(ValueError, match="actual"):
        m.actual_proof(plan, counter)
    with pytest.raises(FileExistsError):
        await m.execute(plan, counter, transport=transport)
    assert len(calls) == 2


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "fault", ["criterion", "unknown", "overrun", "citation", "private", "provider"]
)
async def test_failure_stops_empty_and_keeps_original_usage(candidate, fault):
    m, plan, counter = candidate
    calls, transport = responder(fault)
    result = await m.execute(plan, counter, transport=transport)
    assert result.status == "failed" and len(calls) == 1
    assert result.cases[1].status == "unstarted"
    if fault == "unknown":
        assert result.cases[0].usage.unresolved == 1
        assert result.cases[0].usage.output_tokens == 2048
    elif fault == "provider":
        assert result.cases[0].usage.input_tokens == 123
        assert result.cases[0].usage.output_tokens == 9
    with pytest.raises(ValueError):
        m.audit(plan, counter)


@pytest.mark.asyncio
@pytest.mark.parametrize("fault", ["code", "policy", "profile", "actual"])
async def test_changed_or_fixture_impersonated_plan_cannot_start(candidate, fault):
    m, plan, counter = candidate
    changed = plan.model_copy(
        update={
            "code": {"runtime_hash": "0" * 64},
            "policy": {"policy_hash": "0" * 64},
            "profile": {"profile_hash": "0" * 64},
            "actual": {"evidence_kind": "actual"},
        }[fault]
    )
    calls, transport = responder()
    with pytest.raises(ValueError):
        await m.execute(changed, counter, transport=transport)
    assert not calls and not m.directory(plan).exists()


@pytest.mark.asyncio
async def test_audit_is_passive_and_tampered_observation_rejected(candidate):
    m, plan, counter = candidate
    _, transport = responder()
    await m.execute(plan, counter, transport=transport)
    output = m.directory(plan)
    before = {p.name: p.read_bytes() for p in output.iterdir()}
    m.audit(plan, counter)
    assert before == {p.name: p.read_bytes() for p in output.iterdir()}
    p = output / "positive-candidate.json"
    obj = json.loads(p.read_text())
    obj["actual_output"] += 1
    p.write_text(json.dumps(obj))
    with pytest.raises(ValueError):
        m.audit(plan, counter)


def test_check_is_passive_and_new_plan_rejected_by_old_boundary(candidate):
    m, plan, counter = candidate
    assert m.check(plan, counter)["research_execution_authorized"] is False
    assert not m.directory(plan).exists()
    with pytest.raises(ValueError):
        m.LEGACY.checked_record(m.LEGACY.Declaration, m.canonical_json(plan).encode())


@pytest.mark.asyncio
@pytest.mark.parametrize("fault", ["cancel", "deadline", "profile"])
async def test_inflight_guard_stops_and_retains_observed_counts(candidate, monkeypatch, fault):
    import httpx

    m, plan, counter = candidate
    calls, base = responder()
    original = m.generate
    ledgers = []

    async def capture(*args, **kwargs):
        ledgers.append(args[4])
        return await original(*args, **kwargs)

    monkeypatch.setattr(m, "generate", capture)

    async def respond(request):
        response = await base.handle_async_request(request)
        if request.url.path == "/api/chat":
            ledger = ledgers[0]
            pair = m.LEGACY.build_pair(plan, counter, "positive", m.LEGACY.START)
            root = ledger.store.get_task(pair.identity.root_id, m.OWNER)
            if fault == "cancel":
                ledger.store.transition_task(root.task_id, m.OWNER, "cancelled")
            elif fault == "deadline":
                ledger.clock = lambda: root.deadline_at
            else:
                monkeypatch.setattr(counter, "profile_hash", "f" * 64)
        return response

    result = await m.execute(plan, counter, transport=httpx.MockTransport(respond))
    assert result.status == "failed" and len(calls) == 1
    assert result.cases[0].usage.input_tokens == 100 and result.cases[0].usage.output_tokens == 40
    assert result.cases[1].status == "unstarted"


@pytest.mark.asyncio
async def test_coroutine_cancellation_retains_unknown_usage(candidate):
    import asyncio

    import httpx

    m, plan, counter = candidate
    _, base = responder()

    async def respond(request):
        if request.url.path == "/api/chat":
            raise asyncio.CancelledError
        return await base.handle_async_request(request)

    with pytest.raises(asyncio.CancelledError):
        await m.execute(plan, counter, transport=httpx.MockTransport(respond))
    result = m.checked_record(m.CandidateResult, (m.directory(plan) / "result.json").read_bytes())
    assert result.cases[0].usage.unresolved == 1 and result.cases[0].usage.output_tokens == 2048
    assert result.cases[1].status == "unstarted"


@pytest.mark.asyncio
async def test_rehashed_journal_changed_usage_is_independently_rejected(candidate):
    from sqlalchemy import text

    from research_assistant.storage import _encoded

    m, plan, counter = candidate
    _, transport = responder()
    await m.execute(plan, counter, transport=transport)
    output = m.directory(plan)
    store = m.Store(output / "state.sqlite3")
    pair = m.checked_record(m.LEGACY.PolicyPair, (output / "positive-pair.json").read_bytes())
    ledger = m.BudgetLedger(store)
    with store.transaction() as connection:
        reservation = ledger._reservations(connection, pair.identity.root_id)[0]
    body, digest = _encoded(reservation.model_copy(update={"actual_output": 41}))
    with store.transaction(write=True) as connection:
        connection.execute(
            text("UPDATE reservations SET record=:r,record_hash=:h WHERE task_id=:t"),
            {"r": body, "h": digest, "t": pair.identity.root_id},
        )
    result = json.loads((output / "result.json").read_text())
    result["journal_hash"] = m.LEGACY.digest(output / "state.sqlite3")
    (output / "result.json").write_text(json.dumps(result))
    with pytest.raises(ValueError):
        m.audit(plan, counter)
