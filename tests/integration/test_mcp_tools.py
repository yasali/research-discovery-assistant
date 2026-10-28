"""Negotiated real stdio MCP checks over synthetic frozen sources, never inference."""

import asyncio
import json

import mcp_types as types
import pytest
from mcp.shared.exceptions import MCPError

from research_assistant.langchain_tools import build_langchain_tools
from research_assistant.mcp_tools import (
    MCPBoundaryError,
    _validate_result,
    build_server,
    private_mcp,
)
from research_assistant.research_tools import ARGUMENT_SCHEMAS, normalized_result
from research_assistant.retrieval import Retriever


def usage(service):
    return service.ledger.usage(service.context.task_id, service.context.owner_id)


def test_server_construction_is_passive_and_advertises_only_tools(tmp_path):
    from research_assistant.research_tools import ResearchTools, ToolContext

    service = ResearchTools(
        tmp_path / "absent", ToolContext(task_id="task:1", owner_id="owner:1", corpus_id="corpus:1")
    )
    server = build_server(service)
    caps = server.create_initialization_options().capabilities.model_dump(exclude_none=True)
    assert not caps.pop("extensions", None)
    assert set(caps) == {"tools"}
    assert not server.middleware
    assert not (tmp_path / "absent").exists()
    private_mcp(service)  # Context creation itself starts nothing.
    assert not (tmp_path / "absent").exists()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "name,args,charged",
    [
        ("search_papers", {"query": "evaluation", "limit": 1}, True),
        ("search_papers", {"query": "quasar"}, True),
        ("search_papers", {"query": "evaluation", "limit": True}, False),
        ("get_paper", {"paper_id": "openalex:W1"}, True),
        ("get_paper", {"paper_id": "paper:unknown"}, False),
        ("get_paper", {"paper_id": "openalex:W1", "owner_id": "owner:attacker"}, False),
        ("search_passages", {"paper_ids": ["openalex:W1"], "query": "folds", "limit": 1}, True),
        ("read_passage", {"passage_id": "passage:unknown"}, False),
        ("fetch_permitted_text", {"paper_id": "openalex:W1"}, True),
        ("fetch_permitted_text", {"paper_id": "openalex:W2"}, True),
    ],
)
async def test_real_protocol_matches_direct_and_framework(tool_service, name, args, charged):
    service = tool_service
    direct = normalized_result(await service.execute(name, args, operation_id="tool:direct"))
    wrapped = await next(
        tool for tool in build_langchain_tools(service) if tool.name == name
    ).ainvoke(args)
    assert wrapped == direct
    async with private_mcp(service) as client:
        assert client.initialization.server_info.name == "research-discovery-assistant"
        assert {tool.name for tool in client.tools} == set(ARGUMENT_SCHEMAS)
        for tool in client.tools:
            assert tool.input_schema == ARGUMENT_SCHEMAS[tool.name].model_json_schema()
            assert tool.output_schema["type"] == "object"
            assert "operation_id" not in tool.output_schema["properties"]
        before = list(client.sent_methods)
        assert await client.call_tool(name, args) == direct
        assert client.sent_methods[len(before) :] == ["tools/call"]
        assert usage(service).tool_attempts == (3 if charged else 0)
    assert client.process.returncode is not None


@pytest.mark.asyncio
async def test_server_admits_raw_protocol_and_denies_metadata_continuations(tool_service):
    service = tool_service
    async with private_mcp(service) as client:
        for extra in [
            {"requestState": "state:untrusted"},
            {"inputResponses": {}},
            {"task": {"ttl": 1000}},
            {"_meta": {"owner_id": "owner:attacker"}},
            {"owner_id": "owner:attacker"},
        ]:
            # A raw generic request keeps extra fields that the typed SDK model drops.
            request = types.Request(
                method="tools/call",
                params={"name": "get_paper", "arguments": {"paper_id": "openalex:W1"}, **extra},
            )
            try:
                await client.session.send_request(request, types.CallToolResult)
            except (MCPError, ValueError):
                pass
            else:
                pytest.fail(f"Unsupported fields accepted: {extra}")
            assert usage(service).tool_attempts == 0
        raw = await client.session.send_request(
            types.CallToolRequest(
                params=types.CallToolRequestParams(
                    name="get_paper", arguments={"paper_id": "openalex:W1"}
                )
            ),
            types.CallToolResult,
        )
        assert raw.structured_content["status"] == "ok"
        assert usage(service).tool_attempts == 1
        assert (await client.call_tool("shell", {}))["code"] == "unknown_tool"
        with pytest.raises(MCPError):
            await client.session.send_request(
                types.ListResourcesRequest(), types.ListResourcesResult
            )
        assert usage(service).tool_attempts == 1


