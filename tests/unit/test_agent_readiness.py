"""Counter driver fixtures preserve consumption; no native capability/quality pass."""

import asyncio
import json
from pathlib import Path

import httpx
import pytest
from test_agent_tokens import agent_files as agent_files
from test_tokenizer import counter_files as counter_files

from research_assistant.adapters.model import ModelError
from research_assistant.agent_readiness import load_agent_qualification, smoke_agent_counter
from research_assistant.agent_tokens import AgentCounter
from research_assistant.config import Settings


def response_for(path):
    if path == "/api/version":
        return {"version": "0.40.11"}
    if path == "/api/tags":
        return {"models": [{"name": "fixture-model", "digest": "0" * 64}]}
    if path == "/api/show":
        return {
            "template": "fixture-template",
            "template_source": "gguf_chat_template",
            "capabilities": ["completion", "tools"],
            "model_info": {"tokenizer.ggml.model": "gpt2", "qwen3.context_length": 262144},
        }
    return {
        "model": "fixture-model",
        "done": True,
        "done_reason": "stop",
        "message": {"role": "assistant", "content": "OK"},
        "prompt_eval_count": 20,
        "eval_count": 20,
    }


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "fault",
    [
        "passed",
        "underestimate",
        "output_overrun",
        "zero_input",
        "unknown_input",
        "unknown_output",
        "invalid_input",
        "truncated",
        "thinking",
        "transport",
        "cancelled",
        "identity",
        "late_cancel",
    ],
)
async def test_probe_accounting_retains_all_outcomes_and_never_retries(
    agent_files, tmp_path, monkeypatch, fault
):
    data, base, profile = agent_files
    monkeypatch.chdir(tmp_path)
    counter = AgentCounter(data, base, profile)
    settings = Settings(
        data_dir=data, model_tag=counter.model_tag, expected_model_digest=counter.expected_digest
    )
    chats = []

    def respond(request):
        body = response_for(request.url.path)
        if fault == "identity" and request.url.path == "/api/show":
            body["template"] = "changed"
        if request.url.path == "/api/chat":
            chats.append(request)
            assert b"synthetic" in request.content
            body["prompt_eval_count"] = 20
            if fault == "underestimate":
                body["prompt_eval_count"] = counter.count(request.content.decode()) + 1
            elif fault == "output_overrun":
                body["eval_count"] = 129
            elif fault == "zero_input":
                body["prompt_eval_count"] = 0
            elif fault == "unknown_input":
                body.pop("prompt_eval_count")
            elif fault == "unknown_output":
                body.pop("eval_count")
            elif fault == "invalid_input":
                body["prompt_eval_count"] = True
            elif fault == "truncated":
                body["done_reason"] = "length"
            elif fault == "thinking":
                body["message"]["thinking"] = "private-canary"
            elif fault == "transport":
                raise httpx.ReadTimeout("secret-canary")
            elif fault == "cancelled":
                raise asyncio.CancelledError()
            elif fault == "late_cancel":
                from research_assistant.storage import Store

                path = next(Path("experiments/agent-counter-smoke").glob("*/state.sqlite3"))
                record = json.loads((path.parent / "result.json").read_bytes())
                Store(path).transition_task(record["task_id"], "local-agent-counter", "cancelled")
        return httpx.Response(200, json=body)

    result = await smoke_agent_counter(
        settings, base, profile, qualify=True, transport=httpx.MockTransport(respond)
    )
    assert len(result["probes"]) == 5
    assert len(chats) == (5 if fault == "passed" else 0 if fault == "identity" else 1)
    assert result["usage"]["model_calls"] == (5 if fault == "passed" else 1)
    assert result["usage"]["tool_attempts"] == 0
    text = Path(result["record"]).read_text()
    assert "private-canary" not in text and "secret-canary" not in text
    if fault == "passed":
        assert result["status"] == "passed" and result["qualification_saved"]
        assert result["usage"]["input_tokens"] == 100
        receipt = load_agent_qualification(settings, counter)
        assert receipt.passed and receipt.counting_exact is False
        assert all(probe["status"] == "passed" for probe in result["probes"])
    else:
        assert result["status"] in {"failed", "cancelled"} and not result["qualification_saved"]
        assert all(probe["status"] == "not_started" for probe in result["probes"][1:])
        with pytest.raises(ModelError):
            load_agent_qualification(settings, counter)
        if fault in {"unknown_input", "invalid_input", "transport", "cancelled"}:
            assert result["usage"]["unresolved"] == 1 and result["usage"]["input_tokens"] > 20
        if fault in {"unknown_input", "invalid_input"}:
            assert result["usage"]["output_tokens"] == 20
        if fault == "unknown_output":
            assert result["usage"]["input_tokens"] == 20 and result["usage"]["output_tokens"] == 128


