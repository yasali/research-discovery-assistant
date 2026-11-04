"""Exclusive T085 deadline-audited scoped assessment; passive imports and preflight."""

import argparse
import asyncio
import hashlib
import importlib.util
import json
import sys
import time
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime, timedelta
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
from research_assistant.finish_policies import SynthesisFinishBinding
from research_assistant.investigate import FINAL, SYSTEM
from research_assistant.investigate_comparison import Prepared, _protocol, _sources, load_definition

PREPARED_PLAN_SHA = "fbbcd7bf064bf68b6447fb64130911924ad62ee7f0475261e9b4bc748c2fcc29"
LEGACY_PLAN_SHA = "44eeb79b79b07a2fd8f06144ebe40bdec10ec63760283a7ce9951ce4bca49662"
PLAN_PATH = "docs/evidence/investigate/deadline-scoped-qualification-plan.json"


class TrialGateError(ValueError):
    def __init__(self, code: str):
        self.code = code
        super().__init__(code)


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
    schema_version: Literal["deadline-scoped-readiness-execution-v1"]
    state: Literal["frozen_not_started"]
    prepared_plan_hash: Sha256
    driver_hash: Sha256
    pins_hash: Sha256
    intent_hash: Sha256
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
        self.started_wall = self.phase_wall = self.last_wall = datetime.now(UTC)
        self.agent_hashes: set[str] = set()
        self.agent_final = False

    def current_wall(self) -> datetime:
        self.last_wall = max(
            datetime.now(UTC),
            self.last_wall,
            self.started_wall + timedelta(seconds=max(0.0, time.monotonic() - self.started)),
        )
        return self.last_wall

    def check_time(self) -> None:
        now = self.current_wall()
        if now >= self.started_wall + timedelta(seconds=1440) or (
            self.current is not None
            and now >= self.phase_wall + timedelta(seconds=SECONDS[self.current])
        ):
            raise TrialGateError("trial_wall_deadline_exhausted")

    def enter_phase(self, phase: str) -> None:
        self.check_time()
        if self.phase_index + 1 >= len(PHASES) or phase != PHASES[self.phase_index + 1]:
            raise ValueError("trial_phase_order")
        self.phase_index += 1
        self.current = phase
        self.phase_started = time.monotonic()
        self.phase_wall = self.current_wall()

    def admit(self, request: httpx.Request, phase: str) -> None:
        try:
            self._admit(request, phase)
        except (ValueError, TypeError, KeyError, IndexError, AttributeError):
            self.denials.append(
                dict(phase=phase if phase in PHASES else "unknown", code="trial_request_denied")
            )
            raise ValueError("trial_request_denied") from None

    def _admit(self, request: httpx.Request, phase: str) -> None:
        self.check_time()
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
    return "agent_passed_activation_not_published"


def claim_sequence(directory: Path) -> None:
    directory.parent.mkdir(parents=True, exist_ok=True)
    directory.mkdir()


def result_agrees(name: str, returned: dict[str, Any], saved: dict[str, Any], chats: int) -> bool:
    return json_wire(returned) == json_wire(saved) and (
        0 < chats <= 10 if name == "agent" else chats == CALL_LIMITS[name]
    )


# T076 guard above is retained verbatim as a wire contract. This executor never imports or
# executes any historical harness; scope authority belongs only to the current producers.

PACKAGING_NAMES = ("README.md", "pyproject.toml", "Dockerfile", ".dockerignore")
PHASE_KEYS: dict[str, Literal["counter", "research", "synthesis", "agent"]] = dict(
    zip(PHASES, ("counter", "research", "synthesis", "agent"), strict=True)
)
DIRECTORIES = dict(
    zip(
        PHASES,
        (
            "agent-counter-smoke",
            "agent-capability-query-copy",
            "agent-capability-synthesis",
            "agent-smoke",
        ),
        strict=True,
    )
)
BOUNDS = dict(
    zip(
        PHASES,
        ((5, 20000, 640, 0), (10, 200000, 1280, 20), (3, 60000, 384, 2), (10, 20000, 4000, 12)),
        strict=True,
    )
)


def verify_pinned_files(root: Path, *groups: dict[str, Any]) -> None:
    for group in groups:
        for name, expected in group.items():
            relative = Path(name)
            path = root / relative
            if (
                relative.is_absolute()
                or ".." in relative.parts
                or path.resolve() != path.absolute()
                or not path.resolve().is_relative_to(root)
                or digest(read_regular(path, 32 * 1024 * 1024)) != expected
            ):
                raise ValueError("trial_pinned_file_changed")


