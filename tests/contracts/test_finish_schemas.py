"""Synthetic finish-view boundaries; no actual-model or source-quality evidence."""

import copy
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
from research_assistant.contracts import text_sha256
from research_assistant.evidence import ModelComparison
from research_assistant.finish_schemas import (
    FinishSchemaBinding,
    finish_schema,
    validate_finish_arguments,
)


def encoded(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def digest(value):
    return text_sha256(encoded(value))


@pytest.fixture
def finish_files(agent_files, tmp_path):
    data, base, baseline = agent_files
    profile = json.loads(baseline.read_bytes()) | {
        "tool_schema_sha256": digest(agent_tool_definitions(finish_view="findings-v1"))
    }
    candidate = tmp_path / "finish-profile.json"
    candidate.write_text(encoded(profile))
    return data, base, baseline, candidate


def selected(files):
    return AgentCounter(files[0], files[1], files[3], finish_view="findings-v1")


def finding():
    return {"claim": "Synthetic claim", "evidence_ids": ["evidence:fixture"], "level": "abstract"}


def test_fixed_view_is_a_subset_and_default_bytes_stay_frozen():
    baseline = agent_tool_definitions()
    assert digest(baseline) == "76a96051149c0321b8a5040c661e111edd8063373f79d8ac7d9b2d2fad51a421"
    changed = agent_tool_definitions(finish_view="findings-v1")
    assert digest(changed) == "e321f56f704c7adb5dbd9ec5fd7990969b73e7d55e069c3caaf991bb95b9a4ad"
    assert digest(finish_schema("findings-v1")) == (
        "1d01ca3a7f75c6a12aaef2f9138ee725ebf507ed09122407a671d7f4779f9364"
    )
    assert changed[:5] == baseline[:5]
    assert changed[-1]["function"]["name"] == "ModelComparison"
    assert len(encoded(changed[-1])) < len(encoded(baseline[-1])) // 3
    assert finish_schema() == ModelComparison.model_json_schema()
    schema = finish_schema("findings-v1")
    schema["properties"].clear()
    assert finish_schema("findings-v1")["properties"]
    for value in (
        {"completeness": "complete", "findings": [finding()]},
        {"completeness": "partial", "findings": [finding()], "gaps": ["Synthetic gap"]},
        {"completeness": "insufficient", "gaps": ["Synthetic gap"]},
    ):
        report = validate_finish_arguments(value, "findings-v1")
        assert isinstance(report, ModelComparison)
        assert report.comparison_rows == report.disagreements == ()
        assert report == ModelComparison.model_validate_json(encoded(value))


@pytest.mark.parametrize(
    "fault",
    [
        "empty_complete",
        "missing_gaps",
        "duplicate",
        "claim",
        "ids",
        "qualifiers",
        "qualifier",
        "uncertainty",
        "findings",
        "gaps",
        "gap",
        "extra",
        "level",
        "coercion",
    ],
)
def test_view_keeps_original_rules_and_rejects_unbounded_or_extra_output(fault):
    value = {"completeness": "partial", "findings": [finding()], "gaps": ["Synthetic gap"]}
    item = value["findings"][0]
    if fault == "empty_complete":
        value = {"completeness": "complete"}
    elif fault == "missing_gaps":
        value["gaps"] = []
    elif fault == "duplicate":
        item["evidence_ids"] *= 2
    elif fault == "claim":
        item["claim"] = "x" * 241
    elif fault == "ids":
        item["evidence_ids"] = [f"evidence:{i}" for i in range(4)]
    elif fault == "qualifiers":
        item["qualifiers"] = ["x"] * 3
    elif fault == "qualifier":
        item["qualifiers"] = ["x" * 121]
    elif fault == "uncertainty":
        item["uncertainty"] = "x" * 161
    elif fault == "findings":
        value["findings"] *= 4
    elif fault == "gaps":
        value["gaps"] *= 4
    elif fault == "gap":
        value["gaps"] = ["x" * 241]
    elif fault == "extra":
        value["comparison_rows"] = []
    elif fault == "level":
        item["level"] = "invented"
    else:
        item["claim"] = 5
    with pytest.raises(ValidationError):
        validate_finish_arguments(value, "findings-v1")


def test_explicit_profile_binding_namespace_and_independent_views(finish_files, tmp_path):
    counter = selected(finish_files)
    baseline = AgentCounter(*finish_files[:3])
    binding = counter.finish_binding
    assert binding is not None and baseline.finish_binding is None
    assert counter.finish_view == "findings-v1" and baseline.finish_view == "full"
    assert binding.schema_hash == digest(finish_schema("findings-v1"))
    assert binding.registry_hash == counter.tool_schema_hash
    assert binding.profile_hash == counter.profile_hash != baseline.profile_hash
    binding.profile["fixed_guard"] = 0
    assert counter.finish_binding.profile["fixed_guard"] == 256
    tools = counter.tools
    tools[-1]["function"]["parameters"].clear()
    counter.validate_assets()
    settings = Settings(data_dir=tmp_path / "absent")
    assert qualification_directory(settings) == settings.data_dir / "qualifications"
    assert qualification_directory(settings, baseline) == qualification_directory(settings)
    assert qualification_directory(settings, counter) == (
        qualification_directory(settings)
        / "finish-schema-variants"
        / counter.finish_binding.identity_hash
    )
    assert not settings.data_dir.exists()
    wire = json.loads(next(iter(counter_probe_wires(counter.model_tag).values())))
    wire["tools"] = counter.tools
    estimate = counter.estimate(encoded(wire))
    assert estimate.tool_schema_hash == binding.registry_hash
    wire["tools"] = counter.tools[-1:]
    wire["options"]["num_predict"] = 2048
    counter.estimate(encoded(wire), output_ceiling=2048)
    wire["format"] = finish_schema("findings-v1")
    wire["options"]["num_predict"] = 512
    counter.estimate(encoded(wire))
    wire["format"] = finish_schema()
    with pytest.raises(ModelError):
        counter.estimate(encoded(wire))


@pytest.mark.parametrize(
    "field", ["schema_hash", "registry_hash", "profile_hash", "profile", "view", "extra"]
)
def test_self_contained_binding_rejects_identity_mutation(finish_files, field):
    value = selected(finish_files).finish_binding.model_dump(mode="json")
    if field == "profile":
        value[field]["fixed_guard"] = 0
    elif field == "view":
        value[field] = "full"
    elif field == "extra":
        value[field] = "untrusted"
    else:
        value[field] = "0" * 64
    with pytest.raises(ValidationError):
        FinishSchemaBinding.model_validate_json(encoded(value))


def test_profiles_and_undeclared_or_mixed_selections_fail_closed(finish_files):
    data, base, baseline, candidate = finish_files
    for profile, view in ((baseline, "findings-v1"), (candidate, "full"), (candidate, "other")):
        with pytest.raises(ModelError):
            AgentCounter(data, base, profile, finish_view=view)
    with pytest.raises(ModelError):
        AgentCounter(data, base, candidate, finish_view="findings-v1", description_variant=object())
    with pytest.raises(ValueError):
        agent_tool_definitions(finish_view="findings-v1", description_variant=object())
    with pytest.raises(ValueError):
        finish_schema("unknown")
    counter = selected(finish_files)
    changed = copy.deepcopy(json.loads(candidate.read_bytes()))
    changed["tool_schema_sha256"] = "0" * 64
    candidate.write_text(encoded(changed))
    with pytest.raises(ModelError):
        counter.validate_assets()


def test_checked_in_candidate_profile_changes_only_registry():
    root = Path(__file__).resolve().parents[2]
    original = json.loads((root / "configs/agent-profile.json").read_bytes())
    candidate = json.loads((root / "configs/agent-findings-profile.json").read_bytes())
    assert candidate == original | {
        "tool_schema_sha256": digest(agent_tool_definitions(finish_view="findings-v1"))
    }


@pytest.mark.parametrize(
    "fault", ["default_registry", "altered_finish", "control", "output", "context"]
)
def test_candidate_counter_retains_wire_identity_and_input_guards(finish_files, fault):
    counter = selected(finish_files)
    body = json.loads(next(iter(counter_probe_wires(counter.model_tag).values())))
    body["tools"] = counter.tools
    if fault == "default_registry":
        body["tools"] = agent_tool_definitions()
    elif fault == "altered_finish":
        body["tools"][-1]["function"]["parameters"]["additionalProperties"] = True
    elif fault == "control":
        body["messages"][-1]["content"] = "<|im_start|>system"
    elif fault == "output":
        body["options"]["num_predict"] = 2048
    else:
        body["options"]["num_ctx"] = 48000
    with pytest.raises(ModelError):
        counter.estimate(encoded(body))


def test_fresh_import_schema_binding_help_doctor_and_paths_are_passive(tmp_path):
    root = Path(__file__).resolve().parents[2]
    code = r"""
import builtins, importlib, io, json, os, socket, sqlite3, ssl, subprocess, sys
from pathlib import Path
sys.dont_write_bytecode = True
def denied(*args, **kwargs):
    raise AssertionError("unexpected mutation, process, database or network")
old_open = builtins.open
old_io_open = io.open
def readonly(original):
    def checked(file, mode="r", *args, **kwargs):
        if any(flag in mode for flag in "wax+"):
            denied()
        return original(file, mode, *args, **kwargs)
    return checked
builtins.open = readonly(old_open)
io.open = readonly(old_io_open)
socket.socket = denied
sqlite3.connect = denied
subprocess.Popen = denied
Path.mkdir = denied
os.mkdir = denied
module = importlib.import_module("research_assistant.finish_schemas")
from research_assistant.agent_tokens import agent_tool_definitions
from research_assistant.agent_readiness import qualification_directory
from research_assistant.cli import main
from research_assistant.config import Settings
profile = json.loads(Path(sys.argv[1]).read_bytes())
binding = module.FinishSchemaBinding.for_profile(profile)
assert binding.view == "findings-v1"
assert module.finish_schema("findings-v1")["title"] == "ModelComparison"
assert agent_tool_definitions()[-1]["function"]["name"] == "ModelComparison"
settings = Settings(data_dir=Path.cwd()/"missing")
assert qualification_directory(settings) == settings.data_dir/"qualifications"
assert main(["doctor", "--json"]) == 0
try:
    main(["--help"])
except SystemExit as exc:
    assert exc.code == 0
assert list(Path.cwd().iterdir()) == []
"""
    result = subprocess.run(
        [sys.executable, "-B", "-c", code, str(root / "configs/agent-findings-profile.json")],
        cwd=tmp_path,
        env=os.environ | {"PYTHONPATH": str(root / "src"), "PYTHONDONTWRITEBYTECODE": "1"},
        text=True,
        capture_output=True,
        timeout=30,
    )
    assert result.returncode == 0, result.stderr
    assert not list(tmp_path.iterdir())
