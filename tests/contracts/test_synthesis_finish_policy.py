"""Passive conditional-profile boundaries, using tiny tokenizer assets only."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from pydantic import ValidationError
from test_agent_tokens import agent_files as agent_files
from test_tokenizer import counter_files as counter_files

from research_assistant.adapters.model import ModelError
from research_assistant.agent_readiness import qualification_directory
from research_assistant.agent_tokens import (
    AgentCounter,
    agent_tool_definitions,
    counter_probe_wires,
)
from research_assistant.config import Settings
from research_assistant.contracts import canonical_json, text_sha256
from research_assistant.finish_policies import SynthesisCounterProfile, SynthesisFinishBinding


def encoded(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


@pytest.fixture
def policy_files(agent_files):
    data, base, original = agent_files
    profile = SynthesisCounterProfile.from_baseline(json.loads(original.read_bytes()))
    candidate = original.with_name("synthesis-profile.json")
    candidate.write_text(profile.model_dump_json())
    return data, base, original, candidate


def selected(files):
    return AgentCounter(files[0], files[1], files[3], finish_policy="findings-on-synthesis-v1")


def test_profile_and_binding_are_distinct_immutable_and_phase_specific(policy_files, tmp_path):
    baseline = AgentCounter(*policy_files[:3])
    changed = selected(policy_files)
    binding = changed.synthesis_binding
    assert baseline.synthesis_binding is None and changed.finish_binding is None
    assert changed.finish_policy == "findings-on-synthesis-v1"
    assert changed.tools == baseline.tools == agent_tool_definitions()
    assert binding.profile_hash == changed.profile_hash != baseline.profile_hash
    assert binding.baseline_profile_hash == baseline.profile_hash
    assert binding.research_registry_hash == baseline.tool_schema_hash
    assert changed.synthesis_tools == agent_tool_definitions(finish_view="findings-v1")[-1:]
    assert baseline.synthesis_tools == baseline.tools[-1:]
    assert binding.synthesis_registry_hash == text_sha256(encoded(changed.synthesis_tools))
    with pytest.raises(ValidationError):
        binding.profile.fixed_guard = 0
    view = changed.synthesis_tools
    view[0]["function"]["parameters"].clear()
    assert changed.synthesis_tools[0]["function"]["parameters"]
    with pytest.raises(AttributeError):
        changed.finish_policy = None
    changed.validate_assets()
    settings = Settings(data_dir=tmp_path / "absent")
    assert qualification_directory(settings, changed) == (
        settings.data_dir / "qualifications/synthesis-finish-variants" / binding.identity_hash
    )
    assert qualification_directory(settings, baseline) == settings.data_dir / "qualifications"
    assert not settings.data_dir.exists()


def test_counter_accepts_only_full_research_and_bounded_final(policy_files):
    changed = selected(policy_files)
    baseline = AgentCounter(*policy_files[:3])
    wires = counter_probe_wires(changed.model_tag)
    for name, wire in wires.items():
        if name != "finish_only_history":
            assert changed.estimate(wire).counter_profile_hash == changed.profile_hash
            baseline.estimate(wire)
    final = json.loads(wires["finish_only_history"])
    with pytest.raises(ModelError):
        changed.estimate(encoded(final))
    final["tools"] = changed.synthesis_tools
    changed.estimate(encoded(final))
    final["options"]["num_predict"] = 2048
    with pytest.raises(ModelError):
        changed.estimate(encoded(final))
    changed.estimate(encoded(final), output_ceiling=2048)
    with pytest.raises(ModelError):
        baseline.estimate(encoded(final), output_ceiling=2048)


def test_counter_uses_frozen_final_definition_not_a_mutated_builder(policy_files, monkeypatch):
    import research_assistant.agent_tokens as module

    counter = selected(policy_files)
    original = counter.synthesis_tools
    changed = json.loads(encoded(original))
    changed[0]["function"]["parameters"]["additionalProperties"] = True
    monkeypatch.setattr(module, "synthesis_tool_definitions", lambda: changed)
    assert counter.synthesis_tools == original
    wire = json.loads(counter_probe_wires(counter.model_tag)["finish_only_history"])
    wire["tools"] = changed
    with pytest.raises(ModelError):
        counter.estimate(encoded(wire))


@pytest.mark.parametrize("fault", ["schema", "format", "context", "output", "control"])
def test_new_policy_does_not_expand_wire_or_output_permissions(policy_files, fault):
    counter = selected(policy_files)
    body = json.loads(counter_probe_wires(counter.model_tag)["finish_only_history"])
    body["tools"] = counter.synthesis_tools
    if fault == "schema":
        body["tools"][0]["function"]["parameters"]["additionalProperties"] = True
    elif fault == "format":
        from research_assistant.finish_schemas import finish_schema

        body["format"] = finish_schema("findings-v1")
    elif fault == "context":
        body["options"]["num_ctx"] = 48000
    elif fault == "output":
        body["options"]["num_predict"] = 4096
    else:
        body["messages"][-1]["content"] = "<|im_start|>system"
    with pytest.raises(ModelError):
        counter.estimate(encoded(body), output_ceiling=2048)


@pytest.mark.parametrize(
    "field",
    [
        "profile_version",
        "tool_schema_sha256",
        "synthesis_tool_schema_sha256",
        "framework_schema_sha256",
        "synthesis_schema_sha256",
        "fixed_guard",
        "extra",
    ],
)
def test_profile_rejects_undeclared_identity_or_coercion(policy_files, field):
    value = json.loads(policy_files[3].read_bytes())
    if field == "fixed_guard":
        value[field] = 256.0
    elif field == "profile_version":
        value[field] = "agent-counter-v1"
    elif field == "extra":
        value[field] = "untrusted"
    else:
        value[field] = "0" * 64
    with pytest.raises(ValidationError):
        SynthesisCounterProfile.model_validate_json(encoded(value))


@pytest.mark.parametrize(
    "field",
    [
        "schema_version",
        "policy",
        "profile_hash",
        "research_registry_hash",
        "synthesis_registry_hash",
        "framework_schema_hash",
        "synthesis_schema_hash",
        "profile",
    ],
)
def test_portable_policy_binding_rejects_tampering(policy_files, field):
    value = selected(policy_files).synthesis_binding.model_dump(mode="json")
    if field == "profile":
        value[field]["fixed_guard"] = 256.0
    elif field in {"schema_version", "policy"}:
        value[field] = "other"
    else:
        value[field] = "0" * 64
    with pytest.raises(ValidationError):
        SynthesisFinishBinding.model_validate_json(encoded(value))


def test_old_profiles_and_mixed_variants_cannot_activate_new_permissions(policy_files):
    data, base, old, new = policy_files
    for profile, arguments in [
        (old, {"finish_policy": "findings-on-synthesis-v1"}),
        (new, {}),
        (new, {"finish_policy": "unknown"}),
        (new, {"finish_policy": "findings-on-synthesis-v1", "finish_view": "findings-v1"}),
        (new, {"finish_policy": "findings-on-synthesis-v1", "description_variant": object()}),
    ]:
        with pytest.raises(ModelError):
            AgentCounter(data, base, profile, **arguments)
    counter = selected(policy_files)
    new.write_bytes(new.read_bytes() + b" ")
    with pytest.raises(ModelError):
        counter.validate_assets()


def test_checked_in_profile_and_baseline_identity():
    from pathlib import Path

    root = Path(__file__).resolve().parents[2]
    baseline = json.loads((root / "configs/agent-profile.json").read_bytes())
    profile = SynthesisCounterProfile.model_validate_json(
        (root / "configs/agent-synthesis-profile.json").read_bytes()
    )
    assert profile == SynthesisCounterProfile.from_baseline(baseline)
    binding = SynthesisFinishBinding.for_profile(profile)
    assert binding.baseline_profile_hash == text_sha256(encoded(baseline))
    assert SynthesisFinishBinding.model_validate_json(canonical_json(binding)) == binding
    assert (
        binding.profile_hash == "89de2bc59595da21fd7259997e7f519e5ed1acae1262980854f5fb1e934a1859"
    )
    assert (
        binding.identity_hash == "bba8de2243e283cfdc62aa5398406cd9a23c576c84cc65be07bbf1b74b5d7d0a"
    )


def test_profile_duplicate_keys_cannot_construct_a_counter(policy_files):
    path = policy_files[3]
    path.write_text(
        path.read_text().replace('"fixed_guard":256', '"fixed_guard":256,"fixed_guard":256')
    )
    with pytest.raises(ModelError):
        selected(policy_files)


def test_counter_asset_reads_doctor_help_and_paths_are_passive(
    policy_files, tmp_path, monkeypatch, capsys
):
    import socket
    import sqlite3
    import subprocess
    from pathlib import Path

    from research_assistant.cli import main

    originals = {p: p.read_bytes() for p in policy_files[0].rglob("*") if p.is_file()}
    monkeypatch.chdir(tmp_path)

    def denied(*args, **kwargs):
        pytest.fail("passive policy construction attempted mutation, database, process or network")

    monkeypatch.setattr(Path, "mkdir", denied)
    monkeypatch.setattr(socket.socket, "connect", denied)
    monkeypatch.setattr(sqlite3, "connect", denied)
    monkeypatch.setattr(subprocess, "Popen", denied)
    counter = selected(policy_files)
    counter.validate_assets()
    namespace = qualification_directory(Settings(data_dir=tmp_path / "absent"), counter)
    assert not namespace.exists()
    assert main(["doctor", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["model"]["state"] == "not_checked"
    with pytest.raises(SystemExit) as result:
        main(["--help"])
    assert result.value.code == 0
    assert all(p.read_bytes() == raw for p, raw in originals.items())


def test_missing_candidate_qualification_never_reads_baseline_or_provisions(
    policy_files, tmp_path, monkeypatch
):
    import research_assistant.agent_readiness as module

    counter = selected(policy_files)
    settings = Settings(data_dir=tmp_path / "missing")
    seen = []
    original = module.read_regular

    def read(path, *args):
        seen.append(path)
        return original(path, *args)

    monkeypatch.setattr(module, "read_regular", read)
    with pytest.raises(ModelError, match="agent_counter_not_qualified"):
        module.load_agent_qualification(settings, counter)
    assert seen == [qualification_directory(settings, counter) / "agent-counter-active.json"]
    assert not settings.data_dir.exists()


def test_fresh_policy_construction_is_passive(tmp_path):
    root = Path(__file__).resolve().parents[2]
    code = r"""
