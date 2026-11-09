"""Task-only public checkpoints; no generic object deserialization or implicit provisioning."""

import json
from importlib.metadata import version
from typing import TYPE_CHECKING, Any, Literal

from langchain_core.messages import AIMessage, AnyMessage, HumanMessage, ToolMessage
from pydantic import Field, model_validator

from research_assistant.acquisition import _write_atomic
from research_assistant.adapters.model import ProviderFailure
from research_assistant.adapters.sources import SourceError
from research_assistant.agent_capabilities import _Assistant
from research_assistant.agent_evidence import (
    InvestigationResult,
    SuppliedTool,
    inventory,
    user_content,
    verify_trace,
)
from research_assistant.agent_tokens import CountEstimate
from research_assistant.agent_variants import DescriptionVariantRecord
from research_assistant.budgets import BudgetLedger, Reservation
from research_assistant.comparison_runtime import (
    agent_synthesis_binding_for_calls as synthesis_binding_for_calls,
)
from research_assistant.comparison_runtime import (
    agent_synthesis_call_view as synthesis_call_view,
)
from research_assistant.conditional_description import ConditionalDescriptionBinding
from research_assistant.contracts import (
    Identifier,
    Record,
    ResearchRequest,
    Sha256,
    SourceSnapshot,
    TaskRecord,
    canonical_json,
    text_sha256,
)
from research_assistant.corpus import source_reader
from research_assistant.evidence import EvidenceError, ModelComparison
from research_assistant.finish_policies import (
    SynthesisFinishBinding,
)
from research_assistant.finish_schemas import (
    FinishSchemaBinding,
    FinishView,
    finish_binding_for_calls,
    validate_finish_arguments,
)
from research_assistant.research_tools import ARGUMENT_SCHEMAS, normalized_result
from research_assistant.runtime_readiness import publish_task_readiness
from research_assistant.storage import ACTIVE, StorageError, _root
from research_assistant.tracing import record_schema_hash

if TYPE_CHECKING:
    from research_assistant.investigate import InvestigationRunner


class Decision(Record):
    name: Identifier
    args: dict[str, Any]
    id: Identifier
    type: Literal["tool_call"] = "tool_call"


class SavedCall(Record):
    operation_id: Identifier | None
    chat_started: bool
    wire_json: str = Field(max_length=1_048_576)
    estimate: CountEstimate
    synthesis_only: bool
    actual_input: int | None = Field(ge=0)
    actual_output: int | None = Field(ge=0)
    sdk_request_hash: Sha256 | None
    sdk_matches: bool
    public_response: _Assistant | None
    provider_failure: ProviderFailure | None = None
    decision: tuple[Decision, ...] | None = Field(default=None, max_length=6)
    description_variant: DescriptionVariantRecord | None = None
    finish_binding: FinishSchemaBinding | None = None
    synthesis_finish_binding: SynthesisFinishBinding | None = None
    conditional_description_binding: ConditionalDescriptionBinding | None = None

    @model_validator(mode="after")
    def finish_identity(self) -> "SavedCall":
        conditional = self.conditional_description_binding or self.synthesis_finish_binding
        if (
            self.conditional_description_binding is not None
            and self.synthesis_finish_binding is not None
        ):
            raise ValueError("mixed_comparison_description_bindings")
        if conditional is not None:
            if (
                self.description_variant is not None
                or self.finish_binding is not None
                or self.estimate.counter_profile_hash != conditional.profile_hash
            ):
                raise ValueError("synthesis_profile_identity")
            view = synthesis_call_view(conditional, self.wire_json, self.synthesis_only)
            if self.sdk_matches and self.public_response is not None:
                calls = self.public_response.tool_calls
                if any(c.function.name == "ModelComparison" for c in calls) and len(calls) != 1:
                    raise ValueError("mixed_conditional_finish")
                for call in calls:
                    if call.function.name == "ModelComparison":
                        validate_finish_arguments(call.function.arguments, view)
        binding = self.finish_binding
        if binding is not None:
            if (
                self.description_variant is not None
                or self.estimate.counter_profile_hash != binding.profile_hash
            ):
                raise ValueError("finish_profile_identity")
            if self.sdk_matches and self.public_response is not None:
                for call in self.public_response.tool_calls:
                    if call.function.name == "ModelComparison":
                        validate_finish_arguments(call.function.arguments, binding.view)
        return self

    @property
    def finish_view(self) -> FinishView:
        conditional = self.conditional_description_binding or self.synthesis_finish_binding
        if conditional is not None:
            return conditional.synthesis_view if self.synthesis_only else "full"
        return self.finish_binding.view if self.finish_binding is not None else "full"


