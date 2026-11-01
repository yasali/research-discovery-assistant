"""Explicit one-shot T055 harness. Import and --check perform no provider requests."""

import argparse
import asyncio
import hashlib
import importlib.util
import json
import sys
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast
from unittest.mock import patch

import httpx

from research_assistant.acquisition import _write_atomic, read_regular
from research_assistant.agent_capabilities import run_capability_probes
from research_assistant.agent_check import run_agent_check
from research_assistant.agent_readiness import smoke_agent_counter
from research_assistant.agent_tokens import AgentCounter
from research_assistant.code_identity import lock_hash, package_hash
from research_assistant.config import Settings
from research_assistant.investigate import FINAL, SYSTEM
from research_assistant.investigate_comparison import Prepared, _protocol, _sources, load_definition

PREPARED_PLAN_SHA = "7f42447e8795b02018f634b6e8d72316de43eecb7f79700ce23f97c3136eebaa"


def digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


class RequestGuard:
    def __init__(self, plan: dict[str, Any], tools: list[dict[str, Any]]):
        self.plan, self.tools = plan, tools
        self.requests: list[dict[str, Any]] = []

    def admit(self, request: httpx.Request, phase: str) -> None:
        if (
            phase not in {"counter", "native", "agent"}
            or request.url.scheme != "http"
            or request.url.host != "127.0.0.1"
            or request.url.port != 11434
            or request.url.query
            or request.url.userinfo
            or (request.method, request.url.path)
            not in {
                ("GET", "/api/version"),
                ("GET", "/api/tags"),
                ("POST", "/api/show"),
                ("POST", "/api/chat"),
            }
            or len(self.requests) >= self.plan["scope"]["http_request_attempts_ceiling"]
        ):
            raise ValueError("trial_request_denied")
        if request.url.path == "/api/chat":
            chats = [row for row in self.requests if row["route"] == "/api/chat"]
            if (
                len(chats) >= 25
                or sum(row["phase"] == phase for row in chats)
                >= {"counter": 5, "native": 10, "agent": 10}[phase]
            ):
                raise ValueError("trial_chat_limit")
            body = json.loads(request.content)
            limit = 128
            tools = self.tools
            if phase == "agent":
                system = body["messages"][0]["content"]
                if system not in (SYSTEM, SYSTEM + FINAL):
                    raise ValueError("trial_instruction_changed")
                limit = 2048 if system == SYSTEM + FINAL else 512
                tools = self.tools[-1:] if limit == 2048 else self.tools
            elif phase == "counter" and body["tools"] == self.tools[-1:]:
                tools = self.tools[-1:]
            if (
                body["model"] != self.plan["model_tag"]
                or body["tools"] != tools
                or body["stream"] is not False
                or body["think"] is not False
                or body["options"] != dict(temperature=0, seed=0, num_ctx=24000, num_predict=limit)
            ):
                raise ValueError("trial_wire_changed")
        self.requests.append(
            dict(
                phase=phase,
                method=request.method,
                route=request.url.path,
                status=None,
                started_at=datetime.now(UTC).isoformat(),
            )
        )


async def run_phases(
    counter: Callable[[], Awaitable[dict[str, Any]]],
    native: Callable[[], Awaitable[dict[str, Any]]],
    agent: Callable[[], Awaitable[dict[str, Any]]],
) -> str:
    if (await counter()).get("status") != "passed":
        return "stopped_counter_failed"
    if (await native()).get("native_gate_passed") is not True:
        return "stopped_native_failed"
    if (await agent()).get("actual_agent_check_passed") is not True:
        return "stopped_agent_failed"
    return "agent_passed_pending_acceptance_decision"


