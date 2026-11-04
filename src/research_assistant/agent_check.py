"""One explicit public actual-agent check; no inference, acquisition or provisioning on import."""

import asyncio
import json
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, Literal, Self
from uuid import uuid4

import httpx
from pydantic import Field, model_validator

from research_assistant.acquisition import _write_atomic, read_regular
from research_assistant.adapters.model import ModelError
from research_assistant.agent_capabilities import load_capability_qualification
from research_assistant.agent_evidence import InvestigationResult
from research_assistant.agent_readiness import load_agent_qualification
from research_assistant.agent_tokens import AgentCounter
from research_assistant.budgets import BudgetLedger
from research_assistant.code_identity import lock_hash, package_hash
from research_assistant.config import Settings
from research_assistant.contracts import (
    ExecutionContext,
    Identifier,
    Record,
    ResearchReport,
    ResearchRequest,
    RootLimits,
    Sha256,
    TaskRecord,
    canonical_json,
    text_sha256,
)
from research_assistant.finish_policies import (
    SynthesisPolicy,
    synthesis_result,
)
from research_assistant.finish_schemas import FinishView, finish_experiment_root, finish_result
from research_assistant.investigate import InvestigationRunner, _Session
from research_assistant.readiness_epochs import (
    claim_readiness_phase,
    readiness_experiment_root,
    require_readiness_plans,
    verify_readiness_result,
)
from research_assistant.single_readiness import SingleReadinessScope, readiness_result
from research_assistant.storage import ACTIVE, StorageError, Store
from research_assistant.tracing import verify_bundle
from research_assistant.workflow import _exclusive_task


class AgentCheckPlan(Record):
    schema_version: Literal["single-agent-check-v1"]
    purpose: Literal["public_development_actual_agent_check"]
    corpus_id: Identifier
    corpus_hash: Sha256
    question: str = Field(min_length=1, max_length=2000)
    limits: RootLimits

    @model_validator(mode="after")
    def original_ceiling(self) -> Self:
        if not self.question.strip() or self.limits != RootLimits():
            raise ValueError("check must retain original root ceilings")
        return self


def load_agent_check(path: Path) -> AgentCheckPlan:
    try:
        return AgentCheckPlan.model_validate_json(read_regular(path, 65536))
    except Exception:
        raise ModelError("invalid_agent_check_plan") from None


