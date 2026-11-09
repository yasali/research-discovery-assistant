"""Passive native-history evidence binding and structural validation; no model dispatch."""

import json
from typing import TYPE_CHECKING, Any, Literal

from pydantic import Field, model_validator

from research_assistant.acquisition import _json_object, _reject_constant
from research_assistant.adapters.model import ProviderFailure
from research_assistant.agent_tokens import CountEstimate
from research_assistant.budgets import BudgetUsage, Reservation
from research_assistant.comparison_runtime import (
    agent_synthesis_binding_for_calls as synthesis_binding_for_calls,
)
from research_assistant.comparison_runtime import (
    agent_synthesis_binding_from_runtime as synthesis_binding_from_runtime,
)
from research_assistant.comparison_runtime import (
    agent_synthesis_call_view as synthesis_call_view,
)
from research_assistant.contracts import (
    CorpusManifest,
    Identifier,
    PaperRecord,
    Passage,
    Record,
    ResearchReport,
    ResearchRequest,
    Sha256,
    TaskRecord,
    canonical_json,
    text_sha256,
)
from research_assistant.evidence import (
    EvidenceError,
    ModelComparison,
    ValidatedComparison,
    _gaps,
    _member,
    validate_supplied_comparison,
)
from research_assistant.finish_schemas import (
    binding_from_runtime,
    finish_binding_for_calls,
    finish_schema,
    validate_finish_arguments,
)
from research_assistant.research_tools import (
    ARGUMENT_SCHEMAS,
    PAYLOAD_SCHEMAS,
    PaperPayload,
    PaperSearchPayload,
    PassagePayload,
    PassageSearchPayload,
    ResearchToolResult,
    TextAccessPayload,
    normalized_result,
)

if TYPE_CHECKING:
    from research_assistant.tracing import PortableRunBundle, RunProvenance


def user_content(request: ResearchRequest) -> str:
    return canonical_json(request).replace("<", "\\u003c").replace(">", "\\u003e")


class SuppliedTool(Record):
    call_id: Identifier
    name: Literal[
        "search_papers", "get_paper", "search_passages", "read_passage", "fetch_permitted_text"
    ]
    arguments: dict[str, Any]
    result: ResearchToolResult

    @model_validator(mode="after")
    def result_shape(self) -> "SuppliedTool":
        args = ARGUMENT_SCHEMAS[self.name].model_validate_json(json.dumps(self.arguments))
        payload = self.result.payload
        if payload is not None and not isinstance(payload, PAYLOAD_SCHEMAS[self.name]):
            raise ValueError("wrong tool payload")
        selected: tuple[Passage, ...] = (
            payload.passages
            if isinstance(payload, PassageSearchPayload)
            else (payload.passage,)
            if isinstance(payload, PassagePayload)
            else ()
        )
        if self.result.provenance != tuple(p.passage_id for p in selected):
            raise ValueError("tool provenance differs")
        if isinstance(payload, PaperPayload) and payload.paper.paper_id != getattr(
            args, "paper_id", None
        ):
            raise ValueError("wrong paper result")
        if isinstance(payload, TextAccessPayload) and payload.paper_id != getattr(
            args, "paper_id", None
        ):
            raise ValueError("wrong access result")
        if isinstance(payload, PassagePayload) and payload.passage.passage_id != getattr(
            args, "passage_id", None
        ):
            raise ValueError("wrong passage result")
        if isinstance(payload, PassageSearchPayload) and any(
            p.paper_id not in getattr(args, "paper_ids", ()) for p in selected
        ):
            raise ValueError("wrong passage search result")
        return self


