"""Authenticated delegated evidence and deterministic, verbatim parent aggregation."""

import json
from collections import Counter
from typing import Literal, TypeVar

from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

from research_assistant.adapters.sources import SourceError
from research_assistant.agent_evidence import (
    _verify_trace_for_request,
    all_tools,
    final_packet,
    validate_agent_comparison,
)
from research_assistant.agent_state import SavedCall, history_for_request, reservation_hash
from research_assistant.budgets import Reservation, _usage
from research_assistant.comparison_manifest import checked_record
from research_assistant.config import Settings
from research_assistant.contracts import (
    Citation,
    ComparisonRow,
    CorpusManifest,
    EvidenceItem,
    PaperSelection,
    Passage,
    Record,
    ResearchReport,
    SourceSnapshot,
    TaskRecord,
    canonical_json,
    text_sha256,
)
from research_assistant.coordinate_contracts import (
    WORKFLOW,
    ClaimOrigin,
    CoordinateCheckpoint,
    CoordinatePlan,
    CoordinateProvenance,
    Role,
    WorkerAssignment,
    WorkerEvidence,
    WorkerSnapshot,
    owns_operation,
)
from research_assistant.corpus import source_reader
from research_assistant.evidence import EvidenceError
from research_assistant.research_tools import (
    ARGUMENT_SCHEMAS,
    PassagePayload,
    PassageSearchPayload,
)
from research_assistant.storage import StorageError, Store, _root

Claim = TypeVar("Claim", ComparisonRow, EvidenceItem)


class CoordinateJoin(Record):
    report: ResearchReport
    provenance: CoordinateProvenance


