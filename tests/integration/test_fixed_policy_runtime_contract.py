"""Private packet and budget-contract fixtures; no real root, inference or qualification."""

import importlib.util
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from integration.test_fixed_policy_proposal import operator as operator
from integration.test_fixed_policy_proposal import prepared as prepared
from integration.test_fixed_policy_proposal import proposal_input as proposal_input
from integration.test_fixed_policy_proposal import proposer as proposer
from integration.test_fixed_policy_proposal import selected as selected

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts/fixed_policy_runtime_contract.py"


@pytest.fixture
def runtime():
    spec = importlib.util.spec_from_file_location("fixed_policy_contract_fixture", SCRIPT)
    m = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = m
    spec.loader.exec_module(m)
    return m


@pytest.fixture
def contract(runtime, proposal_input):
    c = proposal_input
    m = runtime
    start = datetime(2000, 1, 1, tzinfo=UTC)
    identity = m.make_identity(
        c.bundle,
        c.basis,
        c.counter,
        root_id="task:private-contract-preview",
        producer_id="task:private-contract-preview:policy-report",
        created_at=start,
    )
    pair = m.build_pair(c.bundle, identity, c.counter)
    start = datetime(2000, 1, 1, tzinfo=UTC)
    root = m.preview_root(pair, start)
    return c, m, pair, root


@pytest.mark.asyncio
async def test_fresh_pair_is_separate_and_never_replays_captured_producer(contract):
    c, m, pair, root = contract
    source = m.PROPOSER.REVIEW["records"](c.bundle)[2]
    assert pair.control.base.producer_id != source.producer_id
    assert pair.control.base.producer_id == pair.candidate.base.producer_id
    assert (
        pair.control.base.request == source.request
        and pair.control.base.passages == source.passages
    )
    assert m.PROPOSER.changed_paths(
        m.PROPOSER.decode(pair.control.wire_json.encode()),
        m.PROPOSER.decode(pair.candidate.wire_json.encode()),
    ) == ["messages.0.content"]
    for packet in [pair.control, pair.candidate]:
        with pytest.raises(ValueError):
            m.PackedEvidence.model_validate_json(m.canonical_json(packet))
    assert pair.control.input_tokens == c.counter.count(pair.control.wire_json)
    assert pair.candidate.input_tokens == c.counter.count(pair.candidate.wire_json)
    assert len(c.c.calls) == 1


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "fault", ["policy", "request", "source", "producer", "profile", "runtime", "wire", "input"]
)
async def test_identity_packet_or_counter_tampering_is_denied(contract, monkeypatch, fault):
    c, m, pair, root = contract
    if fault == "policy":
        pair = pair.model_copy(
            update={"binding": pair.binding.model_copy(update={"addition_hash": "0" * 64})}
        )
    elif fault == "request":
        root = root.model_copy(
            update={"request": root.request.model_copy(update={"question": "Changed"})}
        )
    elif fault == "source":
        pair = pair.model_copy(
            update={"identity": pair.identity.model_copy(update={"source_packet_hash": "0" * 64})}
        )
    elif fault == "producer":
        pair = pair.model_copy(
            update={
                "identity": pair.identity.model_copy(
                    update={"producer_id": m.PROPOSER.REVIEW["records"](c.bundle)[2].producer_id}
                )
            }
        )
    elif fault == "profile":
        monkeypatch.setattr(c.counter, "profile_hash", "0" * 64)
    elif fault == "runtime":
        pair = pair.model_copy(
            update={"identity": pair.identity.model_copy(update={"runtime_hash": "0" * 64})}
        )
    elif fault == "wire":
        pair = pair.model_copy(
            update={
                "candidate": pair.candidate.model_copy(update={"wire_json": pair.control.wire_json})
            }
        )
    else:
        pair = pair.model_copy(
            update={"candidate": pair.candidate.model_copy(update={"input_tokens": 1})}
        )
    with pytest.raises((ValueError, RuntimeError)):
        m.forecast(
            pair,
            c.bundle,
            c.counter,
            root,
            m.BudgetUsage(
                tool_attempts=0, model_calls=0, input_tokens=0, output_tokens=0, unresolved=0
            ),
            stage="control",
            now=root.created_at,
            control_completed=False,
            control_wire_hash=None,
            cancelled=False,
        )


