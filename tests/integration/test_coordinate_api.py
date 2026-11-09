"""Dedicated owner-scoped controls and offline artifact dispatch; no actual mode grant."""

import asyncio
import json

import httpx
import pytest
from contracts.test_agent_evidence import comparison, passages
from integration.test_coordinate_graph import decisions, engine
from integration.test_coordinate_worker import agent_files as agent_files
from integration.test_coordinate_worker import counter_files as counter_files
from integration.test_coordinate_worker import setup as setup
from integration.test_coordinate_worker import workers as workers
from integration.test_investigate import call, finish

from research_assistant.config import Settings
from research_assistant.evidence import EvidenceError
from research_assistant.storage import StorageError


def controls(settings):
    from research_assistant.coordinate_api import CoordinateService

    return CoordinateService(settings)


@pytest.mark.asyncio
async def test_availability_and_public_admission_are_passive_and_closed(tmp_path):
    from research_assistant.api import create_app

    data = tmp_path / "absent"
    settings = Settings(data_dir=data)
    application = create_app(settings)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=application), base_url="http://localhost"
    ) as client:
        availability = await client.get("/api/coordinate/availability")
        assert availability.status_code == 200 and availability.json()["enabled"] is False
        assert (await client.get("/api/modes")).json()["default"] == "fixed"
        response = await client.post(
            "/api/coordinate/tasks",
            json={
                "mode": "coordinate",
                "question": "Compare methods",
                "corpus_id": "corpus:missing",
                "worker_count": 2,
            },
        )
        assert (
            response.status_code == 409 and response.json()["error"] == "coordinate_mode_not_ready"
        )
        for extra in (
            {"worker_count": 0},
            {"owner_id": "someone-else"},
            {"limits": {"max_model_calls": 99}},
        ):
            response = await client.post(
                "/api/coordinate/tasks",
                json={
                    "mode": "coordinate",
                    "question": "Compare methods",
                    "corpus_id": "corpus:missing",
                    **extra,
                },
            )
            assert response.status_code == 422
    assert not data.exists()


@pytest.mark.asyncio
async def test_saved_coordinate_routes_are_owner_checked_and_do_not_execute(workers, monkeypatch):
    import research_assistant.api as api

    s = workers
    decisions(s, lambda body: [finish()])
    joined = await engine(s).execute()
    service = controls(s.runner.settings)
    monkeypatch.setattr(api, "LOCAL_OWNER", s.plan.owner_id)
    application = api.create_app(s.runner.settings, coordinate=service)
    before = len(s.captured)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=application), base_url="http://localhost"
    ) as client:
        base = "/api/coordinate/tasks/" + s.plan.task_id
        status = await client.get(base)
        assert status.status_code == 200 and status.json()["request"]["mode"] == "coordinate"
        assert status.json()["worker_count"] == 2 and len(status.json()["workers"]) == 2
        assert (await client.get(base + "/report")).json() == joined.report.model_dump(mode="json")
        assert (await client.get(base + "/provenance")).json() == joined.provenance.model_dump(
            mode="json"
        )
        trace = await client.get(base + "/trace")
        assert trace.status_code == 200 and trace.json()["schema_version"] == "coordinate-trace-v1"
        assert (await client.get(base + "/export?format=bundle")).json()[
            "schema_version"
        ] == "coordinate-portable-bundle-v1"
        assert (
            (await client.get(base + "/export")).headers["content-type"].startswith("text/markdown")
        )
        assert (await client.post(base + "/resume", json={})).status_code == 409
        monkeypatch.setattr(api, "LOCAL_OWNER", "owner:other")
        for suffix in ("", "/report", "/provenance", "/trace", "/export?format=bundle"):
            assert (await client.get(base + suffix)).status_code == 404
        for suffix in ("/cancel", "/resume"):
            assert (await client.post(base + suffix, json={})).status_code == 404
    assert len(s.captured) == before