def verify_runtime_assets(intent: dict[str, Any]) -> None:
    """Hash only explicitly pinned existing files; no provider, download or provisioning."""
    import stat

    files = intent["local_runtime_assets"]
    if not isinstance(files, list) or not 2 <= len(files) <= 8:
        raise ValueError("trial_runtime_assets_scope")
    for row in files:
        path = Path(row["path"])
        if (
            not path.is_absolute()
            or path.resolve() != path
            or type(row["bytes"]) is not int
            or not 0 < row["bytes"] <= 3_000_000_000
        ):
            raise ValueError("trial_runtime_asset_path")
        before = path.stat()
        if not stat.S_ISREG(before.st_mode) or before.st_size != row["bytes"]:
            raise ValueError("trial_runtime_asset_size")
        hasher = hashlib.sha256()
        with path.open("rb") as handle:
            remaining = row["bytes"]
            while remaining:
                raw = handle.read(min(1048576, remaining))
                if not raw:
                    raise ValueError("trial_runtime_asset_truncated")
                remaining -= len(raw)
                hasher.update(raw)
            if handle.read(1):
                raise ValueError("trial_runtime_asset_growth")
        if path.stat() != before or hasher.hexdigest() != row["sha256"]:
            raise ValueError("trial_runtime_asset_changed")


def fresh_roots(root: Path, plan: dict[str, Any]) -> Path:
    experiment = root / plan["planned_experiment_root"]
    qualification = Path(plan["planned_qualification_root"])
    directory = root / "experiments/scoped-readiness-sequences" / PREPARED_PLAN_SHA
    for path in (experiment, qualification, directory):
        if path.resolve() != path.absolute() or not path.is_relative_to(root):
            raise ValueError("trial_namespace_scope")
        if path.exists():
            raise ValueError("trial_attempt_already_occupied")
    if directory.is_relative_to(experiment) or directory.is_relative_to(qualification):
        raise ValueError("trial_sequence_occupies_epoch")
    return directory


def verify_history(root: Path, intent: dict[str, Any]) -> dict[str, Any]:
    history = intent["historical"]
    if set(history) != {"T066", "T071", "T076", "T083", "T084"}:
        raise ValueError("trial_historical_scope")
    answer = {}
    for name, ref in history.items():
        verify_pinned_files(root, {ref["path"]: ref["sha256"]})
        pins = decode(read_regular(root / ref["path"], 1048576))
        if len(pins) != ref["count"] or set(pins) != set(ref["resolved"]):
            raise ValueError("trial_historical_scope")
        resolved = {ref["resolved"][n]: h for n, h in pins.items()}
        if len(resolved) != len(pins):
            # A historical manifest may name identical bytes twice. Verify each entry instead.
            for n, h in pins.items():
                verify_pinned_files(root, {ref["resolved"][n]: h})
        else:
            verify_pinned_files(root, resolved)
        if "checkpoint_packaging" in ref:
            if {Path(p).name for p in ref["checkpoint_packaging"]} != set(PACKAGING_NAMES):
                raise ValueError("trial_historical_checkpoint_packaging")
            verify_pinned_files(root, ref["checkpoint_packaging"])
        answer[name] = dict(manifest_hash=ref["sha256"], pins=len(pins), packaging=4)
    verify_pinned_files(root, intent["current_packaging"])
    return answer


def check_usage(name: str, result: dict[str, Any], chats: int) -> None:
    usage = result.get("usage")
    keys = ("model_calls", "input_tokens", "output_tokens", "tool_attempts")
    if not isinstance(usage, dict) or any(
        type(usage.get(k)) is not int for k in (*keys, "unresolved")
    ):
        raise ValueError("trial_usage_unavailable")
    if (
        usage["unresolved"] != 0
        or usage["model_calls"] != chats
        or any(not 0 <= usage[k] <= bound for k, bound in zip(keys, BOUNDS[name], strict=True))
    ):
        raise ValueError("trial_usage_unknown_or_overrun")
    if phase_status(name, result) == "passed" and not (
        0 < chats <= 10 if name == "agent" else chats == CALL_LIMITS[name]
    ):
        raise ValueError("trial_dispatch_denominator")


