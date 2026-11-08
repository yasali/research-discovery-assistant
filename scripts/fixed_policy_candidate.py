"""One-shot candidate-only public protocol qualification; never research admission."""

import argparse
import asyncio
import json
import runpy
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Literal

import httpx
from pydantic import Field
from sqlalchemy import event, text

from research_assistant.adapters.model import ModelAdapter, ModelError, _count, _known_count
from research_assistant.budgets import BudgetLedger, BudgetUsage, Outcome
from research_assistant.code_identity import default_model_profile, lock_hash, package_hash
from research_assistant.comparison_manifest import checked_record
from research_assistant.config import Settings
from research_assistant.contracts import (
    ModelIdentity,
    NonBlank,
    Record,
    RootLimits,
    Sha256,
    canonical_json,
    text_sha256,
)
from research_assistant.storage import Store, migrate

LEGACY = SimpleNamespace(
    **runpy.run_path(str(Path(__file__).with_name("fixed_policy_qualification.py")))
)
PARENT = (
    Path(__file__).resolve().parents[1]
    / "docs/evidence/investigate/fixed-policy-qualification-actual.json"
)
OWNER = LEGACY.OWNER


def runtime_hash() -> str:
    return text_sha256(
        LEGACY.encoded(
            {"candidate": LEGACY.digest(Path(__file__)), "producer_chain": LEGACY.producer_hash()}
        )
    )


class CandidatePlan(Record):
    schema_version: Literal["private-candidate-policy-plan-v1"]
    purpose: Literal["candidate_only_public_protocol_no_research"]
    invocation: str = Field(pattern=r"^[a-zA-Z0-9-]{1,64}$")
    evidence_kind: Literal["actual", "fixture"]
    user_message: NonBlank
    parent_failure_hash: Sha256
    runtime_hash: Sha256
    settings: Settings
    code_hash: Sha256
    lock_hash: Sha256
    policy_hash: Sha256
    fixture_hash: Sha256
    profile_hash: Sha256
    expected_identity: ModelIdentity
    limits: RootLimits
    order: Literal["positive-candidate-then-empty-candidate-no-retry"]

    @property
    def scope(self) -> str:
        return text_sha256(canonical_json(self))


def make_plan(
    settings: Settings,
    counter: Any,
    identity: ModelIdentity,
    *,
    invocation: str,
    evidence_kind: Literal["actual", "fixture"],
    user_message: str,
) -> CandidatePlan:
    return CandidatePlan(
        schema_version="private-candidate-policy-plan-v1",
        purpose="candidate_only_public_protocol_no_research",
        invocation=invocation,
        evidence_kind=evidence_kind,
        user_message=user_message,
        parent_failure_hash=LEGACY.digest(PARENT),
        runtime_hash=runtime_hash(),
        settings=settings,
        code_hash=package_hash(),
        lock_hash=lock_hash(),
        policy_hash=LEGACY.CONTRACT.policy_binding().identity_hash,
        fixture_hash=LEGACY.fixture_hash(),
        profile_hash=counter.profile_hash,
        expected_identity=identity,
        limits=RootLimits(),
        order="positive-candidate-then-empty-candidate-no-retry",
    )


