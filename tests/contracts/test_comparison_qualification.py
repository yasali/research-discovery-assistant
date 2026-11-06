"""Temporary synthetic journals only; no actual qualification or inference."""

import asyncio
import hashlib
import json
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest
from contracts.test_conditional_description import agent_files as agent_files
from contracts.test_conditional_description import counter_files as counter_files
from contracts.test_conditional_description import counters as counters

from research_assistant import comparison_qualification as q
from research_assistant.agent_capabilities import load_capability_plan
from research_assistant.agent_tokens import _json
from research_assistant.budgets import BudgetLedger
from research_assistant.code_identity import default_capability_plan, lock_hash, package_hash
from research_assistant.config import Settings
from research_assistant.contracts import (
    ExecutionContext,
    ModelIdentity,
    ResearchRequest,
    TaskRecord,
    canonical_json,
    text_sha256,
)
from research_assistant.single_readiness import public_single_recipe, single_settings_hash
from research_assistant.storage import Store, migrate


@pytest.fixture(params=["single_required_gaps", "single_variant"])
def context(request, counters, tmp_path, monkeypatch, sample_corpus):
    base, variant = counters
    counter = base if request.param == "single_required_gaps" else variant
    plan = load_capability_plan(default_capability_plan())
    monkeypatch.setattr(
        q,
        "public_single_recipe",
        lambda: SimpleNamespace(
            binding=base.synthesis_binding,
            capability_plan_hash=text_sha256(canonical_json(plan)),
        ),
    )
    settings = Settings(
        data_dir=tmp_path / "state",
        model_tag=base.model_tag,
        expected_model_digest=base.expected_digest,
    )
    scope = q.ComparisonQualificationScope(
        schema_version="supported-comparison-qualification-v1",
        proposal_hash=q.PROPOSAL_HASH,
        attempt_id="a" * 32,
        arm=request.param,
        binding_hash=(
            variant.binding.identity_hash
            if counter is variant
            else base.synthesis_binding.identity_hash
        ),
        profile_hash=counter.profile_hash,
        code_hash=package_hash(),
        lock_hash=lock_hash(),
        settings_hash=single_settings_hash(settings),
    )
    identity = ModelIdentity(
        model_tag=base.model_tag,
        digest=base.expected_digest,
        runtime_version=base.runtime_version,
        template_hash=base.template_hash,
        template_source="fixture",
        context_tokens=24000,
        tokenizer_model="fixture",
    )
    # Only native inputs are synthetic replacements; actual frozen-wiring is tested separately.
    real_wires = q.comparison_probe_wires

    def wires(selected, phase):
        if phase == "counter":
            return real_wires(selected, phase)
        seed = json.loads(real_wires(selected, "counter")["simple_tools"])
        if phase == "synthesis":
            seed["tools"] = selected.synthesis_tools
        return {
            p.probe_id: _json(
                seed | {"messages": [seed["messages"][0], {"role": "user", "content": p.prompt}]}
            )
            for p in plan.probes
            if phase != "synthesis" or p.probe_id in q.SYNTHESIS_PROBE_IDS
        }

    monkeypatch.setattr(q, "comparison_probe_wires", wires)
    return SimpleNamespace(
        settings=settings,
        scope=scope,
        counter=counter,
        identity=identity,
        corpus=sample_corpus,
        plan=plan,
        now=datetime.now(UTC),
    )


