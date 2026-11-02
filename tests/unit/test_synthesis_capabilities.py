"""Controlled two-phase gates; every response is synthetic, never model acceptance."""

import asyncio
import json
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest
import pytest_asyncio
from test_agent_capabilities import finish
from test_agent_readiness import response_for
from test_agent_tokens import agent_files as agent_files
from test_tokenizer import counter_files as counter_files

from research_assistant.adapters.model import ModelError
from research_assistant.agent_capabilities import (
    SYNTHESIS_PROBE_IDS,
    SYSTEM,
    CapabilityQualification,
    SynthesisCapabilityQualification,
    _comparison_wire,
    load_capability_plan,
    run_capability_probes,
    synthesis_phase_hash,
)
from research_assistant.agent_capability_experiment import (
    ID_COPY_INSTRUCTION,
    QUERY_COPY_INSTRUCTION,
    assert_wire_delta,
)
from research_assistant.agent_readiness import (
    load_agent_qualification,
    qualification_directory,
    smoke_agent_counter,
)
from research_assistant.agent_tokens import AgentCounter, counter_probe_wires
from research_assistant.config import Settings
from research_assistant.contracts import canonical_json, text_sha256
from research_assistant.finish_policies import SynthesisCounterProfile
from research_assistant.investigate import FINAL

ROOT = Path(__file__).resolve().parents[2]
PLAN = ROOT / "configs/agent-capability-probes.json"