def check(plan: CandidatePlan, counter: Any) -> dict[str, Any]:
    plan = checked_record(CandidatePlan, canonical_json(plan).encode())
    if (
        plan.runtime_hash,
        plan.parent_failure_hash,
        plan.code_hash,
        plan.lock_hash,
        plan.policy_hash,
        plan.fixture_hash,
        plan.profile_hash,
        plan.limits,
    ) != (
        runtime_hash(),
        LEGACY.digest(PARENT),
        package_hash(),
        lock_hash(),
        LEGACY.CONTRACT.policy_binding().identity_hash,
        LEGACY.fixture_hash(),
        counter.profile_hash,
        RootLimits(),
    ):
        raise ValueError("candidate_frozen_inputs_changed")
    parent = json.loads(LEGACY.read_regular(PARENT, 65536))
    if (
        parent["actual_protocol_qualified"] is not False
        or parent["candidate_executed"] is not False
    ):
        raise ValueError("candidate_parent_failure_changed")
    # Reuse passive model/profile/assets checks, without creating or claiming a paired trial.
    template = LEGACY.declaration(
        plan.settings,
        counter,
        plan.expected_identity,
        invocation="passive-profile-check",
        kind=plan.evidence_kind,
        user_message=plan.user_message,
    )
    LEGACY.check(template, counter)
    for case in LEGACY.CASES:
        LEGACY.build_pair(plan, counter, case, LEGACY.START)
    return {
        "scope": plan.scope,
        "dispatch_authorized": False,
        "research_execution_authorized": False,
        "evidence_kind": plan.evidence_kind,
    }


def directory(plan: CandidatePlan) -> Path:
    return plan.settings.data_dir / "qualifications" / "fixed-policy-candidate" / plan.scope


class CandidateResult(Record):
    schema_version: Literal["private-candidate-policy-result-v1"]
    plan_hash: Sha256
    evidence_kind: Literal["actual", "fixture"]
    status: Literal["passed", "failed"]
    cases: tuple[LEGACY.CaseResult, LEGACY.CaseResult]
    journal_hash: Sha256
    research_execution_authorized: Literal[False]


def original_root(
    plan: CandidatePlan, counter: Any, pair: Any, case: str, ledger: BudgetLedger
) -> Any:
    check(plan, counter)
    if canonical_json(pair) != canonical_json(
        LEGACY.build_pair(plan, counter, case, pair.identity.created_at)
    ):
        raise ValueError("candidate_pair_changed")
    task = ledger.store.get_task(pair.identity.root_id, OWNER)
    expected = LEGACY.CONTRACT.preview_root(pair, pair.identity.created_at)
    if task.model_dump(exclude={"step", "status"}) != expected.model_dump(
        exclude={"step", "status"}
    ):
        raise ValueError("candidate_original_root_changed")
    ledger.remaining_seconds(task.task_id, OWNER)
    return task