def phase_evidence(c, phase="counter", previous=None, fault=None):
    wires = q.comparison_probe_wires(c.counter, phase)
    groups = {"counter": tuple(wires)} if phase == "counter" else {key: (key,) for key in wires}
    rows, journals = [], []
    plan = {p.probe_id: p for p in c.plan.probes}
    for group, keys in groups.items():
        directory = q.comparison_qualification_root(c.settings, c.scope) / phase / group
        directory.mkdir(parents=True)
        migrate(directory / "state.sqlite3")
        store = Store(directory / "state.sqlite3")
        manifest, passages, sources = c.corpus
        store.publish_corpus(
            manifest, passages, lambda source, sources=sources: sources[source.source_id]
        )
        config = c.scope.configuration_hash(phase)
        task_id = q.comparison_task_id(c.scope, phase, group)
        request = ResearchRequest(
            question="Synthetic comparison probe", corpus_id=manifest.corpus_id
        )
        task = TaskRecord(
            task_id=task_id,
            owner_id="local-agent-counter" if phase == "counter" else "local-capability",
            request=request,
            limits=q.comparison_probe_limits(phase),
            created_at=c.now,
            deadline_at=c.now + timedelta(seconds=120),
            configuration_hash=config,
            execution_context=ExecutionContext(
                trace_id="trace:" + text_sha256(task_id)[:32],
                request_hash=text_sha256(canonical_json(request)),
                configuration_hash=config,
                code_hash=c.scope.code_hash,
                lock_hash=c.scope.lock_hash,
                corpus_hash=text_sha256(canonical_json(manifest)),
                expected_model_tag=c.identity.model_tag,
                expected_model_digest=c.identity.digest,
            ),
        )
        store.create_task(task)
        store.claim_task(task_id, task.owner_id)
        delta = [1]
        book = BudgetLedger(
            store,
            clock=lambda delta=delta: c.now + timedelta(seconds=delta[0]),
            monotonic=lambda: 0,
        )
        for index, key in enumerate(keys):
            wire = wires[key]
            estimate = c.counter.estimate(wire)
            operation = f"model:{index}"
            book.reserve(
                task_id,
                task.owner_id,
                operation,
                "model",
                input_tokens=estimate.estimated_input,
                output_tokens=128,
            )
            book.observe_model_identity(task_id, task.owner_id, operation, c.identity)
            if fault == "late":
                delta[0] = 121
            book.reconcile(
                task_id,
                task.owner_id,
                operation,
                actual_input=20,
                actual_output=None if fault == "unknown" else 10,
            )
            delta[0] = 1
            message = {"role": "assistant", "content": "OK"}
            if phase != "counter":
                probe = plan[key]
                message = {
                    "role": "assistant",
                    "content": "",
                    "tool_calls": [
                        {
                            "function": {
                                "name": call.name,
                                "arguments": (
                                    {
                                        "completeness": "insufficient",
                                        "gaps": ["Synthetic fixture only"],
                                    }
                                    if call.name == "ModelComparison"
                                    else call.arguments
                                ),
                            }
                        }
                        for call in probe.expected
                    ],
                }
                tools = int(probe.seed_paper is not None) + sum(
                    call.name != "ModelComparison" for call in probe.expected
                )
                for n in range(tools):
                    operation_tool = f"tool:{n}"
                    book.reserve(task_id, task.owner_id, operation_tool, "tool")
                    book.reconcile(task_id, task.owner_id, operation_tool)
            rows.append(
                q.ComparisonProbeEvidence(
                    probe_id=key,
                    task_id=task_id,
                    operation_id=operation,
                    wire=wire,
                    estimate=estimate,
                    identity=c.identity,
                    actual_input=20,
                    actual_output=10,
                    public_message=message,
                )
            )
        store.transition_task(
            task_id,
            task.owner_id,
            status="cancelled" if fault == "cancelled" else "partial",
            code="counter_probe_only" if phase == "counter" else "capability_probe_only",
        )
        journals.append(
            q.ComparisonJournalReference(
                probe_id=group,
                sha256=hashlib.sha256((directory / "state.sqlite3").read_bytes()).hexdigest(),
                usage=book.usage(task_id, task.owner_id),
            )
        )
    return q.ComparisonPhaseEvidence(
        schema_version="comparison-phase-evidence-v1",
        scope_hash=c.scope.identity_hash,
        phase=phase,
        prerequisite_hash=previous,
        plan_hash=text_sha256(_json(wires)),
        probes=tuple(rows),
        journals=tuple(journals),
    )


@pytest.mark.asyncio
async def test_complete_independent_chain_uses_original_owned_journals(context):
    calls = []

    async def produce(phase, previous):
        calls.append(phase)
        return phase_evidence(context, phase, previous)

    result = await q.comparison_qualification_sequence(
        context.settings, context.scope, context.counter, produce
    )
    assert calls == list(q.PHASES)
    assert [len(r.probes) for r in result] == [5, 10, 3]
    assert result[1].prerequisite_hash == result[0].identity_hash
    assert result[2].prerequisite_hash == result[1].identity_hash
    assert not list(context.settings.data_dir.rglob("*active*"))


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "fault",
    [
        "late",
        "unknown",
        "cancelled",
        "wire",
        "estimate",
        "identity",
        "scope",
        "linkage",
        "journal",
        "source",
        "cancel",
    ],
)
async def test_failure_preserves_charges_and_schedules_no_dependent_phase(
    context, fault, monkeypatch
):
    calls = []

    async def produce(phase, previous):
        calls.append(phase)
        evidence = phase_evidence(context, phase, previous, fault)
        if fault == "cancel":
            raise asyncio.CancelledError
        if fault in {"wire", "estimate", "identity"}:
            row = evidence.probes[0]
            changes = {
                "wire": {"wire": row.wire + " "},
                "estimate": {"estimate": row.estimate.model_copy(update={"estimated_input": 1})},
                "identity": {"identity": row.identity.model_copy(update={"digest": "f" * 64})},
            }[fault]
            evidence = evidence.model_copy(
                update={"probes": (row.model_copy(update=changes),) + evidence.probes[1:]}
            )
        elif fault in {"scope", "linkage"}:
            evidence = evidence.model_copy(
                update={"scope_hash" if fault == "scope" else "prerequisite_hash": "f" * 64}
            )
        elif fault == "journal":
            evidence = evidence.model_copy(
                update={"journals": (evidence.journals[0].model_copy(update={"sha256": "f" * 64}),)}
            )
        elif fault == "source":
            monkeypatch.setattr(q, "package_hash", lambda: "f" * 64)
        return evidence

    with pytest.raises((ValueError, asyncio.CancelledError)):
        await q.comparison_qualification_sequence(
            context.settings, context.scope, context.counter, produce
        )
    assert calls == ["counter"]
    directory = (
        q.comparison_qualification_root(context.settings, context.scope) / "counter" / "counter"
    )
    store = Store(directory / "state.sqlite3")
    usage = BudgetLedger(store).usage(
        q.comparison_task_id(context.scope, "counter", "counter"), "local-agent-counter"
    )
    assert usage.model_calls == 5
    assert usage.input_tokens == 100
    assert usage.output_tokens == (640 if fault == "unknown" else 50)
    assert usage.unresolved == (5 if fault == "unknown" else 0)


