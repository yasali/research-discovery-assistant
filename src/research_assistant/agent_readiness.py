"""Explicit public counter qualification only; no tool dispatch or adaptive runtime."""

import asyncio
import json
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

import httpx
from pydantic import AwareDatetime, Field

from research_assistant.acquisition import _write_atomic, read_regular
from research_assistant.adapters.model import ModelAdapter, ModelError
from research_assistant.agent_tokens import AgentCounter, counter_probe_wires
from research_assistant.agent_variants import BoundDescriptionVariant
from research_assistant.budgets import BudgetError, BudgetLedger, Outcome
from research_assistant.code_identity import lock_hash, package_hash
from research_assistant.config import Settings
from research_assistant.contracts import (
    CorpusManifest,
    ModelIdentity,
    PaperRecord,
    Record,
    ResearchRequest,
    RootLimits,
    Sha256,
    SourceSnapshot,
    TaskRecord,
    canonical_json,
    text_sha256,
)
from research_assistant.finish_policies import (
    SynthesisFinishBinding,
    SynthesisPolicy,
    synthesis_binding_from_result,
    synthesis_result,
)
from research_assistant.finish_schemas import (
    FinishSchemaBinding,
    FinishView,
    binding_from_result,
    finish_experiment_root,
    finish_result,
)
from research_assistant.readiness_epochs import (
    claim_readiness_phase,
    readiness_experiment_root,
    verify_readiness_result,
)
from research_assistant.single_readiness import (
    SingleReadinessScope,
    readiness_result,
    require_current_scope,
    scoped_readiness_root,
)
from research_assistant.storage import ACTIVE, StorageError, Store, migrate


class CounterQualification(Record):
    schema_version: str = "agent-counter-qualification-v2"
    checked_at: AwareDatetime
    identity: ModelIdentity | None
    counter_profile_hash: Sha256
    tool_schema_hash: Sha256
    probe_plan_hash: Sha256
    code_hash: Sha256
    lock_hash: Sha256
    probe_count: int = Field(ge=0, le=5)
    passed: bool
    counting_exact: bool = False
    result_hash: Sha256


def qualification_directory(settings: Settings, counter: AgentCounter | None = None) -> Path:
    directory = settings.data_dir / "qualifications"
    finish = getattr(counter, "finish_binding", None)
    variant = counter.description_variant if counter is not None else None
    synthesis = getattr(counter, "synthesis_binding", None)
    if synthesis is not None:
        if (
            not isinstance(synthesis, SynthesisFinishBinding)
            or finish is not None
            or variant is not None
        ):
            raise ModelError("unsupported_mixed_variants")
        scope = counter.readiness_scope if counter is not None else None
        root = directory / "synthesis-finish-variants" / synthesis.identity_hash
        if scope is not None:
            require_current_scope(scope, settings)
            root = root.resolve()
        return scoped_readiness_root(root, scope, binding=synthesis)

    if finish is not None:
        if not isinstance(finish, FinishSchemaBinding) or variant is not None:
            raise ModelError("unsupported_mixed_variants")
        return directory / "finish-schema-variants" / finish.identity_hash
    if variant is not None:
        directory = (
            directory
            / "comparison-variants"
            / variant.record.parent_plan_hash
            / variant.identity_hash
        )
    return directory


def qualification_path(settings: Settings, counter: AgentCounter | None = None) -> Path:
    return qualification_directory(settings, counter) / "agent-counter-active.json"


