"""One declared current-source qualification of the unchanged supported Single recipe."""

import argparse
import asyncio
import hashlib
import runpy
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Literal
from unittest.mock import patch

import httpx
from pydantic import Field
from sqlalchemy import event

from research_assistant.acquisition import _write_atomic, read_regular
from research_assistant.agent_capabilities import load_capability_plan, run_capability_probes
from research_assistant.agent_capability_experiment import load_baseline, load_experiment
from research_assistant.agent_check import run_agent_check
from research_assistant.agent_readiness import smoke_agent_counter
from research_assistant.agent_tokens import AgentCounter, counter_probe_wires
from research_assistant.code_identity import lock_hash, package_hash
from research_assistant.comparison_admission import verify_sources
from research_assistant.comparison_manifest import checked_record
from research_assistant.config import Settings
from research_assistant.contracts import Record, Sha256, canonical_json, text_sha256
from research_assistant.readiness_epochs import _roots
from research_assistant.single_readiness import (
    SingleReadinessScope,
    public_single_recipe,
    require_current_scope,
    single_settings_hash,
)

ROOT = Path(__file__).resolve().parents[1]
H = SimpleNamespace(**runpy.run_path(str(ROOT / "scripts/deadline_scoped_readiness_trial.py")))
PHASES = H.PHASES
FILES = (
    "scripts/deadline_scoped_readiness_trial.py",
    "configs/model-profile.json",
    "configs/agent-synthesis-required-gaps-profile.json",
    "configs/agent-runtime-check.json",
    "configs/agent-capability-probes.json",
    "configs/agent-query-copy-experiment.json",
    "docs/evidence/investigate/required-gaps-trial-plan.json",
)


def sha(path: Path) -> str:
    return hashlib.sha256(read_regular(path, 16777216)).hexdigest()


def inputs_hash() -> str:
    return text_sha256(H.json_wire({name: sha(ROOT / name) for name in FILES}))


class CurrentPlan(Record):
    schema_version: Literal["current-supported-single-completion-v1"]
    purpose: Literal["unchanged_supported_recipe_current_qualification_only"]
    requested_by: Literal["finish it"]
    settings: Settings
    scope: SingleReadinessScope
    operator_hash: Sha256
    inputs_hash: Sha256
    database_preimage: str = Field(
        pattern=r"^experiments/[a-zA-Z0-9._/-]+/central-before\.sqlite3$"
    )
    database_hash: Sha256
    phases: tuple[
        Literal["counter"],
        Literal["native_research"],
        Literal["native_synthesis"],
        Literal["agent"],
    ]
    activation_authorized: Literal[False]


def make_plan(
    settings: Settings, *, attempt_id: str, database_preimage: str, database_hash: str
) -> CurrentPlan:
    scope = SingleReadinessScope(
        schema_version="single-readiness-scope-v1",
        purpose="public-single-required-gaps-v1",
        attempt_id=attempt_id,
        code_hash=package_hash(),
        lock_hash=lock_hash(),
        settings_hash=single_settings_hash(settings),
        recipe_hash=public_single_recipe().identity_hash,
    )
    return CurrentPlan(
        schema_version="current-supported-single-completion-v1",
        purpose="unchanged_supported_recipe_current_qualification_only",
        requested_by="finish it",
        settings=settings,
        scope=scope,
        operator_hash=sha(Path(__file__)),
        inputs_hash=inputs_hash(),
        database_preimage=database_preimage,
        database_hash=database_hash,
        phases=PHASES,
        activation_authorized=False,
    )


def directory(plan: CurrentPlan) -> Path:
    return (
        plan.settings.data_dir
        / "qualifications/current-single-completion"
        / plan.scope.identity_hash
    )


def check(plan: CurrentPlan) -> dict[str, Any]:
    plan = checked_record(CurrentPlan, canonical_json(plan).encode())
    require_current_scope(plan.scope, plan.settings)
    if plan.operator_hash != sha(Path(__file__)) or plan.inputs_hash != inputs_hash():
        raise ValueError("current_single_frozen_input_changed")
    p = ROOT / plan.database_preimage
    if p.resolve() != p.absolute() or not p.is_relative_to(ROOT / "experiments"):
        raise ValueError("current_single_preimage_path")
    return {
        "scope_hash": plan.scope.identity_hash,
        "dispatch_authorized": False,
        "activation_authorized": False,
        "code_hash": package_hash(),
        "lock_hash": lock_hash(),
    }


def check_before_execute(plan: CurrentPlan) -> None:
    check(plan)
    if Path.cwd().resolve() != ROOT:
        raise ValueError("current_single_working_directory")
    try:
        if (
            sha(ROOT / plan.database_preimage) != plan.database_hash
            or sha(plan.settings.data_dir / "state.sqlite3") != plan.database_hash
        ):
            raise ValueError("current_single_preimage_changed")
    except (OSError, RuntimeError):
        raise ValueError("current_single_preimage_missing") from None
    if plan.settings.data_dir.resolve() != ROOT / "data":
        raise ValueError("current_single_data_scope")
    if directory(plan).exists():
        raise ValueError("current_single_attempt_consumed")
    recipe = public_single_recipe()
    if any(p.exists() for p in _roots(plan.settings, recipe.binding, plan.scope)):
        raise ValueError("current_single_scope_consumed")