def checked_context(args: argparse.Namespace) -> SimpleNamespace:
    root = args.root.resolve()
    declaration_raw = read_regular(args.declaration, 65_536)
    if digest(declaration_raw) != args.expected_declaration_sha:
        raise ValueError("execution_declaration_changed")
    declaration = json.loads(declaration_raw)
    pins_raw = read_regular(args.pins, 1_048_576)
    plan_path = root / "docs/evidence/investigate/finish-schema-trial-plan.json"
    raw = read_regular(plan_path, 65_536)
    if (
        digest(raw) != PREPARED_PLAN_SHA
        or declaration["prepared_plan_hash"] != PREPARED_PLAN_SHA
        or declaration["driver_hash"] != digest(Path(__file__).read_bytes())
        or declaration["pins_hash"] != digest(pins_raw)
    ):
        raise ValueError("trial_declaration_changed")
    plan, pins = json.loads(raw), json.loads(pins_raw)
    if package_hash() != plan["code_hash"] or lock_hash() != plan["lock_hash"]:
        raise ValueError("trial_code_changed")
    for name, expected in (pins | plan["files"] | plan["baseline_receipts"]).items():
        path = root / name
        if (
            not path.resolve().is_relative_to(root)
            or digest(read_regular(path, 32 * 1024 * 1024)) != expected
        ):
            raise ValueError("trial_pinned_file_changed")
    if digest(read_regular(args.wheel, 16 * 1024 * 1024)) != plan["wheel_hash"]:
        raise ValueError("trial_wheel_changed")
    settings = Settings(data_dir=root / "data")
    counter = AgentCounter(
        settings.data_dir,
        root / "configs/model-profile.json",
        root / "configs/agent-findings-profile.json",
        finish_view="findings-v1",
    )
    counter.validate_assets()
    if (
        counter.finish_binding is None
        or counter.finish_binding.model_dump(mode="json") != plan["finish_binding"]
        or counter.finish_binding.identity_hash != plan["finish_binding_hash"]
        or counter.model_tag != plan["model_tag"]
        or counter.expected_digest != plan["model_digest"]
        or counter.runtime_version != plan["runtime_version"]
        or counter.template_hash != plan["template_hash"]
        or settings.model_tag != counter.model_tag
        or settings.expected_model_digest != counter.expected_digest
        or settings.model_endpoint != "http://127.0.0.1:11434"
    ):
        raise ValueError("trial_model_or_binding_changed")
    definition = load_definition(root / "configs/investigate-development.json")
    _protocol(definition)
    _sources(cast(Prepared, SimpleNamespace(definition=definition, settings=settings)))
    directory = root / plan["candidate_experiment_root"] / "trial-sequences" / PREPARED_PLAN_SHA
    if directory.exists() or (root / plan["candidate_qualification_directory"]).exists():
        raise ValueError("trial_already_started_or_unexpected_qualification")
    return SimpleNamespace(
        root=root,
        plan=plan,
        plan_raw=raw,
        declaration_raw=declaration_raw,
        pins=pins,
        pins_raw=pins_raw,
        declaration=declaration,
        settings=settings,
        counter=counter,
        directory=directory,
    )


