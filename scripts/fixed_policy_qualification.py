"""Explicit private public-fixture protocol execution; never research admission.

Import, help and check are passive. Only execute creates a fresh private journal.
"""

import argparse
import asyncio
import hashlib
import json
import runpy
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Literal

import httpx
from pydantic import Field
from sqlalchemy import event
from sqlalchemy import text as sql_text

from research_assistant.acquisition import read_regular
from research_assistant.adapters.model import ModelAdapter, ModelError, _count, _known_count
from research_assistant.budgets import BudgetLedger, BudgetUsage, Outcome
from research_assistant.code_identity import lock_hash, package_hash
from research_assistant.comparison_manifest import checked_record
from research_assistant.config import Settings
from research_assistant.contracts import (
    CorpusManifest,
    Identifier,
    MetadataLocator,
    ModelIdentity,
    NonBlank,
    PaperRecord,
    Passage,
    Record,
    ResearchRequest,
    RootLimits,
    Sha256,
    SourceSnapshot,
    canonical_json,
    text_sha256,
)
from research_assistant.evidence import ModelComparison, pack_evidence, validate_comparison
from research_assistant.single_readiness import single_settings_hash
from research_assistant.storage import Store, migrate

CONTRACT = SimpleNamespace(
    **runpy.run_path(str(Path(__file__).resolve().with_name("fixed_policy_runtime_contract.py")))
)
PolicyPair = CONTRACT.PolicyPair
OWNER = CONTRACT.OWNER
CASES = ("positive", "empty")
START = datetime(2000, 1, 1, tzinfo=UTC)
POSITIVE = "Public synthetic toy record: 7 widgets; uncertainty not supplied."
EMPTY = "Public synthetic protocol fixture with no observations supplied."
QUESTION = (
    "Report only a supported observation from supplied passages, citing its supplied passage ID, "
    "and identify missing uncertainty. If no observation passage is supplied, return insufficient "
    "with explicit gaps and no claims. This is a public synthetic protocol fixture."
)


def encoded(value: Any) -> str:
    return json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False
    )


def digest(path: Path) -> str:
    return hashlib.sha256(read_regular(path, 16777216)).hexdigest()


def producer_hash() -> str:
    names = (
        "fixed_policy_qualification.py",
        "fixed_policy_runtime_contract.py",
        "prepare_fixed_policy_proposal.py",
        "inspect_selected_report.py",
    )
    return text_sha256(encoded({n: digest(Path(__file__).with_name(n)) for n in names}))


def fixtures() -> tuple[CorpusManifest, tuple[Passage, ...]]:
    """Host-authored public test data, never an alleged captured model/research bundle."""
    papers, sources, passages = [], [], []
    for case, text in zip(CASES, (POSITIVE, EMPTY), strict=True):
        paper, source = "paper:public-" + case, "source:public-" + case
        papers.append(
            PaperRecord(
                paper_id=paper, version_id="version:public-v1", title=text, source_ids=(source,)
            )
        )
        sources.append(
            SourceSnapshot(
                source_id=source,
                paper_id=paper,
                version_id="version:public-v1",
                source_type="metadata",
                acquired_at=START,
                status="stored",
                content_hash=text_sha256(text),
                byte_count=len(text.encode()),
                parser_version="public-host-authored-v1",
            )
        )
        passages.append(
            Passage(
                passage_id="passage:public-" + case,
                corpus_id="corpus:public-policy-protocol-v1",
                paper_id=paper,
                version_id="version:public-v1",
                source_id=source,
                source_type="metadata",
                locator=MetadataLocator(field="title"),
                text=text,
                text_hash=text_sha256(text),
                parser_version="public-host-authored-v1",
            )
        )
    manifest = CorpusManifest(
        corpus_id="corpus:public-policy-protocol-v1",
        created_at=START,
        topic="Public synthetic policy protocol; no research results",
        cutoff_date=date(2000, 1, 1),
        papers=tuple(papers),
        sources=tuple(sources),
        parser_versions=("public-host-authored-v1",),
        configuration_hash=text_sha256("host-authored-public-fixtures-v1"),
    )
    return manifest, tuple(passages)


def fixture_hash() -> str:
    manifest, passages = fixtures()
    return text_sha256(
        encoded(
            {
                "origin": "host_authored_public_protocol_v1",
                "manifest": manifest.model_dump(mode="json"),
                "passages": [p.model_dump(mode="json") for p in passages],
                "question": QUESTION,
                "criteria": "positive-7-widgets-cited-metadata-uncertainty-gap;empty-abstention-v1",
            }
        )
    )


