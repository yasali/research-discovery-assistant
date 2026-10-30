"""Test-only hard process exit over a temporary fixture root and HTTP transport."""

import asyncio
import json
import os
import sys
from pathlib import Path
from types import SimpleNamespace

import httpx

import research_assistant.investigate as module
from research_assistant.agent_state import AgentState
from research_assistant.agent_tokens import AgentCounter
from research_assistant.config import Settings
from research_assistant.contracts import ModelIdentity

config = json.loads(Path(sys.argv[1]).read_text())
point = sys.argv[2]
counter = AgentCounter(Path(config["assets"]), Path(config["base"]), Path(config["profile"]))
identity = ModelIdentity(
    model_tag=counter.model_tag,
    digest=counter.expected_digest,
    runtime_version=counter.runtime_version,
    template_hash=counter.template_hash,
    template_source="gguf_chat_template",
    context_tokens=262144,
    tokenizer_model="gpt2",
)
module.load_agent_qualification = lambda *a, **k: SimpleNamespace(identity=identity)
module.load_capability_qualification = lambda *a, **k: SimpleNamespace(
    identity=identity, experiment_hash=runner.policy_hash
)
module._blocked_counter = lambda *a: None


def serve(request):
    if request.url.path == "/api/version":
        body = {"version": counter.runtime_version}
    elif request.url.path == "/api/tags":
        body = {"models": [{"name": counter.model_tag, "digest": counter.expected_digest}]}
    elif request.url.path == "/api/show":
        body = {
            "template": "fixture-template",
            "template_source": "gguf_chat_template",
            "capabilities": ["completion", "tools"],
            "model_info": {"tokenizer.ggml.model": "gpt2", "qwen3.context_length": 262144},
        }
    else:
        if point == "dispatch":
            os._exit(23)
        body = {
            "model": counter.model_tag,
            "done": True,
            "done_reason": "stop",
            "prompt_eval_count": 100,
            "eval_count": 20,
            "message": {
                "role": "assistant",
                "content": "",
                "tool_calls": [
                    {
                        "function": {
                            "name": "ModelComparison",
                            "arguments": {"completeness": "insufficient", "gaps": ["Fixture only"]},
                        }
                    }
                ],
            },
        }
        if point == "after_first_tool":
            papers = runner.store.get_manifest(
                runner.store.get_task("task:tools", "owner:tools").request.corpus_id
            ).papers
            body["message"]["tool_calls"] = [
                {"function": {"name": "get_paper", "arguments": {"paper_id": p.paper_id}}}
                for p in papers
            ]
    return httpx.Response(200, json=body)


runner = module.InvestigationRunner(
    Settings(
        data_dir=Path(config["data"]),
        model_tag=counter.model_tag,
        expected_model_digest=counter.expected_digest,
    ),
    counter=counter,
    capability_plan=Path(config["plan"]),
    policy=Path(config["policy"]),
    transport=httpx.MockTransport(serve),
)
save = AgentState.save
publish_checkpoint = runner.store.save_checkpoint


def publication_window(task_id, owner_id, digest, publish):
    def written():
        publish()
        if (
            point == "publication_window"
            and json.loads(runner._read_object(task_id, digest))["result"]["calls"]
        ):
            os._exit(27)

    return publish_checkpoint(task_id, owner_id, digest, written)


runner.store.save_checkpoint = publication_window


def crash(self, task, result, *, terminal=False):
    if result.calls and point == "after_response":
        os._exit(24)
    save(self, task, result, terminal=terminal)
    if result.finish is not None and point == "after_checkpoint":
        os._exit(25)
    if point == "after_first_tool" and len(result.tools) == 1:
        os._exit(26)


AgentState.save = crash
asyncio.run(runner.execute("task:tools", "owner:tools"))