@pytest.mark.asyncio
@pytest.mark.parametrize("spent,allowed", [(0, True), (1952, True), (1953, False), (2048, False)])
async def test_candidate_output_reservation_uses_original_cumulative_ceiling(
    contract, spent, allowed
):
    c, m, pair, root = contract
    usage = m.BudgetUsage(
        tool_attempts=1,
        model_calls=1,
        input_tokens=pair.control.input_tokens,
        output_tokens=spent,
        unresolved=0,
    )
    kwargs = dict(
        stage="candidate",
        now=root.created_at + timedelta(seconds=1),
        control_completed=True,
        control_wire_hash=pair.control.prompt_hash,
        cancelled=False,
    )
    if allowed:
        result = m.forecast(pair, c.bundle, c.counter, root, usage, **kwargs)
        assert result["output_allocation"] == 2048 and result["dispatch_authorized"] is False
        assert result["remaining_output_after_reservation"] == 4000 - spent - 2048
    else:
        with pytest.raises(ValueError, match="capacity"):
            m.forecast(pair, c.bundle, c.counter, root, usage, **kwargs)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "fault",
    [
        "unknown",
        "late",
        "cancelled",
        "order",
        "hash",
        "deadline",
        "both-times",
        "owner",
        "workflow",
        "input",
        "tools",
    ],
)
async def test_no_new_stage_after_uncertainty_cancel_late_or_changed_root(contract, fault):
    c, m, pair, root = contract
    usage = m.BudgetUsage(
        tool_attempts=1,
        model_calls=1,
        input_tokens=pair.control.input_tokens,
        output_tokens=100,
        unresolved=0,
    )
    kwargs = dict(
        stage="candidate",
        now=root.created_at + timedelta(seconds=1),
        control_completed=True,
        control_wire_hash=pair.control.prompt_hash,
        cancelled=False,
    )
    if fault == "unknown":
        usage = usage.model_copy(update={"unresolved": 1})
    elif fault == "late":
        kwargs["now"] = root.deadline_at
    elif fault == "cancelled":
        kwargs["cancelled"] = True
    elif fault == "order":
        kwargs["control_completed"] = False
    elif fault == "hash":
        kwargs["control_wire_hash"] = "0" * 64
    elif fault == "deadline":
        root = root.model_copy(update={"deadline_at": root.deadline_at + timedelta(seconds=1)})
    elif fault == "both-times":
        root = root.model_copy(
            update={
                "created_at": root.created_at + timedelta(seconds=1),
                "deadline_at": root.deadline_at + timedelta(seconds=1),
            }
        )
    elif fault == "workflow":
        root = root.model_copy(update={"workflow_version": "other-fixed"})
    elif fault == "owner":
        root = root.model_copy(update={"owner_id": "local-user"})
    elif fault == "input":
        usage = usage.model_copy(update={"input_tokens": 20000 - pair.candidate.input_tokens + 1})
    else:
        usage = usage.model_copy(update={"tool_attempts": 13})
    with pytest.raises(ValueError):
        m.forecast(pair, c.bundle, c.counter, root, usage, **kwargs)


@pytest.mark.asyncio
async def test_control_forecast_and_repeated_stage_are_not_execution_authority(contract):
    c, m, pair, root = contract
    usage = m.BudgetUsage(
        tool_attempts=0, model_calls=0, input_tokens=0, output_tokens=0, unresolved=0
    )
    result = m.forecast(
        pair,
        c.bundle,
        c.counter,
        root,
        usage,
        stage="control",
        now=root.created_at,
        control_completed=False,
        control_wire_hash=None,
        cancelled=False,
    )
    assert (
        result["dispatch_authorized"] is False and result["ledger_reservation_performed"] is False
    )
    with pytest.raises(ValueError):
        m.forecast(
            pair,
            c.bundle,
            c.counter,
            root,
            usage.model_copy(update={"model_calls": 1}),
            stage="control",
            now=root.created_at,
            control_completed=False,
            control_wire_hash=None,
            cancelled=False,
        )
    for receipt in [
        None,
        {"passed": True},
        {"evidence_kind": "actual_local_model", "passed": True},
        {"schema_version": "comparison-trial-evidence-v1"},
    ]:
        with pytest.raises(ValueError, match="bridge"):
            m.require_execution(receipt, {"approved": True})