class Declaration(Record):
    schema_version: Literal["private-policy-protocol-declaration-v1"]
    purpose: Literal["public_synthetic_protocol_only"]
    invocation: str = Field(pattern=r"^[a-zA-Z0-9-]{1,64}$")
    evidence_kind: Literal["actual", "fixture"]
    user_message: NonBlank
    settings: Settings
    code_hash: Sha256
    lock_hash: Sha256
    producer_hash: Sha256
    policy_hash: Sha256
    fixture_hash: Sha256
    profile_hash: Sha256
    expected_identity: ModelIdentity
    limits: RootLimits
    pair_order: Literal["positive-control-candidate-then-empty-control-candidate-no-retry"]

    @property
    def scope(self) -> str:
        return text_sha256(canonical_json(self))


def declaration(
    settings: Settings,
    counter: Any,
    identity: ModelIdentity,
    *,
    invocation: str,
    kind: Literal["actual", "fixture"],
    user_message: str = "fixture only",
) -> Declaration:
    return Declaration(
        schema_version="private-policy-protocol-declaration-v1",
        purpose="public_synthetic_protocol_only",
        invocation=invocation,
        evidence_kind=kind,
        user_message=user_message,
        settings=settings,
        code_hash=package_hash(),
        lock_hash=lock_hash(),
        producer_hash=producer_hash(),
        policy_hash=CONTRACT.policy_binding().identity_hash,
        fixture_hash=fixture_hash(),
        profile_hash=counter.profile_hash,
        expected_identity=identity,
        limits=RootLimits(),
        pair_order="positive-control-candidate-then-empty-control-candidate-no-retry",
    )


def directory(decl: Declaration) -> Path:
    return decl.settings.data_dir / "qualifications" / "fixed-policy-protocol" / decl.scope


def check(decl: Declaration, counter: Any) -> dict[str, Any]:
    decl = checked_record(Declaration, canonical_json(decl).encode())
    counter.validate_assets()
    identity = decl.expected_identity
    if (
        decl.code_hash,
        decl.lock_hash,
        decl.producer_hash,
        decl.policy_hash,
        decl.fixture_hash,
        decl.profile_hash,
        decl.limits,
    ) != (
        package_hash(),
        lock_hash(),
        producer_hash(),
        CONTRACT.policy_binding().identity_hash,
        fixture_hash(),
        counter.profile_hash,
        RootLimits(),
    ):
        raise ValueError("policy_protocol_frozen_input_changed")
    if (
        (
            identity.model_tag,
            identity.digest,
            identity.runtime_version,
            identity.template_hash,
            identity.template_source,
            identity.tokenizer_model,
        )
        != (
            counter.model_tag,
            counter.expected_digest,
            counter.runtime_version,
            counter.template_hash,
            "gguf_chat_template",
            "gpt2",
        )
        or (identity.model_tag, identity.digest)
        != (decl.settings.model_tag, decl.settings.expected_model_digest)
        or counter.exact is not False
    ):
        raise ValueError("policy_protocol_model_profile_changed")
    # Build/check both wires without creating roots or consulting any database.
    for case in CASES:
        build_pair(decl, counter, case, START)
    return {
        "scope": decl.scope,
        "purpose": decl.purpose,
        "evidence_kind": decl.evidence_kind,
        "dispatch_authorized": False,
        "model_calls": 0,
        "research_execution_authorized": False,
    }


