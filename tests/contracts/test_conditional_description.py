"""Controlled identities/counts only; these fixtures qualify no real model."""

import json
from types import SimpleNamespace

import pytest
from test_agent_tokens import agent_files as agent_files
from test_tokenizer import counter_files as counter_files

from research_assistant import conditional_description as variant
from research_assistant.adapters.model import ModelError
from research_assistant.agent_tokens import AgentCounter, _json, counter_probe_wires
from research_assistant.contracts import canonical_json, text_sha256
from research_assistant.finish_policies import SynthesisCounterProfile


@pytest.fixture
def counters(agent_files, monkeypatch):
    data, base, path = agent_files
    profile = SynthesisCounterProfile.from_baseline(
        json.loads(path.read_text()), policy="findings-on-synthesis-required-gaps-v1"
    )
    path.write_text(canonical_json(profile))
    original = AgentCounter(data, base, path, finish_policy=profile.policy)
    # Test-only tiny assets; production always validates the pinned public recipe.
    monkeypatch.setattr(
        variant, "public_single_recipe", lambda: SimpleNamespace(binding=original.synthesis_binding)
    )
    return original, variant.ConditionalDescriptionCounter(original, variant.description_binding())


def test_exact_research_leaf_and_unchanged_forced_wires(counters):
    baseline, candidate = counters
    wires = counter_probe_wires(baseline.model_tag, finish_policy=baseline.finish_policy)
    changed = variant.description_probe_wires(candidate)
    assert len(wires) == len(changed) == 5
    assert changed["finish_only_history"] == wires["finish_only_history"]
    for key, wire in changed.items():
        old, new = json.loads(wires[key]), json.loads(wire)
        if key != "finish_only_history":
            assert new["tools"][2]["function"]["description"] == variant.REPLACEMENT
            new["tools"][2]["function"]["description"] = variant.BASELINE
        assert new == old
        estimate = candidate.estimate(wire)
        rendered = baseline.template.render(
            messages=json.loads(wire)["messages"],
            tools=json.loads(wire)["tools"],
            add_generation_prompt=True,
            enable_thinking=False,
        )
        assert estimate.request_hash == text_sha256(wire)
        assert estimate.frame_hash == text_sha256(rendered)
        assert estimate.counter_profile_hash == candidate.profile_hash != baseline.profile_hash
        assert estimate.tool_schema_hash == text_sha256(_json(json.loads(wire)["tools"]))
        assert estimate.wire_bytes == len(wire.encode())
        assert estimate.estimated_input == (
            estimate.rendered_tokens
            + max(estimate.wire_tokens, (estimate.wire_bytes + 3) // 4)
            + 256
            + estimate.message_count * 16
            + len(candidate.tools) * 32
        )
    assert candidate.synthesis_tools == baseline.synthesis_tools
    assert baseline.tools[2]["function"]["description"] == variant.BASELINE
    view = candidate.tools
    view[2]["function"]["description"] = "mutated"
    assert candidate.tools[2]["function"]["description"] == variant.REPLACEMENT


@pytest.mark.parametrize(
    "fault", ["baseline", "other_leaf", "format", "output", "duplicate", "nan", "history", "option"]
)
def test_complete_original_wire_is_validated(counters, fault):
    _, candidate = counters
    wire = variant.description_probe_wires(candidate)["simple_tools"]
    body = json.loads(wire)
    if fault == "baseline":
        body["tools"][2]["function"]["description"] = variant.BASELINE
    elif fault == "other_leaf":
        body["tools"][0]["function"]["description"] += "changed"
    elif fault == "format":
        body["format"] = {"type": "string"}
    elif fault == "output":
        body["options"]["num_predict"] = 2048
    elif fault == "history":
        body["messages"].append({"role": "tool", "tool_name": "get_paper", "content": "orphan"})
    elif fault == "option":
        body["options"]["seed"] = False
    wire = _json(body)
    if fault == "duplicate":
        wire = '{"model":"fixture-model",' + wire[1:]
    elif fault == "nan":
        wire = wire.replace('"temperature":0', '"temperature":NaN')
    with pytest.raises(ModelError):
        candidate.estimate(wire, output_ceiling=2048)


@pytest.mark.parametrize(
    "field,value",
    [
        ("proposal_hash", "0" * 64),
        ("replacement", "changed"),
        ("research_registry_hash", "0" * 64),
        ("baseline_binding", None),
    ],
)
def test_binding_and_bypassed_models_cannot_drift(counters, field, value):
    baseline, candidate = counters
    bad = candidate.binding.model_copy(update={field: value})
    with pytest.raises((ValueError, ModelError)):
        variant.ConditionalDescriptionCounter(baseline, bad)


def test_source_drift_and_mixed_public_scope_are_rejected(counters):
    baseline, candidate = counters
    path = baseline._profile_paths[0][0]
    path.write_bytes(path.read_bytes() + b" ")
    with pytest.raises(ModelError):
        candidate.estimate(variant.description_probe_wires(candidate)["simple_tools"])


def test_changed_tools_reach_actual_renderer_and_baseline_cannot_accept_them(counters):
    from jinja2.sandbox import ImmutableSandboxedEnvironment

    baseline, candidate = counters
    baseline.template = ImmutableSandboxedEnvironment(autoescape=False).from_string(
        "{% for tool in tools %}{{tool.function.description}}{% endfor %}"
    )
    old_wire = counter_probe_wires(baseline.model_tag, finish_policy=baseline.finish_policy)[
        "simple_tools"
    ]
    wire = variant.description_probe_wires(candidate)["simple_tools"]
    old, new = baseline.estimate(old_wire), candidate.estimate(wire)
    assert old.frame_hash != new.frame_hash
    assert new.wire_bytes > old.wire_bytes
    assert new.estimated_input > old.estimated_input
    with pytest.raises(ModelError):
        baseline.estimate(wire)


def test_changed_forced_registry_is_refused(counters):
    baseline, candidate = counters
    baseline._synthesis_tools_json = "[]"
    with pytest.raises(ModelError):
        candidate.validate_assets()