def _scope(tools: tuple[SuppliedTool, ...]) -> tuple[tuple[str, ...], tuple[Passage, ...]]:
    papers: dict[str, None] = {}
    passages: dict[str, Passage] = {}
    for tool in tools:
        payload = tool.result.payload
        selected: tuple[Passage, ...] = ()
        if isinstance(payload, PaperPayload):
            papers[payload.paper.paper_id] = None
        elif isinstance(payload, PaperSearchPayload):
            for hit in payload.papers:
                papers[hit.paper.paper_id] = None
        elif isinstance(payload, TextAccessPayload):
            papers[payload.paper_id] = None
        elif isinstance(payload, PassagePayload):
            selected = (payload.passage,)
        elif isinstance(payload, PassageSearchPayload):
            selected = payload.passages
        for passage in selected:
            papers[passage.paper_id] = None
            if passage.passage_id in passages and passages[passage.passage_id] != passage:
                raise ValueError("conflicting supplied passage")
            passages[passage.passage_id] = passage
    return tuple(papers), tuple(passages.values())


class AgentEvidencePacket(Record):
    schema_version: Literal["agent-evidence-v1"] = "agent-evidence-v1"
    task_id: Identifier
    operation_id: Identifier
    producer_id: Identifier
    request: ResearchRequest
    corpus_hash: Sha256
    wire_json: str = Field(max_length=1_048_576)
    prompt_hash: Sha256
    tools: tuple[SuppliedTool, ...] = Field(max_length=12)
    paper_ids: tuple[Identifier, ...] = Field(max_length=10)
    passages: tuple[Passage, ...] = Field(max_length=100)

    @model_validator(mode="after")
    def exact_scope(self) -> "AgentEvidencePacket":
        if (
            self.prompt_hash != text_sha256(self.wire_json)
            or self.producer_id != "model:" + self.operation_id
        ):
            raise ValueError("producer/wire binding")
        body = json.loads(
            self.wire_json, object_pairs_hook=_json_object, parse_constant=_reject_constant
        )
        messages = body["messages"]
        if self.request.mode != "single" or messages[1] != {
            "role": "user",
            "content": user_content(self.request),
        }:
            raise ValueError("request binding")
        if (
            messages[0].get("role") != "system"
            or body.get("stream") is not False
            or body.get("think") is not False
        ):
            raise ValueError("native history framing")
        pending: list[dict[str, Any]] = []
        supplied = iter(self.tools)
        for message in messages[2:]:
            if message["role"] == "assistant":
                if pending:
                    raise ValueError("incomplete group")
                pending = list(message.get("tool_calls", ()))
            elif message["role"] == "tool":
                if not pending:
                    raise ValueError("uncorrelated result")
                call = pending.pop(0)
                tool = next(supplied, None)
                if (
                    tool is None
                    or call.get("id") != tool.call_id
                    or call["function"]["name"] != tool.name
                    or message.get("tool_name") != tool.name
                ):
                    raise ValueError("tool correlation")
                schema = ARGUMENT_SCHEMAS[tool.name]
                expected = canonical_json(schema.model_validate_json(json.dumps(tool.arguments)))
                if (
                    canonical_json(
                        schema.model_validate_json(json.dumps(call["function"]["arguments"]))
                    )
                    != expected
                ):
                    raise ValueError("tool arguments changed")
                if (
                    json.loads(message["content"]) != normalized_result(tool.result)
                    or tool.result.corpus_id != self.request.corpus_id
                ):
                    raise ValueError("tool result changed")
            else:
                raise ValueError("unexpected history")
        if (
            pending
            or next(supplied, None) is not None
            or len({t.call_id for t in self.tools}) != len(self.tools)
        ):
            raise ValueError("incomplete supplied history")
        if (self.paper_ids, self.passages) != _scope(self.tools):
            raise ValueError("supplied scope changed")
        return self


def bind_agent_evidence(
    task_id: str,
    operation_id: str,
    request: ResearchRequest,
    manifest: CorpusManifest,
    wire: str,
    tools: list[dict[str, Any]],
) -> AgentEvidencePacket:
    by_id = {item["call_id"]: item for item in tools}
    ids = [
        call["id"]
        for m in json.loads(wire)["messages"]
        if m["role"] == "assistant"
        for call in m.get("tool_calls", ())
    ]
    selected = tuple(SuppliedTool.model_validate_json(json.dumps(by_id[key])) for key in ids)
    papers, passages = _scope(selected)
    packet = AgentEvidencePacket(
        task_id=task_id,
        operation_id=operation_id,
        producer_id="model:" + operation_id,
        request=request,
        corpus_hash=text_sha256(canonical_json(manifest)),
        wire_json=wire,
        prompt_hash=text_sha256(wire),
        tools=selected,
        paper_ids=papers,
        passages=passages,
    )
    packet_context(packet, manifest)
    return packet


