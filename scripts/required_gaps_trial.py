"""Explicit one-shot T076 harness. Import and default preflight perform no provider requests."""

import argparse
import asyncio
import hashlib
import importlib.util
import json
import sys
import time
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Literal, cast
from unittest.mock import patch

import httpx
from pydantic import Field

from research_assistant.acquisition import (
    _json_object,
    _reject_constant,
    _write_atomic,
    read_regular,
)
from research_assistant.agent_capabilities import (
    PROBE_IDS,
    SYNTHESIS_PROBE_IDS,
    load_capability_plan,
    run_capability_probes,
    synthesis_phase_hash,
)
from research_assistant.agent_capability_experiment import (
    QueryCopyExperiment,
    load_baseline,
    load_experiment,
)
from research_assistant.agent_check import load_agent_check, run_agent_check
from research_assistant.agent_evidence import user_content
from research_assistant.agent_readiness import qualification_directory, smoke_agent_counter
from research_assistant.agent_tokens import AgentCounter, counter_probe_wires
from research_assistant.code_identity import lock_hash, package_hash
from research_assistant.config import Settings
from research_assistant.contracts import (
    Record,
    ResearchRequest,
    Sha256,
    canonical_json,
    text_sha256,
)
from research_assistant.finish_policies import SynthesisFinishBinding, synthesis_experiment_root
from research_assistant.investigate import FINAL, SYSTEM
from research_assistant.investigate_comparison import Prepared, _protocol, _sources, load_definition

PREPARED_PLAN_SHA = "44eeb79b79b07a2fd8f06144ebe40bdec10ec63760283a7ce9951ce4bca49662"


def digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


PHASES = ("counter", "native_research", "native_synthesis", "agent")
CALL_LIMITS = dict(zip(PHASES, (5, 10, 3, 10), strict=True))
SECONDS = dict(zip(PHASES, (120, 600, 600, 120), strict=True))


def json_wire(value: object) -> str:
    return json.dumps(
        value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False
    )


def decode(raw: bytes | str) -> Any:
    return json.loads(raw, object_pairs_hook=_json_object, parse_constant=_reject_constant)


class Declaration(Record):
    schema_version: Literal["required-gaps-execution-v1"]
    state: Literal["frozen_not_started"]
    prepared_plan_hash: Sha256
    driver_hash: Sha256
    pins_hash: Sha256
    wheel_hash: Sha256
    harness_commit: str = Field(pattern=r"^[0-9a-f]{40}$")


def native_wires(
    parent: dict[str, Any],
    policy: QueryCopyExperiment,
    tools: list[dict[str, Any]],
    synthesis_tools: list[dict[str, Any]],
) -> dict[str, list[str]]:
    if [row["probe_id"] for row in parent["probes"]] != list(PROBE_IDS):
        raise ValueError("trial_parent_scope_changed")
    result: dict[str, list[str]] = {"native_research": [], "native_synthesis": []}
    for row in parent["probes"]:
        original = decode(row["wire_json"])
        if original["tools"] != tools or original["messages"][0] != {
            "role": "system",
            "content": policy.parent_system,
        }:
            raise ValueError("trial_parent_wire_changed")
        original["messages"][0]["content"] = policy.system
        result["native_research"].append(json_wire(original))
        if row["probe_id"] in SYNTHESIS_PROBE_IDS:
            original["messages"][0]["content"] += FINAL
            original["tools"] = synthesis_tools
            result["native_synthesis"].append(json_wire(original))
    return result