class InvestigationCheckpoint(Record):
    schema_version: Literal["single-checkpoint-v1"] = "single-checkpoint-v1"
    task_id: Identifier
    owner_id: Identifier
    root_hash: Sha256
    code_hash: Sha256
    lock_hash: Sha256 | None
    schema_hash: Sha256
    runtime_hash: Sha256
    profile_hash: Sha256
    policy_hash: Sha256
    corpus_hash: Sha256
    reservations_hash: Sha256
    terminal: bool
    result: InvestigationResult


def runtime_hash() -> str:
    return text_sha256(
        json.dumps(
            {
                name: version(name)
                for name in (
                    "langchain",
                    "langchain-core",
                    "langchain-ollama",
                    "langgraph",
                    "ollama",
                )
            },
            sort_keys=True,
        )
    )


def reservation_hash(records: tuple[Reservation, ...]) -> str:
    return text_sha256(
        json.dumps(
            [r.model_dump(mode="json") for r in sorted(records, key=lambda r: r.operation_id)],
            sort_keys=True,
            ensure_ascii=False,
            separators=(",", ":"),
        )
    )


def history(
    result: InvestigationResult, task: TaskRecord
) -> tuple[list[AnyMessage], list[dict[str, Any]]]:
    return history_for_request(result, task.request)


def history_for_request(
    result: InvestigationResult, request: ResearchRequest
) -> tuple[list[AnyMessage], list[dict[str, Any]]]:
    """Rebuild only validated public messages; missing tools must form the last group's suffix."""
    messages: list[AnyMessage] = [HumanMessage(content=user_content(request))]
    finish_binding_for_calls(result.calls)
    synthesis_binding_for_calls(result.calls)
    tools = [SuppliedTool.model_validate_json(json.dumps(t)) for t in result.tools]
    consumed, seen = 0, set()
    pending: list[dict[str, Any]] = []
    for raw in result.calls:
        call = SavedCall.model_validate_json(json.dumps(raw))
        view = call.finish_view
        if not call.sdk_matches:
            if result.stop_code is None:
                raise ValueError("unaccepted continuation")
            continue
        public, decisions = call.public_response, call.decision
        if (
            not call.chat_started
            or call.actual_input is None
            or call.actual_input <= 0
            or call.actual_output is None
            or public is None
            or public.content
            or not decisions
            or len(decisions) != len(public.tool_calls)
            or pending
        ):
            raise ValueError("decision identity")
        for decision, observed in zip(decisions, public.tool_calls, strict=True):
            schema = (
                ModelComparison
                if decision.name == "ModelComparison"
                else ARGUMENT_SCHEMAS.get(decision.name)
            )
            if schema is None or decision.id in seen or decision.name != observed.function.name:
                raise ValueError("decision authority")
            expected = (
                validate_finish_arguments(decision.args, view)
                if decision.name == "ModelComparison"
                else schema.model_validate_json(json.dumps(decision.args))
            )
            actual = (
                validate_finish_arguments(observed.function.arguments, view)
                if decision.name == "ModelComparison"
                else schema.model_validate_json(json.dumps(observed.function.arguments))
            )
            if canonical_json(expected) != canonical_json(actual):
                raise ValueError("changed arguments")
            seen.add(decision.id)
        if any(d.name == "ModelComparison" for d in decisions):
            if len(decisions) != 1 or result.finish != validate_finish_arguments(
                decisions[0].args, view
            ):
                raise ValueError("finish identity")
            continue
        messages.append(AIMessage(content="", tool_calls=[d.model_dump() for d in decisions]))
        for decision in decisions:
            if consumed < len(tools) and tools[consumed].call_id == decision.id:
                if pending:
                    raise ValueError("nonprefix results")
                tool = tools[consumed]
                consumed += 1
                if tool.name != decision.name or canonical_json(
                    ARGUMENT_SCHEMAS[tool.name].model_validate_json(json.dumps(tool.arguments))
                ) != canonical_json(
                    ARGUMENT_SCHEMAS[tool.name].model_validate_json(json.dumps(decision.args))
                ):
                    raise ValueError("result authority")
                content = json.dumps(
                    normalized_result(tool.result),
                    ensure_ascii=False,
                    allow_nan=False,
                    separators=(",", ":"),
                )
                messages.append(
                    ToolMessage(
                        content=content.replace("<", "\\u003c").replace(">", "\\u003e"),
                        name=tool.name,
                        tool_call_id=tool.call_id,
                    )
                )
            else:
                pending.append(decision.model_dump())
    if consumed != len(tools):
        raise ValueError("orphan result")
    return messages, pending