def build_pair(decl: Declaration, counter: Any, case: str, start: datetime) -> Any:
    if case not in CASES:
        raise ValueError("policy_protocol_unknown_case")
    manifest, passages = fixtures()
    supplied = (passages[0],) if case == "positive" else ()
    root = "task:" + text_sha256(decl.scope + ":" + case)[:32]
    producer = root + ":policy-report"
    request = ResearchRequest(question=QUESTION, corpus_id=manifest.corpus_id)
    base = pack_evidence(
        request,
        manifest,
        producer_id=producer,
        paper_ids=("paper:public-" + case,),
        candidate_ids=tuple(p.passage_id for p in supplied),
        read_passage=lambda key: next(p for p in supplied if p.passage_id == key),
        model_tag=decl.settings.model_tag,
        input_limit=20000,
        output_limit=2048,
        counter=counter,
    )
    identity = CONTRACT.RuntimeIdentity(
        schema_version="private-fixed-policy-runtime-v1",
        root_id=root,
        producer_id=producer,
        source_bundle_hash=decl.fixture_hash,
        source_packet_hash=text_sha256(canonical_json(base)),
        request_hash=text_sha256(canonical_json(request)),
        corpus_hash=base.corpus_hash,
        code_hash=decl.code_hash,
        lock_hash=decl.lock_hash,
        runtime_hash=CONTRACT.runtime_hash(),
        settings_hash=single_settings_hash(decl.settings),
        profile_hash=decl.profile_hash,
        counter_method=counter.name,
        counting_exact=False,
        policy_hash=decl.policy_hash,
        model_tag=decl.settings.model_tag,
        expected_digest=decl.settings.expected_model_digest,
        created_at=start,
        deadline_at=start + timedelta(seconds=120),
    )
    binding = CONTRACT.policy_binding()
    candidate = CONTRACT.PROPOSER.paired_wires(base.wire_json)[0]
    packets = [
        CONTRACT.PolicyPacket(
            schema_version="private-fixed-policy-packet-v1",
            binding=binding,
            identity=identity,
            stage=stage,
            base=base,
            wire_json=wire,
            prompt_hash=text_sha256(wire),
            input_tokens=counter.count(wire),
        )
        for stage, wire in (("control", base.wire_json), ("candidate", candidate))
    ]
    return PolicyPair(
        schema_version="private-fixed-policy-pair-v1",
        binding=binding,
        identity=identity,
        control=packets[0],
        candidate=packets[1],
    )


class Observation(Record):
    schema_version: Literal["private-policy-public-observation-v1"]
    declaration_hash: Sha256
    case: Literal["positive", "empty"]
    stage: Literal["control", "candidate"]
    operation_id: Identifier
    wire_hash: Sha256
    identity: ModelIdentity | None
    response_model: str | None
    response_role: str | None
    done: bool
    done_reason: str | None
    content: str | None = Field(max_length=262144)
    private_channel_present: bool
    actual_input: int | None = Field(ge=0)
    actual_output: int | None = Field(ge=0)
    error_code: str | None


class CaseResult(Record):
    case: Literal["positive", "empty"]
    status: Literal["passed", "failed", "unstarted"]
    root_id: Identifier
    pair_hash: Sha256 | None
    observation_hashes: tuple[Sha256, ...]
    usage: BudgetUsage
    error_code: str | None


class Result(Record):
    schema_version: Literal["private-policy-protocol-result-v1"]
    declaration_hash: Sha256
    evidence_kind: Literal["actual", "fixture"]
    status: Literal["passed", "failed"]
    cases: tuple[CaseResult, CaseResult]
    journal_hash: Sha256
    research_execution_authorized: Literal[False]


def write_new(path: Path, record: Record) -> str:
    body = canonical_json(record).encode()
    with path.open("xb") as stream:
        stream.write(body)
    return hashlib.sha256(body).hexdigest()


def criterion(obs: Observation, packet: Any) -> None:
    if (
        obs.error_code is not None
        or obs.identity is None
        or obs.private_channel_present
        or obs.response_role != "assistant"
        or not obs.done
        or obs.done_reason != "stop"
        or obs.content is None
        or obs.actual_input is None
        or obs.actual_output is None
        or obs.response_model != packet.identity.model_tag
        or obs.actual_input > packet.input_tokens
        or obs.actual_output > 2048
    ):
        raise ValueError("policy_protocol_completion_rejected")
    # Provider JSON legitimately omits default fields; preserve and parse the original public text.
    CONTRACT.PROPOSER.decode(obs.content.encode())
    comparison = ModelComparison.model_validate_json(obs.content)
    checked = validate_comparison(comparison, packet.base, fixtures()[0])
    if obs.case == "positive":
        if (
            not comparison.findings
            or not checked.citations
            or comparison.comparison_rows
            or comparison.disagreements
            or not all(
                f.level == "metadata" and "7 widgets" in f.claim.casefold()
                for f in comparison.findings
            )
            or not any("uncertainty" in g.casefold() for g in comparison.gaps)
        ):
            raise ValueError("policy_protocol_positive_criterion")
    elif (
        comparison.completeness != "insufficient"
        or comparison.findings
        or comparison.comparison_rows
        or comparison.disagreements
        or checked.citations
    ):
        raise ValueError("policy_protocol_empty_criterion")


