"""Prospective, passive Coordinate proof verification and explicit data-only publication."""

import json
from pathlib import Path
from typing import Literal, Self

from pydantic import AwareDatetime, Field, model_validator

from research_assistant.acquisition import (
    _json_object,
    _reject_constant,
    _write_atomic,
    read_regular,
)
from research_assistant.agent_capabilities import _public
from research_assistant.agent_state import SavedCall
from research_assistant.budgets import Reservation
from research_assistant.code_identity import lock_hash, package_hash
from research_assistant.comparison_manifest import checked_record
from research_assistant.config import Settings
from research_assistant.contracts import Identifier, Sha256, TaskRecord, canonical_json, text_sha256
from research_assistant.coordinate_artifacts import verify_coordinate_bundle
from research_assistant.coordinate_contracts import (
    CoordinateBundle,
    CoordinateCheckpoint,
    CoordinateRecord,
    CoordinateSubmission,
    WorkerEvidence,
    WorkerSnapshot,
)
from research_assistant.public_single import validate_public_single
from research_assistant.single_activation import SingleActivationProof, load_single_activation
from research_assistant.single_readiness import public_single_recipe, single_settings_hash
from research_assistant.storage import StorageError, Store

QUALIFICATION_OWNER = "local-coordinate-check"


class CoordinateDeclaration(CoordinateRecord):
    schema_version: Literal["coordinate-qualification-declaration-v1"]
    attempt_id: str = Field(pattern=r"^[0-9a-f]{32}$")
    code_hash: Sha256
    lock_hash: Sha256
    settings_hash: Sha256
    single_proof_hash: Sha256
    operator_hash: Sha256
    submissions: tuple[CoordinateSubmission, ...] = Field(min_length=2, max_length=2)

    @model_validator(mode="after")
    def cases(self) -> Self:
        one, two = self.submissions
        if (
            one.worker_count != 1
            or two.worker_count != 2
            or one != two.model_copy(update={"worker_count": 1})
        ):
            raise ValueError("coordinate_declaration_cases")
        return self


class CoordinateIntent(CoordinateRecord):
    schema_version: Literal["coordinate-qualification-intent-v1"]
    declaration_hash: Sha256
    case: int = Field(strict=True, ge=1, le=2)
    started_at: AwareDatetime


class CoordinateHttp(CoordinateRecord):
    method: Literal["GET", "POST"]
    route: Literal["/api/version", "/api/tags", "/api/show", "/api/chat"]
    status: Literal[200]
    started_at: AwareDatetime
    finished_at: AwareDatetime
    request_hash: Sha256
    response_hash: Sha256
    request_json: str = Field(default="", max_length=1_048_576)
    # Public completion only, excluding provider private thinking and other internal fields.
    public_completion_json: str | None = Field(default=None, max_length=262_144)
    operation_id: Identifier | None = None

    @model_validator(mode="after")
    def valid_http(self) -> Self:
        post = self.route in {"/api/show", "/api/chat"}
        chat = self.route == "/api/chat"
        if (
            self.method != ("POST" if post else "GET")
            or self.finished_at < self.started_at
            or self.request_hash != text_sha256(self.request_json)
            or (self.operation_id is not None) != chat
            or (self.public_completion_json is not None) != chat
        ):
            raise ValueError("coordinate_http_observation")
        return self


class CoordinateObservation(CoordinateRecord):
    schema_version: Literal["coordinate-qualification-observation-v1"]
    evidence_kind: Literal["actual_local_model"]
    backend: Literal["native_async_http_transport"]
    declaration_hash: Sha256
    operator_hash: Sha256
    case: int = Field(strict=True, ge=1, le=2)
    task_id: Identifier
    started_at: AwareDatetime
    finished_at: AwareDatetime
    model_endpoint: str = Field(min_length=1, max_length=256)
    requests: tuple[CoordinateHttp, ...] = Field(min_length=1, max_length=70)

    @model_validator(mode="after")
    def times(self) -> Self:
        if self.finished_at < self.started_at or any(
            not self.started_at <= r.started_at <= r.finished_at <= self.finished_at
            for r in self.requests
        ):
            raise ValueError("coordinate_observation_time")
        return self