@pytest_asyncio.fixture(
    params=[
        "findings-on-synthesis-v1",
        "findings-on-synthesis-limits-v1",
        "findings-on-synthesis-gaps-v1",
        "findings-on-synthesis-required-gaps-v1",
    ]
)
async def candidate(agent_files, tmp_path, monkeypatch, request):
    import research_assistant.agent_capabilities as module

    monkeypatch.chdir(tmp_path)
    data, base, profile = agent_files
    counter = AgentCounter(data, base, profile)
    settings = Settings(
        data_dir=data, model_tag=counter.model_tag, expected_model_digest=counter.expected_digest
    )
    plan = load_capability_plan(PLAN)
    transport = httpx.MockTransport(lambda r: httpx.Response(200, json=response_for(r.url.path)))
    await smoke_agent_counter(settings, base, profile, qualify=True, transport=transport)
    calls = []
    faults = ["none"]

    def respond(request):
        body = response_for(request.url.path)
        if request.url.path == "/api/chat":
            wire = json.loads(request.content)
            probe = next(p for p in plan.probes if p.prompt == wire["messages"][1]["content"])
            calls.append(wire)
            decisions = (
                [finish()]
                if probe.expected[0].name == "ModelComparison"
                else [{"function": e.model_dump()} for e in probe.expected]
            )
            if faults[0] == "research":
                decisions = [
                    {
                        "function": {
                            "name": "get_paper",
                            "arguments": {"paper_id": "paper:capability-1"},
                        }
                    }
                ]
            if faults[0] == "oversized":
                decisions[0]["function"]["arguments"]["gaps"] = ["x" * 241]
            body["message"] = {"role": "assistant", "content": "", "tool_calls": decisions}
            if faults[0] == "unknown":
                body.pop("eval_count")
            if faults[0] == "overrun":
                body["eval_count"] = 129
            if faults[0] == "cancelled":
                raise asyncio.CancelledError()
        return httpx.Response(200, json=body)

    native_transport = httpx.MockTransport(respond)
    original = await run_capability_probes(
        settings, base, profile, PLAN, transport=native_transport
    )
    old_path = Path(original["record"])
    id_policy = tmp_path / "id.json"
    id_policy.write_text(
        json.dumps(
            {
                "schema_version": "native-id-copy-experiment-v1",
                "baseline_run_id": old_path.parent.name,
                "baseline_result_hash": text_sha256(old_path.read_text()),
                "baseline_plan_hash": original["plan_hash"],
                "baseline_system_hash": text_sha256(SYSTEM),
                "instruction": ID_COPY_INSTRUCTION,
            }
        )
    )
    parent = await run_capability_probes(
        settings,
        base,
        profile,
        PLAN,
        transport=native_transport,
        experiment=id_policy,
        qualify=True,
    )
    parent_path = Path(parent["record"])
    query_policy = tmp_path / "query.json"
    query_policy.write_text(
        json.dumps(
            {
                "schema_version": "native-query-copy-experiment-v1",
                "baseline_run_id": parent_path.parent.name,
                "baseline_result_hash": text_sha256(parent_path.read_text()),
                "baseline_plan_hash": parent["plan_hash"],
                "baseline_system_hash": parent["system_hash"],
                "parent_experiment_hash": parent["experiment_hash"],
                "instruction": QUERY_COPY_INSTRUCTION,
            }
        )
    )
    preserved = {p: p.read_bytes() for p in (data / "qualifications").rglob("*.json")}
    value = SynthesisCounterProfile.from_baseline(
        json.loads(profile.read_bytes()), policy=request.param
    )
    selected = profile.with_name("synthesis-profile.json")
    selected.write_text(canonical_json(value))
    counter = AgentCounter(data, base, selected, finish_policy=request.param)
    args = dict(
        experiment=query_policy,
        finish_policy=request.param,
        transport=native_transport,
        qualify=True,
    )
    await smoke_agent_counter(
        settings,
        base,
        selected,
        finish_policy=request.param,
        qualify=True,
        transport=transport,
    )
    real_loader = module.load_capability_qualification
    return SimpleNamespace(
        settings=settings,
        base=base,
        profile=selected,
        counter=counter,
        args=args,
        calls=calls,
        faults=faults,
        parent=parent,
        preserved=preserved,
        plan=plan,
        loader=real_loader,
        module=module,
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "fault", ["none", "research", "oversized", "unknown", "overrun", "cancelled"]
)
async def test_separate_supplemental_gate_preserves_original_ten_and_never_executes_proposals(
    candidate, monkeypatch, fault
):
    c = candidate
    views = []
    assess = c.module.assess_decision

    def observed(*args, **kwargs):
        views.append(kwargs["finish_view"])
        return assess(*args, **kwargs)

    monkeypatch.setattr(c.module, "assess_decision", observed)
    root = qualification_directory(c.settings, c.counter)
    # A supplemental phase cannot start from a missing or fixture-only original gate.
    for stage in ("missing", "fixture"):
        before = list(root.rglob("*"))
        with pytest.raises(ModelError, match="agent_native_capability_not_qualified"):
            await run_capability_probes(
                c.settings, c.base, c.profile, PLAN, synthesis_only=True, **c.args
            )
        assert list(root.rglob("*")) == before and not (root / "synthesis-final").exists()
        if stage == "missing":
            research = await run_capability_probes(c.settings, c.base, c.profile, PLAN, **c.args)
    assert research["phase"] == "research" and research["status"] == "fixture_passed"
    assert research["checks_passed"] and not research["native_gate_passed"]
    assert len(research["probes"]) == 10 and len(c.calls) == 30
    for old, new in zip(c.parent["probes"], research["probes"], strict=True):
        assert_wire_delta(old["wire_json"], new["wire_json"], QUERY_COPY_INSTRUCTION)
        assert json.loads(new["wire_json"])["tools"] == c.counter.tools
    research_receipt = (root / "agent-capability-active.json").read_bytes()
    assert not CapabilityQualification.model_validate_json(research_receipt).passed
    # Readiness alone is stubbed to exercise supplemental software with synthetic responses.
    identity = load_agent_qualification(c.settings, c.counter).identity
    monkeypatch.setattr(
        c.module,
        "load_capability_qualification",
        lambda *a, **k: SimpleNamespace(
            identity=identity, result_hash=text_sha256(Path(research["record"]).read_text())
        ),
    )
    c.faults[0] = fault
    views.clear()
    invalidated = []
    monkeypatch.setattr(c.module, "_blocked_counter", lambda *a: invalidated.append(a))
    final = await run_capability_probes(
        c.settings, c.base, c.profile, PLAN, synthesis_only=True, **c.args
    )
    monkeypatch.setattr(c.module, "load_capability_qualification", c.loader)
    assert all(view == c.counter.synthesis_binding.synthesis_view for view in views)
    if fault in {"none", "research", "oversized"}:
        assert views
    else:
        assert not views
    assert [r["probe_id"] for r in final["probes"]] == list(SYNTHESIS_PROBE_IDS)
    assert final["phase_plan_hash"] == synthesis_phase_hash(
        c.plan,
        c.counter.synthesis_binding,
        SYSTEM + "\n\n" + ID_COPY_INSTRUCTION + "\n\n" + QUERY_COPY_INSTRUCTION + FINAL,
    )
    assert final["phase"] == "synthesis" and not final["native_gate_passed"]
    assert (root / "agent-capability-active.json").read_bytes() == research_receipt
    receipt = SynthesisCapabilityQualification.model_validate_json(
        (root / "synthesis-final/agent-capability-active.json").read_bytes()
    )
    assert not receipt.passed and receipt.probe_ids == SYNTHESIS_PROBE_IDS
    assert (
        receipt.result_hash
        != CapabilityQualification.model_validate_json(research_receipt).result_hash
    )
    for row in final["probes"]:
        if "wire_json" not in row:
            continue
        wire = json.loads(row["wire_json"])
        assert wire["tools"] == c.counter.synthesis_tools and wire["options"]["num_predict"] == 128
        assert all(t["seed"] for t in row["tool_trace"])
        old = next(p for p in c.parent["probes"] if p["probe_id"] == row["probe_id"])
        assert_wire_delta(
            old["wire_json"],
            _comparison_wire(c.counter, row["wire_json"], wire["messages"][0]["content"], True),
            QUERY_COPY_INSTRUCTION,
        )
    if fault == "none":
        assert final["checks_passed"] and final["status"] == "fixture_passed"
        assert final["usage"]["model_calls"] == 3 and final["usage"]["tool_attempts"] == 2
    elif fault in {"research", "oversized"}:
        assert not final["checks_passed"] and final["status"] == "failed"
        assert final["usage"]["model_calls"] == 3 and final["usage"]["tool_attempts"] == 2
    else:
        assert final["usage"]["model_calls"] == 1 and final["usage"]["tool_attempts"] == 0
        assert final["status"] == "failed" and not final["checks_passed"]
        if fault in {"unknown", "overrun"}:
            assert len(invalidated) == 1 and invalidated[0][2] == root
    for phase in (False, True):
        with pytest.raises(ModelError, match="agent_native_capability_not_qualified"):
            c.loader(
                c.settings, c.counter, PLAN, experiment=c.args["experiment"], synthesis_only=phase
            )
    assert all(p.read_bytes() == raw for p, raw in c.preserved.items())


