"""Public synthetic protocol fixtures; no actual qualification or research acceptance."""

import importlib.util
import json
import sys
from pathlib import Path

import httpx
import pytest
from integration.test_fixed_workflow import Counter

from research_assistant.config import Settings
from research_assistant.contracts import ModelIdentity

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def module():
    spec = importlib.util.spec_from_file_location(
        "private_policy_qualification_fixture", ROOT / "scripts/fixed_policy_qualification.py"
    )
    m = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = m
    spec.loader.exec_module(m)
    return m


@pytest.fixture
def setup(module, tmp_path):
    m = module
    counter = Counter()
    settings = Settings(
        data_dir=tmp_path,
        model_tag=counter.model_tag,
        expected_model_digest=counter.expected_digest,
    )
    identity = ModelIdentity(
        model_tag=counter.model_tag,
        digest=counter.expected_digest,
        runtime_version=counter.runtime_version,
        template_hash=counter.template_hash,
        template_source="gguf_chat_template",
        context_tokens=262144,
        tokenizer_model="gpt2",
    )
    decl = m.declaration(settings, counter, identity, invocation="fixture-one", kind="fixture")
    return m, counter, decl


def responder(fault=None):
    calls = []

    def respond(req):
        path = req.url.path
        if path == "/api/version":
            body = {"version": "0.40.11"}
        elif path == "/api/tags":
            body = {"models": [{"name": "fixture-model", "digest": "0" * 64}]}
        elif path == "/api/show":
            body = {
                "template": "fixture-template",
                "template_source": "gguf_chat_template",
                "capabilities": ["completion"],
                "model_info": {"tokenizer.ggml.model": "gpt2", "qwen3.context_length": 262144},
            }
        else:
            calls.append(req)
            packet = json.loads(json.loads(req.content)["messages"][1]["content"])
            passages = packet["passages"]
            content = {"completeness": "insufficient", "gaps": ["No observations supplied."]}
            if passages:
                content = {
                    "completeness": "partial",
                    "findings": [
                        {
                            "claim": "7 widgets recorded.",
                            "evidence_ids": [passages[0]["passage_id"]],
                            "level": "metadata",
                        }
                    ],
                    "gaps": ["No uncertainty supplied."],
                }
            if fault == "criterion":
                content = {"completeness": "insufficient", "gaps": ["No finding."]}
            if fault == "citation" and passages:
                content["findings"][0]["evidence_ids"] = ["passage:invented"]
            body = {
                "model": "fixture-model",
                "done": True,
                "done_reason": "stop",
                "message": {"role": "assistant", "content": json.dumps(content)},
                "prompt_eval_count": 100,
                "eval_count": 40,
            }
            if fault == "unknown":
                body.pop("eval_count")
            if fault == "overrun":
                body["eval_count"] = 2049
            if fault == "capacity":
                body["eval_count"] = 1953
            if fault == "private":
                body["message"]["thinking"] = "private-canary"
            if fault == "provider":
                return httpx.Response(
                    500,
                    json={
                        "error": "private-provider-canary",
                        "model": "fixture-model",
                        "prompt_eval_count": 123,
                        "eval_count": 9,
                    },
                )
        return httpx.Response(200, json=body)

    return calls, httpx.MockTransport(respond)


@pytest.mark.asyncio
async def test_real_producer_four_fixture_calls_and_independent_audit(setup):
    m, counter, decl = setup
    calls, transport = responder()
    result = await m.execute(decl, counter, transport=transport)
    assert result["status"] == "passed" and len(calls) == 4
    audit = m.audit(decl, counter)
    assert audit["model_calls"] == 4 and audit["unresolved"] == 0
    assert audit["evidence_kind"] == "fixture" and audit["research_execution_authorized"] is False
    with pytest.raises(ValueError, match="actual"):
        m.actual_proof(decl, counter)
    with pytest.raises((ValueError, FileExistsError)):
        await m.execute(decl, counter, transport=transport)
    assert len(calls) == 4


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "fault", ["criterion", "citation", "unknown", "overrun", "capacity", "private", "provider"]
)
async def test_first_failure_retains_charge_and_stops_later_work(setup, fault):
    m, counter, decl = setup
    calls, transport = responder(fault)
    result = await m.execute(decl, counter, transport=transport)
    assert result["status"] == "failed" and len(calls) == 1
    assert result["cases"][1]["status"] == "unstarted"
    usage = result["cases"][0]["usage"]
    assert usage["model_calls"] == 1
    if fault == "unknown":
        assert usage["output_tokens"] == 2048 and usage["unresolved"] == 1
    elif fault == "provider":
        assert usage["input_tokens"] == 123 and usage["output_tokens"] == 9
    else:
        assert usage["output_tokens"] == {"overrun": 2049, "capacity": 1953}.get(fault, 40)
    assert "private-canary" not in "".join(p.read_text() for p in m.directory(decl).glob("*.json"))
    assert "private-provider-canary" not in json.dumps(result)
    with pytest.raises(ValueError):
        m.audit(decl, counter)