def test_scope_is_passive_and_strict_and_cannot_select_other_arm(context):
    before = tuple(context.settings.data_dir.parent.iterdir())
    path = q.comparison_qualification_root(context.settings, context.scope)
    assert "supported-comparison" in path.parts
    assert not path.exists()
    assert tuple(context.settings.data_dir.parent.iterdir()) == before
    bad = context.scope.model_copy(
        update={
            "arm": "single_variant"
            if context.scope.arm == "single_required_gaps"
            else "single_required_gaps"
        }
    )
    with pytest.raises(ValueError):
        q.require_current_comparison_scope(bad, context.settings, context.counter)
    with pytest.raises(ValueError):
        q.ComparisonQualificationScope.model_validate_json(
            canonical_json(context.scope).replace(
                '"attempt_id":"' + "a" * 32 + '"', '"attempt_id":"auto"'
            )
        )


def test_production_native_shapes_preserve_frozen_inputs_and_synthesis_contract():
    recipe = public_single_recipe()
    from research_assistant.agent_tokens import agent_tool_definitions
    from research_assistant.finish_policies import synthesis_tool_definitions

    counter = SimpleNamespace(
        model_tag=recipe.model_tag,
        tools=agent_tool_definitions(),
        synthesis_tools=synthesis_tool_definitions(recipe.binding.policy),
    )
    research = q.comparison_probe_wires(counter, "research")
    synthesis = q.comparison_probe_wires(counter, "synthesis")
    assert len(research) == 10 and tuple(synthesis) == q.SYNTHESIS_PROBE_IDS
    for key, wire in synthesis.items():
        body = json.loads(wire)
        old = json.loads(research[key])
        old["tools"] = counter.synthesis_tools
        old["messages"][0]["content"] += q.FINAL
        assert body == old
        assert body["options"]["num_predict"] == 128


@pytest.mark.asyncio
@pytest.mark.parametrize("failed_phase", ["research", "synthesis"])
@pytest.mark.parametrize("fault", ["late", "unknown", "cancelled", "decision"])
async def test_later_phase_failure_never_schedules_following_phase(context, failed_phase, fault):
    calls = []

    async def produce(phase, previous):
        calls.append(phase)
        evidence = phase_evidence(
            context, phase, previous, fault if phase == failed_phase else None
        )
        if phase == failed_phase and fault == "decision":
            row = evidence.probes[0].model_copy(
                update={"public_message": {"role": "assistant", "content": "invented"}}
            )
            evidence = evidence.model_copy(update={"probes": (row,) + evidence.probes[1:]})
        return evidence

    with pytest.raises(ValueError):
        await q.comparison_qualification_sequence(
            context.settings, context.scope, context.counter, produce
        )
    assert calls == list(q.PHASES[: q.PHASES.index(failed_phase) + 1])


@pytest.mark.parametrize(
    "fault", ["context", "configuration", "owner", "operation", "limits", "lower_limits"]
)
def test_rehashed_foreign_or_changed_root_cannot_qualify(context, fault):
    from research_assistant.storage import StorageError

    evidence = phase_evidence(context)
    directory = (
        q.comparison_qualification_root(context.settings, context.scope) / "counter" / "counter"
    )
    store = Store(directory / "state.sqlite3")
    task_id = q.comparison_task_id(context.scope, "counter", "counter")
    with store.transaction(write=True) as connection:
        task = store._task(connection, task_id, "local-agent-counter")
        changes = {}
        if fault == "context":
            changes["execution_context"] = None
        elif fault == "configuration":
            changes["configuration_hash"] = "f" * 64
            changes["execution_context"] = task.execution_context.model_copy(
                update={"configuration_hash": "f" * 64}
            )
        elif fault == "owner":
            changes["owner_id"] = "foreign-owner"
        elif fault == "lower_limits":
            changes["limits"] = task.limits.model_copy(update={"max_model_calls": 0})
        elif fault == "limits":
            changes["limits"] = task.limits.model_copy(update={"max_model_calls": 100})
        if changes:
            store._save_task(connection, task.model_copy(update=changes))
    if fault == "operation":
        row = evidence.probes[0].model_copy(update={"operation_id": "copied-operation"})
        evidence = evidence.model_copy(update={"probes": (row,) + evidence.probes[1:]})
    reference = evidence.journals[0].model_copy(
        update={"sha256": hashlib.sha256((directory / "state.sqlite3").read_bytes()).hexdigest()}
    )
    evidence = evidence.model_copy(update={"journals": (reference,)})
    with pytest.raises((ValueError, StorageError)):
        q.verify_comparison_phase(
            context.settings, context.scope, context.counter, "counter", evidence, None
        )