async def run_agent_check(
    settings: Settings,
    base_profile: Path,
    profile: Path,
    plan_path: Path,
    capability_plan: Path,
    policy: Path,
    *,
    transport: httpx.AsyncBaseTransport | None = None,
    synthesis_style: str = "baseline",
    finish_view: FinishView = "full",
    finish_policy: SynthesisPolicy | None = None,
    readiness_scope: SingleReadinessScope | None = None,
) -> dict[str, Any]:
    plan = load_agent_check(plan_path)
    counter = AgentCounter(
        settings.data_dir,
        base_profile,
        profile,
        finish_view=finish_view,
        finish_policy=finish_policy,
        readiness_scope=readiness_scope,
    )
    if counter.synthesis_binding is not None and synthesis_style != "synthesis-2048-v1":
        raise ModelError("invalid_agent_policy")
    counting = load_agent_qualification(settings, counter)
    native = load_capability_qualification(settings, counter, capability_plan, experiment=policy)
    if counting.identity != native.identity:
        raise ModelError("agent_qualification_mismatch")
    final = None
    if counter.synthesis_binding is not None:
        final = load_capability_qualification(
            settings, counter, capability_plan, experiment=policy, synthesis_only=True
        )
        if final.identity != counting.identity:
            raise ModelError("agent_qualification_mismatch")
    if counter.readiness_scope is not None:
        require_readiness_plans(
            counter.readiness_scope,
            plan_hash=native.plan_hash,
            policy_hash=native.experiment_hash,
            agent_plan_hash=text_sha256(canonical_json(plan)),
        )
    store = Store(settings.data_dir / "state.sqlite3")
    manifest = store.get_manifest(plan.corpus_id)
    if text_sha256(canonical_json(manifest)) != plan.corpus_hash:
        raise ModelError("agent_check_corpus_changed")
    runner = InvestigationRunner(
        settings,
        counter=counter,
        capability_plan=capability_plan,
        policy=policy,
        transport=transport,
        synthesis_style=synthesis_style,
    )
    run_id = uuid4().hex
    root = (
        readiness_experiment_root(counter.synthesis_binding, counter.readiness_scope)
        if counter.synthesis_binding
        else finish_experiment_root(counter.finish_binding)
    )
    directory = root / "agent-smoke" / run_id
    claim_readiness_phase(
        settings,
        counter.synthesis_binding,
        counter.readiness_scope,
        "agent",
        str(directory / "result.json"),
    )
    task_id = "agent-check:" + run_id
    owner = "local-agent-check"
    request = ResearchRequest(question=plan.question, corpus_id=plan.corpus_id, mode="single")
    now = datetime.now(UTC)
    config = runner.configuration_hash(plan.limits)
    task = TaskRecord(
        task_id=task_id,
        owner_id=owner,
        request=request,
        limits=plan.limits,
        created_at=now,
        deadline_at=now + timedelta(seconds=plan.limits.deadline_seconds),
        configuration_hash=config,
        workflow_version=runner.workflow_version,
        execution_context=ExecutionContext(
            trace_id="trace:" + text_sha256(task_id)[:32],
            request_hash=text_sha256(canonical_json(request)),
            configuration_hash=config,
            code_hash=package_hash(),
            lock_hash=lock_hash(),
            corpus_hash=plan.corpus_hash,
            expected_model_tag=settings.model_tag,
            expected_model_digest=settings.expected_model_digest,
        ),
    )
    envelope: dict[str, Any] = {
        "schema_version": "single-agent-check-result-v1",
        "purpose": plan.purpose,
        "evidence_kind": "fixture" if transport is not None else "actual_local_model",
        "record": str(directory / "result.json"),
        "plan_hash": text_sha256(canonical_json(plan)),
        "code_hash": package_hash(),
        "lock_hash": lock_hash(),
        "corpus_id": plan.corpus_id,
        "corpus_hash": plan.corpus_hash,
        "task_id": task_id,
        "owner_id": owner,
        "data_dir": str(settings.data_dir),
        "limits": plan.limits.model_dump(mode="json"),
        "counter_profile_hash": counter.profile_hash,
        "tool_schema_hash": counter.tool_schema_hash,
        "policy_hash": runner.policy_hash,
        "status": "planned",
        "checks_passed": False,
        "actual_agent_check_passed": False,
        "error": None,
        "report_status": None,
        "report_hash": None,
        "manifest_hash": None,
        "observation_hash": None,
        "bundle_hash": None,
    }
    if runner.synthesis_style != "baseline":
        envelope.update(
            synthesis_style=runner.synthesis_style,
            synthesis_instruction_hash=text_sha256(runner.synthesis_instruction),
            synthesis_output_limit=runner.synthesis_output_limit,
            acceptance_scope="separate_candidate_not_baseline_or_frozen_comparison",
        )
    if counter.finish_binding is not None:
        envelope.update(finish_result(counter.finish_binding))
        envelope["acceptance_scope"] = "separate_candidate_not_baseline_or_frozen_comparison"
    envelope.update(synthesis_result(counter.synthesis_binding))
    envelope.update(readiness_result(counter.readiness_scope, binding=counter.synthesis_binding))
    if counter.readiness_scope is not None:
        if final is None:
            raise ModelError("agent_qualification_mismatch")
        envelope.update(
            counter_receipt_hash=text_sha256(canonical_json(counting)),
            research_receipt_hash=text_sha256(canonical_json(native)),
            research_result_hash=native.result_hash,
            synthesis_receipt_hash=text_sha256(canonical_json(final)),
            synthesis_result_hash=final.result_hash,
        )

    def persist() -> None:
        _write_atomic(
            directory / "result.json",
            json.dumps(envelope, sort_keys=True, ensure_ascii=False, allow_nan=False).encode(),
        )

    _write_atomic(directory / "plan.json", canonical_json(plan).encode(), immutable=True)
    persist()
    book = BudgetLedger(store)
    session = None
    observation = None
    started = time.monotonic()
    try:
        store.create_task(task)
        task = store.claim_task(task_id, owner)
        envelope["status"] = "running"
        persist()
        with _exclusive_task(settings.data_dir / "runs" / text_sha256(task_id) / "execution.lock"):
            current_counting = runner.check(task)
            session = _Session(runner, task, current_counting)
            try:
                observation = await session.run()
            finally:
                if observation is None:
                    observation = InvestigationResult(
                        evidence_kind=envelope["evidence_kind"],
                        task_id=task_id,
                        finish=None,
                        stop_code="task_cancelled"
                        if session.cancelled
                        else "agent_check_interrupted",
                        calls=tuple(session.calls),
                        tools=tuple(session.tools),
                        evidence_packets=tuple(session.evidence_packets),
                        usage=book.usage(task_id, owner),
                    )
                body = canonical_json(observation)
                _write_atomic(directory / "observation.json", body.encode(), immutable=True)
                envelope["observation_hash"] = text_sha256(body)
                persist()
            try:
                report = runner._publish(task, observation)
            except StorageError as error:
                if error.code != "deadline_exhausted":
                    raise
                report = runner._publish(task, observation, error_override="deadline_exhausted")
            bundle = runner.export_bundle(task_id, owner)
            assert verify_bundle(bundle) == report
            body = canonical_json(bundle)
            _write_atomic(directory / "bundle.json", body.encode(), immutable=True)
            envelope.update(
                bundle_hash=text_sha256(body),
                report_status=report.status,
                report_hash=bundle.task.report_hash,
                manifest_hash=bundle.task.manifest_hash,
                error=report.error_code,
            )
            criteria = agent_check_criteria(observation, report)
            envelope["criteria"] = criteria
            envelope["checks_passed"] = all(criteria.values())
            envelope["actual_agent_check_passed"] = envelope["checks_passed"] and transport is None
            envelope["status"] = "passed" if envelope["checks_passed"] else "failed"
    except asyncio.CancelledError:
        envelope.update(status="cancelled", error="task_cancelled")
    except (ModelError, StorageError) as error:
        envelope.update(status="failed", error=error.code)
    except Exception:
        envelope.update(status="failed", error="agent_check_failed")
    finally:
        envelope["duration_seconds"] = time.monotonic() - started
        try:
            envelope["usage"] = book.usage(task_id, owner).model_dump(mode="json")
            current = store.get_task(task_id, owner)
            envelope["task_status"] = current.status
            if current.status in ACTIVE:
                store.transition_task(
                    task_id, owner, "failed", code=envelope["error"] or "agent_check_incomplete"
                )
                envelope["task_status"] = "failed"
        except StorageError:
            envelope["usage"] = None
        persist()
    return envelope