@pytest.mark.asyncio
@pytest.mark.parametrize("fault", ["code", "policy", "profile", "model", "kind"])
async def test_drift_denied_before_journal_or_transport(setup, fault):
    m, counter, decl = setup
    updates = {
        "code": {"producer_hash": "0" * 64},
        "policy": {"policy_hash": "0" * 64},
        "profile": {"profile_hash": "0" * 64},
        "model": {
            "expected_identity": decl.expected_identity.model_copy(update={"digest": "f" * 64})
        },
        "kind": {"evidence_kind": "actual"},
    }[fault]
    changed = decl.model_copy(update=updates)
    calls, transport = responder()
    with pytest.raises(ValueError):
        await m.execute(changed, counter, transport=transport)
    assert not calls and not m.directory(decl).exists()


@pytest.mark.asyncio
@pytest.mark.parametrize("target", ["observation", "result", "journal"])
async def test_tampered_proof_inputs_cannot_qualify(setup, target):
    m, counter, decl = setup
    _, transport = responder()
    await m.execute(decl, counter, transport=transport)
    directory = m.directory(decl)
    if target == "journal":
        with (directory / "state.sqlite3").open("ab") as stream:
            stream.write(b"changed")
    else:
        p = directory / ("positive-control.json" if target == "observation" else "result.json")
        value = json.loads(p.read_text())
        value["unexpected_authority"] = True
        p.write_text(json.dumps(value))
    with pytest.raises(ValueError):
        m.audit(decl, counter)


def test_passive_check_has_no_directory_or_database(setup):
    m, counter, decl = setup
    assert m.check(decl, counter)["dispatch_authorized"] is False
    assert not m.directory(decl).exists()


@pytest.mark.asyncio
@pytest.mark.parametrize("fault", ["cancel", "deadline", "root", "identity"])
async def test_inflight_changes_block_next_rpc_and_preserve_first_charge(setup, fault, monkeypatch):
    m, counter, decl = setup
    calls, base = responder()
    original_dispatch = m.dispatch
    ledger_ref = []

    async def capture(*args, **kwargs):
        ledger_ref.append(args[5])
        return await original_dispatch(*args, **kwargs)

    monkeypatch.setattr(m, "dispatch", capture)

    async def respond(request):
        response = await base.handle_async_request(request)
        if request.url.path == "/api/chat":
            ledger = ledger_ref[0]
            pair = m.build_pair(decl, counter, "positive", m.START)
            root = ledger.store.get_task(pair.identity.root_id, m.OWNER)
            if fault == "cancel":
                ledger.store.transition_task(root.task_id, m.OWNER, "cancelled")
            elif fault == "deadline":
                ledger.clock = lambda: root.deadline_at + m.timedelta(seconds=1)
            elif fault == "root":
                from sqlalchemy import text

                from research_assistant.storage import _encoded

                changed = root.model_copy(
                    update={"deadline_at": root.deadline_at - m.timedelta(seconds=1)}
                )
                body, digest = _encoded(changed)
                with ledger.store.transaction(write=True) as connection:
                    connection.execute(
                        text("UPDATE tasks SET record=:r,record_hash=:h WHERE task_id=:t"),
                        {"r": body, "h": digest, "t": root.task_id},
                    )
            else:
                monkeypatch.setattr(counter, "profile_hash", "f" * 64)
        return response

    result = await m.execute(decl, counter, transport=httpx.MockTransport(respond))
    assert result["status"] == "failed" and len(calls) == 1
    assert result["cases"][0]["usage"]["input_tokens"] == 100
    assert result["cases"][0]["usage"]["output_tokens"] == 40
    assert result["cases"][1]["status"] == "unstarted"