class RequestGuard:
    def __init__(
        self,
        plan: dict[str, Any],
        tools: list[dict[str, Any]],
        synthesis_tools: list[dict[str, Any]],
        expected: dict[str, list[str]],
    ):
        binding = SynthesisFinishBinding.model_validate_json(
            json_wire(plan["synthesis_finish_binding"])
        )
        if (
            binding.policy != "findings-on-synthesis-required-gaps-v1"
            or binding.identity_hash != plan["synthesis_finish_binding_hash"]
            or text_sha256(json_wire(tools)) != binding.research_registry_hash
            or text_sha256(json_wire(synthesis_tools)) != binding.synthesis_registry_hash
            or any(len(expected[name]) != CALL_LIMITS[name] for name in PHASES[:-1])
        ):
            raise ValueError("trial_guard_identity")
        self.plan, self.tools, self.synthesis_tools, self.expected = (
            plan,
            tools,
            synthesis_tools,
            expected,
        )
        self.requests: list[dict[str, Any]] = []
        self.denials: list[dict[str, str]] = []
        self.current: str | None = None
        self.phase_index = -1
        self.started = self.phase_started = time.monotonic()
        self.agent_hashes: set[str] = set()
        self.agent_final = False

    def enter_phase(self, phase: str) -> None:
        if self.phase_index + 1 >= len(PHASES) or phase != PHASES[self.phase_index + 1]:
            raise ValueError("trial_phase_order")
        self.phase_index += 1
        self.current = phase
        self.phase_started = time.monotonic()

    def admit(self, request: httpx.Request, phase: str) -> None:
        try:
            self._admit(request, phase)
        except (ValueError, TypeError, KeyError, IndexError, AttributeError):
            self.denials.append(
                dict(phase=phase if phase in PHASES else "unknown", code="trial_request_denied")
            )
            raise ValueError("trial_request_denied") from None

    def _admit(self, request: httpx.Request, phase: str) -> None:
        now = time.monotonic()
        if (
            phase != self.current
            or phase not in PHASES
            or now - self.started >= 1440
            or now - self.phase_started >= SECONDS[phase]
            or request.url.scheme != "http"
            or request.url.host != "127.0.0.1"
            or request.url.port != 11434
            or request.url.query
            or request.url.userinfo
            or request.url.raw_path != request.url.path.encode()
            or (request.method, request.url.path)
            not in {
                ("GET", "/api/version"),
                ("GET", "/api/tags"),
                ("POST", "/api/show"),
                ("POST", "/api/chat"),
            }
            or any(
                key in request.headers
                for key in ("authorization", "proxy-authorization", "cookie", "x-api-key")
            )
            or len(self.requests) >= 140
            or sum(row["phase"] == phase for row in self.requests) >= 5 * CALL_LIMITS[phase]
        ):
            raise ValueError("trial_request_denied")
        chat_index = sum(
            row["phase"] == phase and row["route"] == "/api/chat" for row in self.requests
        )
        wire_hash = None
        if request.url.path == "/api/chat":
            if (
                chat_index >= CALL_LIMITS[phase]
                or sum(r["route"] == "/api/chat" for r in self.requests) >= 28
            ):
                raise ValueError("trial_chat_limit")
            if not 0 < len(request.content) <= 1048576:
                raise ValueError("trial_wire_bound")
            body = decode(request.content)
            if request.content != json_wire(body).encode():
                raise ValueError("trial_noncanonical_wire")
            wire_hash = digest(request.content)
            if phase != "agent":
                if request.content != self.expected[phase][chat_index].encode():
                    raise ValueError("trial_wire_changed")
            else:
                if self.agent_final or wire_hash in self.agent_hashes:
                    raise ValueError("trial_retry_denied")
                if chat_index == 0 and wire_hash != self.plan["initial_agent_wire_sha256"]:
                    raise ValueError("trial_initial_wire_changed")
                system = body["messages"][0]
                if system not in (
                    {"role": "system", "content": SYSTEM},
                    {"role": "system", "content": SYSTEM + FINAL},
                ):
                    raise ValueError("trial_instruction_changed")
                final = system["content"] == SYSTEM + FINAL
                if (
                    set(body) != {"model", "messages", "tools", "stream", "think", "options"}
                    or body["model"] != self.plan["model_tag"]
                    or json_wire(body["tools"])
                    != json_wire(self.synthesis_tools if final else self.tools)
                    or body["stream"] is not False
                    or body["think"] is not False
                    or json_wire(body["options"])
                    != json_wire(
                        dict(
                            temperature=0, seed=0, num_ctx=24000, num_predict=2048 if final else 512
                        )
                    )
                ):
                    raise ValueError("trial_wire_changed")
                self.agent_hashes.add(wire_hash)
                self.agent_final = final
        elif request.url.path == "/api/show":
            if json_wire(decode(request.content)) != json_wire(
                dict(model=self.plan["model_tag"], verbose=False)
            ):
                raise ValueError("trial_show_changed")
        elif request.content:
            raise ValueError("trial_identity_body")
        self.requests.append(
            dict(
                phase=phase,
                method=request.method,
                route=request.url.path,
                status=None,
                chat_index=chat_index if wire_hash else None,
                wire_hash=wire_hash,
                started_at=datetime.now(UTC).isoformat(),
            )
        )


