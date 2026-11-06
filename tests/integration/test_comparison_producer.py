"""Guarded raw qualification producer under controlled transports, never real evidence."""

import asyncio
import json
from types import SimpleNamespace

import httpx
import pytest
from contracts.test_comparison_qualification import agent_files as agent_files
from contracts.test_comparison_qualification import context as context
from contracts.test_comparison_qualification import counter_files as counter_files
from contracts.test_comparison_qualification import counters as counters
from test_agent_readiness import response_for

from research_assistant import comparison_producer as producer
from research_assistant import comparison_qualification as q
from research_assistant.budgets import BudgetLedger
from research_assistant.comparison_admission import native_readiness
from research_assistant.comparison_manifest import (
    ComparisonAdmissionError,
    NativeQualificationReferences,
)
from research_assistant.single_readiness import public_single_recipe
from research_assistant.storage import Store

WIRE_FACTORY = q.comparison_probe_wires
REAL_MODEL = public_single_recipe().model_tag


@pytest.fixture
def controlled(context, monkeypatch):
    def wires(counter, phase):
        if phase == "counter":
            return WIRE_FACTORY(counter, phase)
        raw = WIRE_FACTORY(
            SimpleNamespace(
                model_tag=REAL_MODEL, tools=counter.tools, synthesis_tools=counter.synthesis_tools
            ),
            phase,
        )
        return {
            key: json.dumps(
                json.loads(wire) | {"model": counter.model_tag},
                sort_keys=True,
                ensure_ascii=False,
                separators=(",", ":"),
            )
            for key, wire in raw.items()
        }

    monkeypatch.setattr(q, "comparison_probe_wires", wires)
    monkeypatch.setattr(producer, "comparison_probe_wires", wires)
    calls = []
    fault = {"mode": None, "phase": "counter"}
    prompts = {p.prompt: p for p in context.plan.probes}

    def serve(request):
        body = response_for(request.url.path)
        if request.url.path == "/api/chat":
            wire = json.loads(request.content)
            calls.append(wire)
            if fault["mode"] == "unknown":
                return httpx.Response(500, json={"error": "fixture"})
            if fault["mode"] == "cancel":
                raise asyncio.CancelledError
            probe = prompts.get(wire["messages"][1]["content"])
            if probe:
                decisions = [
                    {
                        "function": {
                            "name": call.name,
                            "arguments": (
                                {
                                    "completeness": "insufficient",
                                    "gaps": ["Controlled fixture only"],
                                }
                                if call.name == "ModelComparison"
                                else call.arguments
                            ),
                        }
                    }
                    for call in probe.expected
                ]
                body["message"] = {"role": "assistant", "content": "", "tool_calls": decisions}
            else:
                body["message"] = {"role": "assistant", "content": "OK"}
        return httpx.Response(200, json=body)

    selected = producer.ComparisonQualificationProducer(
        context.settings, context.scope, context.counter, transport=httpx.MockTransport(serve)
    )
    return SimpleNamespace(c=context, p=selected, calls=calls, fault=fault)


@pytest.mark.asyncio
async def test_finite_owned_chain_and_exclusive_original_intents(controlled):
    c, p = controlled.c, controlled.p
    result = await q.comparison_qualification_sequence(c.settings, c.scope, c.counter, p.produce)
    assert [len(phase.probes) for phase in result] == [5, 10, 3]
    assert len(controlled.calls) == 18 and all(phase.evidence_kind == "fixture" for phase in result)
    assert all(phase.producer_intent_hash and phase.completed_at for phase in result)
    assert all(reference.completed_at for phase in result for reference in phase.journals)
    root = q.comparison_qualification_root(c.settings, c.scope)
    assert (root / "claim.json").exists() and not (root / "revoked.json").exists()
    with pytest.raises(ComparisonAdmissionError, match="consumed"):
        await p.produce("counter", None)
    refs = NativeQualificationReferences(
        scope=c.scope,
        counter=result[0].identity_hash,
        research=result[1].identity_hash,
        synthesis=result[2].identity_hash,
    )
    with pytest.raises(ComparisonAdmissionError, match="actual_qualification_required"):
        native_readiness(c.settings, refs, c.counter)
    assert len(controlled.calls) == 18


@pytest.mark.asyncio
@pytest.mark.parametrize("fault", ["unknown", "cancel"])
async def test_uncertain_or_cancelled_counter_stops_at_first_probe(controlled, fault):
    c, p = controlled.c, controlled.p
    controlled.fault["mode"] = fault
    with pytest.raises((Exception, asyncio.CancelledError)):
        await q.comparison_qualification_sequence(c.settings, c.scope, c.counter, p.produce)
    assert len(controlled.calls) == 1
    root = q.comparison_qualification_root(c.settings, c.scope)
    assert (root / "counter" / "failure.json").exists() and not (root / "research").exists()
    store = Store(root / "counter" / "counter" / "state.sqlite3")
    usage = BudgetLedger(store).usage(
        q.comparison_task_id(c.scope, "counter", "counter"), "local-agent-counter"
    )
    assert usage.model_calls == 1 and usage.unresolved == 1 and usage.output_tokens == 128
    with pytest.raises(ComparisonAdmissionError):
        await p.produce("counter", None)
    assert len(controlled.calls) == 1


@pytest.mark.asyncio
async def test_changed_producer_intent_never_qualifies_or_starts_native(controlled):
    c, p = controlled.c, controlled.p
    first = await p.produce("counter", None)
    root = q.comparison_qualification_root(c.settings, c.scope)
    path = root / "counter" / "intent.json"
    body = json.loads(path.read_bytes())
    body["scope_hash"] = "f" * 64
    path.write_text(json.dumps(body, sort_keys=True, separators=(",", ":")))
    with pytest.raises(ValueError):
        await p.produce("research", first.identity_hash)
    assert len(controlled.calls) == 5 and not (root / "research").exists()


@pytest.mark.asyncio
async def test_unexpected_denial_code_does_not_qualify_or_schedule_synthesis(
    controlled, monkeypatch
):
    from research_assistant.research_tools import ResearchTools

    c, p = controlled.c, controlled.p
    original = ResearchTools.execute

    async def changed(self, name, arguments, **kwargs):
        result = await original(self, name, arguments, **kwargs)
        return (
            result.model_copy(update={"code": "source_unavailable"})
            if name == "fetch_permitted_text"
            else result
        )

    monkeypatch.setattr(ResearchTools, "execute", changed)
    from research_assistant.adapters.model import ModelError

    with pytest.raises(ModelError, match="comparison_native_tool_outcome"):
        await q.comparison_qualification_sequence(c.settings, c.scope, c.counter, p.produce)
    root = q.comparison_qualification_root(c.settings, c.scope)
    assert not (root / "synthesis").exists() and len(controlled.calls) == 10
    store = Store(root / "research" / "native-frozen-text" / "state.sqlite3")
    task = q.comparison_task_id(c.scope, "research", "native-frozen-text")
    with store.transaction() as connection:
        rows = BudgetLedger(store)._reservations(connection, task)
    assert [row.outcome for row in rows if row.kind == "tool"] == ["fatal_error"]