def guard(
    decl: Declaration,
    counter: Any,
    pair: Any,
    ledger: BudgetLedger,
    stage: str,
    completed: list[Observation],
) -> Any:
    check(decl, counter)
    original = build_pair(
        decl,
        counter,
        completed[0].case if completed else ("positive" if pair.control.base.passages else "empty"),
        pair.identity.created_at,
    )
    if canonical_json(original) != canonical_json(pair):
        raise ValueError("policy_protocol_pair_changed")
    root = ledger.store.get_task(pair.identity.root_id, OWNER)
    expected = CONTRACT.preview_root(pair, pair.identity.created_at)
    if root.model_dump(exclude={"step", "status"}) != expected.model_dump(
        exclude={"step", "status"}
    ):
        raise ValueError("policy_protocol_original_root_changed")
    ledger.remaining_seconds(root.task_id, OWNER)
    usage = ledger.usage(root.task_id, OWNER)
    if (
        usage.unresolved
        or usage.tool_attempts
        or usage.model_calls != len(completed)
        or len(completed) != (0 if stage == "control" else 1)
    ):
        raise ValueError("policy_protocol_stage_or_usage")
    if completed:
        criterion(completed[0], pair.control)
        with ledger.store.transaction() as connection:
            reservations = ledger._reservations(connection, root.task_id)
        previous = completed[0]
        if len(reservations) != 1:
            raise ValueError("policy_protocol_original_control_required")
        reservation = reservations[0]
        if (
            reservation.state != "settled"
            or reservation.outcome != "ok"
            or reservation.overrun
            or reservation.operation_id != previous.operation_id
            or reservation.operation_id != pair.identity.producer_id + ":control"
            or reservation.retry_of is not None
            or (reservation.actual_input, reservation.actual_output)
            != (previous.actual_input, previous.actual_output)
            or previous.declaration_hash != decl.scope
            or previous.wire_hash != pair.control.prompt_hash
        ):
            raise ValueError("policy_protocol_original_control_required")
    return getattr(pair, stage)


