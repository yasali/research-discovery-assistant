"""Explicit lifecycle, integrity, owner isolation and real independent SQLite connections."""

import sqlite3
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from research_assistant.personal_contracts import (
    FullTextPreference,
    PreferenceDelete,
    PreferenceEdit,
    PreferenceSave,
    PresentationPreference,
    TopicPreference,
)
from research_assistant.preferences import PersonalError, PreferenceStore


def topic(value="Exact saved topic"):
    return PreferenceSave(preference=TopicPreference(value=value))


def test_missing_reads_edits_deletes_and_purge_never_provision(tmp_path):
    path = tmp_path / "absent/personal/preferences.sqlite3"
    store = PreferenceStore(path)
    assert not store.storage_present
    assert store.list("owner:1") == ()
    for action in (
        lambda: store.get("pref:missing", "owner:1"),
        lambda: store.edit(
            "pref:missing",
            PreferenceEdit(preference=topic().preference, expected_version=1),
            "owner:1",
        ),
        lambda: store.delete("pref:missing", PreferenceDelete(expected_version=1), "owner:1"),
    ):
        with pytest.raises(PersonalError, match="personal_unavailable"):
            action()
    assert store.purge("owner:1") == 0
    assert not path.parent.parent.exists()


def test_exact_save_inspect_edit_delete_and_recreate_never_reuses_identity(tmp_path):
    path = tmp_path / "personal/preferences.sqlite3"
    store = PreferenceStore(path)
    saved = store.save(topic(), "owner:1")
    assert saved.version == 1 and saved.owner_id == "owner:1"
    assert store.get(saved.preference_id, "owner:1") == saved
    with pytest.raises(PersonalError, match="personal_kind_exists"):
        store.save(topic("Do not implicitly overwrite"), "owner:1")
    changed = store.edit(
        saved.preference_id,
        PreferenceEdit(expected_version=1, preference=TopicPreference(value="New exact value")),
        "owner:1",
    )
    assert changed.version == 2 and changed.created_at == saved.created_at
    assert changed.updated_at >= saved.updated_at
    assert changed.preference.value == "New exact value"
    with pytest.raises(PersonalError, match="personal_stale"):
        store.delete(saved.preference_id, PreferenceDelete(expected_version=1), "owner:1")
    store.delete(saved.preference_id, PreferenceDelete(expected_version=2), "owner:1")
    assert store.list("owner:1") == ()
    assert store.save(topic(), "owner:1").preference_id != saved.preference_id
    assert path.stat().st_mode & 0o777 == 0o600


def test_owner_queries_and_purge_preserve_inode_and_unrelated_files(tmp_path):
    path = tmp_path / "preferences.sqlite3"
    a, b = PreferenceStore(path), PreferenceStore(path)
    own = a.save(topic(), "owner:1")
    foreign = b.save(topic("Unrelated"), "owner:2")
    a.save(PreferenceSave(preference=FullTextPreference(value=False)), "owner:1")
    before = path.stat().st_ino
    sentinels = [tmp_path / "feedback.sqlite3", tmp_path / "state.sqlite3"]
    for p in sentinels:
        p.write_bytes(b"untouched")
    for action in (
        lambda: a.get(foreign.preference_id, "owner:1"),
        lambda: a.edit(
            foreign.preference_id,
            PreferenceEdit(expected_version=1, preference=topic().preference),
            "owner:1",
        ),
        lambda: a.delete(foreign.preference_id, PreferenceDelete(expected_version=1), "owner:1"),
    ):
        with pytest.raises(PersonalError, match="personal_unavailable"):
            action()
    assert a.purge("owner:1") == 2
    assert path.stat().st_ino == before
    assert b.list("owner:2") == (foreign,)
    assert a.list("owner:1") == ()
    with pytest.raises(PersonalError, match="personal_unavailable"):
        a.get(own.preference_id, "owner:1")
    assert all(p.read_bytes() == b"untouched" for p in sentinels)


