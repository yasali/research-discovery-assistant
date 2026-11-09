"""Real graph fixtures cannot grant actual readiness, even with reshaped top-level flags."""

from datetime import timedelta
from types import SimpleNamespace

import pytest
from contracts.test_agent_evidence import comparison, passages
from integration.test_coordinate_graph import decisions, engine
from integration.test_coordinate_worker import agent_files as agent_files
from integration.test_coordinate_worker import counter_files as counter_files
from integration.test_coordinate_worker import setup as setup
from integration.test_coordinate_worker import workers as workers
from integration.test_investigate import call

from research_assistant.contracts import canonical_json, text_sha256
from research_assistant.coordinate_api import CoordinateService
from research_assistant.coordinate_readiness import (
    CoordinateCase,
    CoordinateDeclaration,
    CoordinateHttp,
    CoordinateIntent,
    CoordinateObservation,
    _validate_case,
)


@pytest.mark.asyncio
@pytest.mark.parametrize("reshape", [False, True])
async def test_actual_gate_rejects_genuine_fixture_or_relabelled_plan(workers, reshape):
    s = workers
    p = next(p for p in passages(s.service) if p.source_type == "full_text")
    decisions(
        s,
        lambda body: (
            [call("read_passage", {"passage_id": p.passage_id})]
            if len(body["messages"]) == 2
            else [comparison(p)]
        ),
    )
    await engine(s).execute()
    bundle = CoordinateService(s.runner.settings).export_bundle(s.plan.task_id, s.plan.owner_id)
    declaration = CoordinateDeclaration(
        schema_version="coordinate-qualification-declaration-v1",
        attempt_id="a" * 32,
        code_hash=s.plan.code_hash,
        lock_hash=s.plan.lock_hash,
        settings_hash=s.plan.settings_hash,
        single_proof_hash=s.plan.native_proof_hash,
        operator_hash=text_sha256("operator"),
        submissions=tuple(s.plan.submission.model_copy(update={"worker_count": n}) for n in (1, 2)),
    )
    started = bundle.task.created_at - timedelta(microseconds=1)
    observation = CoordinateObservation(
        schema_version="coordinate-qualification-observation-v1",
        evidence_kind="actual_local_model",
        backend="native_async_http_transport",
        declaration_hash=declaration.identity_hash,
        operator_hash=declaration.operator_hash,
        case=2,
        task_id=bundle.task.task_id,
        started_at=started,
        finished_at=bundle.captured_at + timedelta(microseconds=1),
        model_endpoint=s.runner.settings.model_endpoint,
        requests=(
            CoordinateHttp(
                method="GET",
                route="/api/tags",
                status=200,
                started_at=bundle.task.created_at,
                finished_at=bundle.captured_at,
                request_hash=text_sha256(""),
                response_hash=text_sha256("fixture"),
            ),
        ),
    )
    if reshape:
        # Adversarial untrusted copy, never written into the original fixture journal.
        bundle = bundle.model_copy(
            update={
                "task": bundle.task.model_copy(update={"owner_id": "local-coordinate-check"}),
                "plan": bundle.plan.model_copy(
                    update={
                        "owner_id": "local-coordinate-check",
                        "evidence_kind": "actual_local_model",
                    }
                ),
            }
        )
    case = CoordinateCase(
        schema_version="coordinate-qualification-case-v1",
        bundle=bundle,
        intent=CoordinateIntent(
            schema_version="coordinate-qualification-intent-v1",
            declaration_hash=declaration.identity_hash,
            case=2,
            started_at=started,
        ),
        observation=observation,
    )
    before = canonical_json(s.service.store.get_task(s.plan.task_id, s.plan.owner_id))
    with pytest.raises((ValueError, RuntimeError)):
        _validate_case(
            s.runner.settings,
            declaration,
            case,
            2,
            SimpleNamespace(identity_hash=s.plan.native_proof_hash),
        )
    assert canonical_json(s.service.store.get_task(s.plan.task_id, s.plan.owner_id)) == before
    assert CoordinateService(s.runner.settings).availability()["enabled"] is False