def load_agent_qualification(settings: Settings, counter: AgentCounter) -> CounterQualification:
    try:
        counter.validate_assets()
        directory = qualification_directory(settings, counter)
        raw = read_regular(qualification_path(settings, counter), 65_536)
        receipt = CounterQualification.model_validate_json(raw)
        if receipt.identity is None:
            raise ValueError("missing identity")
        if (
            read_regular(
                directory / "agent-counter" / f"{text_sha256(raw.decode())}.json",
                65_536,
            )
            != raw
        ):
            raise ValueError("receipt differs")
        result_raw = read_regular(
            directory / "agent-counter-results" / f"{receipt.result_hash}.json",
            65_536,
        )
        if text_sha256(result_raw.decode()) != receipt.result_hash:
            raise ValueError("result differs")
        result = json.loads(result_raw)
        verify_readiness_result(
            settings,
            counter.synthesis_binding,
            counter.readiness_scope,
            "counter",
            result,
            result_raw,
        )
        wires = counter_probe_wires(
            counter.model_tag,
            description_variant=counter.description_variant.record
            if counter.description_variant
            else None,
            finish_view=counter.finish_view,
            finish_policy=counter.finish_policy,
        )
        if (
            result["status"] != "passed"
            or binding_from_result(result) != counter.finish_binding
            or synthesis_binding_from_result(result) != counter.synthesis_binding
            or result.get("description_variant_hash")
            != (counter.description_variant.identity_hash if counter.description_variant else None)
            or len(result["probes"]) != len(wires)
            or [row["name"] for row in result["probes"]] != list(wires)
            or any(
                result[key] != getattr(receipt, key)
                for key in (
                    "counter_profile_hash",
                    "tool_schema_hash",
                    "probe_plan_hash",
                    "code_hash",
                    "lock_hash",
                )
            )
            or result["usage"]["model_calls"] != len(wires)
            or result["usage"]["tool_attempts"] != 0
            or result["usage"]["unresolved"] != 0
            or any(
                row["status"] != "passed"
                or row["actual_input"] <= 0
                or row["actual_input"] > row["estimate"]["estimated_input"]
                or not 0 <= row["actual_output"] <= 128
                or row["estimate"] != counter.estimate(wires[row["name"]]).model_dump(mode="json")
                or row["identity"] != receipt.identity.model_dump(mode="json")
                for row in result["probes"]
            )
        ):
            raise ValueError("unqualified result")
        if (
            not receipt.passed
            or receipt.counting_exact
            or receipt.probe_count != len(wires)
            or receipt.schema_version != "agent-counter-qualification-v2"
            or receipt.counter_profile_hash != counter.profile_hash
            or receipt.tool_schema_hash != counter.tool_schema_hash
            or receipt.probe_plan_hash != text_sha256(json.dumps(wires, sort_keys=True))
            or receipt.code_hash != package_hash()
            or receipt.lock_hash != lock_hash()
            or receipt.identity is None
            or receipt.identity.template_source != "gguf_chat_template"
            or receipt.identity.tokenizer_model != "gpt2"
            or (
                receipt.identity.model_tag,
                receipt.identity.digest,
                receipt.identity.runtime_version,
                receipt.identity.template_hash,
            )
            != (
                settings.model_tag,
                settings.expected_model_digest,
                counter.runtime_version,
                counter.template_hash,
            )
        ):
            raise ValueError("stale counter qualification")
        if counter.readiness_scope is not None:
            from research_assistant.qualification_deadlines import verify_counter_deadlines

            verify_counter_deadlines(result)
        return receipt
    except Exception:
        raise ModelError("agent_counter_not_qualified") from None


