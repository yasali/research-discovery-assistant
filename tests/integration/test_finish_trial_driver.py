"""Driver guard checks use synthetic requests/callbacks and never qualify a model."""

import importlib.util
import json
import sys
from pathlib import Path

import httpx
import pytest

from research_assistant.agent_tokens import agent_tool_definitions, counter_probe_wires
from research_assistant.investigate import FINAL, SYSTEM

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location(
    "finish_trial_driver", ROOT / "scripts/finish_schema_trial.py"
)
assert SPEC and SPEC.loader
driver = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = driver
SPEC.loader.exec_module(driver)


def guard():
    plan = json.loads(
        (ROOT / "docs/evidence/investigate/finish-schema-trial-plan.json").read_bytes()
    )
    return driver.RequestGuard(plan, agent_tool_definitions(finish_view="findings-v1"))


def request(phase="counter"):
    body = json.loads(
        counter_probe_wires("qwen3:4b-instruct-2507-q4_K_M", finish_view="findings-v1")[
            "simple_tools"
        ]
    )
    if phase == "agent":
        body["messages"][0]["content"] = SYSTEM + FINAL
        body["tools"] = body["tools"][-1:]
        body["options"]["num_predict"] = 2048
    return httpx.Request("POST", "http://127.0.0.1:11434/api/chat", json=body)


@pytest.mark.parametrize(
    "fault", ["none", "host", "route", "query", "phase", "tools", "output", "model"]
)
def test_request_guard_is_exact_and_counts_before_dispatch(fault):
    obj = guard()
    req = request("agent")
    phase = "agent"
    if fault == "host":
        req = httpx.Request("POST", "https://example.org/api/chat", content=req.content)
    elif fault == "route":
        req = httpx.Request("POST", "http://127.0.0.1:11434/api/pull", content=req.content)
    elif fault == "query":
        req = httpx.Request("POST", "http://127.0.0.1:11434/api/chat?extra=1", content=req.content)
    elif fault == "phase":
        phase = "other"
    elif fault in {"tools", "output", "model"}:
        body = json.loads(req.content)
        if fault == "tools":
            body["tools"] = agent_tool_definitions()[-1:]
        elif fault == "output":
            body["options"]["num_predict"] = 4096
        else:
            body["model"] = "other"
        req = httpx.Request("POST", req.url, json=body)
    if fault == "none":
        obj.admit(req, phase)
        assert len(obj.requests) == 1 and obj.requests[0]["status"] is None
    else:
        with pytest.raises(ValueError):
            obj.admit(req, phase)
        assert not obj.requests


def test_limits_and_native_observer_phase_are_not_expanded():
    obj = guard()
    for _ in range(5):
        obj.admit(request(), "counter")
    with pytest.raises(ValueError):
        obj.admit(request(), "counter")
    assert len(obj.requests) == 5
    req = request()
    for _ in range(10):
        obj.admit(req, "native")
    with pytest.raises(ValueError):
        obj.admit(req, "native")
    for _ in range(10):
        obj.admit(request("agent"), "agent")
    with pytest.raises(ValueError):
        obj.admit(request("agent"), "agent")
    assert len(obj.requests) == 25
    identity = httpx.Request("GET", "http://127.0.0.1:11434/api/tags")
    for _ in range(100):
        obj.admit(identity, "agent")
    with pytest.raises(ValueError):
        obj.admit(identity, "agent")
    assert len(obj.requests) == 125


def test_import_is_passive_in_an_empty_directory(tmp_path, monkeypatch):
    import runpy
    import socket
    import sqlite3
    import subprocess

    def denied(*args, **kwargs):
        pytest.fail("driver import attempted provisioning, database, network or process")

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(Path, "mkdir", denied)
    monkeypatch.setattr(socket.socket, "connect", denied)
    monkeypatch.setattr(sqlite3, "connect", denied)
    monkeypatch.setattr(subprocess, "Popen", denied)
    runpy.run_path(str(ROOT / "scripts/finish_schema_trial.py"), run_name="passive_finish_trial")
    assert not list(tmp_path.iterdir())


@pytest.mark.asyncio
@pytest.mark.parametrize("failure", ["counter", "native", "agent", "none"])
async def test_sequence_calls_each_phase_at_most_once_and_stops(failure):
    seen = []

    async def run(name):
        seen.append(name)
        return {
            "status": "failed" if failure == name else "passed",
            "native_gate_passed": failure != name,
            "actual_agent_check_passed": failure != name,
        }

    state = await driver.run_phases(
        lambda: run("counter"), lambda: run("native"), lambda: run("agent")
    )
    assert seen == ["counter", "native", "agent"][: len(seen)]
    assert len(seen) == (1 if failure == "counter" else 2 if failure == "native" else 3)
    assert state == (
        "agent_passed_pending_acceptance_decision"
        if failure == "none"
        else f"stopped_{failure}_failed"
    )
