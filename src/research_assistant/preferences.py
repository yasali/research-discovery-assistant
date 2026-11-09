"""Explicit owned preference lifecycle; no automatic remembering or native schema change."""

import json
import sqlite3
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from research_assistant.acquisition import _write_atomic, read_regular
from research_assistant.adapters.sources import SourceError
from research_assistant.contracts import (
    FixedPaperRequest,
    ResearchFilters,
    ResearchRequest,
    TaskRecord,
    canonical_json,
    text_sha256,
)
from research_assistant.coordinate_contracts import CoordinateSubmission
from research_assistant.personal_contracts import (
    AppliedContext,
    AppliedField,
    AppliedReference,
    ExplicitOverride,
    NativePersonalRequest,
    PersonalDraft,
    PersonalField,
    PersonalSubmission,
    PreferenceDelete,
    PreferenceEdit,
    PreferencePreview,
    PreferenceRecord,
    PreferenceReference,
    PreferenceSave,
)
from research_assistant.personal_storage import (
    PersonalDatabase,
    PersonalError,
    decode,
    encode,
    identity,
    safe_path,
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

    def _resolve(
        self,
        connection: sqlite3.Connection | None,
        selected: tuple[PreferenceReference, ...],
        owner_id: str,
    ) -> tuple[PreferenceRecord, ...]:
        records = tuple(self._get(connection, ref.preference_id, owner_id) for ref in selected)
        if any(
            ref.version != record.version for ref, record in zip(selected, records, strict=True)
        ):
            raise PersonalError("personal_stale")
        return records

    def preview(self, draft: PersonalDraft, owner_id: str) -> PreferencePreview:
        identity(owner_id)
        draft = PersonalDraft.model_validate_json(canonical_json(draft))
        with self.transaction() as connection:
            return compile_preview(draft, self._resolve(connection, draft.selected, owner_id))

    def admit(
        self,
        submission: PersonalSubmission,
        owner_id: str,
        create: Callable[[NativePersonalRequest, Callable[[TaskRecord], None]], TaskRecord],
        data_dir: Path,
        *,
        on_admit: Callable[[TaskRecord], None] | None = None,
    ) -> TaskRecord:
        identity(owner_id)
        submission = PersonalSubmission.model_validate_json(canonical_json(submission))
        draft = submission.draft
        # All preference edits/deletes/purges take this same SQLite write lock. Missing storage
        # is allowed only with no selected references, so concurrent first saves cannot change it.
        with self.transaction(write=True) as connection:
            preview = compile_preview(draft, self._resolve(connection, draft.selected, owner_id))
            if preview.preview_hash != submission.preview_hash:
                raise PersonalError("personal_preview_changed")
            called: list[TaskRecord] = []

            def publish(task: TaskRecord) -> None:
                expected = preview.request
                if isinstance(expected, CoordinateSubmission):
                    expected = ResearchRequest(
                        question=expected.question,
                        corpus_id=expected.corpus_id,
                        mode="single",
                        filters=expected.filters,
                    )
                if task.owner_id != owner_id or task.request != expected or called:
                    raise PersonalError("personal_admission_mismatch")
                context = AppliedContext(
                    task_id=task.task_id,
                    owner_id=owner_id,
                    request_hash=text_sha256(canonical_json(task.request)),
                    created_at=task.created_at,
                    selected=draft.selected,
                    presentation=preview.presentation,
                    applied=tuple(
                        AppliedReference(
                            field=a.field,
                            preference_id=a.preference_id,
                            version=a.version,
                            value_hash=text_sha256(
                                json.dumps(
                                    a.value,
                                    ensure_ascii=False,
                                    sort_keys=True,
                                    separators=(",", ":"),
                                )
                            ),
                        )
                        for a in preview.applied
                    ),
                )
                path = _context_path(data_dir, task.task_id)
                safe_path(path)
                try:
                    _write_atomic(path, canonical_json(context).encode(), immutable=True)
                except SourceError:
                    raise PersonalError("personal_context_failed") from None
                if on_admit is not None:
                    on_admit(task)
                called.append(task)

            task = create(preview.request, publish)
            if called != [task]:
                raise PersonalError("personal_admission_callback_required")
            return task


def compile_preview(
    draft: PersonalDraft, records: tuple[PreferenceRecord, ...]
) -> PreferencePreview:
    """Pure exact-value compilation; this function neither saves nor authorizes a mode."""
    draft = PersonalDraft.model_validate_json(canonical_json(draft))
    if tuple((r.preference_id, r.version) for r in draft.selected) != tuple(
        (p.preference_id, p.version) for p in records
    ):
        raise PersonalError("personal_stale")
    if len({p.preference.kind for p in records}) != len(records):
        raise PersonalError("personal_ambiguous_preference")
    values: dict[PersonalField, str | int | bool | None] = {
        "question": None,
        "filters.year_from": None,
        "filters.year_to": None,
        "filters.full_text_only": False,
        "presentation": "standard",
    }
    applied: dict[PersonalField, AppliedField] = {}
    for record in records:
        preference = record.preference
        fields: dict[PersonalField, str | int | bool | None]
        if preference.kind == "topic":
            fields = {"question": preference.value}
        elif preference.kind == "publication_dates":
            fields = {
                "filters.year_from": preference.year_from,
                "filters.year_to": preference.year_to,
            }
        elif preference.kind == "full_text_only":
            fields = {"filters.full_text_only": preference.value}
        else:
            fields = {"presentation": preference.value}
        for field, value in fields.items():
            values[field] = value
            applied[field] = AppliedField(
                field=field, preference_id=record.preference_id, version=record.version, value=value
            )
    explicit: dict[PersonalField, ExplicitOverride] = {}
    for leaf in ("question", "presentation"):
        if leaf in draft.explicit.model_fields_set:
            key: PersonalField = "question" if leaf == "question" else "presentation"
            explicit[key] = ExplicitOverride(field=key, value=getattr(draft.explicit, leaf))
    filter_fields: dict[str, PersonalField] = {
        "year_from": "filters.year_from",
        "year_to": "filters.year_to",
        "full_text_only": "filters.full_text_only",
    }
    for leaf, key in filter_fields.items():
        if leaf in draft.explicit.filters.model_fields_set:
            explicit[key] = ExplicitOverride(field=key, value=getattr(draft.explicit.filters, leaf))
    for field, override in explicit.items():
        values[field] = override.value
        applied.pop(field, None)
    if values["question"] is None:
        raise PersonalError("personal_question_required")
    try:
        filters = ResearchFilters.model_validate(
            {leaf: values[field] for leaf, field in filter_fields.items()}
        )
        body = {
            "question": values["question"],
            "corpus_id": draft.corpus_id,
            "mode": draft.mode,
            "filters": filters,
        }
        request: NativePersonalRequest
        if draft.mode == "coordinate":
            request = CoordinateSubmission.model_validate(
                body | {"worker_count": draft.worker_count or 2}
            )
        elif draft.paper_ids:
            request = FixedPaperRequest.model_validate(body | {"paper_ids": draft.paper_ids})
        else:
            request = ResearchRequest.model_validate(body)
        preview = PreferencePreview.model_validate(
            {
                "request": request,
                "presentation": values["presentation"],
                "applied": tuple(applied[k] for k in sorted(applied)),
                "explicit": tuple(explicit[k] for k in sorted(explicit)),
                "preview_hash": "0" * 64,
            }
        )
    except ValueError:
        raise PersonalError("personal_invalid_request") from None
    # The full sparse draft also binds selected versions even when explicit leaves override them.
    digest = text_sha256(draft.identity_hash + ":" + canonical_json(preview))
    return preview.model_copy(update={"preview_hash": digest})


def _context_path(data_dir: Path, task_id: str) -> Path:
    return data_dir.absolute() / "runs" / text_sha256(task_id) / "personal" / "context.json"


def read_context(task: TaskRecord, owner_id: str, data_dir: Path) -> AppliedContext | None:
    if task.owner_id != identity(owner_id):
        raise PersonalError("personal_unavailable")
    path = _context_path(data_dir, task.task_id)
    if not safe_path(path):
        return None
    try:
        body = read_regular(path, 65536)
        context = AppliedContext.model_validate_json(body)
        if canonical_json(context).encode() != body or (
            context.task_id,
            context.owner_id,
            context.request_hash,
            context.created_at,
        ) != (task.task_id, owner_id, text_sha256(canonical_json(task.request)), task.created_at):
            raise ValueError("binding")
        return context
    except (SourceError, ValueError):
        raise PersonalError("personal_context_integrity") from None