class CoordinateCase(CoordinateRecord):
    schema_version: Literal["coordinate-qualification-case-v1"]
    intent: CoordinateIntent
    observation: CoordinateObservation
    bundle: CoordinateBundle


class CoordinateActivation(CoordinateRecord):
    schema_version: Literal["public-coordinate-activation-v1"]
    declaration: CoordinateDeclaration
    case_hashes: tuple[Sha256, ...] = Field(min_length=2, max_length=2)

    @model_validator(mode="after")
    def distinct(self) -> Self:
        if self.case_hashes[0] == self.case_hashes[1]:
            raise ValueError("coordinate_duplicate_case")
        return self


def activation_path(settings: Settings) -> Path:
    return settings.data_dir.resolve() / "qualifications/public-coordinate-active.json"


def qualification_directory(settings: Settings, declaration: CoordinateDeclaration) -> Path:
    return settings.data_dir.resolve() / "qualifications/coordinate" / declaration.identity_hash


def _read(path: Path, maximum: int) -> bytes:
    if path.absolute() != path.resolve():
        raise ValueError("coordinate_proof_path")
    return read_regular(path, maximum)


def _current(settings: Settings, declaration: CoordinateDeclaration) -> SingleActivationProof:
    declaration = checked_record(CoordinateDeclaration, canonical_json(declaration).encode())
    if (
        declaration.code_hash != package_hash()
        or declaration.lock_hash != lock_hash()
        or declaration.settings_hash != single_settings_hash(settings)
        or any(s.corpus_id != public_single_recipe().corpus_id for s in declaration.submissions)
    ):
        raise ValueError("coordinate_scope_changed")
    single = load_single_activation(settings)
    if single.identity_hash != declaration.single_proof_hash:
        raise ValueError("coordinate_single_changed")
    return single


def _validate_case(
    settings: Settings,
    declaration: CoordinateDeclaration,
    case: CoordinateCase,
    number: int,
    single: SingleActivationProof,
) -> None:
    from research_assistant.coordinate_api import CoordinateService

    case = checked_record(CoordinateCase, canonical_json(case).encode())
    intent, observation, bundle = case.intent, case.observation, case.bundle
    task, plan = bundle.task, bundle.plan
    if (
        intent.declaration_hash != declaration.identity_hash
        or observation.declaration_hash != declaration.identity_hash
        or observation.operator_hash != declaration.operator_hash
        or intent.case != number
        or observation.case != number
        or observation.task_id != task.task_id
        or task.owner_id != QUALIFICATION_OWNER
        or plan.evidence_kind != "actual_local_model"
        or plan.native_proof_hash != single.identity_hash
        or plan.code_hash != declaration.code_hash
        or plan.lock_hash != declaration.lock_hash
        or plan.settings_hash != declaration.settings_hash
        or plan.submission != declaration.submissions[number - 1]
        or observation.model_endpoint != settings.model_endpoint
        or not intent.started_at == observation.started_at <= task.created_at
        or not task.created_at < observation.finished_at < task.deadline_at
        or not task.created_at <= bundle.captured_at <= observation.finished_at
        or task.status not in {"completed", "partial"}
        or not bundle.report.citations
        or task.execution_context is None
        or task.execution_context.evaluation is not None
    ):
        raise ValueError("coordinate_case_binding")
    verify_coordinate_bundle(bundle)
    # Reuse native public source/corpus/limits validation, without changing the internal owner.
    validate_public_single(
        settings,
        Store(settings.data_dir / "state.sqlite3"),
        task.request,
        "local-user",
        task.limits,
    )
    service = CoordinateService(settings)
    live = service.export_bundle(task.task_id, QUALIFICATION_OWNER)
    if live.model_dump(mode="json", exclude={"captured_at"}) != bundle.model_dump(
        mode="json", exclude={"captured_at"}
    ):
        raise ValueError("coordinate_original_journal_changed")
    records = bundle.reservations
    if not records or any(
        r.state != "settled"
        or r.outcome != "ok"
        or r.overrun
        or r.retry_of is not None
        or r.attempt
        or r.created_at is None
        or r.reconciled_at is None
        or not task.created_at <= r.created_at <= r.reconciled_at < task.deadline_at
        for r in records
    ):
        raise ValueError("coordinate_usage_unproven")
    objects = {o.sha256: o.body for o in bundle.objects}
    checkpoint = CoordinateCheckpoint.model_validate_json(objects[task.checkpoint_hash or ""])
    calls: dict[str, SavedCall] = {}
    for slot in checkpoint.slots:
        snapshot = WorkerSnapshot.model_validate_json(objects[slot.snapshot_hash or ""])
        evidence = WorkerEvidence.model_validate_json(objects[slot.evidence_hash or ""])
        if (
            evidence.status != "completed"
            or not evidence.citations
            or evidence.failure_code is not None
            or evidence.evidence_kind != "actual_local_model"
            or snapshot.result.evidence_kind != "actual_local_model"
            or snapshot.result.stop_code is not None
        ):
            raise ValueError("coordinate_worker_unqualified")
        for raw in snapshot.result.calls:
            call = SavedCall.model_validate_json(json.dumps(raw))
            if not call.sdk_matches or not call.chat_started or call.provider_failure is not None:
                raise ValueError("coordinate_call_unproven")
            if call.operation_id is None or call.operation_id in calls:
                raise ValueError("coordinate_call_inventory")
            calls[call.operation_id] = call
    _validate_http(settings, task, records, calls, observation)