class CoordinateEvidence:
    def __init__(self, settings: Settings, store: Store, task: TaskRecord, plan: CoordinatePlan):
        # Passive construction, with no provisioning, inference or network access.
        self.settings, self.store, self.task, self.plan = settings, store, task, plan

    def manifest(self) -> CorpusManifest:
        return self.store.get_manifest(self.task.request.corpus_id)

    def _trace(
        self,
        assignment: WorkerAssignment,
        snapshot: WorkerSnapshot,
        records: tuple[Reservation, ...],
    ) -> CorpusManifest:
        try:
            self.plan.require_assignment(assignment)
            snapshot = checked_record(WorkerSnapshot, canonical_json(snapshot).encode())
            plan, task = self.plan, self.task
            context = task.execution_context
            if (
                task.task_id != plan.task_id
                or task.owner_id != plan.owner_id
                or task.workflow_version != WORKFLOW
                or task.request != plan.root_request
                or task.configuration_hash != plan.configuration_hash
                or task.created_at != plan.created_at
                or task.deadline_at != plan.deadline_at
                or task.limits != plan.limits
                or context is None
                or (
                    context.code_hash,
                    context.lock_hash,
                    context.corpus_hash,
                    context.request_hash,
                    context.configuration_hash,
                )
                != (
                    plan.code_hash,
                    plan.lock_hash,
                    plan.corpus_hash,
                    plan.root_request_hash,
                    plan.configuration_hash,
                )
                or snapshot.task_id != task.task_id
                or snapshot.owner_id != task.owner_id
                or snapshot.worker_id != assignment.worker_id
                or snapshot.assignment_hash != assignment.identity_hash
                or snapshot.root_hash != text_sha256(_root(task))
                or snapshot.result.evidence_kind != plan.evidence_kind
                or set(snapshot.operation_ids) != {r.operation_id for r in records}
                or snapshot.result.usage != _usage(records)
            ):
                raise ValueError("original root/snapshot binding")
            result = snapshot.result
            if (
                any(
                    p.request != assignment.request
                    or not owns_operation(assignment, p.operation_id)
                    for p in result.evidence_packets
                )
                or any(
                    c.get("operation_id") is not None
                    and (
                        not isinstance(c["operation_id"], str)
                        or not owns_operation(assignment, c["operation_id"])
                    )
                    for c in result.calls
                )
                or any(
                    not owns_operation(assignment, t.result.operation_id) for t in all_tools(result)
                )
            ):
                raise ValueError("private worker operation/history binding")
            manifest = self.manifest()
            if text_sha256(canonical_json(manifest)) != self.plan.corpus_hash:
                raise ValueError("source identity changed")
            if len({r.operation_id for r in records}) != len(records) or any(
                r.task_id != self.task.task_id
                or not r.operation_id.startswith(assignment.operation_prefix(r.kind))
                or r.retry_of is not None
                or r.attempt
                for r in records
            ):
                raise ValueError("reservation authority")
            if (
                result.usage.model_calls > assignment.max_model_calls
                or result.usage.tool_attempts > assignment.max_tool_attempts
            ):
                raise ValueError("worker action cap")
            covered = {c.get("operation_id") for c in result.calls} | {
                t.result.operation_id for t in all_tools(result)
            }
            if any(r.operation_id not in covered for r in records):
                raise ValueError("unrecorded dispatch")
            for raw in result.calls:
                call = SavedCall.model_validate_json(json.dumps(raw))
                if call.sdk_matches:
                    reserved = next(
                        (r for r in records if r.operation_id == call.operation_id), None
                    )
                    context = self.task.execution_context
                    if (
                        reserved is None
                        or reserved.kind != "model"
                        or reserved.state != "settled"
                        or reserved.outcome != "ok"
                        or reserved.overrun
                        or reserved.model_identity is None
                        or context is None
                        or reserved.model_identity.model_tag != context.expected_model_tag
                        or reserved.model_identity.digest != context.expected_model_digest
                    ):
                        raise ValueError("unproven accepted dispatch")
            _verify_trace_for_request(result, self.task, manifest, records, assignment.request)
            self._wire_histories(assignment, snapshot)
            if result.stop_code is None:
                _, pending = history_for_request(result, assignment.request)
                if snapshot.terminal and pending:
                    raise ValueError("unfinished tool group")
            return manifest
        except (ValueError, TypeError, KeyError, StorageError) as error:
            raise EvidenceError("coordinate_delegated_trace_invalid") from error

    def _wire_histories(self, assignment: WorkerAssignment, snapshot: WorkerSnapshot) -> None:
        from research_assistant.investigate import FINAL, SYSTEM
        from research_assistant.single_readiness import public_single_recipe

        result = snapshot.result
        context = self.task.execution_context
        if context is None:
            raise ValueError("missing execution context")
        supported_binding = public_single_recipe().binding.model_dump(mode="json")
        for index, raw in enumerate(result.calls):
            binding = raw.get("synthesis_finish_binding")
            if binding != supported_binding and (
                binding is not None or self.plan.evidence_kind != "fixture"
            ):
                raise ValueError("delegated unsupported native finish binding")
            prior = result.calls[:index]
            ids = {d["id"] for c in prior for d in c.get("decision") or ()}
            prefix = result.model_copy(
                update={
                    "calls": prior,
                    "tools": tuple(t for t in result.tools if t["call_id"] in ids),
                    "finish": None,
                }
            )
            messages, pending = history_for_request(prefix, assignment.request)
            if pending:
                raise ValueError("model before tool group settled")
            expected: list[dict[str, object]] = []
            for message in messages:
                if isinstance(message, HumanMessage):
                    expected.append({"role": "user", "content": message.content})
                elif isinstance(message, AIMessage):
                    expected.append(
                        {
                            "role": "assistant",
                            "content": message.content,
                            "tool_calls": [
                                {
                                    "function": {"name": t["name"], "arguments": t["args"]},
                                    "type": "function",
                                    "id": t["id"],
                                }
                                for t in message.tool_calls
                            ],
                        }
                    )
                elif isinstance(message, ToolMessage):
                    expected.append(
                        {"role": "tool", "content": message.content, "tool_name": message.name}
                    )
                else:
                    raise ValueError("unexpected private history")
            body = json.loads(raw["wire_json"])
            synthesis = raw["synthesis_only"]
            if (
                body["messages"]
                != [
                    {"role": "system", "content": SYSTEM + FINAL if synthesis else SYSTEM},
                    *expected,
                ]
                or body["model"] != context.expected_model_tag
                or body["options"]
                != {
                    "temperature": 0,
                    "seed": 0,
                    "num_ctx": 24000,
                    "num_predict": 2048 if synthesis else 512,
                }
                or any(
                    raw.get(k) is not None
                    for k in (
                        "description_variant",
                        "finish_binding",
                        "conditional_description_binding",
                    )
                )
                or (not raw["sdk_matches"] and index != len(result.calls) - 1)
            ):
                raise ValueError("delegated native history or supported policy changed")

    def _sources(self, snapshot: WorkerSnapshot, manifest: CorpusManifest) -> tuple[Passage, ...]:
        original = source_reader(self.settings.data_dir, manifest)
        cache: dict[str, bytes] = {}

        def read(source: SourceSnapshot) -> bytes:
            if source.source_id not in cache:
                cache[source.source_id] = original(source)
            return cache[source.source_id]

        passages: dict[str, Passage] = {}
        for tool in all_tools(snapshot.result):
            payload = tool.result.payload
            selected = (
                payload.passages
                if isinstance(payload, PassageSearchPayload)
                else (payload.passage,)
                if isinstance(payload, PassagePayload)
                else ()
            )
            for passage in selected:
                if (
                    passage.passage_id in passages and passages[passage.passage_id] != passage
                ) or self.store.get_passage(
                    manifest.corpus_id, passage.passage_id, read
                ) != passage:
                    raise EvidenceError("source_integrity")
                passages[passage.passage_id] = passage
        return tuple(passages.values())

    def verify_snapshot(
        self,
        assignment: WorkerAssignment,
        snapshot: WorkerSnapshot,
        records: tuple[Reservation, ...],
    ) -> None:
        """Continue only a fully recorded, settled, timely, source-verified private history."""
        manifest = self._trace(assignment, snapshot, records)
        if snapshot.terminal or snapshot.result.finish is not None or snapshot.result.stop_code:
            raise EvidenceError("coordinate_terminal_worker_reuse")
        if not self._timely(records) or any(r.state != "settled" or r.overrun for r in records):
            raise EvidenceError("coordinate_unsafe_worker_resume")
        try:
            self._sources(snapshot, manifest)
        except (SourceError, StorageError) as error:
            raise EvidenceError("coordinate_source_changed") from error

    def _timely(self, records: tuple[Reservation, ...]) -> bool:
        return all(
            r.created_at is not None
            and r.reconciled_at is not None
            and self.task.created_at <= r.created_at <= r.reconciled_at < self.task.deadline_at
            for r in records
        )

    def build(
        self,
        assignment: WorkerAssignment,
        snapshot: WorkerSnapshot,
        records: tuple[Reservation, ...],
    ) -> WorkerEvidence:
        manifest = self._trace(assignment, snapshot, records)
        if not snapshot.terminal:
            raise EvidenceError("coordinate_unfinished_worker")
        result = snapshot.result
        error = result.stop_code
        passages: tuple[Passage, ...] = ()
        try:
            passages = self._sources(snapshot, manifest)
        except (SourceError, StorageError, EvidenceError) as failure:
            error = (
                "source_unavailable"
                if failure.code in {"cache_unavailable", "source_unavailable"}
                else "source_integrity"
            )
        if not self._timely(records):
            error = error or "deadline_exhausted"
        if result.usage.unresolved or any(r.overrun for r in records):
            error = error or "coordinate_usage_unproven"
        checked = None
        if error is None and result.finish is not None:
            try:
                checked = validate_agent_comparison(result.finish, final_packet(result), manifest)
            except EvidenceError as failure:
                error = failure.code
        status: Literal["completed", "failed", "budget_exhausted", "cancelled"] = (
            "completed" if checked is not None else "failed"
        )
        if error in {"budget_exhausted", "agent_synthesis_exhausted"}:
            status = "budget_exhausted"
        elif error == "cancelled":
            status = "cancelled"
        gaps = tuple(
            dict.fromkeys(
                (
                    *(checked.gaps if checked is not None else ()),
                    f"Worker {assignment.role}: bounded supplied context; "
                    "semantic review is pending.",
                    *(
                        (
                            f"Worker {assignment.role} produced no retained claims: "
                            f"{error or 'finish_missing'}.",
                        )
                        if checked is None
                        else ()
                    ),
                )
            )
        )
        if len(gaps) > 100:
            gaps = (*gaps[:99], f"Omitted {len(gaps) - 99} additional worker gap strings.")
        # Retain only passages supporting actual claims. Failed packets never donate excerpts.
        citations = checked.citations if checked is not None else ()
        cited = {c.passage_id for c in citations}
        return WorkerEvidence(
            task_id=self.task.task_id,
            worker_id=assignment.worker_id,
            assignment_hash=assignment.identity_hash,
            snapshot_hash=snapshot.identity_hash,
            status=status,
            evidence_kind=self.plan.evidence_kind,
            failure_code=None if checked is not None else error or "finish_missing",
            comparison=checked.comparison if checked is not None else None,
            passages=tuple(p for p in passages if p.passage_id in cited),
            citations=citations,
            gaps=gaps,
            usage=result.usage,
        )

    def validate(
        self,
        plan: CoordinatePlan,
        assignment: WorkerAssignment,
        snapshot: WorkerSnapshot,
        evidence: WorkerEvidence,
        records: tuple[Reservation, ...],
    ) -> None:
        if plan != self.plan or evidence != self.build(assignment, snapshot, records):
            raise EvidenceError("coordinate_worker_evidence_invalid")

    def join(
        self,
        checkpoint: CoordinateCheckpoint,
        pairs: tuple[tuple[WorkerSnapshot, WorkerEvidence], ...],
        records: tuple[Reservation, ...],
    ) -> CoordinateJoin:
        """Revalidate every slot before copying whole model objects in stable role order."""
        plan = self.plan
        if (
            checkpoint.plan_hash != plan.identity_hash
            or checkpoint.phase not in {"aggregate", "terminal"}
            or checkpoint.task_id != plan.task_id
            or checkpoint.owner_id != plan.owner_id
            or checkpoint.root_hash != text_sha256(_root(self.task))
            or checkpoint.reservations_hash != reservation_hash(records)
            or [s.worker_id for s in checkpoint.slots] != list(plan.roles)
            or [e.worker_id for _, e in pairs] != list(plan.roles)
            or len({r.operation_id for r in records}) != len(records)
        ):
            raise EvidenceError("coordinate_join_binding")
        manifest = self.manifest()
        claimed: set[str] = set()
        for assignment, slot, (snapshot, evidence) in zip(
            plan.assignments, checkpoint.slots, pairs, strict=True
        ):
            owned = tuple(r for r in records if owns_operation(assignment, r.operation_id))
            self.validate(plan, assignment, snapshot, evidence, owned)
            if (slot.snapshot_hash, slot.evidence_hash, slot.status) != (
                snapshot.identity_hash,
                evidence.identity_hash,
                evidence.status,
            ):
                raise EvidenceError("coordinate_join_slot")
            claimed.update(snapshot.operation_ids)
        if claimed != {r.operation_id for r in records}:
            raise EvidenceError("coordinate_join_unmatched_dispatch")
        usage = _usage(records)
        limits = plan.limits
        if (
            usage.model_calls > limits.max_model_calls
            or usage.tool_attempts > limits.max_tool_attempts
            or usage.input_tokens > limits.max_input_tokens
            or usage.output_tokens > limits.max_output_tokens
        ):
            raise EvidenceError("coordinate_root_overrun")
        return self._aggregate(checkpoint, pairs, records, manifest)

    def _aggregate(
        self,
        checkpoint: CoordinateCheckpoint,
        pairs: tuple[tuple[WorkerSnapshot, WorkerEvidence], ...],
        records: tuple[Reservation, ...],
        manifest: CorpusManifest,
    ) -> CoordinateJoin:
        rows: list[ComparisonRow] = []
        findings: list[EvidenceItem] = []
        disagreements: list[EvidenceItem] = []
        citations: dict[str, Citation] = {}
        sources: dict[str, Passage] = {}
        origins: dict[str, tuple[list[Role], list[str]]] = {}
        seen: set[tuple[str, str]] = set()
        gaps = [
            "Coordinate preserves worker claims verbatim; coverage is partial and no parent "
            "scientific synthesis or literature-wide agreement is inferred.",
            "Repeated use of a passage or paper version is shared support, "
            "not independent confirmation.",
        ]
        passage_counts: Counter[str] = Counter()
        paper_counts: Counter[tuple[str, str]] = Counter()
        action_counts: Counter[str] = Counter()
        selected_papers: dict[str, None] = {}
        omitted = 0
        for snapshot, evidence in pairs:
            for tool in all_tools(snapshot.result):
                args = ARGUMENT_SCHEMAS[tool.name].model_validate_json(json.dumps(tool.arguments))
                action_counts[tool.name + ":" + canonical_json(args)] += 1
            passage_counts.update(p.passage_id for p in evidence.passages)
            paper_counts.update({(p.paper_id, p.version_id) for p in evidence.passages})
            for passage in evidence.passages:
                if passage.passage_id in sources and sources[passage.passage_id] != passage:
                    raise EvidenceError("coordinate_conflicting_source")
                sources[passage.passage_id] = passage
            available = {c.passage_id: c for c in evidence.citations}
            for citation in evidence.citations:
                old = citations.get(citation.passage_id)
                if old is not None and old.model_dump(
                    exclude={"producer_id"}
                ) != citation.model_dump(exclude={"producer_id"}):
                    raise EvidenceError("coordinate_conflicting_citation")
            gaps.extend(evidence.gaps)
            comparison = evidence.comparison
            retained = 0
            if comparison is not None:

                def merge(
                    items: tuple[Claim, ...],
                    target: list[Claim],
                    capacity: int,
                    category: str,
                    available: dict[str, Citation],
                    worker_id: Role,
                ) -> None:
                    nonlocal retained, omitted

                    for item in items:
                        digest = text_sha256(canonical_json(item))
                        claims = (
                            item.evidence_items() if isinstance(item, ComparisonRow) else (item,)
                        )
                        keys = {k for claim in claims for k in claim.evidence_ids}
                        papers = {available[k].paper_id for k in keys}
                        duplicate = (category, digest) in seen
                        if not duplicate and (
                            len(target) >= capacity
                            or len(set(selected_papers) | papers) > 10
                            or len(set(citations) | keys) > 200
                        ):
                            omitted += 1
                            continue
                        retained += 1
                        if not duplicate:
                            target.append(item)
                            seen.add((category, digest))
                        workers, producers = origins.setdefault(digest, ([], []))
                        if worker_id not in workers:
                            workers.append(worker_id)
                        # Rows without populated evidence cells carry no finding/support.
                        for key in sorted(keys):
                            citation = available[key]
                            citations.setdefault(key, citation)
                            selected_papers.setdefault(citation.paper_id, None)
                            if citation.producer_id not in producers:
                                producers.append(citation.producer_id)
                        if not producers:
                            # A row containing no evidence is not an eligible scientific object.
                            if not duplicate:
                                target.pop()
                                seen.remove((category, digest))
                            origins.pop(digest, None)
                            omitted += 1
                            retained -= 1

                merge(comparison.comparison_rows, rows, 5, "row", available, evidence.worker_id)
                merge(comparison.findings, findings, 100, "finding", available, evidence.worker_id)
                merge(
                    comparison.disagreements,
                    disagreements,
                    50,
                    "disagreement",
                    available,
                    evidence.worker_id,
                )
            if not retained:
                gaps.append(
                    f"Worker {evidence.worker_id}: no retained claims; "
                    "this role supplies no conclusion or agreement."
                )
        if omitted:
            gaps.append(
                f"Omitted {omitted} whole claim/row objects at report bounds or without evidence; "
                "no references or qualifiers were trimmed."
            )
        unique_gaps = list(dict.fromkeys(gaps))
        if len(unique_gaps) > 200:
            unique_gaps = unique_gaps[:199] + [
                f"Omitted {len(unique_gaps) - 199} additional worker gap strings "
                "at the report bound."
            ]
        registered = {p.paper_id: p for p in manifest.papers}
        selections = tuple(
            PaperSelection(
                paper=registered[key],
                rank=i + 1,
                reason="Original registered source used by a retained worker claim; "
                "shared sources are counted once.",
                used_passage_ids=tuple(
                    c.passage_id for c in citations.values() if c.paper_id == key
                ),
            )
            for i, key in enumerate(selected_papers)
        )
        provenance = CoordinateProvenance(
            task_id=self.task.task_id,
            plan_hash=self.plan.identity_hash,
            checkpoint_hash=checkpoint.identity_hash,
            corpus_hash=self.plan.corpus_hash,
            code_hash=self.plan.code_hash,
            lock_hash=self.plan.lock_hash,
            native_proof_hash=self.plan.native_proof_hash,
            worker_evidence=tuple(e.identity_hash for _, e in pairs),
            origins=tuple(
                ClaimOrigin(claim_hash=d, worker_ids=tuple(w), producer_ids=tuple(p))
                for d, (w, p) in origins.items()
            ),
            usage=_usage(records),
            repeated_tool_actions=sum(n - 1 for n in action_counts.values()),
            overlapping_passages=sum(n - 1 for n in passage_counts.values()),
            overlapping_paper_versions=sum(n - 1 for n in paper_counts.values()),
        )
        report = ResearchReport(
            task_id=self.task.task_id,
            corpus_id=manifest.corpus_id,
            trace_id="trace:" + text_sha256(self.task.task_id)[:32],
            status="partial",
            completeness="partial" if rows or findings or disagreements else "insufficient",
            papers=selections,
            comparison_rows=tuple(rows),
            findings=tuple(findings),
            disagreements=tuple(disagreements),
            citations=tuple(citations.values()),
            gaps=tuple(unique_gaps),
            corpus_date=manifest.created_at.date(),
            run_manifest_hash=provenance.identity_hash,
        )
        return CoordinateJoin(report=report, provenance=provenance)
