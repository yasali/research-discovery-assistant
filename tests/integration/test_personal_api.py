"""Local explicit actions, exact sparse values and owned saved controls without mode activation."""

import asyncio
import json

import httpx
import pytest
from contracts.test_personal_feedback import body
from contracts.test_personal_feedback import original as original
from contracts.test_personal_feedback import prepared as prepared

from research_assistant.api import create_app
from research_assistant.config import Settings


@pytest.mark.asyncio
async def test_missing_personal_listing_and_helpful_retention_reads_are_passive(tmp_path):
    data = tmp_path / "absent"
    application = create_app(Settings(data_dir=data))
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=application), base_url="http://localhost"
    ) as client:
        preferences = await client.get("/api/personal/preferences")
        assert preferences.status_code == 200 and preferences.json() == {
            "preferences": [],
            "storage_present": False,
        }
        feedback = await client.get("/api/personal/feedback")
        assert feedback.status_code == 200 and feedback.json()["feedback"] == []
        assert (await client.get("/api/modes")).json()["default"] == "fixed"
        assert not (await client.get("/api/coordinate/availability")).json()["enabled"]
    assert not data.exists()


@pytest.mark.asyncio
async def test_preference_lifecycle_overrides_stale_preview_and_exact_personal_task(
    original, monkeypatch
):
    import research_assistant.api as api

    service, workflow, task, report, captured = original
    monkeypatch.setattr(api, "LOCAL_OWNER", task.owner_id)
    application = create_app(service.settings, workflow=workflow)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=application), base_url="http://localhost"
    ) as client:
        response = await client.post(
            "/api/personal/preferences",
            json={"preference": {"kind": "topic", "value": "unmatchableword"}},
        )
        assert response.status_code == 201
        saved = response.json()
        ref = {"preference_id": saved["preference_id"], "version": saved["version"]}
        draft = {
            "corpus_id": task.request.corpus_id,
            "selected": [ref],
            "explicit": {"filters": {"year_from": None, "full_text_only": False}},
        }
        preview = (await client.post("/api/personal/preview", json=draft)).json()
        assert preview["request"]["question"] == "unmatchableword"
        assert preview["request"]["filters"]["full_text_only"] is False
        changed = await client.post(
            f"/api/personal/preferences/{saved['preference_id']}/edit",
            json={
                "expected_version": 1,
                "preference": {"kind": "topic", "value": "newunmatchableword"},
            },
        )
        assert changed.status_code == 200 and changed.json()["version"] == 2
        denied = await client.post(
            "/api/personal/tasks", json={"draft": draft, "preview_hash": preview["preview_hash"]}
        )
        assert denied.status_code == 409 and denied.json()["error"] == "personal_stale"
        draft["selected"][0]["version"] = 2
        current = (await client.post("/api/personal/preview", json=draft)).json()
        response = await client.post(
            "/api/personal/tasks", json={"draft": draft, "preview_hash": current["preview_hash"]}
        )
        assert response.status_code == 202
        task_id = response.json()["task_id"]
        await asyncio.gather(*list(application.state.jobs.values()))
        context = (await client.get(f"/api/personal/tasks/{task_id}/context")).json()
        assert context["context"]["selected"][0]["version"] == 2
        retention = (await client.get(f"/api/personal/tasks/{task_id}/retention")).json()
        assert retention["retention"]["status"] == "retained"
        status = (await client.get(f"/api/tasks/{task_id}")).json()
        assert status["request"]["question"] == "newunmatchableword"
        assert len(captured) == 1  # This new no-hit task uses no model calls.
        deleted = await client.post(
            f"/api/personal/preferences/{saved['preference_id']}/delete",
            json={"expected_version": 2},
        )
        assert deleted.status_code == 200
        assert (await client.get("/api/personal/preferences")).json()["preferences"] == []
        artifacts = await client.post(
            f"/api/personal/tasks/{task_id}/artifacts/delete",
            json={"expected_root_hash": retention["retention"]["root_hash"]},
        )
        assert artifacts.status_code == 200 and artifacts.json()["status"] == "deleted"
        assert (await client.get(f"/api/tasks/{task_id}")).json()["report"] is None
        assert (await client.get(f"/api/tasks/{task_id}/export")).status_code == 409
        assert (await client.post("/api/personal/preferences/purge", json={})).status_code == 200