@pytest.mark.asyncio
async def test_read_passage_is_exact_and_protocol_ids_are_not_permits(tool_service):
    service = tool_service
    passage = Retriever(service.data_dir).search_passages(
        service.context.corpus_id, ("openalex:W1",), "folds"
    )[0]
    async with private_mcp(service) as client:
        result = await client.call_tool("read_passage", {"passage_id": passage.passage_id})
        assert result["payload"]["passage"] == passage.model_dump(mode="json")
        assert result["provenance"] == [passage.passage_id]
        second = await client.call_tool("read_passage", {"passage_id": passage.passage_id})
        assert second == result
        assert usage(service).tool_attempts == 2


@pytest.mark.asyncio
async def test_server_uses_original_last_unit_and_cancelled_state(tool_service):
    service = tool_service
    task = service.store.get_task(service.context.task_id, service.context.owner_id)
    for i in range(task.limits.max_tool_attempts - 1):
        service.ledger.reserve(task.task_id, task.owner_id, f"tool:previous{i}", "tool")
        service.ledger.reconcile(task.task_id, task.owner_id, f"tool:previous{i}")
    async with private_mcp(service) as client:
        results = await asyncio.gather(
            *[client.call_tool("get_paper", {"paper_id": "openalex:W1"}) for _ in range(3)]
        )
        assert [r["status"] for r in results].count("ok") == 1
        assert [r["code"] for r in results].count("budget_exhausted") == 2
        service.store.transition_task(task.task_id, task.owner_id, "cancelled")
        assert (await client.call_tool("get_paper", {"paper_id": "openalex:W1"}))[
            "code"
        ] == "task_inactive"
    assert usage(service).tool_attempts == task.limits.max_tool_attempts


@pytest.mark.asyncio
async def test_lost_response_is_not_resent_and_owned_process_exits(tool_service, monkeypatch):
    service = tool_service
    entered = asyncio.Event()
    async with private_mcp(service) as client:
        original = client.session.send_request

        async def lose_reply(*args, **kwargs):
            await original(*args, **kwargs)
            entered.set()
            await asyncio.Event().wait()

        monkeypatch.setattr(client.session, "send_request", lose_reply)
        running = asyncio.create_task(client.call_tool("get_paper", {"paper_id": "openalex:W1"}))
        await asyncio.wait_for(entered.wait(), 3)
        running.cancel()
        with pytest.raises(asyncio.CancelledError):
            await running
        assert usage(service).tool_attempts == 1
        with pytest.raises(MCPBoundaryError):
            await client.call_tool("get_paper", {"paper_id": "openalex:W1"})
    assert client.process.returncode is not None
    async with private_mcp(service) as restarted:
        assert usage(service).tool_attempts == 1
        assert restarted.sent_methods == ["initialize", "notifications/initialized", "tools/list"]
    assert usage(service).tool_attempts == 1


@pytest.mark.asyncio
async def test_oversize_arguments_are_denied_without_acquisition(tool_service):
    async with private_mcp(tool_service) as client:
        result = await client.call_tool(
            "get_paper", {"paper_id": "openalex:W1", "unknown": "x" * 66000}
        )
        assert result["code"] == "invalid_arguments"
        with pytest.raises(MCPBoundaryError):
            await client.call_tool(
                "get_paper", {"paper_id": "openalex:W1", "unknown": "x" * 1100000}
            )
    assert usage(tool_service).tool_attempts == 0