@pytest.mark.asyncio
async def test_portable_coordinate_bundle_is_independently_verified_without_assets(
    workers, tmp_path, monkeypatch
):
    from research_assistant.coordinate_artifacts import verify_coordinate_bundle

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
    joined = await engine(s).execute()
    bundle = controls(s.runner.settings).export_bundle(s.plan.task_id, s.plan.owner_id)
    assert bundle.report.findings and len(bundle.report.citations) == 1
    import research_assistant.coordinate_evidence as evidence
    from research_assistant.storage import Store

    def forbidden(*args, **kwargs):
        pytest.fail("portable verification opened original source/storage assets")

    monkeypatch.setattr(evidence, "source_reader", forbidden)
    monkeypatch.setattr(Store, "get_manifest", forbidden)
    assert verify_coordinate_bundle(bundle) == joined
    path = tmp_path / "coordinate.json"
    path.write_text(bundle.model_dump_json())
    from research_assistant.cli import main

    before = len(s.captured)
    assert main(["inspect-bundle", "--path", str(path)]) == 0
    assert len(s.captured) == before
    assert verify_coordinate_bundle(type(bundle).model_validate_json(path.read_text())) == joined
    changed = bundle.model_copy(update={"reservations": bundle.reservations[:-1]})
    with pytest.raises((EvidenceError, ValueError, StorageError)):
        verify_coordinate_bundle(changed)
    changed = bundle.model_copy(update={"objects": bundle.objects[:-1]})
    with pytest.raises((EvidenceError, ValueError, StorageError)):
        verify_coordinate_bundle(changed)


def test_coordinate_cli_availability_help_and_doctor_remain_passive(tmp_path, capsys):
    from research_assistant.cli import main

    settings = tmp_path / "settings.toml"
    data = tmp_path / "absent"
    settings.write_text(f'data_dir = "{data}"\n')
    assert main(["coordinate", "availability", "--settings", str(settings)]) == 0
    assert json.loads(capsys.readouterr().out)["enabled"] is False
    assert main(["doctor", "--config", str(settings), "--json"]) == 0
    assert not data.exists()


@pytest.mark.asyncio
async def test_controlled_api_creation_schedules_only_one_original_root(workers, monkeypatch):
    from test_agent_readiness import response_for

    import research_assistant.api as api

    s = workers
    generated = []

    def serve(request):
        raw = response_for(request.url.path)
        if request.url.path == "/api/chat":
            generated.append(json.loads(request.content))
            raw.update(
                prompt_eval_count=100,
                eval_count=20,
                message={"role": "assistant", "content": "", "tool_calls": [finish()]},
            )
        return httpx.Response(200, json=raw)

    s.runner.transport = httpx.MockTransport(serve)
    service = controls(s.runner.settings)
    # Trusted test-only admission stub. All produced packets remain fixture-labelled;
    # availability and real public admission stay closed in the actual service.
    monkeypatch.setattr(service, "_execution", lambda: (s.runner, None))
    monkeypatch.setattr(api, "LOCAL_OWNER", s.plan.owner_id)
    application = api.create_app(s.runner.settings, coordinate=service)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=application), base_url="http://localhost"
    ) as client:
        assert (await client.get("/api/coordinate/availability")).json()["enabled"] is False
        response = await client.post(
            "/api/coordinate/tasks",
            json={
                "question": "Inspect methods",
                "corpus_id": s.plan.submission.corpus_id,
                "mode": "coordinate",
                "worker_count": 2,
            },
        )
        assert response.status_code == 202
        task_id = response.json()["task_id"]
        pending = list(application.state.jobs.values())
        await asyncio.gather(*pending)
        view = (await client.get("/api/coordinate/tasks/" + task_id)).json()
        assert view["status"] == "partial" and view["usage"]["model_calls"] == 2
        assert service.ledger.usage(s.plan.task_id, s.plan.owner_id).model_calls == 0
        bundle = service.export_bundle(task_id, s.plan.owner_id)
        assert bundle.plan.evidence_kind == "fixture" and len(generated) == 2


@pytest.mark.asyncio
async def test_coordinate_and_legacy_share_workspace_busy_admission(tmp_path):
    from research_assistant.api import create_app

    application = create_app(Settings(data_dir=tmp_path / "absent"))
    job = asyncio.create_task(asyncio.Event().wait())
    application.state.jobs["task:busy"] = job
    try:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=application), base_url="http://localhost"
        ) as client:
            for route, mode in (("/api/coordinate/tasks", "coordinate"), ("/api/tasks", "fixed")):
                response = await client.post(
                    route, json={"question": "Inspect", "corpus_id": "corpus:1", "mode": mode}
                )
                assert response.status_code == 409 and response.json()["error"] == "workspace_busy"
    finally:
        job.cancel()
        await asyncio.gather(job, return_exceptions=True)
    assert not (tmp_path / "absent").exists()