def test_kind_cannot_be_changed_by_edit(tmp_path):
    store = PreferenceStore(tmp_path / "preferences.sqlite3")
    old = store.save(topic(), "owner:1")
    with pytest.raises(PersonalError, match="personal_kind_change"):
        store.edit(
            old.preference_id,
            PreferenceEdit(expected_version=1, preference=PresentationPreference(value="concise")),
            "owner:1",
        )
    assert store.get(old.preference_id, "owner:1") == old


@pytest.mark.parametrize("damage", ["hash", "body", "owner", "kind", "version", "schema"])
def test_existing_corrupt_or_incompatible_store_fails_without_repair(tmp_path, damage):
    path = tmp_path / "preferences.sqlite3"
    store = PreferenceStore(path)
    saved = store.save(topic(), "owner:1")
    with sqlite3.connect(path) as db:
        if damage == "schema":
            db.execute("PRAGMA user_version=99")
        else:
            field, value = {
                "hash": ("record_hash", "a" * 64),
                "body": ("record", "{}"),
                "owner": ("owner_id", "owner:2"),
                "kind": ("kind", "presentation"),
                "version": ("version", 2),
            }[damage]
            db.execute(f"UPDATE preferences SET {field}=?", (value,))
    before = path.read_bytes()
    with pytest.raises(PersonalError):
        store.get(saved.preference_id, "owner:2" if damage == "owner" else "owner:1")
    with pytest.raises(PersonalError):
        store.save(topic("Do not repair"), "owner:1")
    assert path.read_bytes() == before


@pytest.mark.parametrize(
    "layout",
    ["symlink", "directory", "empty", "corrupt", "parent_link", "journal_link", "hardlink"],
)
def test_unsafe_paths_are_refused_passively_and_on_save(tmp_path, layout):
    target = tmp_path / "target"
    target.mkdir()
    path = tmp_path / "personal/preferences.sqlite3"
    path.parent.mkdir()
    if layout == "parent_link":
        path.parent.rmdir()
        path.parent.symlink_to(target, target_is_directory=True)
    elif layout == "journal_link":
        PreferenceStore(path).save(topic(), "owner:1")
        Path(str(path) + "-journal").symlink_to(target / "sentinel")
    elif layout == "hardlink":
        PreferenceStore(path).save(topic(), "owner:1")
        (target / "copy").hardlink_to(path)
    elif layout == "symlink":
        path.symlink_to(target / "sentinel")
    elif layout == "directory":
        path.mkdir()
    else:
        path.write_bytes(b"" if layout == "empty" else b"bad database")
    store = PreferenceStore(path)
    for action in (lambda: store.list("owner:1"), lambda: store.save(topic(), "owner:1")):
        with pytest.raises(PersonalError):
            action()
    assert not (target / "sentinel").exists()


def test_reads_open_sqlite_read_only_and_do_not_change_bytes(tmp_path, monkeypatch):
    path = tmp_path / "preferences.sqlite3"
    store = PreferenceStore(path)
    saved = store.save(topic(), "owner:1")
    before = path.read_bytes()
    real_connect = sqlite3.connect
    calls = []

    def inspect(database, *args, **kwargs):
        calls.append(database)
        return real_connect(database, *args, **kwargs)

    monkeypatch.setattr(sqlite3, "connect", inspect)
    assert store.list("owner:1") == (saved,)
    assert store.get(saved.preference_id, "owner:1") == saved
    assert calls and all("mode=ro" in url for url in calls)
    assert path.read_bytes() == before
    assert not Path(str(path) + "-journal").exists()


def test_independent_concurrent_cas_writes_have_one_winner(tmp_path):
    path = tmp_path / "preferences.sqlite3"
    saved = PreferenceStore(path).save(topic(), "owner:1")

    def change(index):
        try:
            return PreferenceStore(path).edit(
                saved.preference_id,
                PreferenceEdit(
                    expected_version=1, preference=TopicPreference(value=f"Value {index}")
                ),
                "owner:1",
            )
        except PersonalError as exc:
            return exc.code

    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(change, range(8)))
    assert results.count("personal_stale") == 7
    current = PreferenceStore(path).get(saved.preference_id, "owner:1")
    assert current.version == 2 and current in results