async def smoke_agent_counter(
    settings: Settings,
    base_profile: Path,
    profile: Path,
    *,
    qualify: bool = False,
    transport: httpx.AsyncBaseTransport | None = None,
    description_variant: BoundDescriptionVariant | None = None,
    finish_view: FinishView = "full",
    finish_policy: SynthesisPolicy | None = None,
    readiness_scope: SingleReadinessScope | None = None,
) -> dict[str, object]:
    counter = AgentCounter(
        settings.data_dir,
        base_profile,
        profile,
        description_variant=description_variant,
        finish_view=finish_view,
        finish_policy=finish_policy,
        readiness_scope=readiness_scope,
    )
    try:
        qualified_directory = qualification_directory(settings, counter)
    except ValueError:
        raise ModelError("invalid_readiness_scope") from None
    if (counter.model_tag, counter.expected_digest) != (
        settings.model_tag,
        settings.expected_model_digest,
    ):
        raise ModelError("model_profile_mismatch")
    wires = counter_probe_wires(
        counter.model_tag,
        description_variant=description_variant.record if description_variant else None,
        finish_view=finish_view,
        finish_policy=finish_policy,
    )
    estimates = {name: counter.estimate(wire) for name, wire in wires.items()}
    now = datetime.now(UTC)
    run_id = uuid4().hex
    root = (
        readiness_experiment_root(counter.synthesis_binding, counter.readiness_scope)
        if counter.synthesis_binding
        else finish_experiment_root(counter.finish_binding)
    )
    directory = root / "agent-counter-smoke" / run_id
    claim_readiness_phase(
        settings,
        counter.synthesis_binding,
        counter.readiness_scope,
        "counter",
        str(directory / "result.json"),
    )
    corpus_id = "counter-corpus:" + run_id
    text = "Public synthetic counter fixture only; no research evidence."
    source = SourceSnapshot(
        source_id="counter-source:1",
        paper_id="counter-paper:1",
        version_id="v1",
        source_type="metadata",
        acquired_at=now,
        status="stored",
        content_hash=text_sha256(text),
        byte_count=len(text.encode()),
        parser_version="public-counter-v1",
        section_coverage=("metadata",),
    )
    manifest = CorpusManifest(
        corpus_id=corpus_id,
        created_at=now,
        cutoff_date=now.date(),
        topic=text,
        papers=(
            PaperRecord(
                paper_id=source.paper_id,
                version_id="v1",
                title=text,
                source_ids=(source.source_id,),
            ),
        ),
        sources=(source,),
        parser_versions=("public-counter-v1",),
        configuration_hash=counter.profile_hash,
    )
    migrate(directory / "state.sqlite3")
    store = Store(directory / "state.sqlite3")
    store.publish_corpus(manifest, (), lambda _: text.encode())
    task = TaskRecord(
        task_id="counter-task:" + run_id,
        owner_id="local-agent-counter",
        request=ResearchRequest(question=text, corpus_id=corpus_id),
        limits=RootLimits(max_model_calls=len(wires), max_output_tokens=128 * len(wires)),
        created_at=now,
        deadline_at=now + timedelta(seconds=120),
        configuration_hash=counter.profile_hash,
    )
    store.create_task(task)
    store.transition_task(task.task_id, task.owner_id, "running")
    ledger = BudgetLedger(store)
    adapter = ModelAdapter(settings, counter=counter, transport=transport, qualification_mode=True)
    probes: list[dict[str, object]] = [
        {"name": name, "status": "not_started", "estimate": estimates[name].model_dump(mode="json")}
        for name in wires
    ]
    report: dict[str, object] = {
        "purpose": "counter_protocol_only_not_native_capability_or_quality",
        "status": "planned",
        "task_id": task.task_id,
        "counter": counter.name,
        "counter_profile_hash": counter.profile_hash,
        "tool_schema_hash": counter.tool_schema_hash,
        "code_hash": package_hash(),
        "lock_hash": lock_hash(),
        "probe_plan_hash": text_sha256(json.dumps(wires, sort_keys=True)),
        "probes": probes,
        "record": str(directory / "result.json"),
        "counting_exact": False,
        "qualification_saved": False,
    }

    if description_variant is not None:
        report["description_variant_hash"] = description_variant.identity_hash
    report.update(finish_result(counter.finish_binding))
    report.update(synthesis_result(counter.synthesis_binding))
    report.update(readiness_result(counter.readiness_scope, binding=counter.synthesis_binding))

    def persist() -> None:
        report["usage"] = ledger.usage(task.task_id, task.owner_id).model_dump(mode="json")
        _write_atomic(
            directory / "result.json", json.dumps(report, sort_keys=True, allow_nan=False).encode()
        )

    persist()
    identities: list[ModelIdentity] = []
    cancelled = False
    for index, (name, wire) in enumerate(wires.items()):
        operation = f"counter:{run_id}:{index}"
        estimate = estimates[name]
        _write_atomic(directory / f"{name}.wire.json", wire.encode(), immutable=True)
        reserved = False
        actual_input: int | None = 0
        actual_output: int | None = 0
        outcome: Outcome = "fatal_error"
        start = time.monotonic()
        try:
            counter.validate_assets()
            if package_hash() != report["code_hash"] or lock_hash() != report["lock_hash"]:
                raise ModelError("code_changed_restart_required")
            if counter.count(wire) != estimate.estimated_input:
                raise ModelError("agent_counter_changed")
            ledger.reserve(
                task.task_id,
                task.owner_id,
                operation,
                "model",
                input_tokens=estimate.estimated_input,
                output_tokens=128,
            )
            reserved = True
            probes[index].update(status="running", operation_id=operation)
            persist()
            timeout = min(90.0, ledger.remaining_seconds(task.task_id, task.owner_id))
            async with asyncio.timeout(timeout), adapter.client(timeout) as client:
                identity = await adapter.inspect_identity(client)
                if estimate.estimated_input + 128 > min(identity.context_tokens, 24000):
                    raise ModelError("agent_counter_context_exhausted")
                ledger.observe_model_identity(task.task_id, task.owner_id, operation, identity)
                ledger.remaining_seconds(task.task_id, task.owner_id)
                actual_input = actual_output = None
                response = await adapter._json(client, "POST", "/api/chat", wire=wire)
                raw_in, raw_out = response.get("prompt_eval_count"), response.get("eval_count")
                actual_input = raw_in if type(raw_in) is int and raw_in >= 0 else None
                actual_output = raw_out if type(raw_out) is int and raw_out >= 0 else None
                if actual_input is None or actual_output is None or actual_input == 0:
                    raise ModelError("model_usage_unavailable")
                if actual_input > estimate.estimated_input:
                    raise ModelError("agent_counter_underestimated")
                if actual_output > 128:
                    raise ModelError("model_output_overrun")
                if (
                    response.get("model") != counter.model_tag
                    or response.get("done") is not True
                    or response.get("done_reason") != "stop"
                ):
                    raise ModelError("invalid_model_completion")
                message = response.get("message")
                if (
                    not isinstance(message, dict)
                    or message.get("role") != "assistant"
                    or not isinstance(message.get("content"), str)
                ):
                    raise ModelError("invalid_model_message")
                if message.get("thinking") or message.get("reasoning_content"):
                    raise ModelError("unexpected_model_channel")
                calls = message.get("tool_calls", [])
                if not isinstance(calls, list) or len(calls) > 6:
                    raise ModelError("invalid_model_message")
                ledger.remaining_seconds(task.task_id, task.owner_id)
                adapter._tag(await adapter._json(client, "GET", "/api/tags"))
                counter.validate_assets()
                if package_hash() != report["code_hash"] or lock_hash() != report["lock_hash"]:
                    raise ModelError("code_changed_restart_required")
                identities.append(identity)
                probes[index].update(
                    status="passed",
                    identity=identity.model_dump(mode="json"),
                    public_response_hash=text_sha256(
                        json.dumps(
                            {"content": message["content"], "tool_calls": calls}, sort_keys=True
                        )
                    ),
                    native_decision_assessed=False,
                )
                outcome = "ok"
        except asyncio.CancelledError:
            cancelled = True
            probes[index].update(status="cancelled", error="cancelled")
        except (ModelError, BudgetError) as error:
            probes[index].update(status="failed", error=error.code)
            outcome = (
                "retryable_error"
                if isinstance(error, ModelError) and error.retryable
                else "fatal_error"
            )
        except TimeoutError:
            probes[index].update(status="failed", error="model_timeout")
            outcome = "retryable_error"
        finally:
            if reserved:
                try:
                    ledger.reconcile(
                        task.task_id,
                        task.owner_id,
                        operation,
                        actual_input=actual_input,
                        actual_output=actual_output,
                        outcome=outcome,
                    )
                except BudgetError as error:
                    probes[index].update(status="failed", reconciliation_error=error.code)
                if probes[index]["status"] == "passed":
                    try:
                        ledger.remaining_seconds(task.task_id, task.owner_id)
                    except BudgetError as error:
                        probes[index].update(status="failed", error=error.code)
            probes[index].update(
                actual_input=actual_input,
                actual_output=actual_output,
                duration_seconds=time.monotonic() - start,
            )
            persist()
        if probes[index]["status"] != "passed":
            break
    passed = (
        all(probe["status"] == "passed" for probe in probes)
        and len({identity.model_dump_json() for identity in identities}) == 1
        and ledger.usage(task.task_id, task.owner_id).unresolved == 0
    )
    current = store.get_task(task.task_id, task.owner_id)
    cancelled = cancelled or current.status == "cancelled"
    passed = passed and not cancelled
    if current.status in ACTIVE:
        try:
            store.transition_task(
                task.task_id,
                task.owner_id,
                "cancelled" if cancelled else "partial" if passed else "failed",
                code="counter_probe_only" if passed else "counter_probe_failed",
                requires_active_deadline=passed,
            )
        except StorageError as error:
            if not passed:
                raise
            passed = False
            probes[-1].update(status="failed", error=error.code)
            current = store.get_task(task.task_id, task.owner_id)
            cancelled = current.status == "cancelled"
            if current.status in ACTIVE:
                store.transition_task(task.task_id, task.owner_id, "failed", code=error.code)
    report.update(
        status="cancelled" if cancelled else "passed" if passed else "failed",
        qualification_saved=passed and qualify,
    )
    persist()
    if qualify:
        result_bytes = (directory / "result.json").read_bytes()
        result_hash = text_sha256(result_bytes.decode())
        _write_atomic(
            qualified_directory / "agent-counter-results" / f"{result_hash}.json",
            result_bytes,
            immutable=True,
        )
        receipt = CounterQualification(
            checked_at=datetime.now(UTC),
            identity=identities[0] if identities else None,
            counter_profile_hash=counter.profile_hash,
            tool_schema_hash=counter.tool_schema_hash,
            probe_plan_hash=str(report["probe_plan_hash"]),
            code_hash=str(report["code_hash"]),
            lock_hash=str(report["lock_hash"]),
            probe_count=sum(probe["status"] == "passed" for probe in probes),
            passed=passed,
            result_hash=result_hash,
        )
        body = canonical_json(receipt).encode()
        _write_atomic(
            qualified_directory / "agent-counter" / f"{text_sha256(body.decode())}.json",
            body,
            immutable=True,
        )
        _write_atomic(qualified_directory / "agent-counter-active.json", body)
    return report