def packet_context(
    packet: AgentEvidencePacket, manifest: CorpusManifest
) -> tuple[PaperRecord, ...]:
    if packet.request.corpus_id != manifest.corpus_id or packet.corpus_hash != text_sha256(
        canonical_json(manifest)
    ):
        raise EvidenceError("wrong_corpus")
    registered = {p.paper_id: p for p in manifest.papers}
    if any(p not in registered for p in packet.paper_ids):
        raise EvidenceError("wrong_paper_version")
    for tool in packet.tools:
        payload = tool.result.payload
        if (
            isinstance(payload, PaperPayload)
            and registered.get(payload.paper.paper_id) != payload.paper
        ):
            raise EvidenceError("unregistered_evidence")
        if isinstance(payload, PaperSearchPayload) and any(
            registered.get(h.paper.paper_id) != h.paper for h in payload.papers
        ):
            raise EvidenceError("unregistered_evidence")
        if isinstance(payload, TextAccessPayload) and any(
            s not in manifest.sources or s.paper_id != payload.paper_id for s in payload.sources
        ):
            raise EvidenceError("unregistered_evidence")
    for passage in packet.passages:
        _member(passage, manifest, set(packet.paper_ids))
    return tuple(registered[p] for p in packet.paper_ids)


def validate_agent_comparison(
    comparison: ModelComparison, packet: AgentEvidencePacket, manifest: CorpusManifest
) -> ValidatedComparison:
    packet = AgentEvidencePacket.model_validate(packet)
    papers = packet_context(packet, manifest)
    return validate_supplied_comparison(
        comparison,
        papers,
        packet.passages,
        _gaps(papers, packet.passages),
        packet.producer_id,
        manifest,
    )


class InvestigationResult(Record):
    schema_version: Literal["investigation-proposal-v1"] = "investigation-proposal-v1"
    purpose: Literal["unpublished_structural_proposal"] = "unpublished_structural_proposal"
    evidence_kind: Literal["fixture", "actual_local_model"]
    task_id: Identifier
    finish: ModelComparison | None
    stop_code: Identifier | None
    calls: tuple[dict[str, Any], ...] = Field(max_length=1000)
    tools: tuple[dict[str, Any], ...] = Field(max_length=1000)
    evidence_packets: tuple[AgentEvidencePacket, ...] = Field(default=(), max_length=1000)
    usage: BudgetUsage


def final_packet(result: InvestigationResult) -> AgentEvidencePacket:
    if result.finish is None or result.stop_code or not result.calls:
        raise EvidenceError("agent_finish_unbound")
    call = result.calls[-1]
    packet = next(
        (p for p in result.evidence_packets if p.operation_id == call.get("operation_id")), None
    )
    native = call.get("public_response", {}).get("tool_calls", ())
    if (
        packet is None
        or not call.get("sdk_matches")
        or packet.wire_json != call["wire_json"]
        or len(native) != 1
        or native[0]["function"]["name"] != "ModelComparison"
    ):
        raise EvidenceError("agent_finish_unbound")
    binding = finish_binding_for_calls(result.calls)
    conditional = synthesis_binding_for_calls(result.calls)
    view = (
        synthesis_call_view(conditional, call["wire_json"], call["synthesis_only"])
        if conditional is not None
        else binding.view
        if binding is not None
        else "full"
    )
    proposed = validate_finish_arguments(native[0]["function"]["arguments"], view)
    if proposed != result.finish:
        raise EvidenceError("agent_finish_unbound")
    return packet


def all_tools(result: InvestigationResult) -> tuple[SuppliedTool, ...]:
    return tuple(SuppliedTool.model_validate_json(json.dumps(t)) for t in result.tools)