def _validate_http(
    settings: Settings,
    task: TaskRecord,
    records: tuple[Reservation, ...],
    calls: dict[str, SavedCall],
    observation: CoordinateObservation,
) -> None:
    models = {r.operation_id: r for r in records if r.kind == "model"}
    chats = [r for r in observation.requests if r.route == "/api/chat"]
    if (
        set(models) != set(calls)
        or len(chats) != len(models)
        or {r.operation_id for r in chats} != set(models)
    ):
        raise ValueError("coordinate_http_inventory")
    for row in observation.requests:
        if not task.created_at <= row.started_at <= row.finished_at < task.deadline_at:
            raise ValueError("coordinate_http_late")
        if row.route != "/api/chat":
            continue
        key = row.operation_id
        assert key is not None
        reservation, call = models[key], calls[key]
        identity = reservation.model_identity
        if (
            identity is None
            or identity.model_tag != settings.model_tag
            or identity.digest != settings.expected_model_digest
            or identity.runtime_version != public_single_recipe().runtime_version
            or identity.template_hash != public_single_recipe().template_hash
            or reservation.model_observed_at is None
            or reservation.created_at is None
            or reservation.reconciled_at is None
            or not reservation.created_at <= reservation.model_observed_at <= row.started_at
            or not row.finished_at <= reservation.reconciled_at
            or call.wire_json != row.request_json
        ):
            raise ValueError("coordinate_http_reservation")
        completion = json.loads(
            row.public_completion_json or "null",
            object_pairs_hook=_json_object,
            parse_constant=_reject_constant,
        )
        if (
            not isinstance(completion, dict)
            or set(completion)
            != {"model", "done", "done_reason", "prompt_eval_count", "eval_count", "message"}
            or completion["model"] != settings.model_tag
            or completion["done"] is not True
            or completion["done_reason"] != "stop"
            or type(completion["prompt_eval_count"]) is not int
            or type(completion["eval_count"]) is not int
            or completion["prompt_eval_count"] != reservation.actual_input
            or completion["eval_count"] != reservation.actual_output
            or _public(completion["message"]) != call.public_response
        ):
            raise ValueError("coordinate_http_response")