def phase_status(name: str, result: dict[str, Any]) -> str:
    if name == "counter":
        return "passed" if result.get("status") == "passed" else "failed"
    field = "actual_agent_check_passed" if name == "agent" else "native_gate_passed"
    return (
        "passed"
        if result.get(field) is True and result.get("evidence_kind") == "actual_local_model"
        else "failed"
    )


async def run_phases(
    counter: Callable[[], Awaitable[dict[str, Any]]],
    research: Callable[[], Awaitable[dict[str, Any]]],
    synthesis: Callable[[], Awaitable[dict[str, Any]]],
    agent: Callable[[], Awaitable[dict[str, Any]]],
) -> str:
    for name, callback in zip(PHASES, (counter, research, synthesis, agent), strict=True):
        result = await callback()
        if phase_status(name, result) != "passed":
            return f"stopped_{name}_failed"
    return "agent_passed_pending_acceptance_decision"


def claim_sequence(directory: Path) -> None:
    directory.parent.mkdir(parents=True, exist_ok=True)
    directory.mkdir()


def result_agrees(name: str, returned: dict[str, Any], saved: dict[str, Any], chats: int) -> bool:
    return json_wire(returned) == json_wire(saved) and (
        0 < chats <= 10 if name == "agent" else chats == CALL_LIMITS[name]
    )


PACKAGING_NAMES = ("README.md", "pyproject.toml", "Dockerfile", ".dockerignore")
HISTORICAL_SCOPES: dict[str, dict[str, Any]] = {
    "T066": {
        "path": (
            "experiments/synthesis-finish-variants/"
            "abc80a6d3929760a3dbbbef023c05516ba323ed1f8dfb9ef07db474ce3357287/"
            "trial-sequences/"
            "5631d614e149d97b3031cae211984ce0cdca4dd43693e76e24a05b6eb872ac16/prior-pins.json"
        ),
        "sha256": "c55f814deb43917cfefa57f013847a33bf581838eeab7ec87183e79d88c4ee22",
        "pins": 832,
        "packaging_root": "experiments/investigate-explicit-gaps/packaging-518a766-20261102-v1",
    },
    "T071": {
        "path": (
            "experiments/synthesis-finish-variants/"
            "d468805600d54ea44678bfdb13ed61ea02b8c738062d155cf1bd4f21b7b60c48/"
            "trial-sequences/"
            "8a74a4169680a3457b7f147277a44e54d2efb06f17c6f39a6d277f8354fb47b1/prior-pins.json"
        ),
        "sha256": "de54e97c09a267eec9c0255a4000c64078eec3ad4dabf76c1bd1e86b85b141db",
        "pins": 994,
        "packaging_root": (
            "experiments/synthesis-finish-variants/"
            "d468805600d54ea44678bfdb13ed61ea02b8c738062d155cf1bd4f21b7b60c48/"
            "trial-sequences/"
            "8a74a4169680a3457b7f147277a44e54d2efb06f17c6f39a6d277f8354fb47b1/"
            "active-packaging"
        ),
    },
}