def retained_usage(phases: list[dict[str, Any]]) -> dict[str, int]:
    totals = dict.fromkeys(
        ("model_calls", "input_tokens", "output_tokens", "tool_attempts", "unresolved"), 0
    )
    for row in phases:
        if isinstance(row.get("usage"), dict):
            for key in totals:
                value = row["usage"].get(key)
                if type(value) is not int or value < 0:
                    raise ValueError("trial_usage_unavailable")
                totals[key] += value
    return totals


def check_total(phases: list[dict[str, Any]]) -> dict[str, int]:
    totals = retained_usage(phases)
    if any(totals[k] > b for k, b in zip(totals, (28, 300000, 6304, 34, 0), strict=True)):
        raise ValueError("trial_envelope_exceeded")
    return totals


def checked_context(args: argparse.Namespace) -> SimpleNamespace:
    from research_assistant.readiness_epochs import readiness_experiment_root
    from research_assistant.single_readiness import (
        SingleReadinessScope,
        public_single_recipe,
        require_current_scope,
    )

    root = args.root.resolve()
    if root != Path.cwd().resolve():
        raise ValueError("trial_working_directory_changed")
    declaration_raw = read_regular(args.declaration, 65536)
    if digest(declaration_raw) != args.expected_declaration_sha:
        raise ValueError("execution_declaration_changed")
    declaration = Declaration.model_validate_json(declaration_raw).model_dump(mode="json")
    pins_raw = read_regular(args.pins, 1048576)
    intent_raw = read_regular(args.intent, 4194304)
    raw = read_regular(root / PLAN_PATH, 65536)
    if (
        digest(raw) != PREPARED_PLAN_SHA
        or declaration["prepared_plan_hash"] != PREPARED_PLAN_SHA
        or declaration["driver_hash"] != digest(Path(__file__).read_bytes())
        or declaration["pins_hash"] != digest(pins_raw)
        or declaration["intent_hash"] != digest(intent_raw)
        or declaration["harness_commit"] != args.expected_harness_commit
    ):
        raise ValueError("trial_declaration_changed")
    plan, pins, intent = decode(raw), decode(pins_raw), decode(intent_raw)
    if (
        intent["prepared_plan_hash"] != PREPARED_PLAN_SHA
        or intent["scope_hash"] != plan["scope_hash"]
        or package_hash() != plan["producing_code_hash"]
        or lock_hash() != plan["lock_hash"]
    ):
        raise ValueError("trial_code_or_intent_changed")
    verify_pinned_files(root, pins, plan["current_files"], plan["historical_evidence"])
    verify_pinned_files(root, {plan["prior_pins"]["path"]: plan["prior_pins"]["sha256"]})
    previous = decode(read_regular(root / plan["prior_pins"]["path"], 1048576))
    if len(previous) != plan["prior_pins"]["count"] or any(
        pins.get(k) != v for k, v in previous.items()
    ):
        raise ValueError("trial_prior_manifest_changed")
    wheel = plan["software_prerequisites"]["wheel"]
    if (
        args.wheel.resolve() != (root / wheel["path"]).resolve()
        or declaration["wheel_hash"] != wheel["sha256"]
    ):
        raise ValueError("trial_wheel_changed")
    verify_pinned_files(root, {wheel["path"]: wheel["sha256"]})
    historical = verify_history(root, intent)
    verify_runtime_assets(intent)
    settings = Settings.model_validate_json(json_wire(plan["settings"]))
    scope = SingleReadinessScope.model_validate_json(json_wire(plan["scope"]))
    require_current_scope(scope, settings)
    recipe = public_single_recipe()
    if (
        recipe.model_dump(mode="json") != plan["recipe"]
        or scope.identity_hash != plan["scope_hash"]
    ):
        raise ValueError("trial_recipe_or_scope_changed")
    directory = fresh_roots(root, plan)
    counter = AgentCounter(
        settings.data_dir,
        root / "configs/model-profile.json",
        root / "configs/agent-synthesis-required-gaps-profile.json",
        finish_policy=recipe.binding.policy,
        readiness_scope=scope,
    )
    counter.validate_assets()
    if (
        counter.synthesis_binding != recipe.binding
        or counter.readiness_scope != scope
        or counter.model_tag != recipe.model_tag
        or counter.expected_digest != recipe.model_digest
        or counter.runtime_version != recipe.runtime_version
        or counter.template_hash != recipe.template_hash
        or qualification_directory(settings, counter) != Path(plan["planned_qualification_root"])
        or readiness_experiment_root(recipe.binding, scope).as_posix()
        != plan["planned_experiment_root"]
    ):
        raise ValueError("trial_model_binding_or_roots_changed")
    legacy_raw = read_regular(
        root / "docs/evidence/investigate/required-gaps-trial-plan.json", 65536
    )
    if digest(legacy_raw) != LEGACY_PLAN_SHA:
        raise ValueError("trial_T076_wire_contract_changed")
    wire_plan = decode(legacy_raw)
    native = load_capability_plan(root / "configs/agent-capability-probes.json")
    policy = load_experiment(root / "configs/agent-query-copy-experiment.json", native)
    agent = load_agent_check(root / "configs/agent-runtime-check.json")
    wires = counter_probe_wires(counter.model_tag, finish_policy=recipe.binding.policy)
    if (
        not isinstance(policy, QueryCopyExperiment)
        or text_sha256(canonical_json(native)) != recipe.capability_plan_hash
        or text_sha256(canonical_json(policy)) != recipe.copy_policy_hash
        or text_sha256(canonical_json(agent)) != recipe.agent_plan_hash
        or synthesis_phase_hash(native, recipe.binding, policy.system + FINAL)
        != wire_plan["native_synthesis_phase_plan_hash"]
        or text_sha256(json.dumps(wires, sort_keys=True)) != wire_plan["counter_probe_plan_hash"]
    ):
        raise TrialGateError("trial_original_phase_definition_changed")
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
                            question=agent.question, corpus_id=agent.corpus_id, mode="single"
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
    if digest(initial.encode()) != wire_plan["initial_agent_wire_sha256"]:
        raise ValueError("trial_initial_wire_changed")
    definition = load_definition(root / "configs/investigate-development.json")
    _protocol(definition)
    _sources(cast(Prepared, SimpleNamespace(definition=definition, settings=settings)))
    return SimpleNamespace(
        root=root,
        plan=plan,
        plan_raw=raw,
        pins=pins,
        pins_raw=pins_raw,
        intent=intent,
        intent_raw=intent_raw,
        declaration=declaration,
        declaration_raw=declaration_raw,
        settings=settings,
        scope=scope,
        counter=counter,
        directory=directory,
        expected_wires=expected,
        wire_plan=wire_plan,
        historical=historical,
        definition=definition,
    )