@pytest.mark.asyncio
async def test_captured_identity_cannot_be_reused(contract):
    c, m, pair, _ = contract
    packet = m.PROPOSER.REVIEW["records"](c.bundle)[2]
    with pytest.raises(ValueError):
        m.make_identity(
            c.bundle,
            c.basis,
            c.counter,
            root_id=packet.producer_id.rsplit(":", 1)[0],
            producer_id=packet.producer_id,
            created_at=pair.identity.created_at,
        )


def test_import_help_are_passive():
    import subprocess

    code = """
import os,runpy,sys
sys.dont_write_bytecode=True
effects=[]
def guard(event,args):
 flags=os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC|os.O_APPEND
 blocked=(event=='open' and isinstance(args[2],int) and args[2]&flags) or event in {
  'os.mkdir','os.rename','os.remove','os.link','socket.connect',
  'socket.getaddrinfo','subprocess.Popen','sqlite3.connect'}
 if blocked:effects.append(event);raise AssertionError(event)
sys.addaudithook(guard)
n=runpy.run_path('scripts/fixed_policy_runtime_contract.py')
try:n['main'](['--help'])
except SystemExit as e:assert e.code==0
else:raise AssertionError('help')
assert not effects
"""
    r = subprocess.run(
        [sys.executable, "-I", "-B", "-c", code], cwd=ROOT, capture_output=True, text=True
    )
    assert r.returncode == 0, r.stderr


@pytest.mark.asyncio
@pytest.mark.parametrize("at_boundary", [True, False])
async def test_original_input_ceiling_is_cumulative(contract, at_boundary):
    c, m, pair, root = contract
    usage = m.BudgetUsage(
        tool_attempts=1,
        model_calls=1,
        input_tokens=20000 - pair.candidate.input_tokens + (0 if at_boundary else 1),
        output_tokens=100,
        unresolved=0,
    )
    kwargs = dict(
        stage="candidate",
        now=root.created_at + timedelta(seconds=1),
        control_completed=True,
        control_wire_hash=pair.control.prompt_hash,
        cancelled=False,
    )
    if at_boundary:
        assert (
            m.forecast(pair, c.bundle, c.counter, root, usage, **kwargs)[
                "remaining_input_after_reservation"
            ]
            == 0
        )
    else:
        with pytest.raises(ValueError, match="capacity"):
            m.forecast(pair, c.bundle, c.counter, root, usage, **kwargs)


@pytest.mark.asyncio
async def test_counter_method_drift_cannot_validate_a_pair(contract, monkeypatch):
    c, m, pair, _ = contract
    monkeypatch.setattr(c.counter, "name", "different-counter")
    with pytest.raises(ValueError):
        m.verify_pair(pair, c.bundle, c.counter)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "field,value",
    [("report_output", 4000), ("wire_context", 32000), ("pair_policy", "retry-until-passed")],
)
async def test_policy_binding_cannot_widen_allocation_or_retry(contract, field, value):
    _, m, pair, _ = contract
    body = pair.binding.model_dump(mode="json")
    body[field] = value
    with pytest.raises(ValueError):
        m.checked_record(m.PolicyBinding, m.encoded(body).encode())


@pytest.mark.asyncio
@pytest.mark.parametrize("flag,value", [("cancelled", 0), ("control_completed", "false")])
async def test_forecast_flags_are_strict_not_truthy_coercions(contract, flag, value):
    c, m, pair, root = contract
    args = dict(
        stage="control",
        now=root.created_at,
        control_completed=False,
        control_wire_hash=None,
        cancelled=False,
    )
    args[flag] = value
    with pytest.raises(ValueError, match="strict_flags"):
        m.forecast(
            pair,
            c.bundle,
            c.counter,
            root,
            m.BudgetUsage(
                tool_attempts=0, model_calls=0, input_tokens=0, output_tokens=0, unresolved=0
            ),
            **args,
        )


@pytest.mark.asyncio
async def test_default_boundary_still_rejects_unwrapped_candidate(contract):
    _, m, pair, _ = contract
    result = m.verify_legacy_rejection(pair)
    assert result == {
        "envelopes_rejected": ["control", "candidate"],
        "unwrapped_candidate_rejected": True,
    }