def inventory(
    result: InvestigationResult, manifest: CorpusManifest
) -> tuple[tuple[str, ...], tuple[Passage, ...], bool]:
    ids, passages = _scope(all_tools(result))
    registered = {p.paper_id: p for p in manifest.papers}
    if any(p not in registered for p in ids):
        raise EvidenceError("unregistered_evidence")
    for passage in passages:
        _member(passage, manifest, set(ids))
    kept_ids = ids[:10]
    kept = tuple(p for p in passages if p.paper_id in kept_ids)[:100]
    return kept_ids, kept, len(kept_ids) != len(ids) or len(kept) != len(passages)


def report_content(
    result: InvestigationResult, manifest: CorpusManifest, error_override: str | None = None
) -> tuple[dict[str, Any], str, AgentEvidencePacket | None]:
    from research_assistant.contracts import Citation, PaperSelection

    error = error_override or result.stop_code
    packet = result.evidence_packets[-1] if result.evidence_packets else None
    checked = None
    if error is None and result.finish is not None:
        try:
            packet = final_packet(result)
            checked = validate_agent_comparison(result.finish, packet, manifest)
        except EvidenceError as rejected:
            error = rejected.code
    producer = "host:" + result.task_id
    if checked is not None and packet is not None:
        producer = packet.producer_id
        ids = packet.paper_ids
        citations = checked.citations
        gaps = checked.gaps
        fields = checked.comparison.model_dump()
        fields["status"] = (
            "completed" if checked.comparison.completeness == "complete" else "partial"
        )
        fields["error_code"] = None
    else:
        fatal = error in {"source_integrity", "source_unavailable", "agent_trace_integrity"}
        ids, kept, omitted = inventory(result, manifest) if not fatal else ((), (), False)
        sources = {s.source_id: s for s in manifest.sources}
        citations = tuple(
            Citation(
                passage_id=p.passage_id,
                corpus_id=p.corpus_id,
                paper_id=p.paper_id,
                version_id=p.version_id,
                source_id=p.source_id,
                source_type=p.source_type,
                locator=p.locator,
                text_hash=p.text_hash,
                excerpt=p.text,
                producer_id=producer,
                source_url=sources[p.source_id].origin_url,
            )
            for p in kept
        )
        gaps = (
            f"Synthesis unavailable: {error or 'insufficient_context'}. "
            "Retained excerpts are an evidence inventory, not generated conclusions.",
        )
        papers = tuple(p for p in manifest.papers if p.paper_id in ids)
        gaps += _gaps(papers, kept)
        if omitted:
            gaps += (
                "Evidence inventory is bounded to ten papers and 100 passages; "
                "additional results are omitted.",
            )
        fields = dict(
            status="failed" if fatal else "partial",
            completeness="insufficient",
            comparison_rows=(),
            findings=(),
            disagreements=(),
            error_code=error,
        )
    registered = {p.paper_id: p for p in manifest.papers}
    selections = tuple(
        PaperSelection(
            paper=registered[key],
            rank=i + 1,
            reason="Registered paper referenced by permitted tool results; "
            "structural verification only.",
            used_passage_ids=tuple(c.passage_id for c in citations if c.paper_id == key),
        )
        for i, key in enumerate(ids)
    )
    fields.update(papers=selections, citations=citations, gaps=gaps)
    return fields, producer, packet


def verify_trace(
    result: InvestigationResult,
    task: TaskRecord,
    manifest: CorpusManifest,
    reservations: tuple[Reservation, ...],
) -> None:
    _verify_trace_for_request(result, task, manifest, reservations, task.request)


