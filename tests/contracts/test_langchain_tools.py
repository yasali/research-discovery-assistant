"""Real framework objects, controlled frozen sources; no model or network calls."""

import json

import pytest
from langchain_core.callbacks import AsyncCallbackHandler
from langchain_core.messages import ToolMessage
from langchain_core.tools import BaseTool
from langchain_core.utils.function_calling import convert_to_openai_tool
from test_research_tools import tool_service as tool_service

from research_assistant.langchain_tools import build_langchain_tools
from research_assistant.research_tools import ARGUMENT_SCHEMAS, normalized_result


class CallbackCanary(AsyncCallbackHandler):
    async def on_tool_start(self, *args, **kwargs):
        pytest.fail("research data reached an ambient framework callback")


@pytest.mark.asyncio
async def test_five_framework_schemas_are_typed_and_authority_is_private(tool_service):
    tools = build_langchain_tools(tool_service)
    assert [tool.name for tool in tools] == list(ARGUMENT_SCHEMAS)
    for tool in tools:
        assert isinstance(tool, BaseTool)
        assert tool.get_input_schema() is ARGUMENT_SCHEMAS[tool.name]
        function = convert_to_openai_tool(tool)["function"]
        assert function["name"] == tool.name
        assert not {"owner_id", "task_id", "corpus_id", "operation_id", "url", "mode"} & set(
            function["parameters"]["properties"]
        )
        assert tool_service.context.owner_id not in str(tool.model_dump())
        assert tool_service.context.owner_id not in json.dumps(function)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "name,args",
    [
        ("search_papers", {"query": "evaluation", "limit": 1}),
        ("search_papers", {"query": "quasar"}),
        ("search_papers", {"query": "evaluation", "limit": True}),
        ("get_paper", {"paper_id": "openalex:W1"}),
        ("get_paper", {"paper_id": "paper:unknown"}),
        ("get_paper", {"paper_id": "openalex:W1", "owner_id": "owner:attacker"}),
        ("search_passages", {"paper_ids": ["openalex:W1"], "query": "folds", "limit": 1}),
        ("read_passage", {"passage_id": "passage:unknown"}),
        ("fetch_permitted_text", {"paper_id": "openalex:W1"}),
        ("fetch_permitted_text", {"paper_id": "openalex:W2"}),
    ],
)
async def test_framework_matches_exact_service_outcomes(tool_service, name, args):
    service = tool_service
    tools = {tool.name: tool for tool in build_langchain_tools(service)}
    direct = await service.execute(name, args, operation_id="tool:direct")
    wrapped = await tools[name].ainvoke(args)
    assert wrapped == normalized_result(direct)
    expected = (
        0
        if direct.code in {"invalid_arguments", "unregistered_paper", "unregistered_passage"}
        else 2
    )
    assert (
        service.ledger.usage(service.context.task_id, service.context.owner_id).tool_attempts
        == expected
    )


@pytest.mark.asyncio
async def test_tool_messages_callbacks_and_correlation_do_not_supply_authority(
    tool_service, monkeypatch
):
    service = tool_service
    monkeypatch.setenv("LANGSMITH_TRACING", "true")
    monkeypatch.setenv("LANGSMITH_API_KEY", "synthetic-canary-key")
    tool = next(tool for tool in build_langchain_tools(service) if tool.name == "get_paper")
    direct = await service.execute(
        "get_paper", {"paper_id": "openalex:W1"}, operation_id="tool:direct"
    )
    message = await tool.ainvoke(
        {
            "type": "tool_call",
            "name": "get_paper",
            "args": {"paper_id": "openalex:W1"},
            "id": "model-correlation",
        },
        config={
            "callbacks": [CallbackCanary()],
            "configurable": {
                "owner_id": "owner:attacker",
                "task_id": "task:other",
                "operation_id": "tool:direct",
            },
        },
    )
    assert isinstance(message, ToolMessage) and message.tool_call_id == "model-correlation"
    assert message.name == "get_paper" and message.status == "success"
    assert json.loads(message.content) == normalized_result(direct)
    assert (
        service.ledger.usage(service.context.task_id, service.context.owner_id).tool_attempts == 2
    )
    denied = await tool.ainvoke({"type": "tool_call", "name": "shell", "args": {}, "id": "other"})
    assert json.loads(denied.content)["code"] == "unknown_tool"
    assert denied.status == "error"
    assert (
        service.ledger.usage(service.context.task_id, service.context.owner_id).tool_attempts == 2
    )


@pytest.mark.asyncio
async def test_wrappers_do_not_offer_sync_dispatch_or_hidden_retries(tool_service):
    service = tool_service
    tool = build_langchain_tools(service)[1]
    for sync in (tool.invoke, tool.run):
        with pytest.raises(NotImplementedError, match="async_tool_required"):
            sync({"paper_id": "openalex:W1"})
    service.store.transition_task(service.context.task_id, service.context.owner_id, "cancelled")
    result = await tool.ainvoke({"paper_id": "openalex:W1"})
    assert result["code"] == "task_inactive"
    assert (
        service.ledger.usage(service.context.task_id, service.context.owner_id).tool_attempts == 0
    )