def phase_record(context: SimpleNamespace, name: str) -> dict[str, Any]:
    parent = context.root / context.plan["planned_experiment_root"] / DIRECTORIES[name]
    paths = list(parent.glob("*/result.json"))
    if len(paths) != 1:
        raise TrialGateError("trial_original_producer_missing")
    result = decode(read_regular(paths[0], 4 * 1024 * 1024))
    if (
        Path(result["record"]).resolve() != paths[0].resolve()
        or result.get("single_readiness_scope") != context.scope.model_dump(mode="json")
        or result.get("single_readiness_scope_hash") != context.scope.identity_hash
        or result.get("code_hash") != context.scope.code_hash
        or result.get("lock_hash") != context.scope.lock_hash
    ):
        raise TrialGateError("trial_original_producer_identity")
    return cast(dict[str, Any], result)


def root_specs(
    context: SimpleNamespace, name: str, result: dict[str, Any], *, active: bool
) -> list[tuple[Path, str, str, dict[str, Any]]]:
    parent = Path(result["record"]).parent
    if name == "counter":
        rows = [(parent, "counter-task:" + parent.name, "local-agent-counter", result)]
    elif name == "agent":
        rows = [
            (context.settings.data_dir, "agent-check:" + parent.name, "local-agent-check", result)
        ]
    else:
        probes = result["probes"]
        expected = list(SYNTHESIS_PROBE_IDS if name == "native_synthesis" else PROBE_IDS)
        if [p["probe_id"] for p in probes] != expected:
            raise TrialGateError("trial_original_probe_denominator")
        rows = []
        for row in probes:
            if "task_id" not in row:
                if row["status"] != "not_started":
                    raise TrialGateError("trial_original_root_missing")
                continue
            if active and row["status"] != "running":
                continue
            directory = parent / row["probe_id"]
            if Path(row["data_dir"]).absolute() != directory.absolute():
                raise TrialGateError("trial_original_root_path")
            rows.append(
                (
                    directory,
                    f"capability-task:{parent.name}:{row['probe_id']}",
                    "local-capability",
                    row,
                )
            )
    for directory, task_id, owner, row in rows:
        if (
            directory.resolve() != directory.absolute()
            or row["task_id"] != task_id
            or (name == "agent" and result["owner_id"] != owner)
        ):
            raise TrialGateError("trial_original_root_identity")
    return rows