def _verify_trace_for_request(
    result: InvestigationResult,
    task: TaskRecord,
    manifest: CorpusManifest,
    reservations: tuple[Reservation, ...],
    request: ResearchRequest,
) -> None:
    """Internal trace mechanics; delegated callers must first authenticate the assignment."""
    if result.task_id != task.task_id:
        raise EvidenceError("agent_trace_integrity")
    from research_assistant.agent_tokens import agent_tool_definitions
    from research_assistant.agent_variants import DescriptionVariantRecord

    try:
        declarations = [
            DescriptionVariantRecord.model_validate_json(json.dumps(c["description_variant"]))
            if c.get("description_variant") is not None
            else None
            for c in result.calls
        ]
        variant = declarations[0] if declarations else None
        if any(v != variant for v in declarations):
            raise ValueError("mixed description bindings")
        binding = finish_binding_for_calls(result.calls)
        conditional = synthesis_binding_for_calls(result.calls)
        registry = (
            agent_tool_definitions(finish_view=binding.view)
            if binding is not None
            else agent_tool_definitions(description_variant=variant)
        )
        if binding is not None or conditional is not None:
            from research_assistant.agent_state import SavedCall

            for raw in result.calls:
                SavedCall.model_validate_json(json.dumps(raw))
    except (ValueError, TypeError, KeyError):
        raise EvidenceError("agent_trace_integrity") from None
    by_id = {r.operation_id: r for r in reservations}
    by_packet = {p.operation_id: p for p in result.evidence_packets}
    if len(by_packet) != len(result.evidence_packets):
        raise EvidenceError("agent_trace_integrity")
    actual = []
    for call in result.calls:
        if call.get("provider_failure") is not None:
            try:
                failure = ProviderFailure.model_validate(call["provider_failure"])
                if (
                    failure.route == "/api/chat"
                    and failure.phase in {"chat", "validation"}
                    and (
                        not call.get("chat_started")
                        or failure.reported_input != call["actual_input"]
                        or failure.reported_output != call["actual_output"]
                    )
                ):
                    raise ValueError()
            except (ValueError, TypeError):
                raise EvidenceError("agent_trace_integrity") from None
        operation = call.get("operation_id")
        reserved = by_id.get(operation) if isinstance(operation, str) else None
        estimate = CountEstimate.model_validate_json(json.dumps(call["estimate"]))
        wire = call["wire_json"]
        body = json.loads(wire)
        if (
            conditional is not None
            and call.get("sdk_matches")
            and (
                reserved is None
                or reserved.kind != "model"
                or reserved.state != "settled"
                or reserved.outcome != "ok"
                or reserved.overrun
                or reserved.model_identity is None
                or not call.get("chat_started")
                or call["actual_input"] is None
                or call["actual_input"] <= 0
                or call["actual_output"] is None
            )
        ):
            raise EvidenceError("agent_trace_integrity")
        if (
            (conditional is None and body["tools"] not in (registry, registry[-1:]))
            or (
                conditional is not None
                and estimate.counter_profile_hash != conditional.profile_hash
            )
            or (
                binding is not None
                and (
                    estimate.counter_profile_hash != binding.profile_hash
                    or (
                        body.get("format") is not None
                        and body["format"] != finish_schema(binding.view)
                    )
                )
            )
            or (
                variant is not None
                and estimate.counter_profile_hash != variant.variant_profile_hash
            )
            or estimate.request_hash != text_sha256(wire)
            or estimate.wire_bytes != len(wire.encode())
            or estimate.message_count != len(body["messages"])
            or estimate.tool_schema_hash
            != text_sha256(
                json.dumps(body["tools"], sort_keys=True, ensure_ascii=False, separators=(",", ":"))
            )
        ):
            raise EvidenceError("agent_trace_integrity")
        if reserved is not None and (
            reserved.input_reserved != estimate.estimated_input
            or reserved.output_reserved != body["options"]["num_predict"]
        ):
            raise EvidenceError("agent_trace_integrity")
        if (
            conditional is not None
            and reserved is not None
            and reserved.model_identity is not None
            and body["model"] != reserved.model_identity.model_tag
        ):
            raise EvidenceError("agent_trace_integrity")
        if call.get("chat_started"):
            packet = by_packet.get(operation) if isinstance(operation, str) else None
            if (
                reserved is None
                or reserved.kind != "model"
                or packet is None
                or packet.task_id != task.task_id
                or packet.request != request
                or packet.wire_json != call["wire_json"]
                or packet.prompt_hash != call["estimate"]["request_hash"]
            ):
                raise EvidenceError("agent_trace_integrity")
            packet_context(packet, manifest)
            for supplied in packet.tools:
                source = by_id.get(supplied.result.operation_id)
                if source is not None and (
                    source.kind != "tool"
                    or source.state != "settled"
                    or source.reconciled_at is None
                    or reserved.created_at is None
                    or source.reconciled_at > reserved.created_at
                ):
                    raise EvidenceError("agent_trace_integrity")
            actual.append(operation)
        if reserved is not None and (
            reserved.kind != "model"
            or reserved.actual_input != call["actual_input"]
            or reserved.actual_output != call["actual_output"]
        ):
            raise EvidenceError("agent_trace_integrity")
    if actual != list(by_packet):
        raise EvidenceError("agent_trace_integrity")
    tool_records = all_tools(result)
    if len({t.call_id for t in tool_records}) != len(tool_records) or len(
        {t.result.operation_id for t in tool_records}
    ) != len(tool_records):
        raise EvidenceError("agent_trace_integrity")
    for tool in tool_records:
        if tool.result.corpus_id != request.corpus_id:
            raise EvidenceError("agent_trace_integrity")
        reserved = by_id.get(tool.result.operation_id)
        if tool.result.payload is not None and (
            reserved is None
            or reserved.kind != "tool"
            or reserved.state != "settled"
            or reserved.outcome != "ok"
        ):
            raise EvidenceError("agent_trace_integrity")
    inventory(result, manifest)