@pytest.mark.asyncio
async def test_http_inventory_binds_every_wire_response_usage_identity_and_deadline(
    workers, monkeypatch
):
    """Isolated HTTP contract over genuine fixture ledgers; outer actual gate remains closed."""
    import json

    import research_assistant.coordinate_readiness as module
    from research_assistant.agent_state import SavedCall
    from research_assistant.coordinate_contracts import CoordinateCheckpoint, WorkerSnapshot

    s = workers
    p = next(p for p in passages(s.service) if p.source_type == "full_text")
    decisions(
        s,
        lambda body: (
            [call("read_passage", {"passage_id": p.passage_id})]
            if len(body["messages"]) == 2
            else [comparison(p)]
        ),
    )
    await engine(s).execute()
    bundle = CoordinateService(s.runner.settings).export_bundle(s.plan.task_id, s.plan.owner_id)
    objects = {o.sha256: o.body for o in bundle.objects}
    cp = CoordinateCheckpoint.model_validate_json(objects[bundle.task.checkpoint_hash])
    calls = {}
    for slot in cp.slots:
        snapshot = WorkerSnapshot.model_validate_json(objects[slot.snapshot_hash])
        for raw in snapshot.result.calls:
            c = SavedCall.model_validate_json(json.dumps(raw))
            calls[c.operation_id] = c
    models = [r for r in bundle.reservations if r.kind == "model"]
    identity = models[0].model_identity
    monkeypatch.setattr(
        module,
        "public_single_recipe",
        lambda: SimpleNamespace(
            runtime_version=identity.runtime_version, template_hash=identity.template_hash
        ),
    )
    rows = []
    for r in models:
        c = calls[r.operation_id]
        completion = dict(
            model=identity.model_tag,
            done=True,
            done_reason="stop",
            prompt_eval_count=r.actual_input,
            eval_count=r.actual_output,
            message=c.public_response.model_dump(mode="json"),
        )
        rows.append(
            CoordinateHttp(
                method="POST",
                route="/api/chat",
                status=200,
                started_at=r.model_observed_at,
                finished_at=r.reconciled_at,
                request_json=c.wire_json,
                request_hash=text_sha256(c.wire_json),
                response_hash=text_sha256(json.dumps(completion)),
                public_completion_json=json.dumps(completion),
                operation_id=r.operation_id,
            )
        )
    observation = CoordinateObservation(
        schema_version="coordinate-qualification-observation-v1",
        evidence_kind="actual_local_model",
        backend="native_async_http_transport",
        declaration_hash="1" * 64,
        operator_hash="2" * 64,
        case=2,
        task_id=bundle.task.task_id,
        started_at=bundle.task.created_at,
        finished_at=bundle.captured_at,
        model_endpoint=s.runner.settings.model_endpoint,
        requests=tuple(rows),
    )
    module._validate_http(s.runner.settings, bundle.task, bundle.reservations, calls, observation)
    # Contract mutations are in-memory only; no source, root, journal or proof is rewritten.
    variants = [
        tuple(rows[:-1]),
        (*rows, rows[0]),
        (rows[0].model_copy(update={"request_json": "{}"}), *rows[1:]),
        (rows[0].model_copy(update={"operation_id": "model:foreign"}), *rows[1:]),
        (rows[0].model_copy(update={"finished_at": bundle.task.deadline_at}), *rows[1:]),
    ]
    for field, value in (
        ("prompt_eval_count", 999),
        ("eval_count", True),
        ("done_reason", "length"),
        ("model", "other"),
        ("message", {"role": "assistant", "content": "invented"}),
    ):
        completion = json.loads(rows[0].public_completion_json)
        completion[field] = value
        variants.append(
            (
                rows[0].model_copy(update={"public_completion_json": json.dumps(completion)}),
                *rows[1:],
            )
        )
    for requests in variants:
        with pytest.raises((ValueError, RuntimeError)):
            module._validate_http(
                s.runner.settings,
                bundle.task,
                bundle.reservations,
                calls,
                observation.model_copy(update={"requests": requests}),
            )
    changed = tuple(
        r.model_copy(update={"model_identity": None, "model_observed_at": None})
        if r == models[0]
        else r
        for r in bundle.reservations
    )
    with pytest.raises(ValueError, match="coordinate_http_reservation"):
        module._validate_http(s.runner.settings, bundle.task, changed, calls, observation)
    assert CoordinateService(s.runner.settings).availability()["enabled"] is False