def read_root(
    directory: Path, task_id: str, owner: str
) -> tuple[Any, tuple[Any, ...], dict[str, Any]]:
    from research_assistant.budgets import BudgetLedger, _usage
    from research_assistant.storage import Store

    path = directory / "state.sqlite3"
    if path.resolve() != path.absolute():
        raise TrialGateError("trial_original_journal_path")
    store = Store(path)
    with store.transaction() as connection:
        task = store._task(connection, task_id, owner)
        reservations = BudgetLedger(store)._reservations(connection, task_id)
    return task, reservations, _usage(reservations).model_dump(mode="json")


def verify_active_root(context: SimpleNamespace, name: str, now: datetime) -> dict[str, Any]:
    from research_assistant.storage import ACTIVE

    result = phase_record(context, name)
    specs = root_specs(context, name, result, active=True)
    if len(specs) != 1:
        raise TrialGateError("trial_original_active_root")
    directory, task_id, owner, _ = specs[0]
    task, _, _ = read_root(directory, task_id, owner)
    if (
        task.status not in ACTIVE
        or task.status == "queued"
        or not task.created_at <= now < task.deadline_at
        or task.deadline_at != task.created_at + timedelta(seconds=task.limits.deadline_seconds)
        or task.limits.deadline_seconds > 120
    ):
        raise TrialGateError("trial_original_active_deadline")
    return dict(
        task_id=task_id,
        owner_id=owner,
        created_at=task.created_at.isoformat(),
        deadline_at=task.deadline_at.isoformat(),
    )


def audit_phase_journals(
    context: SimpleNamespace, name: str, result: dict[str, Any]
) -> list[dict[str, Any]]:
    passed = phase_status(name, result) == "passed"
    roots = []
    for directory, task_id, owner, row in root_specs(context, name, result, active=False):
        task, reservations, usage = read_root(directory, task_id, owner)
        if json_wire(usage) != json_wire(row["usage"]):
            raise TrialGateError("trial_original_usage_mismatch")
        original = (
            task.deadline_at == task.created_at + timedelta(seconds=task.limits.deadline_seconds)
            and task.limits.deadline_seconds <= 120
        )
        timely = original and all(
            r.created_at is not None
            and r.reconciled_at is not None
            and task.created_at <= r.created_at <= r.reconciled_at < task.deadline_at
            and (
                r.kind != "model"
                or (
                    r.model_observed_at is not None
                    and r.created_at <= r.model_observed_at <= r.reconciled_at
                )
            )
            for r in reservations
        )
        if passed and (
            not timely
            or not reservations
            or usage["unresolved"] != 0
            or task.status not in {"partial", "completed"}
            or any(r.state != "settled" for r in reservations)
        ):
            raise TrialGateError("trial_original_settlement_deadline")
        if passed and name != "agent" and task.configuration_hash != result["counter_profile_hash"]:
            raise TrialGateError("trial_original_root_configuration")
        roots.append(
            dict(
                task_id=task_id,
                owner_id=owner,
                created_at=task.created_at.isoformat(),
                deadline_at=task.deadline_at.isoformat(),
                status=task.status,
                usage=usage,
                original_deadline_met=timely,
                task_hash=text_sha256(canonical_json(task)),
                reservations_hash=digest(
                    json_wire([r.model_dump(mode="json") for r in reservations]).encode()
                ),
                latest_reconciliation=max(
                    (
                        r.reconciled_at.isoformat()
                        for r in reservations
                        if r.reconciled_at is not None
                    ),
                    default=None,
                ),
            )
        )
    if passed and len(roots) != (1 if name in {"counter", "agent"} else CALL_LIMITS[name]):
        raise TrialGateError("trial_original_root_denominator")
    return roots