def test_concurrent_first_saves_publish_one_complete_database(tmp_path):
    path = tmp_path / "personal/preferences.sqlite3"

    def save(index):
        return PreferenceStore(path).save(topic(f"Owner {index}"), f"owner:{index}")

    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(save, range(8)))
    assert len(results) == 8
    assert all(PreferenceStore(path).list(row.owner_id) == (row,) for row in results)
    assert not list(path.parent.glob(".personal-*"))


def _process_edit(arguments):
    path, preference_id, index = arguments
    try:
        return (
            PreferenceStore(Path(path))
            .edit(
                preference_id,
                PreferenceEdit(
                    expected_version=1, preference=TopicPreference(value=f"Process {index}")
                ),
                "owner:1",
            )
            .version
        )
    except PersonalError as exc:
        return exc.code


def test_separate_processes_serialize_compare_and_swap(tmp_path):
    import multiprocessing
    from concurrent.futures import ProcessPoolExecutor

    path = tmp_path / "preferences.sqlite3"
    saved = PreferenceStore(path).save(topic(), "owner:1")
    with ProcessPoolExecutor(
        max_workers=3, mp_context=multiprocessing.get_context("spawn")
    ) as pool:
        results = list(
            pool.map(_process_edit, [(str(path), saved.preference_id, i) for i in range(3)])
        )
    assert sorted(results, key=str) == sorted([2, "personal_stale", "personal_stale"], key=str)


@pytest.mark.parametrize("damage", ["trigger", "wal", "shm"])
def test_unexpected_schema_and_wal_companions_fail_before_writes(tmp_path, damage):
    path = tmp_path / "preferences.sqlite3"
    store = PreferenceStore(path)
    store.save(topic(), "owner:1")
    if damage == "trigger":
        with sqlite3.connect(path) as db:
            db.execute(
                "CREATE TRIGGER altered AFTER INSERT ON preferences "
                "BEGIN DELETE FROM preferences; END"
            )
    else:
        Path(str(path) + "-" + damage).write_bytes(b"unexpected")
    before = {p.name: p.read_bytes() for p in tmp_path.iterdir()}
    with pytest.raises(PersonalError, match="personal_schema_incompatible"):
        store.list("owner:1")
    with pytest.raises(PersonalError, match="personal_schema_incompatible"):
        store.save(topic(), "owner:2")
    assert before == {p.name: p.read_bytes() for p in tmp_path.iterdir()}


def test_caller_exception_rolls_back_transaction(tmp_path):
    store = PreferenceStore(tmp_path / "preferences.sqlite3")
    saved = store.save(topic(), "owner:1")
    with pytest.raises(RuntimeError, match="interrupted"):
        with store.transaction(write=True) as db:
            db.execute("DELETE FROM preferences WHERE owner_id=?", ("owner:1",))
            raise RuntimeError("interrupted")
    assert store.list("owner:1") == (saved,)


def test_imports_and_missing_reads_attempt_no_storage_or_provisioning(tmp_path):
    import os
    import subprocess
    import sys

    script = """
import sys
from pathlib import Path
attempts = []
def deny(event, args):
    if event in {"os.mkdir", "sqlite3.connect", "socket.connect", "subprocess.Popen"}:
        attempts.append(event)
        raise RuntimeError(event)
sys.addaudithook(deny)
from research_assistant.preferences import PreferenceStore
store = PreferenceStore(Path("absent/personal/preferences.sqlite3"))
assert not store.storage_present
assert store.list("owner:1") == ()
assert attempts == []
"""
    result = subprocess.run(
        [sys.executable, "-B", "-c", script],
        cwd=tmp_path,
        env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr
    assert list(tmp_path.iterdir()) == []
