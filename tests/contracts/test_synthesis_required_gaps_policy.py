"""Required native field foundation; synthetic fixtures never qualify actual model behavior."""

import copy
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from pydantic import ValidationError
from test_agent_tokens import agent_files as agent_files
from test_synthesis_finish_policy import policy_files as policy_files
from test_synthesis_gaps_policy import final_wire
from test_tokenizer import counter_files as counter_files

from research_assistant.adapters.model import ModelError
from research_assistant.agent_readiness import load_agent_qualification, qualification_directory
from research_assistant.agent_state import InvestigationCheckpoint
from research_assistant.agent_tokens import (
    AgentCounter,
    agent_tool_definitions,
    counter_probe_wires,
)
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
    synthesis_tool_definitions,
)
from research_assistant.finish_schemas import (
    FinishSchemaBinding,
    finish_schema,
    validate_finish_arguments,
)
from research_assistant.tracing import record_schema_hash

ROOT = Path(__file__).resolve().parents[2]
POLICY = "findings-on-synthesis-required-gaps-v1"
VIEW = "findings-required-gaps-v1"
OLD = (
    "findings-on-synthesis-v1",
    "findings-on-synthesis-limits-v1",
    "findings-on-synthesis-gaps-v1",
)


def encoded(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


@pytest.fixture
def required_files(policy_files):
    profile = SynthesisCounterProfile.from_baseline(
        json.loads(policy_files[2].read_bytes()), policy=POLICY
    )
    path = policy_files[3].with_name("required-gaps-profile.json")
    path.write_text(canonical_json(profile))
    return policy_files, path


def selected(files):
    base, profile = files
    return AgentCounter(base[0], base[1], profile, finish_policy=POLICY)


def test_exact_prospective_identities_old_records_and_checkpoint_stay_unchanged():
    baseline = json.loads((ROOT / "configs/agent-profile.json").read_bytes())
    profile = SynthesisCounterProfile.from_baseline(baseline, policy=POLICY)
    binding = SynthesisFinishBinding.for_profile(profile)
    decision = json.loads(
        (ROOT / "docs/evidence/investigate/required-gaps-decision.json").read_bytes()
    )["candidate"]
    assert profile == SynthesisCounterProfile.model_validate_json(
        (ROOT / "configs/agent-synthesis-required-gaps-profile.json").read_bytes()
    )
    assert text_sha256(canonical_json(profile)) == decision["profile_hash"]
    assert binding.identity_hash == decision["binding_hash"]
    assert text_sha256(encoded(finish_schema(VIEW))) == decision["raw_native_schema_hash"]
    assert (
        text_sha256(encoded(synthesis_tool_definitions(POLICY))) == decision["native_registry_hash"]
    )
    assert profile.synthesis_view == binding.synthesis_view == VIEW
    assert binding.baseline_profile_hash == text_sha256(encoded(baseline))
    assert record_schema_hash(InvestigationCheckpoint) == (
        "d2a173b63747e2aa3c93892809c4c0feb3362f4fd7f340c0b02d8f97e642c8dd"
    )
    for name, old_policy in zip(
        ("synthesis", "synthesis-limits", "synthesis-gaps"), OLD, strict=True
    ):
        saved = json.loads((ROOT / f"configs/agent-{name}-profile.json").read_bytes())
        old = SynthesisCounterProfile.from_baseline(baseline, policy=old_policy)
        assert old.model_dump(mode="json") == saved
        assert "synthesis_view" not in saved and old.synthesis_view == "findings-v1"
        assert SynthesisFinishBinding.for_profile(old).synthesis_view == "findings-v1"


def test_presence_and_default_are_only_schema_delta_descriptions_are_exact(required_files):
    old = synthesis_tool_definitions(OLD[-1])
    new = synthesis_tool_definitions(POLICY)
    assert new[0]["function"]["description"] == old[0]["function"]["description"]
    parameters = new[0]["function"]["parameters"]
    assert parameters["required"] == ["completeness", "gaps"]
    assert "default" not in parameters["properties"]["gaps"]
    assert "minItems" not in parameters["properties"]["gaps"]
    parameters["required"].remove("gaps")
    parameters["properties"]["gaps"]["default"] = []
    assert new == old
    schema = finish_schema(VIEW)
    schema["required"].remove("gaps")
    schema["properties"]["gaps"]["default"] = []
    assert schema == finish_schema("findings-v1")
    counter = selected(required_files)
    independent = counter.synthesis_tools
    independent[0]["function"]["parameters"].clear()
    assert counter.synthesis_tools == synthesis_tool_definitions(POLICY)
    counter.validate_assets()


@pytest.mark.parametrize("view", ["full", "findings-v1", VIEW])
@pytest.mark.parametrize(
    "completeness,gaps",
    [
        ("partial", None),
        ("partial", []),
        ("insufficient", None),
        ("insufficient", []),
        ("partial", ["Synthetic missing context"]),
        ("insufficient", ["Synthetic missing context"]),
        ("complete", None),
        ("complete", []),
        ("partial", ["gap"] * 4),
        ("partial", ["x" * 241]),
    ],
)
def test_original_incomplete_rules_and_explicit_complete_empty_array(view, completeness, gaps):
    value = dict(
        completeness=completeness,
        findings=[]
        if completeness == "insufficient"
        else [
            dict(claim="Synthetic fixture only", level="abstract", evidence_ids=["passage:fixture"])
        ],
    )
    if gaps is not None:
        value["gaps"] = gaps
    before = copy.deepcopy(value)
    accepted = (
        (completeness == "complete" and (gaps is not None or view != VIEW))
        or (completeness != "complete" and bool(gaps))
    ) and (view == "full" or gaps is None or (len(gaps) <= 3 and all(len(g) <= 240 for g in gaps)))
    if accepted:
        checked = validate_finish_arguments(value, view)
        assert checked.completeness == completeness
    else:
        with pytest.raises(ValueError):
            validate_finish_arguments(value, view)
    assert value == before  # No inserted default, moved uncertainty or repaired response.


@pytest.mark.parametrize("other", OLD)
def test_old_new_counters_wires_and_phase_readers_are_isolated(required_files, other):
    files, path = required_files
    prior = SynthesisCounterProfile.from_baseline(json.loads(files[2].read_bytes()), policy=other)
    old_path = path.with_name("prior.json")
    old_path.write_text(canonical_json(prior))
    old = AgentCounter(files[0], files[1], old_path, finish_policy=other)
    new = selected(required_files)
    for profile, policy in ((old_path, POLICY), (path, other)):
        with pytest.raises(ModelError):
            AgentCounter(files[0], files[1], profile, finish_policy=policy)
    a = counter_probe_wires(old.model_tag, finish_policy=other)
    b = counter_probe_wires(new.model_tag, finish_policy=POLICY)
    assert list(a) == list(b) and list(a.values())[:4] == list(b.values())[:4]
    assert old.tools == new.tools == agent_tool_definitions()
    for wire in b.values():
        new.estimate(wire)
    with pytest.raises(ModelError):
        old.estimate(b["finish_only_history"])
    with pytest.raises(ModelError):
        new.estimate(a["finish_only_history"])
    with pytest.raises(ValueError):
        synthesis_call_view(new.synthesis_binding, encoded(final_wire(old)), True)
    with pytest.raises(ValueError):
        synthesis_call_view(old.synthesis_binding, encoded(final_wire(new)), True)


@pytest.mark.parametrize("policy", [None, POLICY])
def test_direct_required_view_selection_and_legacy_binding_remain_denied(required_files, policy):
    files, path = required_files
    with pytest.raises(ModelError):
        AgentCounter(files[0], files[1], path, finish_view=VIEW, finish_policy=policy)
    with pytest.raises(ModelError):
        counter_probe_wires("fixture", finish_view=VIEW, finish_policy=policy)
    with pytest.raises(ValidationError):
        FinishSchemaBinding.for_profile(json.loads(path.read_bytes()))


@pytest.mark.parametrize(
    "fault", ["policy", "version", "schema", "registry", "bool", "float", "extra"]
)
def test_strict_profile_binding_identity_rejects_cross_pair_coercion(required_files, fault):
    value = selected(required_files).synthesis_binding.model_dump(mode="json")
    if fault == "policy":
        value["policy"] = OLD[-1]
    elif fault == "version":
        value["profile"]["profile_version"] = "agent-counter-synthesis-gaps-v1"
    elif fault == "schema":
        value["profile"]["synthesis_schema_sha256"] = text_sha256(
            encoded(finish_schema("findings-v1"))
        )
    elif fault == "registry":
        value["profile"]["synthesis_tool_schema_sha256"] = text_sha256(
            encoded(synthesis_tool_definitions(OLD[-1]))
        )
    elif fault == "bool":
        value["profile"]["message_guard"] = True
    elif fault == "float":
        value["profile"]["fixed_guard"] = 256.0
    else:
        value["profile"]["synthesis_view"] = VIEW
    with pytest.raises(ValidationError):
        SynthesisFinishBinding.model_validate_json(encoded(value))


@pytest.mark.parametrize(
    "fault", [None, "default", "required", "description", "phase", "format", "output"]
)
def test_exact_portable_phase_and_field_presence_without_asset_access(
    required_files, monkeypatch, fault
):
    counter = selected(required_files)
    wire = final_wire(counter)
    parameters = wire["tools"][0]["function"]["parameters"]
    if fault == "default":
        parameters["properties"]["gaps"]["default"] = []
    elif fault == "required":
        parameters["required"].remove("gaps")
    elif fault == "description":
        wire["tools"][0]["function"]["description"] += " extra"
    elif fault == "format":
        wire["format"] = finish_schema(VIEW)
    elif fault == "output":
        wire["options"]["num_predict"] = 512

    def denied(*a, **k):
        pytest.fail("passive phase interpretation attempted asset IO")

    monkeypatch.setattr("research_assistant.agent_tokens.read_regular", denied)
    if fault is None:
        assert synthesis_call_view(counter.synthesis_binding, encoded(wire), True) == VIEW
    else:
        with pytest.raises(ValueError):
            synthesis_call_view(counter.synthesis_binding, encoded(wire), fault != "phase")


def test_portable_roundtrips_derived_view_and_absent_readiness_are_passive(
    required_files, tmp_path
):
    counter = selected(required_files)
    binding = counter.synthesis_binding
    assert synthesis_binding_from_runtime(synthesis_runtime(binding)) == binding
    assert synthesis_binding_from_result(synthesis_result(binding)) == binding
    assert "synthesis_view" not in binding.model_dump(mode="json")
    assert (
        synthesis_experiment_root(binding)
        == Path("experiments/synthesis-finish-variants") / binding.identity_hash
    )
    calls = [dict(synthesis_finish_binding=binding.model_dump(mode="json"))] * 2
    assert synthesis_binding_for_calls(calls) == binding
    calls[1] = {}
    with pytest.raises(ValueError):
        synthesis_binding_for_calls(calls)
    settings = Settings(data_dir=tmp_path / "absent")
    assert (
        qualification_directory(settings, counter)
        == settings.data_dir / "qualifications/synthesis-finish-variants" / binding.identity_hash
    )
    with pytest.raises(ModelError, match="agent_counter_not_qualified"):
        load_agent_qualification(settings, counter)
    assert not settings.data_dir.exists()


def test_changed_schema_builder_invalidates_counter_without_mutating_sealed_tools(
    required_files, monkeypatch
):
    import research_assistant.agent_tokens as module

    counter = selected(required_files)
    saved = counter.synthesis_tools
    original = module.synthesis_tool_definitions

    def mutated(policy):
        tools = original(policy)
        tools[0]["function"]["parameters"]["required"].remove("gaps")
        return tools

    monkeypatch.setattr(module, "synthesis_tool_definitions", mutated)
    monkeypatch.setattr("research_assistant.finish_policies.synthesis_tool_definitions", mutated)
    assert counter.synthesis_tools == saved
    with pytest.raises(ModelError):
        counter.validate_assets()


def test_counter_help_doctor_never_provision(required_files, tmp_path, monkeypatch, capsys):
    import socket
    import sqlite3
    import subprocess

    from research_assistant.cli import main

    monkeypatch.chdir(tmp_path)
    before = {p: p.read_bytes() for p in required_files[0][0].rglob("*") if p.is_file()}

    def denied(*a, **k):
        pytest.fail("passive required-gap foundation attempted provisioning/inference")

    monkeypatch.setattr(Path, "mkdir", denied)
    monkeypatch.setattr(socket.socket, "connect", denied)
    monkeypatch.setattr(sqlite3, "connect", denied)
    monkeypatch.setattr(subprocess, "Popen", denied)
    counter = selected(required_files)
    counter.validate_assets()
    assert (
        synthesis_binding_from_runtime(synthesis_runtime(counter.synthesis_binding)).synthesis_view
        == VIEW
    )
    assert not qualification_directory(Settings(data_dir=tmp_path / "absent"), counter).exists()
    assert main(["doctor", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["model"]["state"] == "not_checked"
    with pytest.raises(SystemExit) as result:
        main(["--help"])
    assert result.value.code == 0
    assert all(p.read_bytes() == raw for p, raw in before.items())


@pytest.mark.parametrize("fault", ["blank", "null", "string", "extra", "duplicate", "claim"])
def test_required_presence_never_weakens_existing_typed_validation(fault):
    value = dict(
        completeness="partial",
        gaps=["Synthetic missing context"],
        findings=[
            dict(claim="Synthetic claim", level="abstract", evidence_ids=["passage:fixture"])
        ],
    )
    if fault == "blank":
        value["gaps"] = [" "]
    elif fault == "null":
        value["gaps"] = None
    elif fault == "string":
        value["gaps"] = "Synthetic missing context"
    elif fault == "extra":
        value["repair"] = True
    elif fault == "duplicate":
        value["findings"][0]["evidence_ids"] *= 2
    else:
        value["findings"][0]["claim"] = "x" * 241
    with pytest.raises(ValueError):
        validate_finish_arguments(value, VIEW)


@pytest.mark.parametrize(
    "fault", ["missing_opt_in", "description_variant", "duplicate", "changed_file"]
)
def test_counter_profile_requires_exact_explicit_unmodified_selection(required_files, fault):
    files, path = required_files
    arguments = dict(finish_policy=POLICY)
    if fault == "missing_opt_in":
        arguments = {}
    elif fault == "description_variant":
        arguments["description_variant"] = object()
    elif fault == "duplicate":
        path.write_text(
            path.read_text().replace('"fixed_guard":256', '"fixed_guard":256,"fixed_guard":256')
        )
    else:
        counter = selected(required_files)
        path.write_bytes(path.read_bytes() + b" ")
        with pytest.raises(ModelError):
            counter.validate_assets()
        return
    with pytest.raises(ModelError):
        AgentCounter(files[0], files[1], path, **arguments)


@pytest.mark.parametrize("policy", ["unknown", None, False, 1])
def test_unknown_policy_never_falls_through(policy):
    baseline = json.loads((ROOT / "configs/agent-profile.json").read_bytes())
    with pytest.raises(ValueError):
        SynthesisCounterProfile.from_baseline(baseline, policy=policy)
    with pytest.raises(ValueError):
        synthesis_tool_definitions(policy)


def test_portable_research_remains_full_and_phase_type_is_strict(required_files):
    from research_assistant.investigate import SYSTEM

    counter = selected(required_files)
    wire = final_wire(counter)
    wire["messages"][0]["content"] = SYSTEM
    wire["tools"] = counter.tools
    wire["options"]["num_predict"] = 512
    assert synthesis_call_view(counter.synthesis_binding, encoded(wire), False) == "full"
    for phase in (None, 0, 1, "false"):
        with pytest.raises(ValueError, match="host_phase_required"):
            synthesis_call_view(counter.synthesis_binding, encoded(wire), phase)


def test_fresh_import_and_required_binding_construction_are_read_only(tmp_path):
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
binding=SynthesisFinishBinding.for_profile(profile)
assert binding.synthesis_view=="findings-required-gaps-v1"
assert binding.identity_hash=="ccc35ac82922ba57723c278eecb0f85da62a3aab2c773cfcefc5635f3217666c"
assert list(Path.cwd().iterdir())==[]
"""
    result = subprocess.run(
        [
            sys.executable,
            "-B",
            "-c",
            code,
            str(ROOT / "configs/agent-synthesis-required-gaps-profile.json"),
        ],
        cwd=tmp_path,
        text=True,
        capture_output=True,
        timeout=30,
        env=os.environ | {"PYTHONPATH": str(ROOT / "src"), "PYTHONDONTWRITEBYTECODE": "1"},
    )
    assert result.returncode == 0, result.stderr
