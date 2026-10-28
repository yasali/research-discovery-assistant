"""Private, bounded real MCP over stdio; only explicit context entry starts a child."""

import argparse
import asyncio
import contextlib
import json
import os
import sys
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import anyio
import mcp_types as types
from anyio.abc import ObjectReceiveStream, ObjectSendStream
from mcp.client.session import ClientSession
from mcp.server.context import ServerRequestContext
from mcp.server.lowlevel import Server
from mcp.shared.exceptions import MCPError
from mcp.shared.message import SessionMessage

from research_assistant.research_tools import (
    ARGUMENT_SCHEMAS,
    PAYLOAD_SCHEMAS,
    TOOL_DESCRIPTIONS,
    ResearchToolResult,
    ResearchTools,
    ToolContext,
    normalized_result,
)

MAX_FRAME_BYTES = 1_048_576
MAX_MESSAGES = 64
MAX_CONTROL_MESSAGES = 8
INITIALIZATION_SECONDS = 10.0
CALL_SECONDS = 11.0  # The service's original <=10-second tool timeout remains authoritative.


class MCPBoundaryError(RuntimeError):
    """Stable transport error without protocol/provider/source diagnostics."""


class _Input(ObjectReceiveStream[SessionMessage | Exception]):
    def __init__(self, reader: asyncio.StreamReader, *, server: bool = False):
        self.reader = reader
        self.server = server
        self.count = 0
        self.control_count = 0
        self.closed = False

    async def receive(self) -> SessionMessage | Exception:
        if self.closed:
            raise anyio.EndOfStream
        try:
            line = await self.reader.readline()
            if not line:
                raise anyio.EndOfStream
            self.count += 1
            if len(line) > MAX_FRAME_BYTES or not line.endswith(b"\n") or self.count > MAX_MESSAGES:
                raise ValueError("frame bound")
            message = types.jsonrpc_message_adapter.validate_json(line, by_name=False)
            method = getattr(message, "method", None)
            if self.server and method != "tools/call":
                self.control_count += 1
                if self.control_count > MAX_CONTROL_MESSAGES:
                    raise ValueError("control bound")
            if not self.server and method is not None:
                raise ValueError("unsupported server callback")
            return SessionMessage(message)
        except (ValueError, UnicodeError):
            raise MCPBoundaryError("mcp_frame_invalid") from None

    async def aclose(self) -> None:
        self.closed = True


class _Output(ObjectSendStream[SessionMessage]):
    def __init__(self, write: Callable[[bytes], Awaitable[None]]):
        self.write = write
        self.count = 0
        self.sent_methods: list[str] = []
        self.closed = False
        self.lock = asyncio.Lock()

    async def send(self, item: SessionMessage) -> None:
        async with self.lock:
            if self.closed:
                raise anyio.ClosedResourceError
            body = item.message.model_dump_json(by_alias=True, exclude_unset=True).encode() + b"\n"
            if len(body) > MAX_FRAME_BYTES or self.count >= MAX_MESSAGES:
                raise MCPBoundaryError("mcp_frame_too_large")
            self.count += 1
            method = getattr(item.message, "method", None)
            if isinstance(method, str):
                self.sent_methods.append(method)
            await self.write(body)

    async def aclose(self) -> None:
        self.closed = True


def _output_schema() -> dict[str, Any]:
    schema = ResearchToolResult.model_json_schema()
    for key in ("operation_id", "duration_seconds"):
        schema["properties"].pop(key)
        if key in schema.get("required", []):
            schema["required"].remove(key)
    return schema


def _tools() -> tuple[types.Tool, ...]:
    return tuple(
        types.Tool(
            name=name,
            description=TOOL_DESCRIPTIONS[name],
            input_schema=schema.model_json_schema(),
            output_schema=_output_schema(),
            annotations=types.ToolAnnotations(
                read_only_hint=True, destructive_hint=False, open_world_hint=False
            ),
        )
        for name, schema in ARGUMENT_SCHEMAS.items()
    )