def test_conditional_counter_shapes_change_only_the_final_view():
    old = counter_probe_wires("fixture")
    new = counter_probe_wires("fixture", finish_policy="findings-on-synthesis-v1")
    assert list(old) == list(new)
    assert all(old[name] == new[name] for name in list(old)[:4])
    a, b = json.loads(old["finish_only_history"]), json.loads(new["finish_only_history"])
    assert a.pop("tools") != b.pop("tools") and a == b


@pytest.mark.asyncio
async def test_reader_validates_constructed_receipt_formats_and_rejects_phase_tampering(
    candidate, monkeypatch
):
    """Actual-format metadata is constructed solely in tmp_path to test the reader."""
    import research_assistant.agent_capability_experiment as experiment_module

    c = candidate
    root = qualification_directory(c.settings, c.counter)
    counting = load_agent_qualification(c.settings, c.counter)
    research = await run_capability_probes(c.settings, c.base, c.profile, PLAN, **c.args)
    assert research["evidence_kind"] == "fixture" and not research["native_gate_passed"]
    # Permit synthetic parent lineage only in this reader test; production never does this.
    original_baseline = experiment_module.load_baseline
    monkeypatch.setattr(
        experiment_module,
        "load_baseline",
        lambda policy, **kw: original_baseline(policy, fixture=True),
    )
    research = json.loads(json.dumps(research))
    research.update(evidence_kind="actual_local_model", native_gate_passed=True, status="passed")
    c.module._save(c.settings, research, counting.identity, root)
    base = c.loader(c.settings, c.counter, PLAN, experiment=c.args["experiment"])
    assert type(base) is CapabilityQualification
    final = await run_capability_probes(
        c.settings, c.base, c.profile, PLAN, synthesis_only=True, **c.args
    )
    assert final["evidence_kind"] == "fixture" and not final["native_gate_passed"]
    final.update(evidence_kind="actual_local_model", native_gate_passed=True, status="passed")
    final_dir = root / "synthesis-final"
    c.module._save(c.settings, final, counting.identity, final_dir)
    qualified = c.loader(
        c.settings, c.counter, PLAN, experiment=c.args["experiment"], synthesis_only=True
    )
    assert type(qualified) is SynthesisCapabilityQualification
    assert qualified.research_result_hash == base.result_hash
    views = []
    assess = c.module.assess_decision

    def observed(*args, **kwargs):
        views.append(kwargs["finish_view"])
        return assess(*args, **kwargs)

    monkeypatch.setattr(c.module, "assess_decision", observed)
    c.loader(c.settings, c.counter, PLAN, experiment=c.args["experiment"], synthesis_only=True)
    assert views == ["full"] * 10 + [c.counter.synthesis_binding.synthesis_view] * 3
    for fault in (
        "phase",
        "phase_plan_hash",
        "research_result_hash",
        "probe_ids",
        "counter_receipt_hash",
        "binding",
        "counter_profile_hash",
        "system_hash",
        "options",
        "tools",
        "usage",
        "checks_passed",
        "evidence_kind",
    ):
        changed = json.loads(json.dumps(final))
        if fault in {
            "phase_plan_hash",
            "research_result_hash",
            "counter_receipt_hash",
            "counter_profile_hash",
            "system_hash",
        }:
            changed[fault] = "0" * 64
        elif fault == "phase":
            changed["phase"] = "research"
        elif fault == "probe_ids":
            changed["probes"][0]["probe_id"] = "native-search"
        elif fault == "binding":
            changed.pop("synthesis_finish_binding")
        elif fault in {"options", "tools"}:
            row = changed["probes"][0]
            body = json.loads(row["wire_json"])
            if fault == "options":
                body["options"]["num_predict"] = 512
            else:
                body["tools"] = c.counter.tools[-1:]
            row["wire_json"] = json.dumps(body, sort_keys=True, separators=(",", ":"))
        elif fault == "usage":
            changed["probes"][0]["usage"]["unresolved"] = 1
        elif fault == "checks_passed":
            changed["checks_passed"] = False
        else:
            changed["evidence_kind"] = "fixture"
        c.module._save(c.settings, changed, counting.identity, final_dir)
        with pytest.raises(ModelError, match="agent_native_capability_not_qualified"):
            c.loader(
                c.settings, c.counter, PLAN, experiment=c.args["experiment"], synthesis_only=True
            )
    c.module._save(c.settings, final, counting.identity, final_dir)
    # A newer passing original result invalidates a supplemental receipt tied to the old result.
    other = research | {"record": "constructed-other-result"}
    c.module._save(c.settings, other, counting.identity, root)
    c.loader(c.settings, c.counter, PLAN, experiment=c.args["experiment"])
    with pytest.raises(ModelError, match="agent_native_capability_not_qualified"):
        c.loader(c.settings, c.counter, PLAN, experiment=c.args["experiment"], synthesis_only=True)
    c.module._save(c.settings, research, counting.identity, root)
    c.loader(c.settings, c.counter, PLAN, experiment=c.args["experiment"], synthesis_only=True)
    # A supplemental receipt in the original-ten slot cannot satisfy the base gate.
    (root / "agent-capability-active.json").write_bytes(
        (final_dir / "agent-capability-active.json").read_bytes()
    )
    with pytest.raises(ModelError, match="agent_native_capability_not_qualified"):
        c.loader(c.settings, c.counter, PLAN, experiment=c.args["experiment"])
    assert all(p.read_bytes() == raw for p, raw in c.preserved.items())
