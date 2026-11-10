"""Pure code-defined schema reuse grants no readiness or model authority."""

import copy

import pytest

from research_assistant import agent_tokens, finish_schemas


def clear(module, name):
    function = getattr(module, name, None)
    if function is not None:
        function.cache_clear()


def test_fixed_tool_views_do_not_repeat_framework_conversion(monkeypatch):
    from langchain_core.utils import function_calling

    clear(agent_tokens, "_fixed_tool_definitions_json")
    original = function_calling.convert_to_openai_tool
    calls = []

    def convert(*args, **kwargs):
        calls.append(1)
        return original(*args, **kwargs)

    monkeypatch.setattr(function_calling, "convert_to_openai_tool", convert)
    first = agent_tokens.agent_tool_definitions()
    initial = len(calls)
    assert initial > 0
    second = agent_tokens.agent_tool_definitions()
    assert first == second and first is not second
    assert len(calls) == initial


def test_fixed_finish_view_does_not_repeat_model_schema_generation(monkeypatch):
    clear(finish_schemas, "_fixed_finish_schema_json")
    original = finish_schemas.ModelComparison.model_json_schema
    calls = []

    def schema(cls, *args, **kwargs):
        calls.append(1)
        return original(*args, **kwargs)

    monkeypatch.setattr(finish_schemas.ModelComparison, "model_json_schema", classmethod(schema))
    first = finish_schemas.finish_schema()
    second = finish_schemas.finish_schema()
    assert first == second and first is not second
    assert len(calls) == 1


@pytest.mark.parametrize("view", ["full", "findings-v1", "findings-required-gaps-v1"])
def test_returned_schema_mutations_cannot_change_future_definitions(view):
    tools = agent_tokens.agent_tool_definitions(finish_view=view)
    schema = finish_schemas.finish_schema(view)
    expected_tools, expected_schema = copy.deepcopy(tools), copy.deepcopy(schema)
    tools[0]["function"]["parameters"]["properties"].clear()
    tools[-1]["function"]["description"] = "Caller mutation"
    schema["properties"].clear()
    assert agent_tokens.agent_tool_definitions(finish_view=view) == expected_tools
    assert finish_schemas.finish_schema(view) == expected_schema


def test_only_three_fixed_views_and_mixed_variants_still_reject():
    for view in ("full", "findings-v1", "findings-required-gaps-v1"):
        agent_tokens.agent_tool_definitions(finish_view=view)
        finish_schemas.finish_schema(view)
    for view in ("unsupported", "", None):
        with pytest.raises(ValueError):
            finish_schemas.finish_schema(view)
        with pytest.raises(ValueError):
            agent_tokens.agent_tool_definitions(finish_view=view)
    with pytest.raises(ValueError):
        agent_tokens.agent_tool_definitions(description_variant=object(), finish_view="findings-v1")
    for module, name in (
        (agent_tokens, "_fixed_tool_definitions_json"),
        (finish_schemas, "_fixed_finish_schema_json"),
    ):
        function = getattr(module, name, None)
        if function is not None:
            assert function.cache_info().maxsize == 3
            assert function.cache_info().currsize <= 3
