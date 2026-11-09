"""Explicit LangGraph parent: plan, bounded Send workers, join, validate and publish."""

import asyncio
import contextvars
from dataclasses import dataclass
from typing import Annotated, TypedDict, cast

from langgraph.errors import NodeCancelledError
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph
from langgraph.runtime import Runtime
from langgraph.types import RetryPolicy, Send
from langsmith import tracing_context

from research_assistant.adapters.model import ModelError
from research_assistant.agent_evidence import InvestigationResult
from research_assistant.budgets import BudgetError, Reservation, _usage
from research_assistant.code_identity import lock_hash, package_hash
from research_assistant.contracts import TaskRecord, text_sha256
from research_assistant.coordinate_contracts import (
    CoordinateCheckpoint,
    Role,
    WorkerAssignment,
    WorkerEvidence,
    owns_operation,
)
from research_assistant.coordinate_evidence import CoordinateEvidence, CoordinateJoin
from research_assistant.coordinate_worker import CoordinateSession, WorkerHost
from research_assistant.storage import ACTIVE, StorageError
from research_assistant.workflow import _exclusive_task


def merge_packets(left: dict[str, str], right: dict[str, str]) -> dict[str, str]:
    """Immutable reducer: a worker cannot replace a sibling's committed evidence identity."""
    merged = dict(left)
    for key, value in right.items():
        if key in merged and merged[key] != value:
            raise StorageError("coordinate_conflicting_packet")
        merged[key] = value
    return merged


class ParentState(TypedDict):
    root_id: str
    roles: tuple[Role, ...]
    packets: Annotated[dict[str, str], merge_packets]
    joined: CoordinateJoin | None


class WorkerInput(TypedDict):
    root_id: str
    worker_id: Role
    assignment_hash: str


@dataclass
class ParentContext:
    engine: "CoordinateEngine"