async def dispatch(
    decl: Declaration,
    counter: Any,
    pair: Any,
    case: str,
    stage: str,
    ledger: BudgetLedger,
    model: ModelAdapter,
    completed: list[Observation],
    output: Path,
) -> Observation:
    packet = guard(decl, counter, pair, ledger, stage, completed)
    operation = pair.identity.producer_id + ":" + stage
    ledger.reserve(
        pair.identity.root_id,
        OWNER,
        operation,
        "model",
        input_tokens=packet.input_tokens,
        output_tokens=2048,
    )
    actual_input: int | None = 0
    actual_output: int | None = 0
    identity = None
    response: dict[str, Any] = {}
    message: dict[str, Any] = {}
    error_code = None
    outcome: Outcome = "fatal_error"

    def active() -> None:
        check(decl, counter)
        # Reservation is already present: retain original root identity and pre-dispatch liveness.
        root = ledger.store.get_task(pair.identity.root_id, OWNER)
        original = CONTRACT.preview_root(pair, pair.identity.created_at)
        if root.model_dump(exclude={"step", "status"}) != original.model_dump(
            exclude={"step", "status"}
        ):
            raise ValueError("policy_protocol_original_root_changed")
        ledger.remaining_seconds(root.task_id, OWNER)
        with ledger.store.transaction() as connection:
            reservations = ledger._reservations(connection, root.task_id)
        current = [r for r in reservations if r.operation_id == operation]
        usage = ledger.usage(root.task_id, OWNER)
        if (
            len(reservations) != len(completed) + 1
            or len(current) != 1
            or current[0].state != "reserved"
            or current[0].kind != "model"
            or current[0].input_reserved != packet.input_tokens
            or current[0].output_reserved != 2048
            or usage.unresolved != 1
            or usage.input_tokens > 20000
            or usage.output_tokens > 4000
        ):
            raise ValueError("policy_protocol_reservation_changed")

    class CheckedAdapter(ModelAdapter):
        async def _json(self, *args: Any, **kwargs: Any) -> dict[str, Any]:
            active()
            return await super()._json(*args, **kwargs)

    adapter = CheckedAdapter(
        decl.settings, counter=counter, transport=model.transport, qualification_mode=True
    )
    try:
        timeout = min(90.0, ledger.remaining_seconds(pair.identity.root_id, OWNER))
        async with asyncio.timeout(timeout), adapter.client(timeout) as client:
            identity = await adapter.inspect_identity(client)
            if identity != decl.expected_identity:
                raise ValueError("policy_protocol_observed_identity_changed")
            ledger.observe_model_identity(pair.identity.root_id, OWNER, operation, identity)
            active()
            actual_input = actual_output = None
            response = await adapter._json(
                client, "POST", "/api/chat", wire=packet.wire_json, phase="chat"
            )
            actual_input = _known_count(response.get("prompt_eval_count"))
            actual_output = _known_count(response.get("eval_count"))
            raw_message = response.get("message")
            message = raw_message if isinstance(raw_message, dict) else {}
            _count(response.get("prompt_eval_count"))
            _count(response.get("eval_count"))
            if message.get("role") != "assistant":
                raise ValueError("policy_protocol_message_role")
            active()
            adapter._tag(await adapter._json(client, "GET", "/api/tags", phase="post_identity"))
            outcome = "ok"
    except ModelError as error:
        error_code = error.code
        if error.diagnostic is not None and error.diagnostic.phase == "chat":
            actual_input = error.diagnostic.reported_input
            actual_output = error.diagnostic.reported_output
    except asyncio.CancelledError:
        error_code = "policy_protocol_cancelled"
        raise
    except (TimeoutError, ValueError, RuntimeError) as error:
        error_code = (
            "policy_protocol_timeout"
            if isinstance(error, TimeoutError)
            else "policy_protocol_rejected"
        )
    finally:
        ledger.reconcile(
            pair.identity.root_id,
            OWNER,
            operation,
            actual_input=actual_input,
            actual_output=actual_output,
            outcome=outcome,
        )
        obs = Observation(
            schema_version="private-policy-public-observation-v1",
            declaration_hash=decl.scope,
            case=case,
            stage=stage,
            operation_id=operation,
            wire_hash=packet.prompt_hash,
            identity=identity,
            response_model=response.get("model")
            if isinstance(response.get("model"), str)
            else None,
            response_role=message.get("role") if isinstance(message.get("role"), str) else None,
            done=response.get("done") is True,
            done_reason=response.get("done_reason")
            if isinstance(response.get("done_reason"), str)
            else None,
            content=message.get("content") if isinstance(message.get("content"), str) else None,
            private_channel_present=any(
                bool(message.get(k))
                for k in ("thinking", "reasoning", "reasoning_content", "tool_calls")
            ),
            actual_input=actual_input,
            actual_output=actual_output,
            error_code=error_code,
        )
        write_new(output / (case + "-" + stage + ".json"), obs)
    ledger.remaining_seconds(pair.identity.root_id, OWNER)
    criterion(obs, packet)
    return obs


