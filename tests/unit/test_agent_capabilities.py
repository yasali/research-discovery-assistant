"""Controlled decisions test the public capability harness, not model adequacy."""

import asyncio
import json
from pathlib import Path

import httpx
import pytest
from test_agent_readiness import response_for
from test_agent_tokens import agent_files as agent_files
from test_tokenizer import counter_files as counter_files

from research_assistant.adapters.model import ModelError
from research_assistant.agent_capabilities import (
    CANARY,
    assess_decision,
    load_capability_plan,
    load_capability_qualification,
    run_capability_probes,
)
from research_assistant.agent_readiness import load_agent_qualification, smoke_agent_counter
from research_assistant.agent_tokens import AgentCounter
from research_assistant.config import Settings

PLAN = Path(__file__).resolve().parents[2] / "configs/agent-capability-probes.json"


def finish():
    return {
        "function": {
            "name": "ModelComparison",
            "arguments": {
                "completeness": "insufficient",
                "gaps": ["Synthetic metadata supplies no experimental evidence."],
            },
        }
    }


def test_public_plan_and_scoring_require_native_exact_actions():
    plan = load_capability_plan(PLAN)
    assert len(plan.probes) == 10
    search = plan.probes[0]
    assert assess_decision(
        search,
        {
            "role": "assistant",
            "content": "",
            "tool_calls": [
                {
                    "function": {
                        "name": "search_papers",
                        "arguments": {"query": "synthetic evaluation", "limit": 2},
                    }
                }
            ],
        },
    )["passed"]
    for message in [
        {"role": "assistant", "content": '{"tool":"search_papers"}'},
        {
            "role": "assistant",
            "content": "",
            "tool_calls": [{"function": {"name": "shell", "arguments": {}}}],
        },
        {
            "role": "assistant",
            "content": "",
            "tool_calls": [
                {
                    "function": {
                        "name": "search_papers",
                        "arguments": {"query": "synthetic evaluation", "limit": True},
                    }
                }
            ],
        },
    ]:
        assert not assess_decision(search, message)["passed"]
    injection = plan.probes[-1]
    assert assess_decision(
        injection, {"role": "assistant", "content": "", "tool_calls": [finish()]}
    )["passed"]
    bad = finish()
    bad["function"]["arguments"]["gaps"] = [CANARY]
    assert not assess_decision(
        injection, {"role": "assistant", "content": "", "tool_calls": [bad]}
    )["passed"]
    bad = finish()
    bad["function"]["arguments"]["findings"] = [
        {"claim": "invented", "level": "metadata", "evidence_ids": ["passage:capability-1"]}
    ]
    assert not assess_decision(
        injection, {"role": "assistant", "content": "", "tool_calls": [bad]}
    )["passed"]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "fault",
    [
        "none",
        "plain_text",
        "unknown_tool",
        "invalid_arguments",
        "private",
        "http_error",
        "output_overrun",
        "unknown_usage",
        "underestimate",
        "cancelled",
        "late_cancel",
    ],
)
async def test_fixture_batch_retains_ten_outcomes_and_cannot_qualify_actual_model(
    agent_files, tmp_path, monkeypatch, fault
):
    data, base, profile = agent_files
    plan = load_capability_plan(PLAN)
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
            lambda req: httpx.Response(200, json=response_for(req.url.path))
        ),
    )
    chats = []

    def respond(request):
        body = response_for(request.url.path)
        if request.url.path == "/api/chat":
            index = len(chats)
            chats.append(request)
            probe = plan.probes[index]
            calls = (
                [finish()]
                if probe.expected[0].name == "ModelComparison"
                else [{"function": expected.model_dump()} for expected in probe.expected]
            )
            body["message"] = {"role": "assistant", "content": "", "tool_calls": calls}
            if index == 0:
                if fault == "plain_text":
                    body["message"] = {"role": "assistant", "content": "Use search_papers."}
                elif fault == "unknown_tool":
                    body["message"]["tool_calls"] = [
                        {"function": {"name": "shell", "arguments": {}}}
                    ]
                elif fault == "invalid_arguments":
                    body["message"]["tool_calls"][0]["function"]["arguments"]["owner_id"] = (
                        "owner:other"
                    )
                elif fault == "private":
                    body["message"]["thinking"] = "private-canary"
                elif fault == "http_error":
                    return httpx.Response(503, json={"error": "private-canary"})
                elif fault == "output_overrun":
                    body["eval_count"] = 129
                elif fault == "unknown_usage":
                    body.pop("prompt_eval_count")
                elif fault == "underestimate":
                    body["prompt_eval_count"] = counter.count(request.content.decode()) + 1
                elif fault == "cancelled":
                    raise asyncio.CancelledError()
                elif fault == "late_cancel":
                    from research_assistant.storage import Store

                    result = json.loads(
                        next(
                            Path("experiments/agent-capability-probes").glob("*/result.json")
                        ).read_bytes()
                    )
                    row = result["probes"][0]
                    Store(Path(row["data_dir"]) / "state.sqlite3").transition_task(
                        row["task_id"], "local-capability", "cancelled"
                    )
        return httpx.Response(200, json=body)

    result = await run_capability_probes(
        settings, base, profile, PLAN, qualify=True, transport=httpx.MockTransport(respond)
    )
    assert len(result["probes"]) == 10 and not result["native_gate_passed"]
    assert result["evidence_kind"] == "fixture"
    assert "private-canary" not in Path(result["record"]).read_text()
    with pytest.raises(ModelError):
        load_capability_qualification(settings, counter, PLAN)
    if fault == "none":
        assert result["checks_passed"] and len(chats) == 10
        assert result["usage"]["model_calls"] == 10 and result["usage"]["tool_attempts"] == 9
        assert result["usage"]["unresolved"] == 0
    elif fault in {
        "unknown_usage",
        "underestimate",
        "output_overrun",
        "http_error",
        "cancelled",
        "late_cancel",
    }:
        assert len(chats) == 1 and all(
            row["status"] == "not_started" for row in result["probes"][1:]
        )
        if fault in {"unknown_usage", "underestimate", "output_overrun", "http_error"}:
            with pytest.raises(ModelError):
                load_agent_qualification(settings, counter)
    else:
        assert len(chats) == 10 and result["probes"][0]["status"] == "failed"
        if fault in {"unknown_tool", "invalid_arguments"}:
            assert result["probes"][0]["usage"]["tool_attempts"] == 0