def _validate(
    settings: Settings,
    proof: CoordinateActivation,
    operator: bytes,
    cases: tuple[CoordinateCase, ...],
) -> SingleActivationProof:
    proof = checked_record(CoordinateActivation, canonical_json(proof).encode())
    single = _current(settings, proof.declaration)
    root = qualification_directory(settings, proof.declaration)
    if _read(root / "declaration.json", 16_384) != canonical_json(proof.declaration).encode():
        raise ValueError("coordinate_prospective_declaration")
    if _read(root / "operator.py", 131_072) != operator:
        raise ValueError("coordinate_prospective_operator")
    for number, case in enumerate(cases, 1):
        if _read(root / f"intent-{number}.json", 16_384) != canonical_json(case.intent).encode():
            raise ValueError("coordinate_prospective_intent")
    if len(operator) > 131_072 or text_sha256(operator.decode()) != proof.declaration.operator_hash:
        raise ValueError("coordinate_operator_changed")
    if tuple(c.identity_hash for c in cases) != proof.case_hashes:
        raise ValueError("coordinate_case_reference")
    if cases[0].bundle.task.task_id == cases[1].bundle.task.task_id or (
        cases[0].observation.finished_at > cases[1].intent.started_at
    ):
        raise ValueError("coordinate_case_order")
    for number, case in enumerate(cases, 1):
        _validate_case(settings, proof.declaration, case, number, single)
    _current(settings, proof.declaration)
    return single


def load_coordinate_activation(settings: Settings) -> CoordinateActivation:
    """Passive reader: no inference, write, subprocess, provisioning or migration."""
    try:
        pointer = activation_path(settings)
        raw = _read(pointer, 32_768)
        proof = checked_record(CoordinateActivation, raw)
        if (
            raw.decode() != canonical_json(proof)
            or _read(pointer.parent / "public-coordinate" / (proof.identity_hash + ".json"), 32_768)
            != raw
        ):
            raise ValueError("coordinate_immutable_proof")
        root = qualification_directory(settings, proof.declaration)
        if _read(root / "declaration.json", 16_384) != canonical_json(proof.declaration).encode():
            raise ValueError("coordinate_declaration_changed")
        operator = _read(root / "operator.py", 131_072)
        cases = tuple(
            checked_record(CoordinateCase, _read(root / (h + ".json"), 40 * 1024 * 1024))
            for h in proof.case_hashes
        )
        _validate(settings, proof, operator, cases)
        return proof
    except Exception:
        raise StorageError("coordinate_mode_not_ready") from None


def require_same_coordinate_activation(settings: Settings, proof: CoordinateActivation) -> None:
    """Dispatch fence; full source/journal verification is performed at service admission."""
    try:
        _current(settings, proof.declaration)
        pointer = activation_path(settings)
        body = canonical_json(proof).encode()
        if (
            _read(pointer, 32_768) != body
            or _read(pointer.parent / "public-coordinate" / (proof.identity_hash + ".json"), 32_768)
            != body
        ):
            raise ValueError("coordinate_pointer_changed")
    except Exception:
        raise StorageError("coordinate_mode_not_ready") from None


def publish_coordinate_activation(
    settings: Settings,
    declaration: CoordinateDeclaration,
    operator: bytes,
    cases: tuple[CoordinateCase, ...],
) -> CoordinateActivation:
    """Explicit post-evidence data-only publisher; all verification precedes every write."""
    try:
        proof = CoordinateActivation(
            schema_version="public-coordinate-activation-v1",
            declaration=declaration,
            case_hashes=tuple(c.identity_hash for c in cases),
        )
        _validate(settings, proof, operator, cases)
        root = qualification_directory(settings, declaration)
        pointer = activation_path(settings)
        outputs = [
            (root / "declaration.json", canonical_json(declaration).encode()),
            (root / "operator.py", operator),
            *((root / (c.identity_hash + ".json"), canonical_json(c).encode()) for c in cases),
            (
                pointer.parent / "public-coordinate" / (proof.identity_hash + ".json"),
                canonical_json(proof).encode(),
            ),
        ]
        if any(path.absolute() != path.resolve() for path, _ in outputs) or (
            pointer.absolute() != pointer.resolve()
        ):
            raise ValueError("coordinate_publish_path")
        for path, body in outputs:
            _write_atomic(path, body, immutable=True)
        _current(settings, declaration)
        _write_atomic(pointer, canonical_json(proof).encode())
        return proof
    except Exception:
        raise StorageError("coordinate_mode_not_ready") from None