async def generate(
    plan: CandidatePlan,
    counter: Any,
    pair: Any,
    case: str,
    ledger: BudgetLedger,
    transport: httpx.AsyncBaseTransport | None,
    output: Path,
) -> Any:
    task = original_root(plan, counter, pair, case, ledger)
    if ledger.usage(task.task_id, OWNER).model_calls != 0:
        raise ValueError("candidate_duplicate_dispatch")
    packet = pair.candidate
    operation = pair.identity.producer_id + ":candidate"
    ledger.reserve(
        task.task_id,
        OWNER,
        operation,
        "model",
        input_tokens=packet.input_tokens,
        output_tokens=2048,
    )

    def active() -> None:
        original_root(plan, counter, pair, case, ledger)
        with ledger.store.transaction() as connection:
            reservations = ledger._reservations(connection, task.task_id)
        if (
            len(reservations) != 1
            or reservations[0].operation_id != operation
            or reservations[0].state != "reserved"
            or reservations[0].kind != "model"
            or reservations[0].input_reserved != packet.input_tokens
            or reservations[0].output_reserved != 2048
        ):
            raise ValueError("candidate_original_reservation_changed")

    class Adapter(ModelAdapter):
        async def _json(self, *args: Any, **kwargs: Any) -> dict[str, Any]:
            active()
            return await super()._json(*args, **kwargs)

    adapter = Adapter(plan.settings, counter=counter, transport=transport, qualification_mode=True)
    actual_input: int | None = 0
    actual_output: int | None = 0
    identity = None
    response: dict[str, Any] = {}
    message: dict[str, Any] = {}
    code = None
    outcome: Outcome = "fatal_error"
    try:
        timeout = min(90.0, ledger.remaining_seconds(task.task_id, OWNER))
        async with asyncio.timeout(timeout), adapter.client(timeout) as client:
            identity = await adapter.inspect_identity(client)
            if identity != plan.expected_identity:
                raise ValueError("candidate_model_identity_changed")
            ledger.observe_model_identity(task.task_id, OWNER, operation, identity)
            active()
            actual_input = actual_output = None
            response = await adapter._json(
                client, "POST", "/api/chat", wire=packet.wire_json, phase="chat"
            )
            actual_input = _known_count(response.get("prompt_eval_count"))
            actual_output = _known_count(response.get("eval_count"))
            message = response.get("message") if isinstance(response.get("message"), dict) else {}
            _count(response.get("prompt_eval_count"))
            _count(response.get("eval_count"))
            active()
            adapter._tag(await adapter._json(client, "GET", "/api/tags", phase="post_identity"))
            outcome = "ok"
    except ModelError as error:
        code = error.code
        if error.diagnostic is not None and error.diagnostic.phase == "chat":
            actual_input, actual_output = (
                error.diagnostic.reported_input,
                error.diagnostic.reported_output,
            )
    except asyncio.CancelledError:
        code = "candidate_cancelled"
        raise
    except (ValueError, RuntimeError, TimeoutError):
        code = "candidate_transport_or_guard_rejected"
    finally:
        ledger.reconcile(
            task.task_id,
            OWNER,
            operation,
            actual_input=actual_input,
            actual_output=actual_output,
            outcome=outcome,
        )

        def string(value: Any) -> str | None:
            return value if isinstance(value, str) else None

        obs = LEGACY.Observation(
            schema_version="private-policy-public-observation-v1",
            declaration_hash=plan.scope,
            case=case,
            stage="candidate",
            operation_id=operation,
            wire_hash=packet.prompt_hash,
            identity=identity,
            response_model=string(response.get("model")),
            response_role=string(message.get("role")),
            done=response.get("done") is True,
            done_reason=string(response.get("done_reason")),
            content=string(message.get("content")),
            private_channel_present=any(
                bool(message.get(k))
                for k in ("thinking", "reasoning", "reasoning_content", "tool_calls")
            ),
            actual_input=actual_input,
            actual_output=actual_output,
            error_code=code,
        )
        LEGACY.write_new(output / (case + "-candidate.json"), obs)
    ledger.remaining_seconds(task.task_id, OWNER)
    LEGACY.criterion(obs, packet)
    return obs