def verify_pinned_files(root: Path, *groups: dict[str, Any]) -> None:
    # Verify each declaration independently: a later group cannot conceal a contradictory pin.
    for group in groups:
        for name, expected in group.items():
            relative = Path(name)
            path = root / relative
            if (
                relative.is_absolute()
                or ".." in relative.parts
                or not path.resolve().is_relative_to(root)
                or digest(read_regular(path, 32 * 1024 * 1024)) != expected
            ):
                raise ValueError("trial_pinned_file_changed")


def unstarted_namespaces(root: Path, plan: dict[str, Any]) -> None:
    for name in ("candidate_experiment_root", "candidate_qualification_directory"):
        relative = Path(plan[name])
        path = root / relative
        if (
            relative.is_absolute()
            or ".." in relative.parts
            or not path.resolve().is_relative_to(root)
        ):
            raise ValueError("trial_namespace_scope")
        if path.exists():
            raise ValueError("trial_already_started_or_unexpected_qualification")


def verify_historical_packaging(root: Path, plan: dict[str, Any]) -> dict[str, Any]:
    references, files = plan.get("historical_manifests"), plan.get("files")
    if (
        not isinstance(references, dict)
        or set(references) != set(HISTORICAL_SCOPES)
        or not isinstance(files, dict)
    ):
        raise ValueError("trial_historical_scope")
    result = {}
    for checkpoint, scope in HISTORICAL_SCOPES.items():
        ref = references[checkpoint]
        if (
            not isinstance(ref, dict)
            or set(ref) != {"path", "sha256", "pins", "live_pins", "packaging"}
            or ref["path"] != scope["path"]
            or ref["sha256"] != scope["sha256"]
            or type(ref["pins"]) is not int
            or ref["pins"] != scope["pins"]
            or type(ref["live_pins"]) is not int
            or ref["live_pins"] != scope["pins"] - 4
            or not isinstance(ref["packaging"], dict)
            or set(ref["packaging"]) != set(PACKAGING_NAMES)
            or files.get(ref["path"]) != scope["sha256"]
        ):
            raise ValueError("trial_historical_scope")
        raw = read_regular(root / ref["path"], 1_048_576)
        if digest(raw) != scope["sha256"]:
            raise ValueError("trial_historical_manifest_changed")
        pins = decode(raw)
        if not isinstance(pins, dict) or len(pins) != scope["pins"]:
            raise ValueError("trial_historical_scope")
        for name in PACKAGING_NAMES:
            archived = ref["packaging"][name]
            expected_path = (Path(scope["packaging_root"]) / name).as_posix()
            if (
                not isinstance(archived, dict)
                or set(archived) != {"path", "sha256"}
                or archived["path"] != expected_path
                or archived["sha256"] != pins.get(name)
                or files.get(expected_path) != pins.get(name)
            ):
                raise ValueError("trial_historical_packaging_identity")
            verify_pinned_files(root, {expected_path: pins[name]})
        for name, expected in pins.items():
            if not isinstance(name, str) or not isinstance(expected, str):
                raise ValueError("trial_historical_artifact_changed")
            path = ref["packaging"][name]["path"] if name in PACKAGING_NAMES else name
            verify_pinned_files(root, {path: expected})
        result[checkpoint] = dict(
            manifest_hash=digest(raw),
            historical_pins=len(pins),
            live_artifacts=len(pins) - 4,
            frozen_packaging=4,
        )
    verify_pinned_files(root, {name: files[name] for name in PACKAGING_NAMES})
    return result


def archive_historical_packaging(root: Path, directory: Path, plan: dict[str, Any]) -> None:
    def archive(source: str, target: Path, expected: str) -> None:
        raw = read_regular(root / source, 1_048_576)
        if digest(raw) != expected:
            raise ValueError("trial_archive_identity_changed")
        _write_atomic(target, raw, immutable=True)

    for checkpoint, ref in plan["historical_manifests"].items():
        target = directory / "historical" / checkpoint
        _write_atomic(target / "reference.json", json_wire(ref).encode(), immutable=True)
        archive(ref["path"], target / "prior-pins.json", ref["sha256"])
        for name in PACKAGING_NAMES:
            archive(
                ref["packaging"][name]["path"],
                target / "packaging" / name,
                ref["packaging"][name]["sha256"],
            )
    for name in PACKAGING_NAMES:
        archive(name, directory / "active-packaging" / name, plan["files"][name])