class AgentState:
    def __init__(self, runner: "InvestigationRunner"):
        self.runner = runner

    def _reservations(self, task: TaskRecord) -> tuple[str, tuple[Reservation, ...]]:
        book = BudgetLedger(self.runner.store)
        with self.runner.store.transaction() as connection:
            records = book._reservations(connection, task.task_id)
        return reservation_hash(records), records

    def _validate(
        self, task: TaskRecord, checkpoint: InvestigationCheckpoint, *, sources: bool
    ) -> None:
        runner = self.runner
        manifest = runner.store.get_manifest(task.request.corpus_id)
        digest, records = self._reservations(task)
        if checkpoint.reservations_hash != digest or checkpoint.result.usage != BudgetLedger(
            runner.store
        ).usage(task.task_id, task.owner_id):
            raise StorageError("agent_checkpoint_unmatched_usage")
        try:
            for call in checkpoint.result.calls:
                saved = SavedCall.model_validate_json(json.dumps(call))
                expected_variant = (
                    runner.counter.description_variant.record
                    if runner.counter.description_variant
                    else None
                )
                if saved.description_variant != expected_variant:
                    raise ValueError("description binding differs")
                if saved.finish_binding != runner.counter.finish_binding:
                    raise ValueError("finish binding differs")
                if (
                    saved.conditional_description_binding or saved.synthesis_finish_binding
                ) != runner.counter.synthesis_binding:
                    raise ValueError("synthesis binding differs")
                if call.get("sdk_matches"):
                    reserved = next(
                        (r for r in records if r.operation_id == call.get("operation_id")), None
                    )
                    if (
                        reserved is None
                        or reserved.kind != "model"
                        or reserved.state != "settled"
                        or reserved.outcome != "ok"
                        or reserved.overrun
                        or reserved.model_identity is None
                    ):
                        raise ValueError("unproven accepted dispatch")
            if checkpoint.result.task_id != task.task_id:
                raise ValueError()
            verify_trace(checkpoint.result, task, manifest, records)
            covered = {c.get("operation_id") for c in checkpoint.result.calls} | {
                t["result"]["operation_id"] for t in checkpoint.result.tools
            }
            if any(r.operation_id not in covered for r in records):
                raise ValueError("unrecorded dispatch")
            if not checkpoint.terminal and (
                checkpoint.result.stop_code
                or checkpoint.result.finish
                or any(r.state != "settled" for r in records)
            ):
                raise ValueError("nonterminal uncertain state")
            if checkpoint.result.stop_code is None:
                history(checkpoint.result, task)
            if sources:
                original = source_reader(runner.settings.data_dir, manifest)
                cache: dict[str, bytes] = {}

                def reader(source: SourceSnapshot) -> bytes:
                    if source.source_id not in cache:
                        cache[source.source_id] = original(source)
                    return cache[source.source_id]

                for p in inventory(checkpoint.result, manifest)[1]:
                    if runner.store.get_passage(manifest.corpus_id, p.passage_id, reader) != p:
                        raise ValueError("source changed")
        except (ValueError, TypeError, KeyError, EvidenceError, SourceError):
            raise StorageError("agent_checkpoint_integrity") from None

    def save(
        self, task: TaskRecord, result: InvestigationResult, *, terminal: bool = False
    ) -> None:
        runner = self.runner
        current = runner.store.get_task(task.task_id, task.owner_id)
        checkpoint = InvestigationCheckpoint(
            task_id=task.task_id,
            owner_id=task.owner_id,
            root_hash=text_sha256(_root(current)),
            code_hash=runner.code_hash,
            lock_hash=runner.lock_hash,
            schema_hash=record_schema_hash(InvestigationCheckpoint),
            runtime_hash=runtime_hash(),
            profile_hash=runner.counter.profile_hash,
            policy_hash=runner.policy_hash,
            corpus_hash=text_sha256(
                canonical_json(runner.store.get_manifest(task.request.corpus_id))
            ),
            reservations_hash=self._reservations(task)[0],
            terminal=terminal,
            result=result,
        )
        self._validate(current, checkpoint, sources=False)
        body = canonical_json(checkpoint)
        if len(body.encode()) > 8 * 1024 * 1024:
            raise StorageError("agent_checkpoint_capacity")
        digest = text_sha256(body)

        def publish() -> None:
            try:
                publish_task_readiness(
                    runner.settings.data_dir, current, runner.task_readiness(current)
                )
            except ValueError:
                raise StorageError("agent_readiness_scope_integrity") from None
            _write_atomic(runner._object(task.task_id, digest), body.encode(), immutable=True)

        runner.store.save_checkpoint(
            task.task_id,
            task.owner_id,
            digest,
            publish,
        )

    def load(self, task: TaskRecord) -> InvestigationCheckpoint:
        runner = self.runner
        if task.status not in ACTIVE or task.status == "queued":
            raise StorageError("task_inactive")
        if task.checkpoint_hash is None:
            raise StorageError("checkpoint_unavailable")
        try:
            checkpoint = InvestigationCheckpoint.model_validate_json(
                runner._read_object(task.task_id, task.checkpoint_hash)
            )
        except (ValueError, TypeError):
            raise StorageError("checkpoint_incompatible") from None
        if (
            (task.request.mode, task.workflow_version) != ("single", runner.workflow_version)
            or checkpoint.task_id != task.task_id
            or checkpoint.owner_id != task.owner_id
            or checkpoint.root_hash != text_sha256(_root(task))
            or checkpoint.code_hash != runner.code_hash
            or checkpoint.lock_hash != runner.lock_hash
            or checkpoint.schema_hash != record_schema_hash(InvestigationCheckpoint)
            or checkpoint.runtime_hash != runtime_hash()
            or checkpoint.profile_hash != runner.counter.profile_hash
            or checkpoint.policy_hash != runner.policy_hash
            or checkpoint.corpus_hash
            != text_sha256(canonical_json(runner.store.get_manifest(task.request.corpus_id)))
            or task.configuration_hash != runner.configuration_hash(task.limits)
            or checkpoint.result.evidence_kind
            != ("fixture" if runner.transport is not None else "actual_local_model")
        ):
            raise StorageError("checkpoint_incompatible")
        runner.check_task_readiness(task)
        runner.counter.validate_assets()
        if not checkpoint.terminal:
            BudgetLedger(runner.store).remaining_seconds(task.task_id, task.owner_id)
        self._validate(task, checkpoint, sources=True)
        return checkpoint