def context(plan: CurrentPlan) -> SimpleNamespace:
    check(plan)
    recipe = public_single_recipe()
    counter = AgentCounter(
        plan.settings.data_dir,
        ROOT / "configs/model-profile.json",
        ROOT / "configs/agent-synthesis-required-gaps-profile.json",
        finish_policy=recipe.binding.policy,
        readiness_scope=plan.scope,
    )
    counter.validate_assets()
    qualification, experiment = _roots(plan.settings, recipe.binding, plan.scope)
    experiment = (ROOT / experiment).resolve()
    native = load_capability_plan(ROOT / "configs/agent-capability-probes.json")
    policy = load_experiment(ROOT / "configs/agent-query-copy-experiment.json", native)
    wire_plan = H.decode(
        read_regular(ROOT / "docs/evidence/investigate/required-gaps-trial-plan.json", 65536)
    )
    expected = H.native_wires(load_baseline(policy), policy, counter.tools, counter.synthesis_tools)
    expected["counter"] = list(
        counter_probe_wires(counter.model_tag, finish_policy=recipe.binding.policy).values()
    )
    if (
        counter.synthesis_binding != recipe.binding
        or counter.profile_hash != recipe.binding.profile_hash
    ):
        raise ValueError("current_single_counter_binding")
    return SimpleNamespace(
        root=ROOT,
        plan={"planned_experiment_root": str(experiment.relative_to(ROOT))},
        scope=plan.scope,
        settings=plan.settings,
        counter=counter,
        experiment=experiment,
        qualification=qualification,
        wire_plan=wire_plan,
        expected=expected,
    )


async def run_sequence(phase: Callable[[str], Awaitable[dict[str, Any]]]) -> str:
    for name in PHASES:
        result = await phase(name)
        if result.get("status") != "passed":
            return "failed"
    return "passed"


async def execute(plan: CurrentPlan) -> dict[str, Any]:
    check_before_execute(plan)
    c = context(plan)
    verify_sources(plan.settings, public_single_recipe().corpus_hash)
    output = directory(plan)
    output.mkdir(parents=True, exist_ok=False)
    _write_atomic(output / "plan.json", canonical_json(plan).encode(), immutable=True)
    guard = H.RequestGuard(c.wire_plan, c.counter.tools, c.counter.synthesis_tools, c.expected)
    original = httpx.AsyncHTTPTransport.handle_async_request
    state = {
        "schema_version": "current-single-completion-result-v1",
        "scope_hash": plan.scope.identity_hash,
        "plan_hash": text_sha256(canonical_json(plan)),
        "status": "running",
        "phases": [{"name": n, "status": "unstarted"} for n in PHASES],
        "requests": guard.requests,
        "activation_performed": False,
        "source_or_human_acceptance": False,
    }

    def persist() -> None:
        _write_atomic(output / "result.json", H.json_wire(state).encode())

    async def observed(transport: Any, request: httpx.Request) -> httpx.Response:
        check(plan)
        c.counter.validate_assets()
        phase = guard.current
        guard.admit(request, phase)
        H.verify_active_root(c, phase, guard.current_wall())
        row = guard.requests[-1]
        response = await original(transport, request)
        row["status"] = response.status_code
        return response

    base = ROOT / "configs/model-profile.json"
    profile = ROOT / "configs/agent-synthesis-required-gaps-profile.json"
    native = ROOT / "configs/agent-capability-probes.json"
    policy = ROOT / "configs/agent-query-copy-experiment.json"
    callbacks = {
        "counter": lambda: smoke_agent_counter(
            plan.settings,
            base,
            profile,
            qualify=True,
            finish_policy="findings-on-synthesis-required-gaps-v1",
            readiness_scope=plan.scope,
        ),
        "native_research": lambda: run_capability_probes(
            plan.settings,
            base,
            profile,
            native,
            qualify=True,
            experiment=policy,
            finish_policy="findings-on-synthesis-required-gaps-v1",
            readiness_scope=plan.scope,
        ),
        "native_synthesis": lambda: run_capability_probes(
            plan.settings,
            base,
            profile,
            native,
            qualify=True,
            experiment=policy,
            finish_policy="findings-on-synthesis-required-gaps-v1",
            synthesis_only=True,
            readiness_scope=plan.scope,
        ),
        "agent": lambda: run_agent_check(
            plan.settings,
            base,
            profile,
            ROOT / "configs/agent-runtime-check.json",
            native,
            policy,
            synthesis_style="synthesis-2048-v1",
            finish_policy="findings-on-synthesis-required-gaps-v1",
            readiness_scope=plan.scope,
        ),
    }

    async def phase(name: str) -> dict[str, Any]:
        check(plan)
        verify_sources(plan.settings, public_single_recipe().corpus_hash)
        guard.enter_phase(name)
        row = state["phases"][PHASES.index(name)]
        row["status"] = "running"
        persist()
        returned = {}
        try:
            async with asyncio.timeout(H.SECONDS[name]):
                returned = await callbacks[name]()
            saved = H.phase_record(c, name)
            raw = read_regular(Path(saved["record"]), 4194304)
            chats = sum(r["phase"] == name and r["route"] == "/api/chat" for r in guard.requests)
            if not H.result_agrees(name, returned, saved, chats):
                raise ValueError("current_single_result_disagrees")
            H.verify_phase(c, name, saved, raw, chats)
            journals = H.audit_phase_journals(c, name, saved)
            row.update(
                status=H.phase_status(name, saved),
                record=saved["record"],
                result_hash=H.digest(raw),
                usage=saved["usage"],
                journals=journals,
                criteria=saved.get("criteria"),
            )
            guard.check_time()
            check(plan)
            if guard.denials:
                raise ValueError("current_single_denied_request")
        except (Exception, asyncio.CancelledError):
            row["status"] = "failed"
            try:
                saved = H.phase_record(c, name)
                row.update(
                    record=saved["record"],
                    usage=saved.get("usage"),
                    result_hash=sha(Path(saved["record"])),
                    journals=H.audit_phase_journals(c, name, saved),
                )
            except Exception:
                row["accounting_requires_original_journal_inspection"] = True
            raise
        finally:
            persist()
        return row

    persist()
    try:
        with patch.object(httpx.AsyncHTTPTransport, "handle_async_request", observed):
            async with asyncio.timeout(1440):
                state["status"] = await run_sequence(phase)
    except asyncio.CancelledError:
        state["status"] = "cancelled"
        raise
    except Exception:
        state["status"] = "failed"
    finally:
        state["finished_at"] = datetime.now(UTC).isoformat()
        state["chat_attempts"] = sum(r["route"] == "/api/chat" for r in guard.requests)
        state["denials"] = guard.denials
        persist()
    return state