def checked_context(args: argparse.Namespace) -> SimpleNamespace:
    root = args.root.resolve()
    if root != Path.cwd().resolve():
        raise ValueError("trial_working_directory_changed")
    declaration_raw = read_regular(args.declaration, 65_536)
    if digest(declaration_raw) != args.expected_declaration_sha:
        raise ValueError("execution_declaration_changed")
    declaration = Declaration.model_validate_json(declaration_raw).model_dump(mode="json")
    pins_raw = read_regular(args.pins, 1_048_576)
    plan_path = root / "docs/evidence/investigate/required-gaps-trial-plan.json"
    raw = read_regular(plan_path, 65_536)
    if (
        digest(raw) != PREPARED_PLAN_SHA
        or declaration["prepared_plan_hash"] != PREPARED_PLAN_SHA
        or declaration["driver_hash"] != digest(Path(__file__).read_bytes())
        or declaration["pins_hash"] != digest(pins_raw)
    ):
        raise ValueError("trial_declaration_changed")
    plan, pins = decode(raw), decode(pins_raw)
    if package_hash() != plan["code_hash"] or lock_hash() != plan["lock_hash"]:
        raise ValueError("trial_code_changed")
    verify_pinned_files(root, pins, plan["files"], plan["baseline_receipts"])
    if (
        digest(read_regular(args.wheel, 16 * 1024 * 1024)) != plan["wheel_hash"]
        or declaration["wheel_hash"] != plan["wheel_hash"]
    ):
        raise ValueError("trial_wheel_changed")
    historical = verify_historical_packaging(root, plan)
    settings = Settings(data_dir=root / "data")
    counter = AgentCounter(
        settings.data_dir,
        root / "configs/model-profile.json",
        root / "configs/agent-synthesis-required-gaps-profile.json",
        finish_policy="findings-on-synthesis-required-gaps-v1",
    )
    counter.validate_assets()
    if (
        counter.synthesis_binding is None
        or counter.synthesis_binding.model_dump(mode="json") != plan["synthesis_finish_binding"]
        or counter.synthesis_binding.identity_hash != plan["synthesis_finish_binding_hash"]
        or counter.model_tag != plan["model_tag"]
        or counter.expected_digest != plan["model_digest"]
        or counter.runtime_version != plan["runtime_version"]
        or counter.template_hash != plan["template_hash"]
        or settings.model_tag != counter.model_tag
        or settings.expected_model_digest != counter.expected_digest
        or settings.model_endpoint != "http://127.0.0.1:11434"
    ):
        raise ValueError("trial_model_or_binding_changed")
    native_plan = load_capability_plan(root / "configs/agent-capability-probes.json")
    policy = load_experiment(root / "configs/agent-query-copy-experiment.json", native_plan)
    check = load_agent_check(root / "configs/agent-runtime-check.json")
    wires = counter_probe_wires(
        counter.model_tag, finish_policy="findings-on-synthesis-required-gaps-v1"
    )
    if (
        not isinstance(policy, QueryCopyExperiment)
        or text_sha256(canonical_json(native_plan)) != plan["native_source_plan_hash"]
        or text_sha256(canonical_json(policy)) != plan["copy_policy_hash"]
        or synthesis_phase_hash(native_plan, counter.synthesis_binding, policy.system + FINAL)
        != plan["native_synthesis_phase_plan_hash"]
        or text_sha256(canonical_json(check)) != plan["agent_check_plan_hash"]
        or text_sha256(json.dumps(wires, sort_keys=True)) != plan["counter_probe_plan_hash"]
        or str(qualification_directory(settings, counter).relative_to(root))
        != plan["candidate_qualification_directory"]
        or str(synthesis_experiment_root(counter.synthesis_binding))
        != plan["candidate_experiment_root"]
    ):
        raise ValueError("trial_phase_definition_changed")
    expected = native_wires(load_baseline(policy), policy, counter.tools, counter.synthesis_tools)
    expected["counter"] = list(wires.values())
    initial = json_wire(
        dict(
            model=counter.model_tag,
            messages=[
                dict(role="system", content=SYSTEM),
                dict(
                    role="user",
                    content=user_content(
                        ResearchRequest(
                            question=check.question, corpus_id=check.corpus_id, mode="single"
                        )
                    ),
                ),
            ],
            tools=counter.tools,
            stream=False,
            think=False,
            options=dict(temperature=0, seed=0, num_ctx=24000, num_predict=512),
        )
    )
    if digest(initial.encode()) != plan["initial_agent_wire_sha256"]:
        raise ValueError("trial_initial_wire_changed")
    definition = load_definition(root / "configs/investigate-development.json")
    _protocol(definition)
    _sources(cast(Prepared, SimpleNamespace(definition=definition, settings=settings)))
    directory = root / plan["candidate_experiment_root"] / "trial-sequences" / PREPARED_PLAN_SHA
    unstarted_namespaces(root, plan)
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
        expected_wires=expected,
        historical=historical,
    )


