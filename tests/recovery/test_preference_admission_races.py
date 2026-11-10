"""Deletion/edit/purge serialize against admission across independent processes."""

import multiprocessing
from queue import Empty

import pytest
from integration.test_personal_admission import native as native
from integration.test_personal_admission import task_count

from research_assistant.contracts import RootLimits, canonical_json
from research_assistant.personal_contracts import (
    ExplicitChoices,
    PersonalDraft,
    PersonalSubmission,
    PreferenceDelete,
    PreferenceEdit,
    PreferenceReference,
    PreferenceSave,
    TopicPreference,
)
from research_assistant.preferences import PersonalError, PreferenceStore, read_context


def mutate(path, preference_id, operation, ready, go, started, results):
    store = PreferenceStore(path)
    ready.set()
    assert go.wait(10)
    started.set()
    try:
        if operation == "delete":
            store.delete(preference_id, PreferenceDelete(expected_version=1), "owner:1")
        elif operation == "edit":
            store.edit(
                preference_id,
                PreferenceEdit(
                    expected_version=1, preference=TopicPreference(value="Changed later")
                ),
                "owner:1",
            )
        else:
            store.purge("owner:1")
        results.put("complete")
    except BaseException as exc:
        results.put(str(exc))


def selected(store):
    value = store.save(
        PreferenceSave(preference=TopicPreference(value="Original exact topic")), "owner:1"
    )
    draft = PersonalDraft(
        corpus_id="corpus:1",
        selected=(PreferenceReference(preference_id=value.preference_id, version=value.version),),
    )
    preview = store.preview(draft, "owner:1")
    return value, PersonalSubmission(draft=draft, preview_hash=preview.preview_hash)


def child(store, value, operation):
    ctx = multiprocessing.get_context("spawn")
    ready, go, started, results = ctx.Event(), ctx.Event(), ctx.Event(), ctx.Queue()
    process = ctx.Process(
        target=mutate,
        args=(store.path, value.preference_id, operation, ready, go, started, results),
    )
    process.start()
    # Arm the child before entering admission. Interpreter/import startup is separate from
    # the unchanged ten-second mutation/deadlock bounds and the lock-order assertions.
    if not ready.wait(30):
        if process.is_alive():
            process.terminate()
        process.join()
        results.close()
        results.join_thread()
        pytest.fail("personal mutation process did not start")
    return process, go, started, results


def finish(process, results):
    process.join(10)
    if process.is_alive():
        process.terminate()
        process.join()
        pytest.fail("personal mutation deadlocked")
    assert process.exitcode == 0 and results.get(timeout=2) == "complete"
    results.close()
    results.join_thread()


@pytest.mark.parametrize("operation", ["delete", "edit", "purge"])
def test_admission_wins_then_mutation_cannot_change_original_root(native, operation):
    service, store = native
    value, submission = selected(store)
    inode = store.path.stat().st_ino
    process, go, started, results = child(store, value, operation)
    callback_entered = []

    def observe(task):
        # The native root transaction has not committed, and the preference write lock is held.
        callback_entered.append(task.task_id)
        go.set()
        assert started.wait(10)
        with pytest.raises(Empty):
            results.get(timeout=0.15)

    try:
        task = store.admit(
            submission,
            "owner:1",
            lambda req, callback: service.create_task(req, "owner:1", on_admit=callback),
            service.settings.data_dir,
            on_admit=observe,
        )
        finish(process, results)
    finally:
        if process.is_alive():
            process.terminate()
            process.join()
    assert callback_entered == [task.task_id]
    assert task_count(service) == 1
    assert task.request.question == "Original exact topic" and task.limits == RootLimits()
    assert service.store.get_task(task.task_id, task.owner_id) == task
    assert store.path.stat().st_ino == inode
    assert (
        read_context(task, "owner:1", service.settings.data_dir).selected
        == submission.draft.selected
    )
    with pytest.raises(PersonalError, match="personal_(stale|unavailable)"):
        store.admit(
            submission,
            "owner:1",
            lambda *args: pytest.fail("stale dispatch"),
            service.settings.data_dir,
        )
    assert task_count(service) == 1


@pytest.mark.parametrize("operation", ["delete", "edit", "purge"])
def test_mutation_wins_then_old_preview_creates_no_original_task(native, operation):
    service, store = native
    value, submission = selected(store)
    process, go, started, results = child(store, value, operation)
    go.set()
    finish(process, results)
    with pytest.raises(PersonalError, match="personal_(stale|unavailable)"):
        store.admit(
            submission,
            "owner:1",
            lambda *args: pytest.fail("stale dispatch"),
            service.settings.data_dir,
        )
    assert task_count(service) == 0
    assert not (service.settings.data_dir / "runs").exists()


@pytest.mark.parametrize("operation", ["delete", "purge"])
def test_deleted_literal_can_still_be_explicit_without_becoming_a_default(native, operation):
    service, store = native
    value, old = selected(store)
    original_preview = store.preview(old.draft, "owner:1")
    if operation == "delete":
        store.delete(value.preference_id, PreferenceDelete(expected_version=1), "owner:1")
    else:
        store.purge("owner:1")
    explicit = PersonalDraft(
        corpus_id="corpus:1", explicit=ExplicitChoices(question="Original exact topic")
    )
    current = store.preview(explicit, "owner:1")
    assert current.request == original_preview.request and current.applied == ()
    task = store.admit(
        PersonalSubmission(draft=explicit, preview_hash=current.preview_hash),
        "owner:1",
        lambda req, callback: service.create_task(req, "owner:1", on_admit=callback),
        service.settings.data_dir,
    )
    context = read_context(task, "owner:1", service.settings.data_dir)
    assert not context.selected and not context.applied
    assert store.list("owner:1") == ()
    with pytest.raises(PersonalError, match="personal_question_required"):
        store.preview(PersonalDraft(corpus_id="corpus:1"), "owner:1")
    assert "Original exact topic" in canonical_json(task.request)