def build_server(service: ResearchTools) -> Server[Any]:
    """Passive server factory; each handler independently enters the common host service."""

    async def listing(
        ctx: ServerRequestContext[Any], params: types.PaginatedRequestParams | None
    ) -> types.ListToolsResult:
        if ctx.params:
            raise MCPError(types.INVALID_PARAMS, "unsupported_protocol_fields")
        return types.ListToolsResult(tools=list(_tools()))

    async def calling(
        ctx: ServerRequestContext[Any], params: types.CallToolRequestParams
    ) -> types.CallToolResult:
        # The SDK's revision parser can sieve unsupported fields out of `params`.
        # Validate the raw context before it can turn a denied request into execution.
        if set(ctx.params or {}) - {"name", "arguments"}:
            raise MCPError(types.INVALID_PARAMS, "unsupported_protocol_fields")
        frame = await service.execute(
            params.name, params.arguments, operation_id="tool:" + uuid.uuid4().hex
        )
        public = normalized_result(frame)
        return types.CallToolResult(
            content=[
                types.TextContent(
                    type="text",
                    text=json.dumps(
                        public, ensure_ascii=False, allow_nan=False, separators=(",", ":")
                    ),
                )
            ],
            structured_content=public,
            is_error=frame.status not in {"ok", "empty"},
        )

    server: Server[Any] = Server(
        "research-discovery-assistant",
        version="0.1.0",
        on_list_tools=listing,
        on_call_tool=calling,
    )
    server.middleware.clear()  # MCP 2.3.0 installs OTel middleware by default.
    return server


def _validate_result(name: str, result: types.CallToolResult, corpus_id: str) -> dict[str, object]:
    try:
        public = result.structured_content
        if (
            result.result_type != "complete"
            or type(public) is not dict
            or set(public) != {"corpus_id", "status", "payload", "code", "provenance"}
            or public["corpus_id"] != corpus_id
            or result.meta is not None
            or bool(result.model_extra)
            or len(result.content) != 1
            or not isinstance(result.content[0], types.TextContent)
            or json.dumps(json.loads(result.content[0].text), sort_keys=True, allow_nan=False)
            != json.dumps(public, sort_keys=True, allow_nan=False)
        ):
            raise ValueError("result envelope")
        frame = ResearchToolResult.model_validate_json(
            json.dumps(
                public | {"operation_id": "tool:remote", "duration_seconds": 0.0}, allow_nan=False
            )
        )
        if result.is_error != (frame.status not in {"ok", "empty"}):
            raise ValueError("error status")
        if frame.payload is not None:
            PAYLOAD_SCHEMAS[name].model_validate_json(frame.payload.model_dump_json())
        if normalized_result(frame) != public:
            raise ValueError("normalization changed")
        return public
    except (ValueError, TypeError, KeyError):
        raise MCPBoundaryError("mcp_result_invalid") from None


async def _stop_process(process: asyncio.subprocess.Process) -> None:
    # Only the explicitly owned child. No process-tree/global service cleanup.
    with anyio.CancelScope(shield=True):
        if process.stdin is not None:
            process.stdin.close()
        try:
            await asyncio.wait_for(process.wait(), 2.0)
        except TimeoutError:
            with contextlib.suppress(ProcessLookupError):
                process.terminate()
            try:
                await asyncio.wait_for(process.wait(), 2.0)
            except TimeoutError:
                with contextlib.suppress(ProcessLookupError):
                    process.kill()
                await asyncio.wait_for(process.wait(), 2.0)


@dataclass
class MCPConnection:
    session: ClientSession
    process: asyncio.subprocess.Process
    tools: tuple[types.Tool, ...]
    initialization: types.InitializeResult
    service: ResearchTools = field(repr=False)
    writer: _Output = field(repr=False)
    failed: bool = False

    @property
    def sent_methods(self) -> list[str]:
        return list(self.writer.sent_methods)

    async def call_tool(self, name: str, arguments: dict[str, Any]) -> dict[str, object]:
        if self.failed:
            raise MCPBoundaryError("mcp_connection_failed")
        try:
            task = self.service.store.get_task(
                self.service.context.task_id, self.service.context.owner_id
            )
            remaining = (task.deadline_at - self.service.ledger._now()).total_seconds()
            if remaining <= 0:
                raise MCPBoundaryError("mcp_deadline_exhausted")
            # Exactly one SDK send. No Client.call_tool continuation or session relisting.
            result = await self.session.send_request(
                types.CallToolRequest(
                    params=types.CallToolRequestParams(name=name, arguments=arguments)
                ),
                types.CallToolResult,
                request_read_timeout_seconds=min(CALL_SECONDS, remaining),
            )
            return _validate_result(name, result, self.service.context.corpus_id)
        except BaseException as error:
            self.failed = True
            await _stop_process(self.process)
            if not isinstance(error, Exception):
                raise
            raise MCPBoundaryError("mcp_call_failed") from None


def _command(service: ResearchTools) -> list[str]:
    return [
        sys.executable,
        "-I",
        "-B",
        "-m",
        "research_assistant.mcp_tools",
        "--data-dir",
        str(service.data_dir.absolute()),
        "--task-id",
        service.context.task_id,
        "--owner-id",
        service.context.owner_id,
        "--corpus-id",
        service.context.corpus_id,
    ]