async def execute(context: SimpleNamespace) -> None:
    root, plan, directory = context.root, context.plan, context.directory
    helper = root / "scripts/provider_error_observer.py"
    spec = importlib.util.spec_from_file_location("pinned_required_gaps_trial_observer", helper)
    if spec is None or spec.loader is None:
        raise ValueError("observer_unavailable")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    observer = module.SafeErrorObserver(plan["model_tag"])
    guard = RequestGuard(
        plan, context.counter.tools, context.counter.synthesis_tools, context.expected_wires
    )
    claim_sequence(directory)  # Exclusive claim; never resume/reset/replay this sequence.
    for name, raw in {
        "prepared-plan.json": context.plan_raw,
        "execution-declaration.json": context.declaration_raw,
        "execution-driver.py": Path(__file__).read_bytes(),
        "observer.py": helper.read_bytes(),
        "prior-pins.json": context.pins_raw,
    }.items():
        _write_atomic(directory / name, raw, immutable=True)
    archive_historical_packaging(root, directory, plan)
    for name in plan["baseline_receipts"]:
        _write_atomic(
            directory / "prior-active" / Path(name).name, (root / name).read_bytes(), immutable=True
        )
    state: dict[str, Any] = dict(
        schema_version="required-gaps-trial-v1",
        state="running",
        prepared_plan_hash=PREPARED_PLAN_SHA,
        code_hash=package_hash(),
        started_at=datetime.now(UTC).isoformat(),
        phases=[dict(name=name, status="not_started") for name in PHASES],
        requests=guard.requests,
        source_requests=0,
        comparison_roots=0,
        historical_preservation=context.historical,
    )
    current = "none"

    def persist() -> None:
        state.update(
            provider_request_attempts=len(guard.requests),
            chat_dispatch_attempts=sum(r["route"] == "/api/chat" for r in guard.requests),
            envelope_observations=[r.model_dump(mode="json") for r in observer.records],
            observer_failed=observer.inspection_failed,
            observer_truncated=observer.records_truncated,
            guard_denials=guard.denials,
        )
        _write_atomic(
            directory / "result.json", json.dumps(state, sort_keys=True, allow_nan=False).encode()
        )

    def unchanged() -> None:
        context.counter.validate_assets()
        if verify_historical_packaging(root, plan) != context.historical:
            raise ValueError("trial_historical_preservation_changed")
        if (
            digest(Path(__file__).read_bytes()) != context.declaration["driver_hash"]
            or digest(
                read_regular(
                    root / "docs/evidence/investigate/required-gaps-trial-plan.json", 65_536
                )
            )
            != PREPARED_PLAN_SHA
        ):
            raise ValueError("trial_harness_changed")
        if package_hash() != plan["code_hash"] or lock_hash() != plan["lock_hash"]:
            raise ValueError("trial_code_changed")
        verify_pinned_files(root, context.pins, plan["files"], plan["baseline_receipts"])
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
        guard.enter_phase(name)
        current = name
        row = next(r for r in state["phases"] if r["name"] == name)
        row.update(status="starting", started_at=datetime.now(UTC).isoformat())
        parent = (
            root
            / plan["candidate_experiment_root"]
            / {
                "counter": "agent-counter-smoke",
                "native_research": "agent-capability-query-copy",
                "native_synthesis": "agent-capability-synthesis",
                "agent": "agent-smoke",
            }[name]
        )
        before = set(parent.glob("*/result.json"))
        persist()
        result: dict[str, Any] = {}
        mismatch = False
        try:
            result = await callback()
            return result
        finally:
            paths = set(parent.glob("*/result.json")) - before
            if len(paths) == 1:
                record = paths.pop()
                raw = read_regular(record, 4 * 1024 * 1024)
                saved = json.loads(raw)
                if phase_status(name, result) == "passed":
                    chats = sum(
                        r["phase"] == name and r["route"] == "/api/chat" for r in guard.requests
                    )
                    mismatch = not result_agrees(name, result, saved, chats)
                row.update(
                    record=str(record.relative_to(root)),
                    result_hash=digest(raw),
                    usage=saved.get("usage"),
                    status="failed" if mismatch else phase_status(name, saved),
                    checks_passed=saved.get("checks_passed"),
                    native_gate_passed=saved.get("native_gate_passed"),
                    actual_agent_check_passed=saved.get("actual_agent_check_passed"),
                    probe_outcomes=[
                        dict(probe_id=p["probe_id"], status=p["status"])
                        for p in saved.get("probes", [])
                        if "probe_id" in p
                    ],
                )
            else:
                row["status"] = "interrupted"
                mismatch = phase_status(name, result) == "passed"
            row["finished_at"] = datetime.now(UTC).isoformat()
            persist()
            print(
                json.dumps(dict(phase=name, status=row["status"], usage=row.get("usage"))),
                flush=True,
            )
            if mismatch:
                raise ValueError("trial_phase_receipt_mismatch")
            unchanged()

    base, profile = (
        root / "configs/model-profile.json",
        root / "configs/agent-synthesis-required-gaps-profile.json",
    )
    native, policy = (
        root / "configs/agent-capability-probes.json",
        root / "configs/agent-query-copy-experiment.json",
    )
    persist()
    transport_patch = patch.object(httpx.AsyncHTTPTransport, "handle_async_request", observed)
    transport_patch.start()
    try:
        async with asyncio.timeout(1440):
            state["state"] = await run_phases(
                lambda: phase(
                    "counter",
                    lambda: smoke_agent_counter(
                        context.settings,
                        base,
                        profile,
                        qualify=True,
                        finish_policy="findings-on-synthesis-required-gaps-v1",
                    ),
                ),
                lambda: phase(
                    "native_research",
                    lambda: run_capability_probes(
                        context.settings,
                        base,
                        profile,
                        native,
                        experiment=policy,
                        qualify=True,
                        finish_policy="findings-on-synthesis-required-gaps-v1",
                    ),
                ),
                lambda: phase(
                    "native_synthesis",
                    lambda: run_capability_probes(
                        context.settings,
                        base,
                        profile,
                        native,
                        experiment=policy,
                        qualify=True,
                        finish_policy="findings-on-synthesis-required-gaps-v1",
                        synthesis_only=True,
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
                        finish_policy="findings-on-synthesis-required-gaps-v1",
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
        except Exception:
            state["state"] = "stopped_preservation_failed"
            state["error"] = "trial_preservation_check_failed"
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
