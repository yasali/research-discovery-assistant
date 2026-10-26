"""Migration, artifact integrity, ownership and durable transition checks."""

import sqlite3
from pathlib import Path

import pytest

from research_assistant.contracts import CorpusManifest, Passage, TaskRecord, canonical_json
from research_assistant.storage import StorageError, Store, migrate

CorpusFixture = tuple[CorpusManifest, tuple[Passage, ...], dict[str, bytes]]


def populated(tmp_path: Path, sample_corpus: CorpusFixture) -> Store:
    path = tmp_path / "state.sqlite3"
    migrate(path)
    store = Store(path)
    manifest, passages, data = sample_corpus
    store.publish_corpus(manifest, passages, lambda source: data[source.source_id])
    return store


def test_store_does_not_implicitly_create_or_migrate(tmp_path: Path) -> None:
    path = tmp_path / "missing" / "state.sqlite3"
    store = Store(path)
    with pytest.raises(StorageError):
        store.get_manifest("corpus:1")
    assert not path.parent.exists()


def test_migrations_and_publication_are_idempotent(
    tmp_path: Path, sample_corpus: CorpusFixture
) -> None:
    store = populated(tmp_path, sample_corpus)
    migrate(store.path)
    manifest, passages, data = sample_corpus
    store.publish_corpus(manifest, passages, lambda source: data[source.source_id])
    assert store.get_manifest(manifest.corpus_id) == manifest
    assert (
        store.get_passage("corpus:1", "passage:1", lambda source: data[source.source_id])
        == passages[0]
    )
    with pytest.raises(StorageError, match="snapshot_conflict"):
        store.publish_corpus(manifest, (), lambda source: data[source.source_id])


def test_failed_source_verification_publishes_nothing(
    tmp_path: Path, sample_corpus: CorpusFixture
) -> None:
    path = tmp_path / "state.sqlite3"
    migrate(path)
    store = Store(path)
    manifest, passages, _ = sample_corpus
    with pytest.raises(StorageError, match="source_integrity"):
        store.publish_corpus(manifest, passages, lambda source: b"changed bytes")
    with pytest.raises(StorageError, match="corpus_unavailable"):
        store.get_manifest("corpus:1")


def test_wrong_corpus_or_parser_cannot_publish_passages(
    tmp_path: Path, sample_corpus: CorpusFixture
) -> None:
    path = tmp_path / "state.sqlite3"
    migrate(path)
    store = Store(path)
    manifest, passages, data = sample_corpus
    for changed in [{"corpus_id": "other:corpus"}, {"parser_version": "unknown-v1"}]:
        bad = Passage.model_validate(passages[0].model_dump() | changed)
        with pytest.raises(StorageError, match="evidence_membership"):
            store.publish_corpus(manifest, (bad,), lambda source: data[source.source_id])


def test_changed_source_and_tampered_record_fail_closed(
    tmp_path: Path, sample_corpus: CorpusFixture
) -> None:
    store = populated(tmp_path, sample_corpus)
    with pytest.raises(StorageError, match="source_integrity"):
        store.get_passage("corpus:1", "passage:1", lambda source: b"changed")
    with sqlite3.connect(store.path) as connection:
        connection.execute("UPDATE passages SET record = ?", ("{}",))
    with pytest.raises(StorageError, match="journal_integrity"):
        store.get_passage("corpus:1", "passage:1", lambda source: b"irrelevant")


def test_tasks_are_owned_and_terminal_state_survives_replay(
    tmp_path: Path, sample_corpus: CorpusFixture, sample_task: TaskRecord
) -> None:
    store = populated(tmp_path, sample_corpus)
    store.create_task(sample_task)
    with pytest.raises(StorageError, match="task_unavailable"):
        store.get_task("task:1", "owner:2")
    store.transition_task("task:1", "owner:1", "running")
    store.transition_task("task:1", "owner:1", "cancelled")
    recreated = Store(store.path).create_task(sample_task)
    assert recreated.status == "cancelled"
    assert recreated.deadline_at == sample_task.deadline_at
    with pytest.raises(StorageError, match="invalid_transition"):
        store.transition_task("task:1", "owner:1", "running")
    assert len(store.task_events("task:1", "owner:1")) == 3


def test_same_task_id_cannot_replace_owner_or_root_limits(
    tmp_path: Path, sample_corpus: CorpusFixture, sample_task: TaskRecord
) -> None:
    store = populated(tmp_path, sample_corpus)
    store.create_task(sample_task)
    forged = TaskRecord.model_validate(sample_task.model_dump() | {"owner_id": "owner:2"})
    with pytest.raises(StorageError, match="task_conflict"):
        store.create_task(forged)
    assert canonical_json(store.get_task("task:1", "owner:1")) == canonical_json(sample_task)


def test_unknown_schema_is_not_silently_migrated_on_read(
    tmp_path: Path, sample_corpus: CorpusFixture
) -> None:
    store = populated(tmp_path, sample_corpus)
    with sqlite3.connect(store.path) as connection:
        connection.execute("UPDATE alembic_version SET version_num='future_revision'")
    with pytest.raises(StorageError, match="schema_incompatible"):
        store.get_manifest("corpus:1")
    with sqlite3.connect(store.path) as connection:
        assert (
            connection.execute("SELECT version_num FROM alembic_version").fetchone()[0]
            == "future_revision"
        )