def test_client_rejects_claimed_or_inconsistent_result_without_retry():
    body = {
        "corpus_id": "corpus:1",
        "status": "empty",
        "payload": None,
        "code": None,
        "provenance": [],
    }
    valid = types.CallToolResult(
        content=[types.TextContent(type="text", text=json.dumps(body))], structured_content=body
    )
    assert _validate_result("search_papers", valid, "corpus:1") == body
    for result in [
        valid.model_copy(update={"structured_content": body | {"owner_id": "owner:other"}}),
        valid.model_copy(update={"structured_content": body | {"corpus_id": "corpus:other"}}),
        valid.model_copy(update={"result_type": "input_required"}),
        valid.model_copy(update={"content": [types.TextContent(type="text", text="different")]}),
    ]:
        with pytest.raises(MCPBoundaryError):
            _validate_result("search_papers", result, "corpus:1")


@pytest.mark.asyncio
async def test_cancel_during_spawn_eventually_reaps_only_owned_child(tool_service, monkeypatch):
    created, release = asyncio.Event(), asyncio.Event()
    original = asyncio.create_subprocess_exec
    processes = []

    async def delayed(*args, **kwargs):
        process = await original(*args, **kwargs)
        processes.append(process)
        created.set()
        await release.wait()
        return process

    monkeypatch.setattr(asyncio, "create_subprocess_exec", delayed)

    async def connect():
        async with private_mcp(tool_service):
            pytest.fail("cancelled startup must not yield a connection")

    running = asyncio.create_task(connect())
    await asyncio.wait_for(created.wait(), 3)
    running.cancel()
    with pytest.raises(asyncio.CancelledError):
        await running
    release.set()
    await asyncio.wait_for(processes[0].wait(), 4)
    assert usage(tool_service).tool_attempts == 0


@pytest.mark.asyncio
async def test_init_timeout_has_bounded_owned_cleanup(tool_service, monkeypatch):
    import research_assistant.mcp_tools as module

    monkeypatch.setattr(module, "INITIALIZATION_SECONDS", 0.05)
    with pytest.raises(MCPBoundaryError, match="mcp_initialization_failed"):
        async with private_mcp(tool_service):
            pytest.fail("timed out initialization yielded a connection")
    assert usage(tool_service).tool_attempts == 0


@pytest.mark.asyncio
async def test_server_frame_and_control_bounds_do_not_execute_sources(tool_service):
    from research_assistant.mcp_tools import MAX_FRAME_BYTES, _command

    for data in [
        b"x" * (MAX_FRAME_BYTES + 2) + b"\n",
        b"{malformed}\n",
        (b'{"jsonrpc":"2.0","method":"ping","id":1}\n' * 9),
    ]:
        process = await asyncio.create_subprocess_exec(
            *_command(tool_service),
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL,
        )
        await asyncio.wait_for(process.communicate(data), 4)
        assert process.returncode != 0
        assert usage(tool_service).tool_attempts == 0


@pytest.mark.asyncio
async def test_framing_denies_server_callbacks_and_message_flood():
    from research_assistant.mcp_tools import MAX_MESSAGES, _Input

    for raw in [
        b'{"jsonrpc":"2.0","method":"sampling/createMessage","id":1,"params":{}}\n',
        b"{bad}\n",
    ]:
        stream = asyncio.StreamReader()
        stream.feed_data(raw)
        stream.feed_eof()
        with pytest.raises(MCPBoundaryError):
            await _Input(stream).receive()
    stream = asyncio.StreamReader()
    stream.feed_data(b'{"jsonrpc":"2.0","id":1,"result":{}}\n' * (MAX_MESSAGES + 1))
    stream.feed_eof()
    incoming = _Input(stream)
    for _ in range(MAX_MESSAGES):
        await incoming.receive()
    with pytest.raises(MCPBoundaryError):
        await incoming.receive()


def test_pipe_writer_handles_short_writes():
    from research_assistant.mcp_tools import _write_all

    seen = bytearray()

    def short_write(body):
        seen.extend(body[:2])
        return min(2, len(body))

    _write_all(short_write, b"exact frame\n")
    assert seen == b"exact frame\n"