def verify_agent_check_scope(
    settings: Settings,
    counter: AgentCounter,
    result: dict[str, Any],
    *,
    capability_plan: Path,
    policy: Path,
) -> None:
    """Check scope/producing qualification linkage only; this never accepts an agent or mode."""
    raw = json.dumps(result, sort_keys=True, ensure_ascii=False, allow_nan=False).encode()
    verify_readiness_result(
        settings, counter.synthesis_binding, counter.readiness_scope, "agent", result, raw
    )
    if counter.readiness_scope is None:
        return
    counting = load_agent_qualification(settings, counter)
    research = load_capability_qualification(settings, counter, capability_plan, experiment=policy)
    synthesis = load_capability_qualification(
        settings, counter, capability_plan, experiment=policy, synthesis_only=True
    )
    if not isinstance(result.get("plan_hash"), str):
        raise ModelError("invalid_readiness_recipe_plan")
    require_readiness_plans(
        counter.readiness_scope,
        plan_hash=research.plan_hash,
        policy_hash=research.experiment_hash,
        agent_plan_hash=result.get("plan_hash"),
    )
    expected = dict(
        counter_receipt_hash=text_sha256(canonical_json(counting)),
        research_receipt_hash=text_sha256(canonical_json(research)),
        research_result_hash=research.result_hash,
        synthesis_receipt_hash=text_sha256(canonical_json(synthesis)),
        synthesis_result_hash=synthesis.result_hash,
    )
    if (
        any(result.get(k) != v for k, v in expected.items())
        or counting.identity != research.identity
        or counting.identity != synthesis.identity
    ):
        raise ModelError("agent_qualification_mismatch")


def agent_check_criteria(
    observation: InvestigationResult, report: "ResearchReport"
) -> dict[str, bool]:
    return {
        "known_usage": observation.usage.unresolved == 0,
        "model_dispatch": observation.usage.model_calls > 0,
        "model_selected_research": any(t["result"]["status"] == "ok" for t in observation.tools),
        "supplied_passages": any(p.passages for p in observation.evidence_packets),
        "native_finish": observation.finish is not None and observation.stop_code is None,
        "cited_model_report": bool(report.citations)
        and all(c.producer_id.startswith("model:") for c in report.citations),
        "partial_scope": report.completeness in {"partial", "insufficient"},
        "no_report_error": report.error_code is None,
        "bundle_verified": True,
    }
