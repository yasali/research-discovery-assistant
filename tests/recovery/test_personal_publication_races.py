"""Deterministic first-publication windows; real threads/processes, no model/source calls."""

import multiprocessing
import os
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path
from threading import Event

import pytest

from research_assistant.personal_contracts import PreferenceSave, TopicPreference
from research_assistant.preferences import PreferenceStore


def save(path, index):
    return PreferenceStore(Path(path)).save(
        PreferenceSave(preference=TopicPreference(value=f"Owner {index}")), f"owner:{index}"
    )


@pytest.mark.parametrize("action", ["read", "write"])
def test_reader_or_second_writer_waits_for_single_link_publication(tmp_path, monkeypatch, action):
    path = tmp_path / "personal/preferences.sqlite3"
    published, release = Event(), Event()
    original = os.link

    def hold(source, destination, **kwargs):
        result = original(source, destination, **kwargs)
        if Path(destination) == path:
            published.set()
            assert release.wait(5), "test publication barrier was not released"
        return result

    monkeypatch.setattr(os, "link", hold)
    with ThreadPoolExecutor(max_workers=2) as pool:
        first = pool.submit(save, str(path), 1)
        try:
            assert published.wait(5)
            assert path.stat().st_nlink == 2
            second = (
                pool.submit(PreferenceStore(path).list, "owner:1")
                if action == "read"
                else pool.submit(save, str(path), 2)
            )
            with pytest.raises(TimeoutError):
                second.result(timeout=0.2)
        finally:
            release.set()
        row = first.result(timeout=5)
        result = second.result(timeout=5)
        assert result in ((), (row,)) if action == "read" else result.owner_id == "owner:2"
    assert path.stat().st_nlink == 1
    assert not list(path.parent.glob(".personal-*"))
    assert PreferenceStore(path).get(row.preference_id, "owner:1") == row


def test_disappeared_rollback_journal_does_not_fail_read(tmp_path, monkeypatch):
    path = tmp_path / "preferences.sqlite3"
    row = save(str(path), 1)
    original = Path.exists

    def stale_exists(candidate):
        # Another valid writer removed its rollback journal between exists and lstat.
        return True if candidate == Path(str(path) + "-journal") else original(candidate)

    monkeypatch.setattr(Path, "exists", stale_exists)
    assert PreferenceStore(path).list("owner:1") == (row,)


def test_separate_process_first_saves_preserve_every_owner(tmp_path):
    path = tmp_path / "personal/preferences.sqlite3"
    with ProcessPoolExecutor(
        max_workers=4, mp_context=multiprocessing.get_context("spawn")
    ) as pool:
        futures = [pool.submit(save, str(path), i) for i in range(4)]
        rows = [f.result(timeout=20) for f in futures]
    assert len(rows) == 4 and path.stat().st_nlink == 1
    assert all(PreferenceStore(path).list(row.owner_id) == (row,) for row in rows)
    assert not list(path.parent.glob(".personal-*"))