class CoordinateEngine:
    def __init__(self, host: WorkerHost) -> None:
        self.host = host
        self.evidence = CoordinateEvidence(
            host.runner.settings, host.runner.store, host.task, host.plan
        )
        # Production state commits and loads always reconstruct evidence independently.
        host.state.validate_evidence = self.evidence.validate
        self.checkpoint: CoordinateCheckpoint | None = None
        self.sessions: dict[Role, CoordinateSession] = {}
        self.graph = self._graph()

    def _graph(self) -> CompiledStateGraph[ParentState, ParentContext, ParentState, ParentState]:
        graph = StateGraph(ParentState, context_schema=ParentContext)

        async def plan(
            state: ParentState, runtime: Runtime[ParentContext]
        ) -> dict[str, tuple[Role, ...]]:
            runtime.context.engine.require_root(state["root_id"])
            return {"roles": runtime.context.engine.host.plan.roles}

        def route(state: ParentState) -> list[Send] | str:
            pending = [
                Send(
                    "worker",
                    WorkerInput(
                        root_id=state["root_id"],
                        worker_id=a.worker_id,
                        assignment_hash=a.identity_hash,
                    ),
                )
                for a in self.host.plan.assignments
                if a.worker_id not in state["packets"]
            ]
            return pending or "aggregate"

        async def worker(
            state: WorkerInput, runtime: Runtime[ParentContext]
        ) -> dict[str, dict[str, str]]:
            return await runtime.context.engine.worker(state)

        async def aggregate(
            state: ParentState, runtime: Runtime[ParentContext]
        ) -> dict[str, CoordinateJoin]:
            return {"joined": await runtime.context.engine.aggregate(state)}

        async def validate(
            state: ParentState, runtime: Runtime[ParentContext]
        ) -> dict[str, CoordinateJoin]:
            return {"joined": await runtime.context.engine.validate(state)}

        async def publish(state: ParentState, runtime: Runtime[ParentContext]) -> dict[str, object]:
            await runtime.context.engine.publish(state)
            return {}

        for name, function in (
            ("plan", plan),
            ("worker", worker),
            ("aggregate", aggregate),
            ("validate", validate),
            ("publish", publish),
        ):
            graph.add_node(name, function, retry_policy=RetryPolicy(max_attempts=1))
        graph.add_edge(START, "plan")
        graph.add_conditional_edges("plan", route, ["worker", "aggregate"])
        graph.add_edge("worker", "aggregate")
        graph.add_edge("aggregate", "validate")
        graph.add_edge("validate", "publish")
        graph.add_edge("publish", END)
        return graph.compile(checkpointer=False, cache=None, store=None)

    def require_root(self, root_id: str) -> TaskRecord:
        if root_id != self.host.plan.task_id:
            raise StorageError("coordinate_wrong_root")
        current = self.host.runner.store.get_task(root_id, self.host.plan.owner_id)
        if current.status == "cancelled":
            raise asyncio.CancelledError
        self.host.state._require_root(current)
        return current

    def records(self, assignment: WorkerAssignment | None = None) -> tuple[Reservation, ...]:
        with self.host.runner.store.transaction() as connection:
            self.host.runner.store._task(
                connection, self.host.task.task_id, self.host.task.owner_id
            )
            records = self.host.book._reservations(connection, self.host.task.task_id)
        return tuple(
            r for r in records if assignment is None or owns_operation(assignment, r.operation_id)
        )

    async def worker(self, data: WorkerInput) -> dict[str, dict[str, str]]:
        self.require_root(data["root_id"])
        assignment = next(
            (a for a in self.host.plan.assignments if a.worker_id == data["worker_id"]), None
        )
        if (
            assignment is None
            or assignment.identity_hash != data["assignment_hash"]
            or self.checkpoint is None
        ):
            raise StorageError("coordinate_unregistered_assignment")
        snapshot = self.host.state.worker_snapshot(self.checkpoint, assignment)
        if snapshot is None or not snapshot.terminal:
            try:
                session = CoordinateSession(self.host, assignment, snapshot=snapshot)
                self.sessions[assignment.worker_id] = session
                await session.run()
                snapshot = session.worker_state.latest
                if snapshot is None or not snapshot.terminal:
                    raise StorageError("coordinate_worker_snapshot_missing")
            except (ModelError, BudgetError) as error:
                # Admission failures before a worker starts become typed empty outcomes.
                # A dispatched worker must supply its own durable trace, never an invented one.
                if self.records(assignment):
                    raise
                result = InvestigationResult(
                    task_id=self.host.task.task_id,
                    evidence_kind=self.host.plan.evidence_kind,
                    finish=None,
                    stop_code=error.code,
                    calls=(),
                    tools=(),
                    usage=_usage(()),
                )
                snapshot = self.host.state.save_snapshot(assignment, result, terminal=True)
        evidence = self.evidence.build(assignment, snapshot, self.records(assignment))
        if evidence.failure_code is not None and snapshot.result.stop_code is None:
            # Persist host rejection separately from the raw native response. Offline readers
            # can reproduce omitted conclusions without pretending to have original raw files.
            rejected = snapshot.result.model_copy(
                update={
                    "finish": None,
                    "stop_code": evidence.failure_code,
                }
            )
            snapshot = self.host.state.save_snapshot(assignment, rejected, terminal=True)
            evidence = self.evidence.build(assignment, snapshot, self.records(assignment))
        self.host.state.complete(assignment, evidence)
        return {"packets": {assignment.worker_id: evidence.identity_hash}}

    def _joined(self, checkpoint: CoordinateCheckpoint, packets: dict[str, str]) -> CoordinateJoin:
        if set(packets) != set(self.host.plan.roles):
            raise StorageError("coordinate_workers_unfinished")
        pairs = []
        for assignment, slot in zip(self.host.plan.assignments, checkpoint.slots, strict=True):
            if (
                slot.evidence_hash is None
                or packets.get(assignment.worker_id) != slot.evidence_hash
            ):
                raise StorageError("coordinate_join_slot")
            snapshot = self.host.state.worker_snapshot(checkpoint, assignment)
            if snapshot is None:
                raise StorageError("coordinate_worker_snapshot_missing")
            evidence = self.host.state.read(WorkerEvidence, slot.evidence_hash)
            pairs.append((snapshot, evidence))
        return self.evidence.join(checkpoint, tuple(pairs), self.records())

    async def aggregate(self, state: ParentState) -> CoordinateJoin:
        self.require_root(state["root_id"])
        checkpoint = self.host.state.load()
        if checkpoint.phase != "terminal":
            checkpoint = self.host.state.advance("aggregate")
        return self._joined(checkpoint, state["packets"])

    async def validate(self, state: ParentState) -> CoordinateJoin:
        self.require_root(state["root_id"])
        checkpoint = self.host.state.load()
        if state["joined"] != self._joined(checkpoint, state["packets"]):
            raise StorageError("coordinate_join_changed")
        checkpoint = self.host.state.advance("terminal")
        return self._joined(checkpoint, state["packets"])

    async def publish(self, state: ParentState) -> None:
        self.require_root(state["root_id"])
        self.host.check(self.host.plan.assignments[0])
        checkpoint = self.host.state.load()
        joined = self._joined(checkpoint, state["packets"])
        if checkpoint.phase != "terminal" or joined != state["joined"]:
            raise StorageError("coordinate_join_changed")
        report, provenance = joined.report, joined.provenance

        def write() -> None:
            self.require_root(state["root_id"])
            # Re-read all source-backed slots inside the publication transaction as well.
            if self._joined(checkpoint, state["packets"]) != joined:
                raise StorageError("coordinate_join_changed")
            if self.host.state.put(report) != report_hash:
                raise StorageError("coordinate_report_integrity")
            if self.host.state.put(provenance) != provenance.identity_hash:
                raise StorageError("coordinate_provenance_integrity")

        from research_assistant.contracts import canonical_json

        report_hash = text_sha256(canonical_json(report))
        self.host.runner.store.publish_task_result(
            self.host.task.task_id,
            self.host.task.owner_id,
            status="partial",
            report_hash=report_hash,
            manifest_hash=provenance.identity_hash,
            evidence_ids=tuple(c.passage_id for c in report.citations),
            publish=write,
            requires_active_deadline=True,
        )

    async def execute(self, *, resume: bool = False) -> CoordinateJoin:
        host = self.host
        with _exclusive_task(host.state.base.parent / "execution.lock"):
            current = host.runner.store.get_task(host.task.task_id, host.task.owner_id)
            host.state._require_root(current, active=False)
            if (package_hash(), lock_hash()) != (host.plan.code_hash, host.plan.lock_hash):
                raise StorageError("coordinate_source_changed")
            if current.status == "cancelled":
                raise asyncio.CancelledError
            if current.status == "queued":
                current = host.runner.store.claim_task(current.task_id, current.owner_id)
            self.require_root(current.task_id)
            if current.checkpoint_hash is None:
                if resume or self.records():
                    raise StorageError("coordinate_state_uninitialized")
                self.checkpoint = host.state.initialize()
            else:
                self.checkpoint = host.state.load()
                if not resume and any(s.status != "unstarted" for s in self.checkpoint.slots):
                    raise StorageError("coordinate_replay_requires_resume")
                if resume:
                    host.runner.store.recover_task(current.task_id, current.owner_id)
            state = ParentState(
                root_id=current.task_id,
                roles=host.plan.roles,
                packets={
                    s.worker_id: s.evidence_hash
                    for s in self.checkpoint.slots
                    if s.evidence_hash is not None
                },
                joined=None,
            )

            async def invoke() -> ParentState:
                with tracing_context(enabled=False):
                    return cast(
                        ParentState,
                        await self.graph.ainvoke(
                            state,
                            context=ParentContext(self),
                            config={
                                "callbacks": [],
                                "max_concurrency": host.plan.submission.worker_count,
                                "recursion_limit": 10,
                            },
                        ),
                    )

            try:
                async with asyncio.timeout(
                    host.book.remaining_seconds(current.task_id, current.owner_id)
                ):
                    result = await asyncio.create_task(invoke(), context=contextvars.Context())
                joined = result.get("joined")
                if not isinstance(joined, CoordinateJoin):
                    raise StorageError("coordinate_result_missing")
                return joined
            except TimeoutError:
                if host.runner.store.get_task(current.task_id, current.owner_id).status in ACTIVE:
                    host.runner.store.transition_task(
                        current.task_id, current.owner_id, "failed", code="deadline_exhausted"
                    )
                raise StorageError("deadline_exhausted") from None
            except (asyncio.CancelledError, NodeCancelledError):
                for session in self.sessions.values():
                    session.cancel()
                if host.runner.store.get_task(current.task_id, current.owner_id).status in ACTIVE:
                    host.runner.store.transition_task(
                        current.task_id, current.owner_id, "cancelled"
                    )
                raise asyncio.CancelledError from None
            except StorageError:
                if (
                    host.runner.store.get_task(current.task_id, current.owner_id).status
                    == "cancelled"
                ):
                    raise asyncio.CancelledError from None
                raise