async def execute(context: SimpleNamespace) -> None:
    root, plan, directory = context.root, context.plan, context.directory
    helper = root / "scripts/provider_error_observer.py"
    spec = importlib.util.spec_from_file_location("pinned_finish_trial_observer", helper)
    if spec is None or spec.loader is None:
        raise ValueError("observer_unavailable")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    observer = module.SafeErrorObserver(plan["model_tag"])
    guard = RequestGuard(plan, context.counter.tools)
    directory.parent.mkdir(parents=True, exist_ok=True)
    directory.mkdir()  # Exclusive claim; never resume/reset/replay this sequence.
    for name, raw in {
        "prepared-plan.json": context.plan_raw,
        "execution-declaration.json": context.declaration_raw,
        "execution-driver.py": Path(__file__).read_bytes(),
        "observer.py": helper.read_bytes(),
        "prior-pins.json": context.pins_raw,
    }.items():
        _write_atomic(directory / name, raw, immutable=True)
    for name in plan["baseline_receipts"]:
        _write_atomic(
            directory / "prior-active" / Path(name).name, (root / name).read_bytes(), immutable=True
        )
    state: dict[str, Any] = dict(
        schema_version="findings-trial-v1",
        state="running",
        prepared_plan_hash=PREPARED_PLAN_SHA,
        code_hash=package_hash(),
        started_at=datetime.now(UTC).isoformat(),
        phases=[dict(name=name, status="not_started") for name in ("counter", "native", "agent")],
        requests=guard.requests,
        source_requests=0,
        comparison_roots=0,
    )
    current = "none"

    def persist() -> None:
        state.update(
            provider_request_attempts=len(guard.requests),
            chat_dispatch_attempts=sum(r["route"] == "/api/chat" for r in guard.requests),
            envelope_observations=[r.model_dump(mode="json") for r in observer.records],
            observer_failed=observer.inspection_failed,
            observer_truncated=observer.records_truncated,
        )
        _write_atomic(
            directory / "result.json", json.dumps(state, sort_keys=True, allow_nan=False).encode()
        )

    def unchanged() -> None:
        context.counter.validate_assets()
        if (
            digest(Path(__file__).read_bytes()) != context.declaration["driver_hash"]
            or digest(
                read_regular(
                    root / "docs/evidence/investigate/finish-schema-trial-plan.json", 65_536
                )
            )
            != PREPARED_PLAN_SHA
        ):
            raise ValueError("trial_harness_changed")
        if package_hash() != plan["code_hash"] or lock_hash() != plan["lock_hash"]:
            raise ValueError("trial_code_changed")
        for name, expected in (context.pins | plan["files"] | plan["baseline_receipts"]).items():
            if digest(read_regular(root / name, 32 * 1024 * 1024)) != expected:
                raise ValueError("trial_prior_file_changed")
        if observer.inspection_failed or observer.records_truncated:
            raise ValueError("trial_observer_failed")

    original = httpx.AsyncHTTPTransport.handle_async_request

    async def observed(
        transport: httpx.AsyncHTTPTransport, request: httpx.Request
    ) -> httpx.Response:
        guard.admit(request, current)
        row = guard.requests[-1]
        persist()
        response = await original(transport, request)
        row["status"] = response.status_code
        # Native uses its existing adapter diagnostics; v3 has no native phase label.
        if request.url.path == "/api/chat" and current in ("counter", "agent"):
            observer.wrap(response, phase=current)
        persist()
        return response

    async def phase(name: str, callback: Callable[[], Awaitable[Any]]) -> dict[str, Any]:
        nonlocal current
        unchanged()
        current = name
        row = next(r for r in state["phases"] if r["name"] == name)
        row.update(status="starting", started_at=datetime.now(UTC).isoformat())
        parent = (
            root
            / plan["candidate_experiment_root"]
            / {
                "counter": "agent-counter-smoke",
                "native": "agent-capability-query-copy",
                "agent": "agent-smoke",
            }[name]
        )
        before = set(parent.glob("*/result.json"))
        persist()
        result: dict[str, Any] = {}
        try:
            result = await callback()
            return result
        finally:
            paths = set(parent.glob("*/result.json")) - before
            if len(paths) == 1:
                record = paths.pop()
                raw = read_regular(record, 4 * 1024 * 1024)
                saved = json.loads(raw)
                row.update(
                    record=str(record.relative_to(root)),
                    result_hash=digest(raw),
                    usage=saved.get("usage"),
                    status=saved.get("status", "interrupted"),
                )
            else:
                row["status"] = "interrupted"
            row["finished_at"] = datetime.now(UTC).isoformat()
            persist()
            print(
                json.dumps(dict(phase=name, status=row["status"], usage=row.get("usage"))),
                flush=True,
            )

    base, profile = (
        root / "configs/model-profile.json",
        root / "configs/agent-findings-profile.json",
    )
    native, policy = (
        root / "configs/agent-capability-probes.json",
        root / "configs/agent-query-copy-experiment.json",
    )
    persist()
    transport_patch = patch.object(httpx.AsyncHTTPTransport, "handle_async_request", observed)
    transport_patch.start()
    try:
        async with asyncio.timeout(840):
            state["state"] = await run_phases(
                lambda: phase(
                    "counter",
                    lambda: smoke_agent_counter(
                        context.settings, base, profile, qualify=True, finish_view="findings-v1"
                    ),
                ),
                lambda: phase(
                    "native",
                    lambda: run_capability_probes(
                        context.settings,
                        base,
                        profile,
                        native,
                        experiment=policy,
                        qualify=True,
                        finish_view="findings-v1",
                    ),
                ),
                lambda: phase(
                    "agent",
                    lambda: run_agent_check(
                        context.settings,
                        base,
                        profile,
                        root / "configs/agent-runtime-check.json",
                        native,
                        policy,
                        synthesis_style="synthesis-2048-v1",
                        finish_view="findings-v1",
                    ),
                ),
            )
    except BaseException as error:
        state["state"] = "stopped_host_error"
        state["error"] = getattr(error, "code", "host_trial_failed")
        if isinstance(error, (KeyboardInterrupt, asyncio.CancelledError)):
            raise
    finally:
        transport_patch.stop()
        try:
            unchanged()
            state["prior_pins_unchanged"] = len(context.pins)
        finally:
            state["finished_at"] = datetime.now(UTC).isoformat()
            persist()
            print(
                json.dumps(
                    dict(
                        state=state["state"],
                        record=str(directory / "result.json"),
                        chats=state["chat_dispatch_attempts"],
                        requests=state["provider_request_attempts"],
                        envelope_observations=state["envelope_observations"],
                    )
                ),
                flush=True,
            )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--declaration", type=Path, required=True)
    parser.add_argument("--expected-declaration-sha", required=True)
    parser.add_argument("--pins", type=Path, required=True)
    parser.add_argument("--wheel", type=Path, required=True)
    parser.add_argument("--execute", action="store_true")
    args = parser.parse_args()
    context = checked_context(args)
    if args.execute:
        asyncio.run(execute(context))
    else:
        print(json.dumps(dict(preflight="passed", provider_requests=0, sequence_claimed=False)))


if __name__ == "__main__":
    main()
