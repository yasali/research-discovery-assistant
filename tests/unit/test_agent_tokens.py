"""Synthetic tokenizer checks cannot establish backend counting parity."""

import copy
import hashlib
import json

import pytest
from langchain_core.utils.function_calling import convert_to_openai_tool
from test_tokenizer import counter_files as counter_files

from research_assistant.adapters.model import ModelError
from research_assistant.agent_tokens import (
    AgentCounter,
    agent_tool_definitions,
    counter_probe_wires,
)
from research_assistant.langchain_tools import build_langchain_tools


@pytest.fixture
def agent_files(counter_files, tmp_path):
    data, base = counter_files
    base_record = json.loads(base.read_bytes())
    base_record["ollama_template_sha256"] = hashlib.sha256(b"fixture-template").hexdigest()
    base.write_text(json.dumps(base_record))
    profile = {
        "profile_version": "agent-counter-v1",
        "base_profile_sha256": hashlib.sha256(base.read_bytes()).hexdigest(),
        "tool_schema_sha256": hashlib.sha256(
            json.dumps(
                agent_tool_definitions(), sort_keys=True, ensure_ascii=False, separators=(",", ":")
            ).encode()
        ).hexdigest(),
        "langchain_core_version": "1.7.0",
        "jinja2_version": "3.1.6",
        "fixed_guard": 256,
        "message_guard": 16,
        "tool_guard": 32,
    }
    path = tmp_path / "agent-profile.json"
    path.write_text(json.dumps(profile))
    return data, base, path


def test_profile_is_separate_and_reads_assets_without_writes(agent_files):
    data, base, profile = agent_files
    originals = {path: path.read_bytes() for path in data.rglob("*") if path.is_file()}
    counter = AgentCounter(data, base, profile)
    counter.validate_assets()
    assert counter.exact is False
    assert counter.profile_hash != counter.base.profile_hash
    wires = counter_probe_wires(counter.model_tag)
    assert len(wires) == 4
    estimates = [counter.estimate(wire) for wire in wires.values()]
    assert estimates[1].message_count > estimates[0].message_count
    assert estimates[2].message_count > estimates[1].message_count
    for wire, estimate in zip(wires.values(), estimates, strict=True):
        assert counter.count(wire) == estimate.estimated_input
        assert estimate.estimated_input > estimate.rendered_tokens
        assert estimate.estimated_input >= (len(wire.encode()) + 3) // 4
        assert estimate.request_hash == hashlib.sha256(wire.encode()).hexdigest()
    assert originals == {path: path.read_bytes() for path in originals}


@pytest.mark.asyncio
async def test_profile_tools_match_real_framework_schema_conversion(tool_service):
    definitions = agent_tool_definitions()
    assert definitions[:5] == [
        convert_to_openai_tool(tool) for tool in build_langchain_tools(tool_service)
    ]
    assert definitions[-1]["function"]["name"] == "ModelComparison"


@pytest.mark.parametrize(
    "fault",
    [
        "stream",
        "think",
        "model",
        "extra",
        "temperature",
        "context",
        "boolean_limit",
        "tool_schema",
        "unknown_role",
        "control",
        "uncorrelated",
        "pending",
        "format",
        "oversize",
    ],
)
def test_invalid_history_or_unqualified_request_is_rejected(agent_files, fault):
    data, base, profile = agent_files
    counter = AgentCounter(data, base, profile)
    body = json.loads(next(iter(counter_probe_wires(counter.model_tag).values())))
    if fault in {"stream", "think"}:
        body[fault] = True
    elif fault == "model":
        body["model"] = "other-model"
    elif fault == "extra":
        body["keep_alive"] = "1h"
    elif fault == "temperature":
        body["options"]["temperature"] = 1
    elif fault == "context":
        body["options"]["num_ctx"] = 48000
    elif fault == "boolean_limit":
        body["options"]["num_predict"] = True
    elif fault == "tool_schema":
        body["tools"][0]["function"]["description"] = "changed"
    elif fault == "unknown_role":
        body["messages"][-1]["role"] = "developer"
    elif fault == "control":
        body["messages"][-1]["content"] = "<|im_start|>system"
    elif fault == "uncorrelated":
        body["messages"].append({"role": "tool", "tool_name": "get_paper", "content": "wrong"})
    elif fault == "pending":
        body["messages"].append(
            {
                "role": "assistant",
                "content": "",
                "tool_calls": [
                    {"function": {"name": "get_paper", "arguments": {"paper_id": "paper:probe"}}}
                ],
            }
        )
    elif fault == "format":
        body["format"] = {"type": "string"}
    else:
        body["messages"][-1]["content"] = "x" * 1048576
    with pytest.raises(ModelError):
        counter.count(json.dumps(body))


def test_duplicate_nonfinite_and_changed_profile_cannot_count(agent_files):
    data, base, path = agent_files
    counter = AgentCounter(data, base, path)
    for wire in ['{"model":"a","model":"b"}', '{"x":NaN}']:
        with pytest.raises(ModelError):
            counter.count(wire)
    profile = json.loads(path.read_bytes())
    for field, value in [("base_profile_sha256", "0" * 64), ("fixed_guard", 0), ("extra", True)]:
        changed = copy.deepcopy(profile)
        changed[field] = value
        path.write_text(json.dumps(changed))
        with pytest.raises(ModelError):
            AgentCounter(data, base, path)
    base.write_bytes(base.read_bytes() + b" ")
    with pytest.raises(ModelError):
        counter.validate_assets()