def verify_phase(
    context: SimpleNamespace, name: str, result: dict[str, Any], raw: bytes, chats: int
) -> None:
    from research_assistant.agent_capabilities import load_capability_qualification
    from research_assistant.agent_check import verify_agent_check_scope
    from research_assistant.agent_readiness import load_agent_qualification
    from research_assistant.readiness_epochs import verify_readiness_result

    if json_wire(result) != json_wire(decode(raw)):
        raise ValueError("trial_phase_receipt_mismatch")
    verify_readiness_result(
        context.settings,
        context.counter.synthesis_binding,
        context.scope,
        PHASE_KEYS[name],
        result,
        raw,
    )
    check_usage(name, result, chats)
    if phase_status(name, result) != "passed":
        return
    counting = load_agent_qualification(context.settings, context.counter)
    if counting.result_hash != digest(raw) and name == "counter":
        raise ValueError("trial_counter_result_link")
    native, policy = (
        context.root / "configs/agent-capability-probes.json",
        context.root / "configs/agent-query-copy-experiment.json",
    )
    if name in ("native_research", "native_synthesis"):
        receipt = load_capability_qualification(
            context.settings,
            context.counter,
            native,
            experiment=policy,
            synthesis_only=name == "native_synthesis",
        )
        if receipt.result_hash != digest(raw):
            raise ValueError("trial_native_result_link")
    if name == "agent":
        from research_assistant.agent_check import agent_check_criteria
        from research_assistant.agent_evidence import InvestigationResult
        from research_assistant.single_artifacts import export_bundle
        from research_assistant.tracing import PortableRunBundle, verify_bundle

        verify_agent_check_scope(
            context.settings, context.counter, result, capability_plan=native, policy=policy
        )
        directory = Path(result["record"]).parent
        observation_raw = read_regular(directory / "observation.json", 8 * 1024 * 1024)
        bundle_raw = read_regular(directory / "bundle.json", 16 * 1024 * 1024)
        observation = InvestigationResult.model_validate_json(observation_raw)
        bundle = PortableRunBundle.model_validate_json(bundle_raw)
        report = verify_bundle(bundle)
        current = export_bundle(context.settings.data_dir, result["task_id"], "local-agent-check")
        criteria = agent_check_criteria(observation, report)
        if (
            result["owner_id"] != "local-agent-check"
            or bundle.task.owner_id != "local-agent-check"
            or current.model_copy(update={"captured_at": bundle.captured_at}) != bundle
            or len(criteria) != 9
            or not all(criteria.values())
            or result["criteria"] != criteria
            or result["observation_hash"] != digest(observation_raw)
            or result["bundle_hash"] != digest(bundle_raw)
            or observation.usage.model_dump(mode="json") != result["usage"]
            or bundle.task.request.question
            != load_agent_check(context.root / "configs/agent-runtime-check.json").question
        ):
            raise ValueError("trial_agent_live_proof_failed")


