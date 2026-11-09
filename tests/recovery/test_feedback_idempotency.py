"""Canonical owner-scoped payload keys, concurrency, corruption and explicit-only storage."""

import sqlite3
from concurrent.futures import ThreadPoolExecutor

import pytest
from contracts.test_personal_feedback import body
from contracts.test_personal_feedback import original as original
from contracts.test_personal_feedback import prepared as prepared

from research_assistant.feedback import FeedbackService
from research_assistant.personal_storage import PersonalError


@pytest.mark.asyncio
async def test_identical_retries_precede_source_revalidation_and_conflicts_preserve_first(
    original, monkeypatch
):
    service, workflow, task, report, captured = original
    request = body(original)
    saved = service.submit(request, task.owner_id)
    before = service.records.path.read_bytes()

    def forbidden(*args):
        pytest.fail("exact retry revalidated source/report bytes")

    monkeypatch.setattr(service, "_report", forbidden)
    assert service.submit(request, task.owner_id) == saved
    with pytest.raises(PersonalError, match="personal_idempotency_conflict"):
        service.submit(body(original, note="Different payload"), task.owner_id)
    assert service.records.path.read_bytes() == before
    assert service.get(saved.feedback_id, task.owner_id) == saved and len(captured) == 1


@pytest.mark.asyncio
@pytest.mark.parametrize("conflicting", [False, True])
async def test_independent_services_concurrent_keys_produce_one_submission(original, conflicting):
    service, workflow, task, report, captured = original

    def submit(index):
        client = FeedbackService(service.settings)
        request = body(original, note=f"Payload {index}" if conflicting else "Identical payload")
        try:
            return client.submit(request, task.owner_id)
        except PersonalError as exc:
            return exc.code

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(submit, range(4)))
    saved = service.list(task.owner_id)
    assert len(saved) == 1 and len(captured) == 1
    if conflicting:
        assert results.count("personal_idempotency_conflict") == 3
        assert saved[0] in results
    else:
        assert results == [saved[0]] * 4
    assert len(service.retention.get(task.task_id, task.owner_id).protections) == 1


@pytest.mark.asyncio
@pytest.mark.parametrize("damage", ["body", "hash", "owner", "payload", "schema"])
async def test_feedback_corruption_is_refused_without_repair(original, damage):
    service, workflow, task, report, captured = original
    saved = service.submit(body(original), task.owner_id)
    path = service.records.path
    with sqlite3.connect(path) as db:
        if damage == "schema":
            db.execute("PRAGMA user_version=99")
        else:
            field, value = {
                "body": ("record", "{}"),
                "hash": ("record_hash", "a" * 64),
                "owner": ("owner_id", "owner:other"),
                "payload": ("payload", "{}"),
            }[damage]
            db.execute(f"UPDATE feedback SET {field}=?", (value,))
    before = path.read_bytes()
    with pytest.raises(PersonalError):
        service.get(saved.feedback_id, "owner:other" if damage == "owner" else task.owner_id)
    assert path.read_bytes() == before


def _process_submit(settings, request_json, owner, go, results):
    from research_assistant.personal_contracts import FeedbackInput

    assert go.wait(10)
    try:
        record = FeedbackService(settings).submit(
            FeedbackInput.model_validate_json(request_json), owner
        )
        results.put(("saved", record.feedback_id))
    except BaseException as exc:
        results.put(("error", str(exc)))


@pytest.mark.asyncio
async def test_identical_keys_across_spawned_processes_return_one_original_record(original):
    import multiprocessing

    service, workflow, task, report, captured = original
    ctx = multiprocessing.get_context("spawn")
    go, results = ctx.Event(), ctx.Queue()
    request = body(original)
    processes = [
        ctx.Process(
            target=_process_submit,
            args=(service.settings, request.model_dump_json(), task.owner_id, go, results),
        )
        for _ in range(3)
    ]
    for process in processes:
        process.start()
    go.set()
    try:
        for process in processes:
            process.join(20)
            assert not process.is_alive() and process.exitcode == 0
        values = [results.get(timeout=2) for _ in processes]
        saved = service.list(task.owner_id)
        assert len(saved) == 1 and values == [("saved", saved[0].feedback_id)] * 3
        assert len(service.retention.get(task.task_id, task.owner_id).protections) == 1
        assert len(captured) == 1
    finally:
        for process in processes:
            if process.is_alive():
                process.terminate()
                process.join()
        results.close()
        results.join_thread()


@pytest.mark.asyncio
async def test_concurrent_reviews_have_one_cas_winner_and_keep_immutable_feedback(original):
    from contracts.test_personal_feedback import review_input

    service, workflow, task, report, captured = original
    saved = service.submit(body(original), task.owner_id)

    def review(index):
        try:
            return FeedbackService(service.settings).review(
                saved.feedback_id,
                review_input(refs=saved.request.source_passage_ids),
                task.owner_id,
            )
        except PersonalError as exc:
            return exc.code

    with ThreadPoolExecutor(max_workers=4) as pool:
        values = list(pool.map(review, range(4)))
    assert values.count("personal_stale") == 3
    assert len(service.reviews(saved.feedback_id, task.owner_id)) == 1
    assert service.get(saved.feedback_id, task.owner_id) == saved and len(captured) == 1
