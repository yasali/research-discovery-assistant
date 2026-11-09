"""Original native admission and companion publication share the root transaction."""

import json

import pytest
from sqlalchemy import text

from research_assistant.config import Settings
from research_assistant.contracts import RootLimits, canonical_json, text_sha256
from research_assistant.execution import ResearchWorkflow
from research_assistant.personal_contracts import (
    ExplicitChoices,
    PersonalDraft,
    PersonalSubmission,
    PreferenceEdit,
    PreferenceReference,
    PreferenceSave,
    TopicPreference,
)
from research_assistant.preferences import PersonalError, PreferenceStore, read_context
from research_assistant.storage import StorageError, migrate
from research_assistant.workflow import FixedWorkflow


@pytest.fixture
def native(tmp_path, sample_corpus):
    migrate(tmp_path / "state.sqlite3")
    service = ResearchWorkflow(Settings(data_dir=tmp_path))
    manifest, passages, raw = sample_corpus
    service.store.publish_corpus(manifest, passages, lambda s: raw[s.source_id])
    return service, PreferenceStore(tmp_path / "personal/preferences.sqlite3")


def submit(store, draft, service, owner="owner:1", on_admit=None):
    preview = store.preview(draft, owner)

    def create(request, callback):
        return service.create_task(request, owner, on_admit=callback)

    return store.admit(
        PersonalSubmission(draft=draft, preview_hash=preview.preview_hash),
        owner,
        create,
        service.settings.data_dir,
        on_admit=on_admit,
    )


@pytest.mark.parametrize("workflow_type", [FixedWorkflow, ResearchWorkflow])
def test_native_callback_occurs_before_task_row_commit(native, workflow_type):
    original, store = native
    service = workflow_type(original.settings)
    draft = PersonalDraft(corpus_id="corpus:1", explicit=ExplicitChoices(question="Exact literal"))
    seen = []

    def on_admit(task):
        with pytest.raises(StorageError):
            service.store.get_task(task.task_id, task.owner_id)
        context = read_context(task, task.owner_id, service.settings.data_dir)
        assert context and context.request_hash == text_sha256(canonical_json(task.request))
        seen.append(task.task_id)

    task = submit(store, draft, service, on_admit=on_admit)
    assert seen == [task.task_id]
    assert task.limits == RootLimits() and task.step == 0 and task.status == "queued"
    assert service.store.get_task(task.task_id, task.owner_id) == task
    assert not store.storage_present


def test_selected_default_context_contains_hashes_without_extra_raw_values(native):
    service, store = native
    saved = store.save(
        PreferenceSave(preference=TopicPreference(value="Private exact topic")), "owner:1"
    )
    draft = PersonalDraft(
        corpus_id="corpus:1",
        selected=(PreferenceReference(preference_id=saved.preference_id, version=1),),
    )
    task = submit(store, draft, service)
    context = read_context(task, "owner:1", service.settings.data_dir)
    assert context.selected == draft.selected and context.presentation == "standard"
    assert context.applied[0].value_hash == text_sha256(json.dumps("Private exact topic"))
    assert "Private exact topic" not in canonical_json(context)
    assert task.request.question == "Private exact topic"
    with pytest.raises(PersonalError, match="personal_unavailable"):
        read_context(task, "owner:other", service.settings.data_dir)


def test_stale_preview_has_no_task_and_no_native_callback(native):
    service, store = native
    saved = store.save(PreferenceSave(preference=TopicPreference(value="Saved")), "owner:1")
    draft = PersonalDraft(
        corpus_id="corpus:1",
        selected=(PreferenceReference(preference_id=saved.preference_id, version=1),),
    )
    old = store.preview(draft, "owner:1")
    store.edit(
        saved.preference_id,
        PreferenceEdit(expected_version=1, preference=TopicPreference(value="Changed")),
        "owner:1",
    )
    called = []
    with pytest.raises(PersonalError, match="personal_stale"):
        store.admit(
            PersonalSubmission(draft=draft, preview_hash=old.preview_hash),
            "owner:1",
            lambda *args: called.append(args),
            service.settings.data_dir,
        )
    assert not called
    assert task_count(service) == 0


def test_failed_companion_publication_rolls_back_original_root(native):
    service, store = native
    draft = PersonalDraft(corpus_id="corpus:1", explicit=ExplicitChoices(question="Compare"))
    seen = []

    def fail(task):
        seen.append(task)
        raise RuntimeError("companion failure")

    with pytest.raises(RuntimeError, match="companion failure"):
        submit(store, draft, service, on_admit=fail)
    assert task_count(service) == 0
    # Orphan companions do not have an owned original root and cannot be served by task routes.
    with pytest.raises(StorageError):
        service.store.get_task(seen[0].task_id, "owner:1")


@pytest.mark.parametrize("mode", ["single", "coordinate"])
def test_personal_defaults_never_bypass_unavailable_mode(native, mode):
    from research_assistant.coordinate_api import CoordinateService

    service, store = native
    draft = PersonalDraft(
        corpus_id="corpus:1", mode=mode, explicit=ExplicitChoices(question="Compare")
    )
    preview = store.preview(draft, "owner:1")

    def create(request, callback):
        if mode == "coordinate":
            return CoordinateService(service.settings).create(request, "owner:1", on_admit=callback)
        return service.create_task(request, "owner:1", on_admit=callback)

    with pytest.raises(StorageError, match=mode + "_mode_not_ready"):
        store.admit(
            PersonalSubmission(draft=draft, preview_hash=preview.preview_hash),
            "owner:1",
            create,
            service.settings.data_dir,
        )
    assert task_count(service) == 0


def task_count(service):
    with service.store.transaction() as connection:
        return connection.execute(text("SELECT count(*) FROM tasks")).scalar_one()


def test_tampered_preview_hash_never_reaches_native_creation(native):
    service, store = native
    draft = PersonalDraft(corpus_id="corpus:1", explicit=ExplicitChoices(question="Compare"))
    called = []
    with pytest.raises(PersonalError, match="personal_preview_changed"):
        store.admit(
            PersonalSubmission(draft=draft, preview_hash="0" * 64),
            "owner:1",
            lambda *args: called.append(args),
            service.settings.data_dir,
        )
    assert not called and task_count(service) == 0


def test_foreign_selected_reference_cannot_be_used_even_if_overridden(native):
    service, store = native
    saved = store.save(
        PreferenceSave(preference=TopicPreference(value="Foreign private")), "owner:2"
    )
    draft = PersonalDraft(
        corpus_id="corpus:1",
        selected=(PreferenceReference(preference_id=saved.preference_id, version=1),),
        explicit=ExplicitChoices(question="Explicit"),
    )
    with pytest.raises(PersonalError, match="personal_unavailable"):
        store.preview(draft, "owner:1")
    assert task_count(service) == 0