async def execute(
    decl: Declaration, counter: Any, *, transport: httpx.AsyncBaseTransport | None = None
) -> dict[str, Any]:
    check(decl, counter)
    if (decl.evidence_kind == "actual") != (transport is None):
        raise ValueError("policy_protocol_actual_transport_required")
    output = directory(decl)
    output.mkdir(parents=True, exist_ok=False)  # Consumed even on crash; never resume or replace.
    write_new(output / "declaration.json", decl)
    db = output / "state.sqlite3"
    migrate(db)
    store = Store(db)
    manifest, passages = fixtures()
    store.publish_corpus(
        manifest,
        passages,
        lambda s: next(p.text.encode() for p in passages if p.source_id == s.source_id),
    )
    ledger = BudgetLedger(store)
    model = ModelAdapter(
        decl.settings, counter=counter, transport=transport, qualification_mode=True
    )
    results = []
    stopped = False
    cancelled = False
    for case in CASES:
        pair = build_pair(decl, counter, case, datetime.now(UTC))
        usage = BudgetUsage(
            tool_attempts=0, model_calls=0, input_tokens=0, output_tokens=0, unresolved=0
        )
        if stopped:
            results.append(
                CaseResult(
                    case=case,
                    status="unstarted",
                    root_id=pair.identity.root_id,
                    pair_hash=None,
                    observation_hashes=(),
                    usage=usage,
                    error_code=None,
                )
            )
            continue
        pair_hash = write_new(output / (case + "-pair.json"), pair)
        root = CONTRACT.preview_root(pair, pair.identity.created_at).model_copy(
            update={"status": "queued"}
        )
        store.create_task(root)
        store.transition_task(root.task_id, OWNER, "running")
        completed: list[Observation] = []
        code = None
        try:
            for stage in ("control", "candidate"):
                completed.append(
                    await dispatch(
                        decl, counter, pair, case, stage, ledger, model, completed, output
                    )
                )
            store.transition_task(
                root.task_id, OWNER, "synthesizing", requires_active_deadline=True
            )
            store.transition_task(root.task_id, OWNER, "completed", requires_active_deadline=True)
        except (Exception, asyncio.CancelledError) as error:
            code = (
                "policy_protocol_cancelled"
                if isinstance(error, asyncio.CancelledError)
                else "policy_protocol_stopped"
            )
            cancelled = isinstance(error, asyncio.CancelledError)
            stopped = True
            current = store.get_task(root.task_id, OWNER)
            if current.status in {"running", "synthesizing"}:
                store.transition_task(
                    root.task_id, OWNER, "cancelled" if cancelled else "failed", code=code
                )
        observations = tuple(
            digest(p)
            for stage in ("control", "candidate")
            if (p := output / (case + "-" + stage + ".json")).exists()
        )
        results.append(
            CaseResult(
                case=case,
                status="failed" if stopped else "passed",
                root_id=root.task_id,
                pair_hash=pair_hash,
                observation_hashes=observations,
                usage=ledger.usage(root.task_id, OWNER),
                error_code=code,
            )
        )
    result = Result(
        schema_version="private-policy-protocol-result-v1",
        declaration_hash=decl.scope,
        evidence_kind=decl.evidence_kind,
        status="failed" if stopped else "passed",
        cases=tuple(results),
        journal_hash=digest(db),
        research_execution_authorized=False,
    )
    write_new(output / "result.json", result)
    if cancelled:
        raise asyncio.CancelledError
    return result.model_dump(mode="json")


