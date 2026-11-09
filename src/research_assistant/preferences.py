"""Explicit owned preference lifecycle; no automatic remembering or native schema change."""

import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from research_assistant.personal_contracts import (
    PreferenceDelete,
    PreferenceEdit,
    PreferenceRecord,
    PreferenceSave,
)
from research_assistant.personal_storage import (
    PersonalDatabase,
    PersonalError,
    decode,
    encode,
    identity,
)

SCHEMA = (
    "CREATE TABLE preferences (preference_id TEXT PRIMARY KEY, owner_id TEXT NOT NULL, "
    "kind TEXT NOT NULL, version INTEGER NOT NULL CHECK(version>0), record TEXT NOT NULL, "
    "record_hash TEXT NOT NULL, UNIQUE(owner_id,kind))",
)


class PreferenceStore(PersonalDatabase):
    def __init__(self, path: Path) -> None:
        super().__init__(path, 0x52445046, SCHEMA)

    @staticmethod
    def _record(row: sqlite3.Row) -> PreferenceRecord:
        result = decode(PreferenceRecord, row["record"], row["record_hash"])
        if (result.preference_id, result.owner_id, result.preference.kind, result.version) != (
            row["preference_id"],
            row["owner_id"],
            row["kind"],
            row["version"],
        ):
            raise PersonalError("personal_integrity")
        return result

    def _check(self, connection: sqlite3.Connection) -> None:
        for row in connection.execute("SELECT * FROM preferences"):
            self._record(row)

    def _get(
        self, connection: sqlite3.Connection | None, preference_id: str, owner_id: str
    ) -> PreferenceRecord:
        row = (
            None
            if connection is None
            else connection.execute(
                "SELECT * FROM preferences WHERE preference_id=? AND owner_id=?",
                (identity(preference_id), identity(owner_id)),
            ).fetchone()
        )
        if row is None:
            raise PersonalError("personal_unavailable")
        return self._record(row)

    def list(self, owner_id: str) -> tuple[PreferenceRecord, ...]:
        identity(owner_id)
        with self.transaction() as connection:
            if connection is None:
                return ()
            return tuple(
                self._record(row)
                for row in connection.execute(
                    "SELECT * FROM preferences WHERE owner_id=? ORDER BY kind", (owner_id,)
                )
            )

    def get(self, preference_id: str, owner_id: str) -> PreferenceRecord:
        identity(preference_id)
        identity(owner_id)
        with self.transaction() as connection:
            return self._get(connection, preference_id, owner_id)

    def save(self, request: PreferenceSave, owner_id: str) -> PreferenceRecord:
        identity(owner_id)
        # Validate copies too: Pydantic model_copy deliberately skips validation.
        request = PreferenceSave.model_validate_json(request.model_dump_json())
        now = datetime.now(UTC)
        record = PreferenceRecord(
            preference_id="pref:" + uuid4().hex,
            owner_id=owner_id,
            version=1,
            created_at=now,
            updated_at=now,
            preference=request.preference,
        )
        body, digest = encode(record)
        with self.transaction(write=True, provision=True) as connection:
            assert connection is not None
            self._check(connection)
            if (
                connection.execute(
                    "SELECT 1 FROM preferences WHERE owner_id=? AND kind=?",
                    (owner_id, request.preference.kind),
                ).fetchone()
                is not None
            ):
                raise PersonalError("personal_kind_exists")
            connection.execute(
                "INSERT INTO preferences VALUES(?,?,?,?,?,?)",
                (record.preference_id, owner_id, record.preference.kind, 1, body, digest),
            )
        return record

    def edit(self, preference_id: str, request: PreferenceEdit, owner_id: str) -> PreferenceRecord:
        identity(preference_id)
        identity(owner_id)
        request = PreferenceEdit.model_validate_json(request.model_dump_json())
        with self.transaction(write=True) as connection:
            old = self._get(connection, preference_id, owner_id)
            assert connection is not None
            self._check(connection)
            if old.version != request.expected_version:
                raise PersonalError("personal_stale")
            if old.preference.kind != request.preference.kind:
                raise PersonalError("personal_kind_change")
            record = PreferenceRecord(
                preference_id=preference_id,
                owner_id=owner_id,
                version=old.version + 1,
                created_at=old.created_at,
                updated_at=datetime.now(UTC),
                preference=request.preference,
            )
            body, digest = encode(record)
            result = connection.execute(
                "UPDATE preferences SET version=?,record=?,record_hash=? "
                "WHERE preference_id=? AND owner_id=? AND version=?",
                (record.version, body, digest, preference_id, owner_id, request.expected_version),
            )
            if result.rowcount != 1:
                raise PersonalError("personal_stale")
            return record

    def delete(self, preference_id: str, request: PreferenceDelete, owner_id: str) -> None:
        identity(preference_id)
        identity(owner_id)
        request = PreferenceDelete.model_validate_json(request.model_dump_json())
        with self.transaction(write=True) as connection:
            old = self._get(connection, preference_id, owner_id)
            assert connection is not None
            self._check(connection)
            if old.version != request.expected_version:
                raise PersonalError("personal_stale")
            connection.execute(
                "DELETE FROM preferences WHERE preference_id=? AND owner_id=? AND version=?",
                (preference_id, owner_id, request.expected_version),
            )

    def purge(self, owner_id: str) -> int:
        identity(owner_id)
        with self.transaction(write=True) as connection:
            if connection is None:
                return 0
            self._check(connection)
            return connection.execute(
                "DELETE FROM preferences WHERE owner_id=?", (owner_id,)
            ).rowcount