@contextlib.asynccontextmanager
async def private_mcp(service: ResearchTools) -> AsyncIterator[MCPConnection]:
    task = service.store.get_task(service.context.task_id, service.context.owner_id)
    if task.request.corpus_id != service.context.corpus_id:
        raise MCPBoundaryError("mcp_context_mismatch")
    remaining = service.ledger.remaining_seconds(service.context.task_id, service.context.owner_id)
    spawning = asyncio.create_task(
        asyncio.create_subprocess_exec(
            *_command(service),
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL,
            cwd="/",
            env={"PATH": os.defpath, "LANG": "C.UTF-8"},
            limit=MAX_FRAME_BYTES + 1,
        )
    )
    try:
        # Cancellation must not lose a child created before the spawn await returns.
        process = await asyncio.wait_for(
            asyncio.shield(spawning), timeout=min(INITIALIZATION_SECONDS, remaining)
        )
    except BaseException as error:

        def reap_late(future: asyncio.Task[asyncio.subprocess.Process]) -> None:
            if not future.cancelled() and future.exception() is None:
                asyncio.create_task(_stop_process(future.result()))

        spawning.add_done_callback(reap_late)
        if not isinstance(error, Exception):
            raise
        raise MCPBoundaryError("mcp_initialization_failed") from None
    connected = False
    try:
        assert process.stdin is not None and process.stdout is not None

        async def write(body: bytes) -> None:
            assert process.stdin is not None
            process.stdin.write(body)
            await process.stdin.drain()

        writer = _Output(write)
        async with ClientSession(
            _Input(process.stdout), writer, result_claims={}, notification_bindings=[]
        ) as session:
            with anyio.fail_after(min(INITIALIZATION_SECONDS, remaining)):
                initialization = await session.initialize()
                listing = await session.list_tools()
                expected = _tools()
                if listing.next_cursor is not None or listing.tools != list(expected):
                    raise MCPBoundaryError("mcp_discovery_invalid")
                caps = initialization.capabilities.model_dump(exclude_none=True)
                # SDK create_initialization_options emits an empty extension map.
                if caps.get("extensions") == {}:
                    caps.pop("extensions")
                if (
                    set(caps) != {"tools"}
                    or initialization.server_info.name != "research-discovery-assistant"
                ):
                    raise MCPBoundaryError("mcp_discovery_invalid")
            connected = True
            yield MCPConnection(
                session, process, tuple(listing.tools), initialization, service, writer
            )
    except Exception:
        if not connected:
            raise MCPBoundaryError("mcp_initialization_failed") from None
        raise
    finally:
        await _stop_process(process)


def _write_all(write: Callable[[bytes], int | None], body: bytes) -> None:
    offset = 0
    while offset < len(body):
        written = write(body[offset:])
        if written is None or written <= 0:
            raise OSError("mcp_pipe_closed")
        offset += written


async def _serve(service: ResearchTools) -> None:
    remaining = service.ledger.remaining_seconds(service.context.task_id, service.context.owner_id)
    loop = asyncio.get_running_loop()
    reader = asyncio.StreamReader(limit=MAX_FRAME_BYTES + 1)
    # Own private duplicates; incidental stdin/stdout in handlers cannot use the protocol pipe.
    with (
        os.fdopen(os.dup(0), "rb", buffering=0) as wire_in,
        os.fdopen(os.dup(1), "wb", buffering=0) as wire_out,
    ):
        with open(os.devnull, "rb") as empty:
            os.dup2(empty.fileno(), 0)
        os.dup2(2, 1)
        transport, _ = await loop.connect_read_pipe(
            lambda: asyncio.StreamReaderProtocol(reader), wire_in
        )
        try:

            async def write(body: bytes) -> None:
                await asyncio.to_thread(_write_all, wire_out.write, body)

            server = build_server(service)
            await asyncio.wait_for(
                server.run(
                    _Input(reader, server=True),
                    _Output(write),
                    server.create_initialization_options(),
                ),
                timeout=remaining,
            )
        finally:
            transport.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Private host-started frozen MCP server")
    parser.add_argument("--data-dir", type=Path, required=True)
    parser.add_argument("--task-id", required=True)
    parser.add_argument("--owner-id", required=True)
    parser.add_argument("--corpus-id", required=True)
    args = parser.parse_args()
    try:
        service = ResearchTools(
            args.data_dir,
            ToolContext(task_id=args.task_id, owner_id=args.owner_id, corpus_id=args.corpus_id),
        )
        asyncio.run(_serve(service))
    except Exception:
        raise SystemExit("mcp_server_failed") from None


if __name__ == "__main__":
    main()