def verify_agent_bundle(
    bundle: "PortableRunBundle",
    report: ResearchReport,
    provenance: "RunProvenance",
    objects: dict[str, str],
) -> ResearchReport:
    from research_assistant.contracts import canonical_json

    if provenance.agent_trace_hash is None:
        raise EvidenceError("agent_trace_integrity")
    result = InvestigationResult.model_validate_json(objects[provenance.agent_trace_hash])
    verify_trace(result, bundle.task, bundle.corpus, bundle.reservations)
    try:
        from research_assistant.runtime_readiness import verify_runtime_readiness

        verify_runtime_readiness(
            provenance.host_runtime,
            bundle.task,
            code_hash=provenance.code_hash,
            lock_hash=provenance.lock_hash,
            profile_hash=provenance.counter_profile_hash,
            expected_model_tag=provenance.expected_model_tag,
            expected_model_digest=provenance.expected_model_digest,
        )
        binding = binding_from_runtime(provenance.host_runtime)
        conditional = synthesis_binding_from_runtime(provenance.host_runtime)
        if (
            (
                conditional is not None
                and (
                    binding is not None
                    or provenance.host_runtime.get("description_variant_hash") is not None
                )
            )
            or (result.calls and conditional != synthesis_binding_for_calls(result.calls))
            or (
                conditional is not None
                and provenance.counter_profile_hash != conditional.profile_hash
            )
        ):
            raise ValueError("synthesis_provenance_identity")
        if (result.calls and binding != finish_binding_for_calls(result.calls)) or (
            binding is not None and provenance.counter_profile_hash != binding.profile_hash
        ):
            raise ValueError("finish_provenance_identity")
    except (ValueError, TypeError, KeyError):
        raise EvidenceError("agent_trace_integrity") from None
    if result.calls:
        from research_assistant.agent_variants import DescriptionVariantRecord

        declared = result.calls[0].get("description_variant")
        variant = (
            DescriptionVariantRecord.model_validate_json(json.dumps(declared)) if declared else None
        )
        if provenance.host_runtime.get("description_variant_hash") != (
            variant.identity_hash if variant else None
        ) or (
            variant is not None and provenance.counter_profile_hash != variant.variant_profile_hash
        ):
            raise EvidenceError("agent_trace_integrity")
    if result.usage != bundle.journal_usage or provenance.usage != bundle.journal_usage:
        raise EvidenceError("agent_trace_integrity")
    natural, _, _ = report_content(result, bundle.corpus)
    if report.error_code != natural["error_code"] and report.error_code not in {
        "source_integrity",
        "source_unavailable",
        "deadline_exhausted",
    }:
        raise EvidenceError("agent_trace_integrity")
    fields, producer, packet = report_content(result, bundle.corpus, report.error_code)
    expected_ids = (
        tuple(p.passage_id for p in packet.passages)
        if packet is not None and not producer.startswith("host:")
        else tuple(c.passage_id for c in fields["citations"])
    )
    if producer != provenance.producer_id or expected_ids != provenance.supplied_evidence_ids:
        raise EvidenceError("agent_trace_integrity")
    expected_report = ResearchReport(
        task_id=bundle.task.task_id,
        corpus_id=bundle.corpus.corpus_id,
        trace_id=provenance.trace_id,
        corpus_date=bundle.corpus.created_at.date(),
        run_manifest_hash=report.run_manifest_hash,
        **fields,
    )
    if report != expected_report:
        raise EvidenceError("agent_trace_integrity")
    required = {bundle.task.report_hash, bundle.task.manifest_hash, provenance.agent_trace_hash}
    if bundle.task.checkpoint_hash is not None:
        from research_assistant.agent_state import (
            InvestigationCheckpoint,
            SavedCall,
            reservation_hash,
        )
        from research_assistant.storage import _root
        from research_assistant.tracing import record_schema_hash

        checkpoint = InvestigationCheckpoint.model_validate_json(
            objects[bundle.task.checkpoint_hash]
        )
        try:
            for call in checkpoint.result.calls:
                SavedCall.model_validate_json(json.dumps(call))
        except ValueError:
            raise EvidenceError("agent_trace_integrity") from None
        if (
            checkpoint.result != result
            or not checkpoint.terminal
            or checkpoint.task_id != bundle.task.task_id
            or checkpoint.owner_id != bundle.task.owner_id
            or checkpoint.root_hash != text_sha256(_root(bundle.task))
            or checkpoint.code_hash != provenance.code_hash
            or checkpoint.lock_hash != provenance.lock_hash
            or checkpoint.profile_hash != provenance.counter_profile_hash
            or checkpoint.corpus_hash != provenance.corpus_hash
            or checkpoint.schema_hash != record_schema_hash(InvestigationCheckpoint)
            or checkpoint.reservations_hash != reservation_hash(bundle.reservations)
        ):
            raise EvidenceError("agent_trace_integrity")
        required.add(bundle.task.checkpoint_hash)
    if packet is not None:
        digest = text_sha256(canonical_json(packet))
        if (
            provenance.packet_object_hash != digest
            or objects[digest] != canonical_json(packet)
            or provenance.prompt_hash != packet.prompt_hash
        ):
            raise EvidenceError("agent_trace_integrity")
        required.add(digest)
    elif provenance.packet_object_hash is not None or provenance.prompt_hash is not None:
        raise EvidenceError("agent_trace_integrity")
    if result.finish is not None:
        digest = text_sha256(canonical_json(result.finish))
        if (
            provenance.response_object_hash != digest
            or provenance.model_response_hash != digest
            or objects[digest] != canonical_json(result.finish)
        ):
            raise EvidenceError("agent_trace_integrity")
        required.add(digest)
    elif provenance.response_object_hash is not None or provenance.model_response_hash is not None:
        raise EvidenceError("agent_trace_integrity")
    if set(objects) != required:
        raise EvidenceError("agent_trace_integrity")
    passages = {p.passage_id: p for p in bundle.passages}
    if len(passages) != len(bundle.passages) or set(passages) != {
        c.passage_id for c in report.citations
    }:
        raise EvidenceError("agent_trace_integrity")
    for citation in report.citations:
        p = passages[citation.passage_id]
        source = next(s for s in bundle.corpus.sources if s.source_id == p.source_id)
        if (
            p.text,
            p.text_hash,
            p.locator,
            p.paper_id,
            p.version_id,
            p.source_id,
            p.source_type,
        ) != (
            citation.excerpt,
            citation.text_hash,
            citation.locator,
            citation.paper_id,
            citation.version_id,
            citation.source_id,
            citation.source_type,
        ) or citation.source_url != source.origin_url:
            raise EvidenceError("agent_trace_integrity")
    return report