@pytest.mark.asyncio
async def test_cancelled_coroutine_keeps_unknown_charge_and_consumed_invocation(setup):
    import asyncio

    m, counter, decl = setup
    calls, base = responder()

    async def cancel(request):
        if request.url.path == "/api/chat":
            raise asyncio.CancelledError
        return await base.handle_async_request(request)

    with pytest.raises(asyncio.CancelledError):
        await m.execute(decl, counter, transport=httpx.MockTransport(cancel))
    result = json.loads((m.directory(decl) / "result.json").read_text())
    assert result["status"] == "failed" and result["cases"][0]["usage"]["unresolved"] == 1
    assert result["cases"][0]["usage"]["output_tokens"] == 2048
    assert result["cases"][1]["status"] == "unstarted"


def test_legacy_markers_and_forged_proof_do_not_grant_authority(setup):
    m, counter, decl = setup
    with pytest.raises(ValueError):
        m.ActualProtocolProof(None, decl.scope, "0" * 64)
    value = json.loads(m.canonical_json(decl))
    value["passed"] = True
    with pytest.raises(ValueError):
        m.checked_record(m.Declaration, json.dumps(value).encode())
    value.pop("passed")
    value["limits"]["max_output_tokens"] = 4096
    with pytest.raises(ValueError):
        m.check(m.checked_record(m.Declaration, json.dumps(value).encode()), counter)


@pytest.mark.asyncio
async def test_query_only_verification_and_rebuilt_pair_tamper(setup, monkeypatch):
    m, counter, decl = setup
    _, transport = responder()
    await m.execute(decl, counter, transport=transport)
    directory = m.directory(decl)
    before = {p.name: p.read_bytes() for p in directory.iterdir()}
    original = m.Store.transaction

    def guarded(store, *, write=False):
        assert not write
        return original(store, write=write)

    monkeypatch.setattr(m.Store, "transaction", guarded)
    m.audit(decl, counter)
    assert before == {p.name: p.read_bytes() for p in directory.iterdir()}
    path = directory / "positive-pair.json"
    value = json.loads(path.read_text())
    value["candidate"]["input_tokens"] += 1
    path.write_text(json.dumps(value))
    with pytest.raises(ValueError):
        m.audit(decl, counter)


@pytest.mark.asyncio
@pytest.mark.parametrize("fault", ["late", "usage", "identity", "retry", "owner", "clock"])
async def test_rehashed_journal_still_needs_original_owned_ledger(setup, fault):
    from sqlalchemy import text

    from research_assistant.storage import _encoded

    m, counter, decl = setup
    _, transport = responder()
    await m.execute(decl, counter, transport=transport)
    directory = m.directory(decl)
    store = m.Store(directory / "state.sqlite3")
    pair = m.checked_record(m.PolicyPair, (directory / "positive-pair.json").read_bytes())
    task_id = pair.identity.root_id
    if fault in {"owner", "clock"}:
        root = store.get_task(task_id, m.OWNER)
        updates = (
            {"owner_id": "owner:other"}
            if fault == "owner"
            else {
                "created_at": root.created_at - m.timedelta(seconds=1),
                "deadline_at": root.deadline_at - m.timedelta(seconds=1),
            }
        )
        body, digest = _encoded(root.model_copy(update=updates))
        with store.transaction(write=True) as connection:
            connection.execute(
                text("UPDATE tasks SET record=:r,record_hash=:h WHERE task_id=:t"),
                {"r": body, "h": digest, "t": task_id},
            )
    else:
        ledger = m.BudgetLedger(store)
        with store.transaction() as connection:
            reservations = ledger._reservations(connection, task_id)
        reservation = next(r for r in reservations if r.operation_id.endswith(":control"))
        updates = {
            "late": {"reconciled_at": pair.identity.deadline_at},
            "usage": {"actual_output": 41},
            "identity": {
                "model_identity": decl.expected_identity.model_copy(update={"digest": "f" * 64})
            },
            "retry": {"retry_of": "operation:other", "attempt": 1},
        }[fault]
        body, digest = _encoded(reservation.model_copy(update=updates))
        with store.transaction(write=True) as connection:
            connection.execute(
                text(
                    "UPDATE reservations SET record=:r,record_hash=:h "
                    "WHERE task_id=:t AND operation_id=:o"
                ),
                {"r": body, "h": digest, "t": task_id, "o": reservation.operation_id},
            )
    result = json.loads((directory / "result.json").read_text())
    result["journal_hash"] = m.digest(directory / "state.sqlite3")
    (directory / "result.json").write_text(json.dumps(result))
    with pytest.raises((ValueError, RuntimeError)):
        m.audit(decl, counter)