@pytest.mark.asyncio
async def test_personal_actions_obey_origin_json_size_and_authority_guards(tmp_path):
    data = tmp_path / "absent"
    app = create_app(Settings(data_dir=data))
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://localhost"
    ) as client:
        target = "/api/personal/preferences"
        value = {"preference": {"kind": "topic", "value": "Exact topic"}}
        assert (
            await client.post(target, json=value, headers={"Origin": "https://other.example"})
        ).status_code == 403
        assert (await client.post(target, content=json.dumps(value))).status_code == 415
        assert (await client.post(target, json=value | {"owner_id": "other"})).status_code == 422
        assert (await client.post(target, json=value | {"model": "paid"})).status_code == 422
        assert (
            await client.post(
                target, content="x" * 65537, headers={"Content-Type": "application/json"}
            )
        ).status_code == 413
    assert not data.exists()


@pytest.mark.asyncio
async def test_all_personal_and_native_starts_share_one_workspace_admission(tmp_path):
    app = create_app(Settings(data_dir=tmp_path / "absent"))
    job = asyncio.create_task(asyncio.Event().wait())
    app.state.jobs["task:busy"] = job
    try:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://localhost"
        ) as client:
            for route, data in [
                (
                    "/api/personal/tasks",
                    {
                        "draft": {"corpus_id": "corpus:1", "explicit": {"question": "Question"}},
                        "preview_hash": "a" * 64,
                    },
                ),
                ("/api/tasks", {"question": "Question", "corpus_id": "corpus:1"}),
                ("/api/coordinate/tasks", {"question": "Question", "corpus_id": "corpus:1"}),
            ]:
                response = await client.post(route, json=data)
                assert response.status_code == 409 and response.json()["error"] == "workspace_busy"
    finally:
        job.cancel()
        await asyncio.gather(job, return_exceptions=True)
    assert not (tmp_path / "absent").exists()


@pytest.mark.asyncio
async def test_feedback_review_draft_and_download_actions_keep_original_scientific_state(
    original, monkeypatch
):
    import research_assistant.api as api

    service, workflow, task, report, captured = original
    monkeypatch.setattr(api, "LOCAL_OWNER", task.owner_id)
    app = create_app(service.settings, workflow=workflow)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://localhost"
    ) as client:
        claims = (await client.get(f"/api/personal/tasks/{task.task_id}/claims")).json()["claims"]
        assert len(claims) == 3
        request = body(original).model_dump(mode="json")
        response = await client.post("/api/personal/feedback", json=request)
        assert response.status_code == 201
        saved = response.json()
        assert (await client.post("/api/personal/feedback", json=request)).json() == saved
        base = f"/api/personal/feedback/{saved['feedback_id']}"
        refs = request["source_passage_ids"]
        review = await client.post(
            base + "/reviews",
            json={
                "expected_version": 0,
                "outcome": "accepted_for_development",
                "source_passage_ids": refs,
                "note": "Explicit local software review",
            },
        )
        assert review.status_code == 201 and review.json()["verification_status"] == "unverified"
        draft = await client.post(
            base + "/regression-drafts",
            json={
                "expected_review_version": 1,
                "expected_version": 0,
                "expected_behavior": "Retain original source qualifier",
            },
        )
        assert draft.status_code == 201 and draft.json()["approval"] == "draft_unapproved"
        draft_id = draft.json()["draft_id"]
        second = await client.post(
            f"/api/personal/regression-drafts/{draft_id}/versions",
            json={
                "expected_review_version": 1,
                "expected_version": 1,
                "expected_behavior": "Retain denominator too",
            },
        )
        assert second.status_code == 201 and second.json()["version"] == 2
        export = await client.post(
            f"/api/personal/regression-drafts/{draft_id}/exports", json={"version": 2}
        )
        assert export.status_code == 201
        exported = await client.get(f"/api/personal/exports/{export.json()['export_id']}")
        assert (
            exported.status_code == 200 and "attachment" in exported.headers["Content-Disposition"]
        )
        assert exported.json()["purpose"] == "development_only"
        assert exported.json()["feedback"] == saved
        inspect = (await client.get(base)).json()
        assert inspect["feedback"]["review_status"] == "unreviewed"
        assert len(inspect["reviews"]) == 1 and len(inspect["drafts"]) == 2
        monkeypatch.setattr(api, "LOCAL_OWNER", "owner:other")
        for path in (
            base,
            f"/api/personal/tasks/{task.task_id}/claims",
            f"/api/personal/tasks/{task.task_id}/context",
            f"/api/personal/tasks/{task.task_id}/retention",
            f"/api/personal/exports/{export.json()['export_id']}",
        ):
            assert (await client.get(path)).status_code == 404
    assert workflow.read_report(task.task_id, task.owner_id) == report and len(captured) == 1