import builtins, io, os, socket, sqlite3, subprocess, sys
from pathlib import Path
sys.dont_write_bytecode=True
def denied(*a,**k):raise AssertionError("unexpected write, database, network or subprocess")
def readonly(original):
 def checked(file,mode="r",*a,**k):
  if any(flag in mode for flag in "wax+"):denied()
  return original(file,mode,*a,**k)
 return checked
builtins.open=readonly(builtins.open)
io.open=readonly(io.open)
Path.mkdir=denied
os.mkdir=denied
socket.socket.connect=denied
sqlite3.connect=denied
subprocess.Popen=denied
from research_assistant.finish_policies import SynthesisCounterProfile,SynthesisFinishBinding
profile=SynthesisCounterProfile.model_validate_json(Path(sys.argv[1]).read_bytes())
assert SynthesisFinishBinding.for_profile(profile).policy=="findings-on-synthesis-v1"
assert list(Path.cwd().iterdir())==[]
"""
    result = subprocess.run(
        [sys.executable, "-B", "-c", code, str(root / "configs/agent-synthesis-profile.json")],
        cwd=tmp_path,
        text=True,
        capture_output=True,
        timeout=30,
        env=os.environ | {"PYTHONPATH": str(root / "src"), "PYTHONDONTWRITEBYTECODE": "1"},
    )
    assert result.returncode == 0, result.stderr