async def execute(context: SimpleNamespace) -> dict[str, Any]:
    root, plan, directory = context.root, context.plan, context.directory
    if context.declaration["harness_commit"] == "0" * 40:
        raise ValueError("trial_harness_not_committed")
    helper = root / "scripts/provider_error_observer.py"
    spec = importlib.util.spec_from_file_location("pinned_deadline_scoped_trial_observer", helper)
    if spec is None or spec.loader is None:
        raise ValueError("observer_unavailable")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    observer = module.SafeErrorObserver(context.counter.model_tag)
    guard = RequestGuard(
        context.wire_plan,
        context.counter.tools,
        context.counter.synthesis_tools,
        context.expected_wires,
    )
    fresh_roots(root, plan)
    claim_sequence(directory)
    for name, raw in {
        "prepared-plan.json": context.plan_raw,
        "execution-declaration.json": context.declaration_raw,
        "execution-driver.py": Path(__file__).read_bytes(),
        "observer.py": helper.read_bytes(),
        "prior-pins.json": context.pins_raw,
        "execution-intent.json": context.intent_raw,
    }.items():
        _write_atomic(directory / name, raw, immutable=True)
    # Self-contained manifests, exact historical packaging, separately current packaging.
    for checkpoint, ref in context.intent["historical"].items():
        _write_atomic(
            directory / "historical" / checkpoint / "prior-pins.json",
            read_regular(root / ref["path"], 1048576),
            immutable=True,
        )
        for name in PACKAGING_NAMES:
            if name in ref["resolved"]:
                _write_atomic(
                    directory / "historical" / checkpoint / "manifest-packaging" / name,
                    read_regular(root / ref["resolved"][name], 1048576),
                    immutable=True,
                )
        for source in ref.get("checkpoint_packaging", {}):
            _write_atomic(
                directory / "historical" / checkpoint / "checkpoint-packaging" / Path(source).name,
                read_regular(root / source, 1048576),
                immutable=True,
            )
    for name in PACKAGING_NAMES:
        _write_atomic(
            directory / "current-packaging" / name,
            read_regular(root / name, 1048576),
            immutable=True,
        )
    state: dict[str, Any] = dict(
        schema_version="deadline-scoped-readiness-trial-v1",
        state="running",
        prepared_plan_hash=PREPARED_PLAN_SHA,
        scope_hash=context.scope.identity_hash,
        code_hash=package_hash(),
        lock_hash=lock_hash(),
        harness_commit=context.declaration["harness_commit"],
        started_at=datetime.now(UTC).isoformat(),
        phases=[
            dict(name=n, status="not_started", planned_model_calls=CALL_LIMITS[n]) for n in PHASES
        ],
        requests=guard.requests,
        source_requests=0,
        comparison_roots=0,
        activation_writes=0,
        public_owner_smoke_roots=0,
        historical_preservation=context.historical,
    )
    current = "none"

    def persist() -> None:
        # Retain failed/unknown consumption even when it cannot pass an admission gate.
        state["usage"] = retained_usage(state["phases"])
        state["usage_rows_missing"] = [
            r["name"]
            for r in state["phases"]
            if r["status"] != "not_started" and not isinstance(r.get("usage"), dict)
        ]
        state.update(
            provider_request_attempts=len(guard.requests),
            chat_dispatch_attempts=sum(r["route"] == "/api/chat" for r in guard.requests),
            envelope_observations=[r.model_dump(mode="json") for r in observer.records],
            observer_failed=observer.inspection_failed,
            observer_truncated=observer.records_truncated,
            guard_denials=guard.denials,
        )
        _write_atomic(directory / "result.json", json_wire(state).encode())

    def unchanged() -> None:
        from research_assistant.single_readiness import require_current_scope

        require_current_scope(context.scope, context.settings)
        context.counter.validate_assets()
        verify_runtime_assets(context.intent)
        if (context.settings.data_dir / "qualifications/public-single-active.json").exists():
            raise ValueError("trial_unexpected_activation")
        if (
            digest(Path(__file__).read_bytes()) != context.declaration["driver_hash"]
            or digest(read_regular(root / PLAN_PATH, 65536)) != PREPARED_PLAN_SHA
            or verify_history(root, context.intent) != context.historical
            or observer.inspection_failed
            or observer.records_truncated
        ):
            raise ValueError("trial_preservation_or_observer_failed")
        verify_pinned_files(root, context.pins, plan["current_files"], plan["historical_evidence"])
        _sources(
            cast(
                Prepared, SimpleNamespace(definition=context.definition, settings=context.settings)
            )
        )

    original = httpx.AsyncHTTPTransport.handle_async_request

    async def observed(
        transport: httpx.AsyncHTTPTransport, request: httpx.Request
    ) -> httpx.Response:
        guard.check_time()
        try:
            active = verify_active_root(context, current, guard.current_wall())
        except Exception:
            guard.denials.append(dict(phase=current, code="original_root_denied"))
            raise TrialGateError("trial_original_root_denied") from None
        guard.admit(request, current)
        row = guard.requests[-1]
        row["root"] = active
        persist()
        response = await original(transport, request)
        row["status"] = response.status_code
        row["response_headers_at"] = datetime.now(UTC).isoformat()
        if request.url.path == "/api/chat" and current in ("counter", "agent"):
            observer.wrap(response, phase=current)
        persist()
        return response

    async def phase(name: str, callback: Callable[[], Awaitable[Any]]) -> dict[str, Any]:
        nonlocal current
        unchanged()
        guard.check_time()
        guard.enter_phase(name)
        current = name
        row = next(r for r in state["phases"] if r["name"] == name)
        row.update(status="starting", started_at=datetime.now(UTC).isoformat())
        parent = root / plan["planned_experiment_root"] / DIRECTORIES[name]
        if parent.exists():
            raise ValueError("trial_phase_already_occupied")
        persist()
        returned: dict[str, Any] = {}
        phase_error: BaseException | None = None
        try:
            async with asyncio.timeout(SECONDS[name]):
                returned = await callback()
            return returned
        except BaseException as error:
            phase_error = error
            raise
        finally:
            paths = list(parent.glob("*/result.json"))
            try:
                if len(paths) != 1:
                    raise ValueError("trial_missing_or_multiple_results")
                record = paths[0]
                raw = read_regular(record, 4 * 1024 * 1024)
                saved = decode(raw)
                row.update(
                    record=str(record.relative_to(root)),
                    result_hash=digest(raw),
                    usage=saved.get("usage"),
                    status=phase_status(name, saved),
                    producer_status=saved.get("status"),
                    criteria=saved.get("criteria"),
                    probe_outcomes=[
                        dict(probe_id=p["probe_id"], status=p["status"])
                        for p in saved.get("probes", [])
                        if "probe_id" in p
                    ],
                )
                chats = sum(
                    r["phase"] == name and r["route"] == "/api/chat" for r in guard.requests
                )
                verify_phase(context, name, returned, raw, chats)
                row["journal_roots"] = audit_phase_journals(context, name, saved)
                guard.check_time()
                if guard.denials:
                    raise ValueError("trial_denied_request")
                if (
                    time.monotonic() - guard.phase_started >= SECONDS[name]
                    or time.monotonic() - guard.started >= 1440
                ):
                    raise ValueError("trial_deadline_exhausted")
                state["usage"] = check_total(state["phases"])
                unchanged()
                guard.check_time()
            except BaseException:
                row["status"] = "interrupted" if not returned else "failed"
                if phase_error is None:
                    raise
            finally:
                row["finished_at"] = datetime.now(UTC).isoformat()
                persist()
                print(
                    json_wire(dict(phase=name, status=row["status"], usage=row.get("usage"))),
                    flush=True,
                )

    base, profile = (
        root / "configs/model-profile.json",
        root / "configs/agent-synthesis-required-gaps-profile.json",
    )
    native, policy = (
        root / "configs/agent-capability-probes.json",
        root / "configs/agent-query-copy-experiment.json",
    )
    scope = context.scope
    persist()
    try:
        with patch.object(httpx.AsyncHTTPTransport, "handle_async_request", observed):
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
                            readiness_scope=scope,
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
                            readiness_scope=scope,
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
                            readiness_scope=scope,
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
                            readiness_scope=scope,
                        ),
                    ),
                )
    except BaseException as error:
        state["state"] = "stopped_host_error"
        state["error"] = getattr(error, "code", "scoped_trial_failed")
        if isinstance(error, (KeyboardInterrupt, asyncio.CancelledError)):
            raise
    finally:
        try:
            unchanged()
            state["prior_pins_unchanged"] = len(context.pins)
        except Exception:
            state["state"] = "stopped_preservation_failed"
            state["error"] = "trial_preservation_check_failed"
        else:
            try:
                guard.check_time()
            except TrialGateError as error:
                state["state"] = "stopped_deadline_gate_failed"
                state["error"] = error.code
        state["finished_at"] = datetime.now(UTC).isoformat()
        state["wall_seconds"] = (datetime.now(UTC) - guard.started_wall).total_seconds()
        state["monotonic_seconds"] = time.monotonic() - guard.started
        persist()
        print(
            json_wire(
                dict(
                    state=state["state"],
                    record=str(directory / "result.json"),
                    chats=state["chat_dispatch_attempts"],
                    requests=state["provider_request_attempts"],
                )
            ),
            flush=True,
        )
    return state


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--declaration", type=Path, required=True)
    parser.add_argument("--expected-declaration-sha", required=True)
    parser.add_argument("--expected-harness-commit", required=True)
    parser.add_argument("--pins", type=Path, required=True)
    parser.add_argument("--intent", type=Path, required=True)
    parser.add_argument("--wheel", type=Path, required=True)
    parser.add_argument("--execute", action="store_true")
    args = parser.parse_args()
    context = checked_context(args)
    if args.execute:
        asyncio.run(execute(context))
    else:
        print(
            json_wire(
                dict(
                    preflight="passed",
                    provider_requests=0,
                    sequence_claimed=False,
                    scope_hash=context.scope.identity_hash,
                )
            )
        )


if __name__ == "__main__":
    main()
