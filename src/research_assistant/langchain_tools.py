"""Typed LangChain tool objects sharing the host service's sole execution policy."""

import asyncio
import contextvars
import json
import uuid
from typing import Any

from langchain_core.messages import ToolCall, ToolMessage
from langchain_core.runnables import RunnableConfig
from langchain_core.tools import BaseTool
from langsmith import tracing_context
from pydantic import PrivateAttr

from research_assistant.research_tools import ARGUMENT_SCHEMAS, ResearchTools, normalized_result

DESCRIPTIONS = {
    "search_papers": "Search the frozen corpus for up to ten matching paper metadata records.",
    "get_paper": "Read one registered paper's metadata, version and source access status.",
    "search_passages": "Find up to twenty exact passages from one to five registered papers.",
    "read_passage": "Read one registered passage with its exact text, source, hash and locator.",
    "fetch_permitted_text": (
        "Check registered stored full-text access. Returns source references or unavailable; "
        "does not download or supply a complete paper's text. Use passage tools to read evidence."
    ),
}


class _ResearchTool(BaseTool):
    _service: ResearchTools = PrivateAttr()
    _bound_name: str = PrivateAttr()

    def __init__(self, service: ResearchTools, name: str):
        super().__init__(
            name=name,
            description=DESCRIPTIONS[name],
            args_schema=ARGUMENT_SCHEMAS[name],
            callbacks=None,
            verbose=False,
        )
        self._service = service
        self._bound_name = name

    def _run(self, *args: Any, **kwargs: Any) -> Any:
        raise NotImplementedError("async_tool_required")

    def run(self, *args: Any, **kwargs: Any) -> Any:
        # BaseTool.run would start callbacks before _run. Deny that entry point too.
        raise NotImplementedError("async_tool_required")

    async def _arun(self, **kwargs: Any) -> Any:
        return await self._call(kwargs)

    async def arun(
        self,
        tool_input: str | dict[str, Any],
        *args: Any,
        tool_call_id: str | None = None,
        **kwargs: Any,
    ) -> Any:
        # The common service validates the complete object, including unknown fields.
        # Do not enter BaseTool.arun's callback/tracing/alternate-validation path.
        return await self._call(tool_input, correlation=tool_call_id)

    async def ainvoke(
        self,
        input: str | dict[str, Any] | ToolCall,
        config: RunnableConfig | None = None,
        **kwargs: Any,
    ) -> Any:
        if isinstance(input, dict) and input.get("type") == "tool_call":
            correlation = input.get("id")
            valid_id = isinstance(correlation, str) and 1 <= len(correlation) <= 128
            if set(input) != {"type", "name", "args", "id"} or not valid_id:
                return await self._call(None)
            return await self._call(
                input["args"],
                correlation=correlation,
                wrong_name=input["name"] != self._bound_name,
            )
        return await self._call(input)

    async def _call(
        self, arguments: object, *, correlation: str | None = None, wrong_name: bool = False
    ) -> Any:
        if correlation is not None and (
            not isinstance(correlation, str) or not 1 <= len(correlation) <= 128
        ):
            raise ValueError("invalid_tool_correlation")

        # Correlation IDs and RunnableConfig are never permits or runtime authority.
        # One host operation per invocation; no wrapper reservation or automatic retry.
        async def execute() -> dict[str, object]:
            with tracing_context(enabled=False):
                frame = await self._service.execute(
                    "unknown_tool" if wrong_name else self._bound_name,
                    arguments,
                    operation_id="tool:" + uuid.uuid4().hex,
                )
                return normalized_result(frame)

        result = await asyncio.create_task(execute(), context=contextvars.Context())
        if correlation is None:
            return result
        return ToolMessage(
            content=json.dumps(result, ensure_ascii=False, allow_nan=False, separators=(",", ":")),
            tool_call_id=correlation,
            name=self._bound_name,
            status="success" if result["status"] in {"ok", "empty"} else "error",
        )


def build_langchain_tools(service: ResearchTools) -> tuple[BaseTool, ...]:
    """Construct five passive tool objects; each actual async call enters the shared service."""
    return tuple(_ResearchTool(service, name) for name in ARGUMENT_SCHEMAS)