def audit(plan: CurrentPlan) -> dict[str, Any]:
    check(plan)
    c = context(plan)
    output = directory(plan)
    if checked_record(CurrentPlan, read_regular(output / "plan.json", 65536)) != plan:
        raise ValueError("current_single_plan_changed")
    state = H.decode(read_regular(output / "result.json", 4194304))
    if state["scope_hash"] != plan.scope.identity_hash or state["plan_hash"] != text_sha256(
        canonical_json(plan)
    ):
        raise ValueError("current_single_result_scope")
    # All existing Store readers, including the frozen verifier, are forced query-only.
    from research_assistant.storage import Store

    original = Store.__init__

    def readonly(store: Store, path: Path) -> None:
        original(store, path)
        event.listen(
            store.engine,
            "connect",
            lambda connection, _: connection.execute("PRAGMA query_only=ON"),
        )

    if [row.get("name") for row in state["phases"]] != list(PHASES):
        raise ValueError("current_single_phase_inventory")
    if state["status"] not in {"passed", "failed", "cancelled"}:
        raise ValueError("current_single_not_terminal")
    if (
        state["chat_attempts"] != sum(r["route"] == "/api/chat" for r in state["requests"])
        or state["chat_attempts"] > 28
        or len(state["requests"]) > 140
    ):
        raise ValueError("current_single_request_inventory")
    reports = []
    with patch.object(Store, "__init__", readonly):
        for row in state["phases"]:
            name = row["name"]
            if row["status"] == "unstarted":
                parent = c.experiment / H.DIRECTORIES[name]
                if parent.exists():
                    raise ValueError("current_single_unstarted_namespace_changed")
                reports.append({"name": name, "status": "unstarted"})
                continue
            saved = H.phase_record(c, name)
            raw = read_regular(Path(saved["record"]), 4194304)
            if row["result_hash"] != H.digest(raw):
                raise ValueError("current_single_result_changed")
            chats = sum(r["phase"] == name and r["route"] == "/api/chat" for r in state["requests"])
            if row["status"] == "passed" and H.phase_status(name, saved) != "passed":
                raise ValueError("current_single_forged_phase_pass")
            H.verify_phase(c, name, saved, raw, chats)
            journals = H.audit_phase_journals(c, name, saved)
            if row["usage"] != saved["usage"] or row["journals"] != journals:
                raise ValueError("current_single_original_journal_changed")
            reports.append(
                {
                    "name": name,
                    "status": row["status"],
                    "usage": saved["usage"],
                    "journal_roots": len(journals),
                    "criteria": saved.get("criteria"),
                }
            )
    passed = state["status"] == "passed" and all(r["status"] == "passed" for r in reports)
    return {
        "scope_hash": plan.scope.identity_hash,
        "status": state["status"],
        "passed": passed,
        "phases": reports,
        "chat_attempts": state["chat_attempts"],
        "activation_authorized": False,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("check", "execute", "audit"))
    parser.add_argument("--plan", type=Path, required=True)
    args = parser.parse_args()
    plan = checked_record(CurrentPlan, read_regular(args.plan, 65536))
    if args.command == "execute":
        result = asyncio.run(execute(plan))
    elif args.command == "audit":
        result = audit(plan)
    else:
        result = check(plan)
    print(H.json_wire(result))


if __name__ == "__main__":
    main()