def test_counter_command_help_is_passive(tmp_path, monkeypatch, capsys):
    from research_assistant.cli import main

    monkeypatch.chdir(tmp_path)
    with pytest.raises(SystemExit) as result:
        main(["agent-counter-smoke", "--help"])
    assert result.value.code == 0
    assert not list(tmp_path.iterdir())
    assert "five" in capsys.readouterr().out


@pytest.mark.asyncio
async def test_last_moment_cancel_denies_chat_and_saved_results_are_hash_checked(
    agent_files, tmp_path, monkeypatch
):
    from research_assistant.budgets import BudgetLedger

    data, base, profile = agent_files
    monkeypatch.chdir(tmp_path)
    counter = AgentCounter(data, base, profile)
    settings = Settings(
        data_dir=data, model_tag=counter.model_tag, expected_model_digest=counter.expected_digest
    )
    chats = []

    def respond(request):
        if request.url.path == "/api/chat":
            chats.append(request)
        return httpx.Response(200, json=response_for(request.url.path))

    passed = await smoke_agent_counter(
        settings, base, profile, qualify=True, transport=httpx.MockTransport(respond)
    )
    assert passed["status"] == "passed"
    receipt = load_agent_qualification(settings, counter)
    immutable = data / "qualifications" / "agent-counter-results" / f"{receipt.result_hash}.json"
    original_bytes = immutable.read_bytes()
    immutable.write_bytes(original_bytes + b" ")
    with pytest.raises(ModelError):
        load_agent_qualification(settings, counter)
    immutable.write_bytes(original_bytes)
    original = BudgetLedger.observe_model_identity

    def cancel(book, task_id, owner_id, operation, identity):
        original(book, task_id, owner_id, operation, identity)
        book.store.transition_task(task_id, owner_id, "cancelled")

    monkeypatch.setattr(BudgetLedger, "observe_model_identity", cancel)
    result = await smoke_agent_counter(
        settings, base, profile, qualify=True, transport=httpx.MockTransport(respond)
    )
    assert result["status"] == "cancelled" and len(chats) == 5
    assert result["usage"]["input_tokens"] == result["usage"]["output_tokens"] == 0
    assert result["usage"]["model_calls"] == 1 and result["usage"]["unresolved"] == 0
    with pytest.raises(ModelError):
        load_agent_qualification(settings, counter)


@pytest.mark.asyncio
@pytest.mark.parametrize("fault", ["prior_version", "missing_fifth_shape"])
async def test_old_or_incomplete_receipt_cannot_qualify_final_shape(
    agent_files, tmp_path, monkeypatch, fault
):
    from research_assistant.contracts import canonical_json, text_sha256

    data, base, profile = agent_files
    monkeypatch.chdir(tmp_path)
    counter = AgentCounter(data, base, profile)
    settings = Settings(
        data_dir=data, model_tag=counter.model_tag, expected_model_digest=counter.expected_digest
    )
    await smoke_agent_counter(
        settings,
        base,
        profile,
        qualify=True,
        transport=httpx.MockTransport(
            lambda request: httpx.Response(200, json=response_for(request.url.path))
        ),
    )
    receipt = load_agent_qualification(settings, counter)
    assert receipt.schema_version == "agent-counter-qualification-v2" and receipt.probe_count == 5
    values = (
        {"schema_version": "agent-counter-qualification-v1"}
        if fault == "prior_version"
        else {"probe_count": 4}
    )
    body = canonical_json(receipt.model_copy(update=values))
    (data / "qualifications/agent-counter-active.json").write_text(body)
    (data / "qualifications/agent-counter" / (text_sha256(body) + ".json")).write_text(body)
    with pytest.raises(ModelError, match="agent_counter_not_qualified"):
        load_agent_qualification(settings, counter)
