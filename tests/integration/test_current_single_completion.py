"""Current-scope completion contracts; no inference or actual acceptance."""

import importlib.util
import sys
from datetime import timedelta
from pathlib import Path

import httpx
import pytest

from research_assistant.config import Settings


@pytest.fixture
def operator():
    path = Path(__file__).resolve().parents[2] / "scripts/current_single_completion.py"
    spec = importlib.util.spec_from_file_location("current_single_completion_fixture", path)
    m = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = m
    spec.loader.exec_module(m)
    return m


@pytest.fixture
def declaration(operator, tmp_path):
    m = operator
    plan = m.make_plan(
        Settings(data_dir=tmp_path / "data"),
        attempt_id="a" * 32,
        database_preimage="experiments/fixture/central-before.sqlite3",
        database_hash="b" * 64,
    )
    return m, plan


def test_plan_is_passive_and_no_scope_creation(declaration):
    m, plan = declaration
    assert m.check(plan)["dispatch_authorized"] is False
    assert not m.directory(plan).exists()
    assert not plan.settings.data_dir.exists()


@pytest.mark.parametrize("field", ["operator_hash", "inputs_hash", "database_hash"])
def test_forged_or_changed_hashes_rejected(declaration, field):
    m, plan = declaration
    changed = plan.model_copy(update={field: "0" * 64})
    if field == "database_hash":
        with pytest.raises(ValueError):
            m.check_before_execute(changed)
    else:
        with pytest.raises(ValueError):
            m.check(changed)


def test_scope_settings_and_code_mismatch_rejected(declaration):
    m, plan = declaration
    scope = plan.scope.model_copy(update={"code_hash": "0" * 64})
    with pytest.raises(ValueError):
        m.check(plan.model_copy(update={"scope": scope}))
    with pytest.raises(ValueError):
        m.check(plan.model_copy(update={"settings": Settings(data_dir=Path("/private/tmp/other"))}))


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "failure", [None, "counter", "native_research", "native_synthesis", "agent"]
)
async def test_serial_phase_contract_stops_first_failure(operator, failure):
    m = operator
    called = []

    async def phase(name):
        called.append(name)
        return {"status": "failed" if name == failure else "passed"}

    result = await m.run_sequence(phase)
    expected = list(m.PHASES)
    if failure:
        expected = expected[: expected.index(failure) + 1]
    assert called == expected
    assert result == ("failed" if failure else "passed")


@pytest.mark.asyncio
async def test_phase_error_cannot_schedule_successor(operator):
    m = operator
    called = []

    async def phase(name):
        called.append(name)
        raise RuntimeError("fixture")

    with pytest.raises(RuntimeError):
        await m.run_sequence(phase)
    assert called == ["counter"]


def test_reused_request_guard_denies_wrong_endpoint_and_expired_wall(operator):
    m = operator
    from research_assistant.agent_tokens import agent_tool_definitions
    from research_assistant.finish_policies import synthesis_tool_definitions

    recipe = m.public_single_recipe()
    tools = agent_tool_definitions()
    synthesis = synthesis_tool_definitions(recipe.binding.policy)
    plan = {
        "synthesis_finish_binding": recipe.binding.model_dump(mode="json"),
        "synthesis_finish_binding_hash": recipe.binding.identity_hash,
        "model_tag": recipe.model_tag,
    }
    expected = {n: ["fixture"] * m.H.CALL_LIMITS[n] for n in m.PHASES[:-1]}
    guard = m.H.RequestGuard(plan, tools, synthesis, expected)
    guard.enter_phase("counter")
    with pytest.raises(ValueError):
        guard.admit(httpx.Request("GET", "https://example.com/api/tags"), "counter")
    guard.phase_wall -= timedelta(seconds=121)
    with pytest.raises(ValueError):
        guard.admit(httpx.Request("GET", "http://127.0.0.1:11434/api/tags"), "counter")