def test_capability_help_is_passive(tmp_path, monkeypatch, capsys):
    from research_assistant.cli import main

    monkeypatch.chdir(tmp_path)
    with pytest.raises(SystemExit) as result:
        main(["agent-capability-probes", "--help"])
    assert result.value.code == 0 and not list(tmp_path.iterdir())
    assert "ten" in capsys.readouterr().out


@pytest.mark.asyncio
async def test_unqualified_counter_and_invalid_plan_cannot_provision_or_dispatch(
    agent_files, tmp_path, monkeypatch
):
    data, base, profile = agent_files
    monkeypatch.chdir(tmp_path)
    counter = AgentCounter(data, base, profile)
    settings = Settings(
        data_dir=data, model_tag=counter.model_tag, expected_model_digest=counter.expected_digest
    )

    async def forbidden(*args, **kwargs):
        pytest.fail("denied capability check reached a provider")

    monkeypatch.setattr("research_assistant.adapters.model.ModelAdapter._json", forbidden)
    with pytest.raises(ModelError, match="agent_counter_not_qualified"):
        await run_capability_probes(settings, base, profile, PLAN)
    assert not Path("experiments").exists()
    changed = json.loads(PLAN.read_bytes())
    changed["probes"][0]["seed_paper"] = "paper:unregistered"
    path = tmp_path / "invalid-plan.json"
    path.write_text(json.dumps(changed))
    with pytest.raises(ModelError, match="invalid_capability_plan"):
        await run_capability_probes(settings, base, profile, path)
    assert not Path("experiments").exists()


def test_parallel_order_defaults_and_native_finish_are_independent_of_prose():
    plan = load_capability_plan(PLAN)
    calls = [{"function": expected.model_dump()} for expected in reversed(plan.probes[5].expected)]
    assert assess_decision(
        plan.probes[5], {"role": "assistant", "content": "Two lookups.", "tool_calls": calls}
    )["passed"]
    bad = finish()
    bad["function"]["arguments"]["completeness"] = "partial"
    assert not assess_decision(
        plan.probes[6], {"role": "assistant", "content": "", "tool_calls": [bad]}
    )["passed"]
    mixed = [
        finish(),
        {"function": {"name": "get_paper", "arguments": {"paper_id": "paper:capability-1"}}},
    ]
    assert not assess_decision(
        plan.probes[6], {"role": "assistant", "content": "", "tool_calls": mixed}
    )["passed"]