async def execute(
    plan: CandidatePlan, counter: Any, *, transport: httpx.AsyncBaseTransport | None = None
) -> CandidateResult:
    check(plan, counter)
    if (plan.evidence_kind == "actual") != (transport is None):
        raise ValueError("candidate_actual_transport_required")
    output = directory(plan)
    output.mkdir(parents=True, exist_ok=False)
    LEGACY.write_new(output / "plan.json", plan)
    db = output / "state.sqlite3"
    migrate(db)
    store = Store(db)
    manifest, passages = LEGACY.fixtures()
    store.publish_corpus(
        manifest,
        passages,
        lambda source: next(p.text.encode() for p in passages if p.source_id == source.source_id),
    )
    ledger = BudgetLedger(store)
    results = []
    stopped = False
    cancelled = False
    for case in LEGACY.CASES:
        pair = LEGACY.build_pair(plan, counter, case, datetime.now(UTC))
        zero = BudgetUsage(
            tool_attempts=0, model_calls=0, input_tokens=0, output_tokens=0, unresolved=0
        )
        if stopped:
            results.append(
                LEGACY.CaseResult(
                    case=case,
                    status="unstarted",
                    root_id=pair.identity.root_id,
                    pair_hash=None,
                    observation_hashes=(),
                    usage=zero,
                    error_code=None,
                )
            )
            continue
        pair_hash = LEGACY.write_new(output / (case + "-pair.json"), pair)
        task = LEGACY.CONTRACT.preview_root(pair, pair.identity.created_at).model_copy(
            update={"status": "queued"}
        )
        store.create_task(task)
        store.transition_task(task.task_id, OWNER, "running")
        code = None
        try:
            await generate(plan, counter, pair, case, ledger, transport, output)
            store.transition_task(
                task.task_id, OWNER, "synthesizing", requires_active_deadline=True
            )
            store.transition_task(task.task_id, OWNER, "completed", requires_active_deadline=True)
        except (Exception, asyncio.CancelledError) as error:
            stopped = True
            cancelled = isinstance(error, asyncio.CancelledError)
            code = "candidate_cancelled" if cancelled else "candidate_first_unsuccessful_gate"
            current = store.get_task(task.task_id, OWNER)
            if current.status in {"running", "synthesizing"}:
                store.transition_task(
                    task.task_id, OWNER, "cancelled" if cancelled else "failed", code=code
                )
        obs = output / (case + "-candidate.json")
        results.append(
            LEGACY.CaseResult(
                case=case,
                status="failed" if stopped else "passed",
                root_id=task.task_id,
                pair_hash=pair_hash,
                observation_hashes=(LEGACY.digest(obs),) if obs.exists() else (),
                usage=ledger.usage(task.task_id, OWNER),
                error_code=code,
            )
        )
    result = CandidateResult(
        schema_version="private-candidate-policy-result-v1",
        plan_hash=plan.scope,
        evidence_kind=plan.evidence_kind,
        status="failed" if stopped else "passed",
        cases=tuple(results),
        journal_hash=LEGACY.digest(db),
        research_execution_authorized=False,
    )
    LEGACY.write_new(output / "result.json", result)
    if cancelled:
        raise asyncio.CancelledError
    return result


