"""Passive explicit-guidance boundaries; no model qualification or production generation."""

import json
from pathlib import Path

import pytest
from pydantic import ValidationError
from test_agent_tokens import agent_files as agent_files
from test_synthesis_finish_policy import policy_files as policy_files
from test_synthesis_finish_policy import selected
from test_tokenizer import counter_files as counter_files

from research_assistant.adapters.model import ModelError
from research_assistant.agent_readiness import qualification_directory
from research_assistant.agent_tokens import AgentCounter, counter_probe_wires
from research_assistant.config import Settings
from research_assistant.contracts import canonical_json, text_sha256
from research_assistant.finish_policies import (
    SynthesisCounterProfile,
    SynthesisFinishBinding,
    synthesis_binding_for_calls,
    synthesis_binding_from_result,
    synthesis_binding_from_runtime,
    synthesis_call_view,
    synthesis_experiment_root,
    synthesis_result,
    synthesis_runtime,
)
from research_assistant.finish_schemas import validate_finish_arguments
from research_assistant.investigate import FINAL, SYSTEM

ROOT = Path(__file__).resolve().parents[2]
NEW = "findings-on-synthesis-limits-v1"


def encoded(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


@pytest.fixture
def limit_files(policy_files):
    profile = SynthesisCounterProfile.from_baseline(
        json.loads(policy_files[2].read_text()), policy=NEW
    )
    path = policy_files[3].with_name("synthesis-limits-profile.json")
    path.write_text(canonical_json(profile))
    return policy_files, path


def limited(files):
    old, profile = files
    return AgentCounter(old[0], old[1], profile, finish_policy=NEW)


def final_wire(counter):
    return dict(
        model=counter.model_tag,
        messages=[
            dict(role="system", content=SYSTEM + FINAL),
            dict(role="user", content="Synthetic passive check"),
        ],
        tools=counter.synthesis_tools,
        stream=False,
        think=False,
        options=dict(temperature=0, seed=0, num_ctx=24000, num_predict=2048),
    )


def test_existing_real_profile_and_binding_bytes_are_unchanged_and_new_pair_is_exact():
    old = SynthesisCounterProfile.model_validate_json(
        (ROOT / "configs/agent-synthesis-profile.json").read_bytes()
    )
    binding = SynthesisFinishBinding.for_profile(old)
    assert (
        text_sha256(canonical_json(old))
        == "89de2bc59595da21fd7259997e7f519e5ed1acae1262980854f5fb1e934a1859"
    )
    assert (
        binding.identity_hash == "bba8de2243e283cfdc62aa5398406cd9a23c576c84cc65be07bbf1b74b5d7d0a"
    )
    baseline = json.loads((ROOT / "configs/agent-profile.json").read_bytes())
    new = SynthesisCounterProfile.from_baseline(baseline, policy=NEW)
    expected = old.model_dump(mode="json") | dict(
        profile_version="agent-counter-synthesis-limits-v1",
        synthesis_tool_schema_sha256="e1613df8183f1a2a2d79a803175c5169006b22e4cedc743ed6223fa6d8a2df55",
    )
    assert new.model_dump(mode="json") == expected
    assert new.policy == NEW and old.policy == "findings-on-synthesis-v1"
    assert new == SynthesisCounterProfile.model_validate_json(
        (ROOT / "configs/agent-synthesis-limits-profile.json").read_bytes()
    )
    assert SynthesisFinishBinding.for_profile(new).identity_hash != binding.identity_hash


def test_description_is_only_native_definition_delta_and_cannot_be_mutated(limit_files):
    counter = limited(limit_files)
    old = selected(limit_files[0])
    assert counter.tools == old.tools
    before, after = old.synthesis_tools, counter.synthesis_tools
    declaration = json.loads(
        (ROOT / "docs/evidence/investigate/synthesis-cardinality-decision.json").read_bytes()
    )
    assert (
        after[0]["function"]["description"]
        == before[0]["function"]["description"] + declaration["description_suffix"]
    )
    assert text_sha256(encoded(after)) == declaration["candidate_synthesis_tool_hash"]
    after[0]["function"]["description"] = before[0]["function"]["description"]
    assert after == before
    changed = counter.synthesis_tools
    changed[0]["function"]["parameters"].clear()
    assert (
        counter.synthesis_tools[0]["function"]["parameters"] == before[0]["function"]["parameters"]
    )
    counter.validate_assets()


def test_counter_permissions_and_five_shapes_are_phase_specific(limit_files):
    counter = limited(limit_files)
    old = selected(limit_files[0])
    a = counter_probe_wires(counter.model_tag, finish_policy=old.finish_policy)
    b = counter_probe_wires(counter.model_tag, finish_policy=NEW)
    assert list(a) == list(b) and all(a[k] == b[k] for k in list(a)[:4])
    for wire in b.values():
        counter.estimate(wire)
    changed = json.loads(b["finish_only_history"])
    baseline = json.loads(a["finish_only_history"])
    changed["tools"][0]["function"]["description"] = baseline["tools"][0]["function"]["description"]
    assert changed == baseline
    with pytest.raises(ModelError):
        counter.estimate(a["finish_only_history"])
    with pytest.raises(ModelError):
        old.estimate(b["finish_only_history"])
    counter.estimate(encoded(final_wire(counter)), output_ceiling=2048)
    with pytest.raises(ModelError):
        counter.estimate(encoded(final_wire(counter)))


def test_new_binding_is_self_contained_and_namespace_is_passive(limit_files, tmp_path):
    counter = limited(limit_files)
    old = selected(limit_files[0])
    binding = counter.synthesis_binding
    assert binding.policy == NEW and binding.profile_hash == counter.profile_hash
    assert binding.baseline_profile_hash == old.synthesis_binding.baseline_profile_hash
    assert synthesis_binding_from_result(synthesis_result(binding)) == binding
    assert synthesis_binding_from_runtime(synthesis_runtime(binding)) == binding
    assert synthesis_experiment_root(binding).parts == (
        "experiments",
        "synthesis-finish-variants",
        binding.identity_hash,
    )
    settings = Settings(data_dir=tmp_path / "absent")
    assert qualification_directory(settings, counter) != qualification_directory(settings, old)
    assert not settings.data_dir.exists()
    calls = [dict(synthesis_finish_binding=binding.model_dump(mode="json"))] * 2
    assert synthesis_binding_for_calls(calls) == binding
    calls[1] = dict(synthesis_finish_binding=old.synthesis_binding.model_dump(mode="json"))
    with pytest.raises(ValueError):
        synthesis_binding_for_calls(calls)


@pytest.mark.parametrize(
    "fault", ["policy", "version", "tool_hash", "schema_hash", "guard_float", "guard_bool", "extra"]
)
def test_profile_binding_cannot_cross_pair_or_coerce(limit_files, fault):
    counter = limited(limit_files)
    binding = counter.synthesis_binding.model_dump(mode="json")
    if fault == "policy":
        binding["policy"] = "findings-on-synthesis-v1"
    elif fault == "version":
        binding["profile"]["profile_version"] = "agent-counter-synthesis-v1"
    elif fault == "tool_hash":
        binding["profile"]["synthesis_tool_schema_sha256"] = "0" * 64
    elif fault == "schema_hash":
        binding["profile"]["synthesis_schema_sha256"] = "0" * 64
    elif fault == "guard_float":
        binding["profile"]["fixed_guard"] = 256.0
    elif fault == "guard_bool":
        binding["profile"]["message_guard"] = True
    else:
        binding["profile"]["suffix"] = "arbitrary"
    if fault in {"guard_float", "guard_bool"}:
        with pytest.raises(ValidationError):
            SynthesisCounterProfile.model_validate_json(encoded(binding["profile"]))
    with pytest.raises(ValidationError):
        SynthesisFinishBinding.model_validate_json(encoded(binding))


@pytest.mark.parametrize(
    "fault", ["old_profile_new_policy", "new_profile_old_policy", "unknown", "mixed_view"]
)
def test_counter_requires_explicit_matching_selection(limit_files, fault):
    old, profile = limit_files
    policy = NEW
    view = "full"
    if fault == "old_profile_new_policy":
        profile = old[3]
    elif fault == "new_profile_old_policy":
        policy = "findings-on-synthesis-v1"
    elif fault == "unknown":
        policy = "unknown"
    else:
        view = "findings-v1"
    with pytest.raises(ModelError):
        AgentCounter(old[0], old[1], profile, finish_policy=policy, finish_view=view)


@pytest.mark.parametrize(
    "fault",
    ["none", "old_description", "arbitrary_description", "schema", "options", "system", "phase"],
)
def test_portable_phase_binds_exact_guidance_without_assets(limit_files, monkeypatch, fault):
    counter = limited(limit_files)
    binding = counter.synthesis_binding
    wire = final_wire(counter)
    if fault == "old_description":
        wire["tools"] = selected(limit_files[0]).synthesis_tools
    elif fault == "arbitrary_description":
        wire["tools"][0]["function"]["description"] += " extra"
    elif fault == "schema":
        wire["tools"][0]["function"]["parameters"]["properties"]["gaps"]["maxItems"] = 4
    elif fault == "options":
        wire["options"]["num_predict"] = 512
    elif fault == "system":
        wire["messages"][0]["content"] += " changed"

    def denied(*a, **k):
        pytest.fail("passive phase interpretation attempted assets")

    monkeypatch.setattr("research_assistant.agent_tokens.read_regular", denied)
    monkeypatch.setattr("research_assistant.adapters.tokenizer.read_regular", denied)
    if fault == "none":
        assert synthesis_call_view(binding, encoded(wire), True) == "findings-v1"
    else:
        with pytest.raises(ValueError):
            synthesis_call_view(binding, encoded(wire), fault != "phase")


def test_explicit_guidance_does_not_relax_four_gap_rejection(limit_files):
    counter = limited(limit_files)
    assert (
        counter.synthesis_tools[0]["function"]["parameters"]["properties"]["gaps"]["maxItems"] == 3
    )
    args = dict(completeness="insufficient", gaps=["gap"] * 4)
    validate_finish_arguments(args, "full")
    with pytest.raises(ValueError):
        validate_finish_arguments(args, "findings-v1")


def test_changed_guidance_builder_invalidates_assets_but_sealed_view_stays_fixed(
    limit_files, monkeypatch
):
    import research_assistant.finish_policies as module

    counter = limited(limit_files)
    view = counter.synthesis_tools
    monkeypatch.setattr(module, "SYNTHESIS_LIMIT_GUIDANCE", " changed")
    assert counter.synthesis_tools == view
    with pytest.raises(ModelError):
        counter.validate_assets()