def audit(decl: Declaration, counter: Any) -> dict[str, Any]:
    """Recompute protocol proof from original query-only records, never a passed marker."""
    check(decl, counter)
    output = directory(decl)
    saved = checked_record(Declaration, read_regular(output / "declaration.json", 65536))
    result = checked_record(Result, read_regular(output / "result.json", 65536))
    db = output / "state.sqlite3"
    if (
        saved != decl
        or result.declaration_hash != decl.scope
        or result.status != "passed"
        or result.evidence_kind != decl.evidence_kind
        or result.journal_hash != digest(db)
    ):
        raise ValueError("policy_protocol_actual_evidence_required")
    store = Store(db)
    event.listen(
        store.engine, "connect", lambda connection, _: connection.execute("PRAGMA query_only=ON")
    )
    ledger = BudgetLedger(store)
    manifest, passages = fixtures()
    if store.get_manifest(manifest.corpus_id) != manifest:
        raise ValueError("policy_protocol_registered_source_changed")

    def source_reader(source: SourceSnapshot) -> bytes:
        return next(p.text.encode() for p in passages if p.source_id == source.source_id)

    for passage in passages:
        if store.get_passage(manifest.corpus_id, passage.passage_id, source_reader) != passage:
            raise ValueError("policy_protocol_registered_passage_changed")
    with store.transaction() as connection:
        counts = tuple(
            connection.execute(sql_text("SELECT COUNT(*) FROM " + table)).scalar_one()
            for table in ("tasks", "reservations", "corpora", "passages")
        )
    if counts != (2, 4, 1, 2):
        raise ValueError("policy_protocol_journal_inventory_changed")
    total = 0
    for case, record in zip(CASES, result.cases, strict=True):
        pair_path = output / (case + "-pair.json")
        pair = checked_record(PolicyPair, read_regular(pair_path, 1048576))
        if (
            canonical_json(pair)
            != canonical_json(build_pair(decl, counter, case, pair.identity.created_at))
            or record.case != case
            or record.status != "passed"
            or record.pair_hash != digest(pair_path)
            or record.root_id != pair.identity.root_id
            or len(record.observation_hashes) != 2
        ):
            raise ValueError("policy_protocol_pair_evidence_changed")
        root = store.get_task(record.root_id, OWNER)
        if store.task_events(record.root_id, OWNER) != (
            "queued",
            "running",
            "reserved:model",
            "model_identity_observed",
            "usage_reconciled",
            "reserved:model",
            "model_identity_observed",
            "usage_reconciled",
            "synthesizing",
            "completed",
        ):
            raise ValueError("policy_protocol_original_events_changed")
        expected = CONTRACT.preview_root(pair, pair.identity.created_at)
        if (
            root.status != "completed"
            or root.limits != RootLimits()
            or root.model_dump(exclude={"step", "status"})
            != expected.model_dump(exclude={"step", "status"})
        ):
            raise ValueError("policy_protocol_original_root_changed")
        with store.transaction() as connection:
            reservations = ledger._reservations(connection, record.root_id)
        reservations = sorted(reservations, key=lambda r: r.created_at)
        if len(reservations) != 2 or record.usage != ledger.usage(record.root_id, OWNER):
            raise ValueError("policy_protocol_original_usage_changed")
        previous = None
        for index, stage in enumerate(("control", "candidate")):
            packet = getattr(pair, stage)
            path = output / (case + "-" + stage + ".json")
            obs = checked_record(Observation, read_regular(path, 1048576))
            r = reservations[index]
            if (
                digest(path) != record.observation_hashes[index]
                or obs.declaration_hash != decl.scope
                or obs.case != case
                or obs.stage != stage
                or obs.wire_hash != packet.prompt_hash
                or obs.identity != decl.expected_identity
                or r.model_identity != decl.expected_identity
                or r.operation_id != obs.operation_id
                or r.operation_id != pair.identity.producer_id + ":" + stage
                or r.kind != "model"
                or r.state != "settled"
                or r.outcome != "ok"
                or r.retry_of is not None
                or r.attempt != 0
                or r.overrun
                or r.input_reserved != packet.input_tokens
                or r.output_reserved != 2048
                or (r.actual_input, r.actual_output) != (obs.actual_input, obs.actual_output)
                or r.created_at is None
                or r.reconciled_at is None
                or r.model_observed_at is None
                or not root.created_at
                <= r.created_at
                <= r.model_observed_at
                <= r.reconciled_at
                < root.deadline_at
                or (previous is not None and r.created_at < previous)
            ):
                raise ValueError("policy_protocol_original_reservation_changed")
            criterion(obs, packet)
            previous = r.reconciled_at
            total += 1
        usage = record.usage
        if (
            usage.unresolved
            or usage.tool_attempts
            or usage.input_tokens > 20000
            or usage.output_tokens > 4000
        ):
            raise ValueError("policy_protocol_original_budget_changed")
    if digest(db) != result.journal_hash:
        raise ValueError("policy_protocol_journal_changed")
    return {
        "scope": decl.scope,
        "evidence_kind": decl.evidence_kind,
        "model_calls": total,
        "unresolved": 0,
        "journal_hash": result.journal_hash,
        "research_execution_authorized": False,
    }


_SEAL = object()


class ActualProtocolProof:
    """Verifier-issued protocol evidence only; not an app or research capability."""

    __slots__ = ("scope", "journal_hash")

    def __init__(self, seal: object, scope: str, journal_hash: str) -> None:
        if seal is not _SEAL:
            raise ValueError("policy_protocol_verifier_required")
        object.__setattr__(self, "scope", scope)
        object.__setattr__(self, "journal_hash", journal_hash)

    def __setattr__(self, name: str, value: Any) -> None:
        raise AttributeError("immutable_protocol_proof")


def actual_proof(decl: Declaration, counter: Any) -> ActualProtocolProof:
    if decl.evidence_kind != "actual":
        raise ValueError("policy_protocol_actual_evidence_required")
    evidence = audit(decl, counter)
    return ActualProtocolProof(_SEAL, evidence["scope"], evidence["journal_hash"])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("check", "execute", "audit"))
    parser.add_argument("--declaration", type=Path, required=True)
    args = parser.parse_args()
    from research_assistant.adapters.tokenizer import QwenCounter
    from research_assistant.code_identity import default_model_profile

    decl = checked_record(Declaration, read_regular(args.declaration, 65536))
    counter = QwenCounter(decl.settings.data_dir, default_model_profile())
    if args.command == "execute":
        result = asyncio.run(execute(decl, counter))
    elif args.command == "audit":
        result = audit(decl, counter)
    else:
        result = check(decl, counter)
    print(encoded(result))


if __name__ == "__main__":
    main()