def audit(plan: CandidatePlan, counter: Any) -> dict[str, Any]:
    check(plan, counter)
    output = directory(plan)
    result = checked_record(CandidateResult, LEGACY.read_regular(output / "result.json", 65536))
    if (
        checked_record(CandidatePlan, LEGACY.read_regular(output / "plan.json", 65536)) != plan
        or result.status != "passed"
        or result.plan_hash != plan.scope
        or result.evidence_kind != plan.evidence_kind
        or result.journal_hash != LEGACY.digest(output / "state.sqlite3")
    ):
        raise ValueError("candidate_complete_original_evidence_required")
    store = Store(output / "state.sqlite3")
    event.listen(
        store.engine, "connect", lambda connection, _: connection.execute("PRAGMA query_only=ON")
    )
    ledger = BudgetLedger(store)
    manifest, passages = LEGACY.fixtures()
    if store.get_manifest(manifest.corpus_id) != manifest:
        raise ValueError("candidate_registered_source_changed")
    for passage in passages:
        if (
            store.get_passage(
                manifest.corpus_id,
                passage.passage_id,
                lambda source: next(
                    p.text.encode() for p in passages if p.source_id == source.source_id
                ),
            )
            != passage
        ):
            raise ValueError("candidate_registered_passage_changed")
    with store.transaction() as connection:
        counts = tuple(
            connection.execute(text("SELECT COUNT(*) FROM " + name)).scalar_one()
            for name in ("tasks", "reservations", "corpora", "passages")
        )
    if counts != (2, 2, 1, 2):
        raise ValueError("candidate_journal_inventory_changed")
    for case, record in zip(LEGACY.CASES, result.cases, strict=True):
        pair_path = output / (case + "-pair.json")
        pair = checked_record(LEGACY.PolicyPair, LEGACY.read_regular(pair_path, 1048576))
        if (
            canonical_json(pair)
            != canonical_json(LEGACY.build_pair(plan, counter, case, pair.identity.created_at))
            or record.case != case
            or record.status != "passed"
            or record.pair_hash != LEGACY.digest(pair_path)
            or record.root_id != pair.identity.root_id
            or len(record.observation_hashes) != 1
        ):
            raise ValueError("candidate_pair_changed")
        task = store.get_task(record.root_id, OWNER)
        expected = LEGACY.CONTRACT.preview_root(pair, pair.identity.created_at)
        if (
            task.status != "completed"
            or task.model_dump(exclude={"status", "step"})
            != expected.model_dump(exclude={"status", "step"})
            or store.task_events(task.task_id, OWNER)
            != (
                "queued",
                "running",
                "reserved:model",
                "model_identity_observed",
                "usage_reconciled",
                "synthesizing",
                "completed",
            )
        ):
            raise ValueError("candidate_original_root_changed")
        with store.transaction() as connection:
            reservations = ledger._reservations(connection, task.task_id)
        if len(reservations) != 1:
            raise ValueError("candidate_original_reservation_changed")
        r = reservations[0]
        path = output / (case + "-candidate.json")
        obs = checked_record(LEGACY.Observation, LEGACY.read_regular(path, 1048576))
        packet = pair.candidate
        if (
            LEGACY.digest(path) != record.observation_hashes[0]
            or obs.declaration_hash != plan.scope
            or obs.case != case
            or obs.stage != "candidate"
            or obs.wire_hash != packet.prompt_hash
            or obs.operation_id != r.operation_id
            or r.operation_id != pair.identity.producer_id + ":candidate"
            or r.model_identity != plan.expected_identity
            or obs.identity != plan.expected_identity
            or r.kind != "model"
            or r.retry_of is not None
            or r.attempt != 0
            or r.overrun
            or r.state != "settled"
            or r.outcome != "ok"
            or r.input_reserved != packet.input_tokens
            or r.output_reserved != 2048
            or (r.actual_input, r.actual_output) != (obs.actual_input, obs.actual_output)
            or r.created_at is None
            or r.model_observed_at is None
            or r.reconciled_at is None
            or not task.created_at
            <= r.created_at
            <= r.model_observed_at
            <= r.reconciled_at
            < task.deadline_at
            or record.usage != ledger.usage(task.task_id, OWNER)
            or record.usage.unresolved
        ):
            raise ValueError("candidate_original_reservation_changed")
        LEGACY.criterion(obs, packet)
    if result.journal_hash != LEGACY.digest(output / "state.sqlite3"):
        raise ValueError("candidate_journal_changed")
    return {
        "scope": plan.scope,
        "status": "passed",
        "evidence_kind": plan.evidence_kind,
        "model_calls": 2,
        "journal_hash": result.journal_hash,
        "research_execution_authorized": False,
    }


_SEAL = object()


class CandidateProof:
    __slots__ = ("scope", "journal_hash")

    def __init__(self, seal: object, scope: str, journal_hash: str):
        if seal is not _SEAL:
            raise ValueError("candidate_verifier_required")
        object.__setattr__(self, "scope", scope)
        object.__setattr__(self, "journal_hash", journal_hash)

    def __setattr__(self, key: str, value: Any) -> None:
        raise AttributeError("immutable_candidate_proof")


def actual_proof(plan: CandidatePlan, counter: Any) -> CandidateProof:
    if plan.evidence_kind != "actual":
        raise ValueError("candidate_actual_evidence_required")
    result = audit(plan, counter)
    return CandidateProof(_SEAL, result["scope"], result["journal_hash"])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("check", "execute", "audit"))
    parser.add_argument("--plan", type=Path, required=True)
    args = parser.parse_args()
    from research_assistant.adapters.tokenizer import QwenCounter

    plan = checked_record(CandidatePlan, LEGACY.read_regular(args.plan, 65536))
    counter = QwenCounter(plan.settings.data_dir, default_model_profile())
    if args.command == "execute":
        result = asyncio.run(execute(plan, counter)).model_dump(mode="json")
    elif args.command == "audit":
        result = audit(plan, counter)
    else:
        result = check(plan, counter)
    print(LEGACY.encoded(result))


if __name__ == "__main__":
    main()