@pytest.mark.asyncio
async def test_recorded_host_source_rejection_survives_portable_verification(workers, monkeypatch):
    from research_assistant.adapters.sources import SourceError
    from research_assistant.coordinate_artifacts import verify_coordinate_bundle
    from research_assistant.coordinate_evidence import CoordinateEvidence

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
    original = CoordinateEvidence._sources

    def rejected(self, snapshot, manifest):
        if snapshot.worker_id == "methods":
            raise SourceError("cache_integrity")
        return original(self, snapshot, manifest)

    with monkeypatch.context() as scoped:
        scoped.setattr(CoordinateEvidence, "_sources", rejected)
        joined = await engine(s).execute()
    assert joined.report.findings and joined.provenance.origins[0].worker_ids == ("results",)
    service = controls(s.runner.settings)
    bundle = service.export_bundle(s.plan.task_id, s.plan.owner_id)
    assert verify_coordinate_bundle(bundle) == joined
    trace = service.trace(s.plan.task_id, s.plan.owner_id)
    methods = next(w for w in trace["workers"] if w["slot"]["worker_id"] == "methods")
    assert methods["result"]["stop_code"] == "source_integrity"
    assert methods["result"]["finish"] is None


def test_coordinate_host_callback_runs_after_plan_before_root_commit(workers, monkeypatch):
    from research_assistant.coordinate_contracts import CoordinatePlan

    s = workers
    service = controls(s.runner.settings)
    monkeypatch.setattr(service, "_execution", lambda: (s.runner, None))
    seen = []

    def on_admit(task):
        plan = CoordinatePlan.model_validate_json(
            (service.directory(task.task_id) / "plan.json").read_bytes()
        )
        assert plan.task_id == task.task_id and plan.root_request == task.request
        with pytest.raises(StorageError):
            service.store.get_task(task.task_id, task.owner_id)
        seen.append(task.task_id)

    task = service.create(s.plan.submission, s.plan.owner_id, on_admit=on_admit)
    assert seen == [task.task_id]
    assert service.task(task.task_id, task.owner_id) == task
    assert not s.captured  # No research generation by admission.


@pytest.mark.asyncio
async def test_public_eligible_coordinate_delete_guards_status_artifacts_and_stale_state(
    workers, monkeypatch
):
    from research_assistant.personal_contracts import ReportDeletionInput
    from research_assistant.retention import ReportRetentionService, root_hash

    s = workers
    service = controls(s.runner.settings)
    monkeypatch.setattr(service, "_execution", lambda: (s.runner, None))
    retention = ReportRetentionService(s.runner.settings.data_dir, service.store)
    task = service.create(s.plan.submission, s.plan.owner_id, on_admit=retention.issue)
    stale_state = service.state(task.task_id, task.owner_id)
    from test_agent_readiness import response_for

    captured = []

    def serve(request):
        # This test admits a NEW original root; the shared setup transport asserts task:tools.
        assert service.ledger.usage(task.task_id, task.owner_id).model_calls >= 1
        assert service.ledger.usage(s.plan.task_id, s.plan.owner_id).model_calls == 0
        body = response_for(request.url.path)
        if request.url.path == "/api/chat":
            captured.append(json.loads(request.content))
            body.update(prompt_eval_count=100, eval_count=20)
            body["message"] = {"role": "assistant", "content": "", "tool_calls": [finish()]}
        return httpx.Response(200, json=body)

    s.runner.transport = httpx.MockTransport(serve)
    joined = await service.execute(task.task_id, task.owner_id)
    assert len(captured) == 2, [
        (w["slot"]["status"], w["result"]["stop_code"])
        for w in service.trace(task.task_id, task.owner_id)["workers"]
    ]
    assert service.read(task.task_id, task.owner_id) == joined
    before = service.store.get_task(task.task_id, task.owner_id)
    usage = service.ledger.usage(task.task_id, task.owner_id)
    retention.delete(
        task.task_id, task.owner_id, ReportDeletionInput(expected_root_hash=root_hash(before))
    )
    view = service.inspect(task.task_id, task.owner_id)
    assert view["report"] is None and not view["checkpoint_available"]
    assert view["retention"]["status"] == "deleted" and view["workers"] == []
    for read in (
        service.plan,
        service.read,
        service.export_bundle,
        service.trace,
        service.markdown,
    ):
        with pytest.raises(StorageError, match="report_artifacts_deleted"):
            read(task.task_id, task.owner_id)
    with pytest.raises(StorageError, match="report_artifacts_deleted"):
        stale_state.put(s.plan.submission)
    assert service.store.get_task(task.task_id, task.owner_id) == before
    assert service.ledger.usage(task.task_id, task.owner_id) == usage
    assert len(captured) == 2 and not s.captured
