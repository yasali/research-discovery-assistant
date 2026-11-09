"""Explicit migrations and short durable transactions; imports never open/create storage."""

import hashlib
import sqlite3
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import URL, Connection, Engine, create_engine, event, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.pool import NullPool

from research_assistant.contracts import (
    CorpusManifest,
    Passage,
    Record,
    SourceSnapshot,
    TaskRecord,
    TaskStatus,
    canonical_json,
    text_sha256,
)

SCHEMA_REVISION = "0002_reservations"
SourceReader = Callable[[SourceSnapshot], bytes]
ACTIVE = {"queued", "running", "waiting_for_tool", "synthesizing"}
TRANSITIONS: dict[str, set[str]] = {
    "queued": {"running", "failed", "cancelled"},
    "running": {"waiting_for_tool", "synthesizing", "partial", "failed", "cancelled"},
    "waiting_for_tool": {"running", "partial", "failed", "cancelled"},
    "synthesizing": {"completed", "partial", "failed", "cancelled"},
}


class StorageError(RuntimeError):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def _engine(path: Path, *, create: bool = False) -> Engine:
    url = URL.create(
        "sqlite+pysqlite",
        database=path.as_uri(),
        query={"uri": "true", **({} if create else {"mode": "rw"})},
    )
    engine = create_engine(
        url,
        poolclass=NullPool,
        hide_parameters=True,
        connect_args={"isolation_level": None, "check_same_thread": False},
    )

    @event.listens_for(engine, "connect")
    def configure(connection: sqlite3.Connection, _: object) -> None:
        connection.execute("PRAGMA foreign_keys=ON")
        connection.execute("PRAGMA busy_timeout=5000")

    return engine


def migrate(path: Path) -> None:
    """The only operation allowed to create directories/database or change schema."""
    path = path.absolute()
    path.parent.mkdir(parents=True, exist_ok=True)
    engine = _engine(path, create=True)
    config = Config()
    config.set_main_option("script_location", "research_assistant:migrations")
    try:
        with engine.connect() as connection:
            connection.exec_driver_sql("BEGIN IMMEDIATE")
            config.attributes["connection"] = connection
            command.upgrade(config, "head")
            connection.commit()
    except Exception:
        raise StorageError("migration_failed") from None
    finally:
        engine.dispose()


def _encoded(record: Record) -> tuple[str, str]:
    try:
        body = canonical_json(record)
        type(record).model_validate_json(body)
        return body, text_sha256(body)
    except (TypeError, ValueError):
        raise StorageError("invalid_record") from None


def _decoded[T: Record](kind: type[T], body: object, digest: object) -> T:
    try:
        if not isinstance(body, str) or text_sha256(body) != digest:
            raise ValueError("hash")
        return kind.model_validate_json(body)
    except (TypeError, ValueError):
        raise StorageError("journal_integrity") from None


def _verify_source(source: SourceSnapshot, reader: SourceReader) -> None:
    try:
        data = reader(source)
    except Exception:
        raise StorageError("source_unavailable") from None
    if (
        not isinstance(data, bytes)
        or len(data) != source.byte_count
        or hashlib.sha256(data).hexdigest() != source.content_hash
    ):
        raise StorageError("source_integrity")


def _member(manifest: CorpusManifest, passage: Passage) -> SourceSnapshot:
    sources = {item.source_id: item for item in manifest.sources}
    source = sources.get(passage.source_id)
    if (
        passage.corpus_id != manifest.corpus_id
        or source is None
        or (source.paper_id, source.version_id, source.source_type)
        != (passage.paper_id, passage.version_id, passage.source_type)
        or source.status != "stored"
        or source.parser_version != passage.parser_version
    ):
        raise StorageError("evidence_membership")
    return source


def _root(task: TaskRecord) -> str:
    return canonical_json(
        task.model_copy(
            update={
                "status": "queued",
                "step": 0,
                "evidence_ids": (),
                "last_error_code": None,
                "report_hash": None,
                "manifest_hash": None,
                "checkpoint_hash": None,
            }
        )
    )


class Store:
    def __init__(self, path: Path) -> None:
        self.path = path.absolute()
        self.engine = _engine(self.path)

    @contextmanager
    def transaction(self, *, write: bool = False) -> Iterator[Connection]:
        try:
            with self.engine.connect() as connection:
                connection.exec_driver_sql("BEGIN IMMEDIATE" if write else "BEGIN")
                try:
                    revisions = (
                        connection.execute(text("SELECT version_num FROM alembic_version"))
                        .scalars()
                        .all()
                    )
                    if revisions != [SCHEMA_REVISION]:
                        raise StorageError("schema_incompatible")
                    yield connection
                except BaseException:
                    connection.rollback()
                    raise
                else:
                    connection.commit()
        except SQLAlchemyError:
            raise StorageError("journal_failed") from None

    def publish_corpus(
        self, manifest: CorpusManifest, passages: tuple[Passage, ...], source_reader: SourceReader
    ) -> None:
        body, digest = _encoded(manifest)
        if len({item.passage_id for item in passages}) != len(passages):
            raise StorageError("evidence_membership")
        for source in manifest.sources:
            if source.status == "stored":
                _verify_source(source, source_reader)
        prepared = []
        for passage in passages:
            encoded, checksum = _encoded(passage)
            _member(manifest, passage)
            prepared.append(
                {
                    "corpus": manifest.corpus_id,
                    "id": passage.passage_id,
                    "record": encoded,
                    "digest": checksum,
                }
            )
        with self.transaction(write=True) as connection:
            existing = (
                connection.execute(
                    text("SELECT record, record_hash FROM corpora WHERE corpus_id=:id"),
                    {"id": manifest.corpus_id},
                )
                .mappings()
                .first()
            )
            if existing is not None:
                _decoded(CorpusManifest, existing["record"], existing["record_hash"])
                rows = (
                    connection.execute(
                        text(
                            "SELECT passage_id, record, record_hash FROM passages "
                            "WHERE corpus_id=:id"
                        ),
                        {"id": manifest.corpus_id},
                    )
                    .mappings()
                    .all()
                )
                saved = {row["passage_id"]: (row["record"], row["record_hash"]) for row in rows}
                desired = {item["id"]: (item["record"], item["digest"]) for item in prepared}
                if existing["record"] != body or saved != desired:
                    raise StorageError("snapshot_conflict")
                return
            connection.execute(
                text("INSERT INTO corpora(corpus_id,record,record_hash) VALUES(:id,:body,:digest)"),
                {"id": manifest.corpus_id, "body": body, "digest": digest},
            )
            if prepared:
                connection.execute(
                    text(
                        "INSERT INTO passages(corpus_id,passage_id,record,record_hash) "
                        "VALUES(:corpus,:id,:record,:digest)"
                    ),
                    prepared,
                )

    def _manifest(self, connection: Connection, corpus_id: str) -> CorpusManifest:
        row = (
            connection.execute(
                text("SELECT record,record_hash FROM corpora WHERE corpus_id=:id"),
                {"id": corpus_id},
            )
            .mappings()
            .first()
        )
        if row is None:
            raise StorageError("corpus_unavailable")
        manifest = _decoded(CorpusManifest, row["record"], row["record_hash"])
        if manifest.corpus_id != corpus_id:
            raise StorageError("journal_integrity")
        return manifest

    def get_manifest(self, corpus_id: str) -> CorpusManifest:
        with self.transaction() as connection:
            return self._manifest(connection, corpus_id)

    def list_manifests(self) -> tuple[CorpusManifest, ...]:
        with self.transaction() as connection:
            ids = (
                connection.execute(text("SELECT corpus_id FROM corpora ORDER BY corpus_id"))
                .scalars()
                .all()
            )
            return tuple(self._manifest(connection, str(value)) for value in ids)

    def list_passages(
        self, corpus_id: str, source_reader: SourceReader, *, paper_id: str | None = None
    ) -> tuple[Passage, ...]:
        with self.transaction() as connection:
            manifest = self._manifest(connection, corpus_id)
            suffix = "ORDER BY passage_id"
            parameters = {"corpus": corpus_id}
            if paper_id is not None:
                if paper_id not in {item.paper_id for item in manifest.papers}:
                    raise StorageError("paper_unavailable")
                parameters["paper"] = paper_id
                suffix = (
                    "AND json_extract(record,'$.paper_id')=:paper "
                    "ORDER BY CASE json_extract(record,'$.source_type') "
                    "WHEN 'metadata' THEN 0 WHEN 'abstract' THEN 1 ELSE 2 END, "
                    "CAST(substr(json_extract(record,'$.locator.paragraph_id'), "
                    "instr(json_extract(record,'$.locator.paragraph_id'),':')+1) AS INTEGER), "
                    "passage_id LIMIT 20"
                )
            rows = (
                connection.execute(
                    text(
                        "SELECT passage_id,record,record_hash FROM passages "
                        "WHERE corpus_id=:corpus " + suffix
                    ),
                    parameters,
                )
                .mappings()
                .all()
            )
            result = []
            verified: set[str] = set()
            for row in rows:
                item = _decoded(Passage, row["record"], row["record_hash"])
                if item.passage_id != row["passage_id"]:
                    raise StorageError("journal_integrity")
                source = _member(manifest, item)
                if source.source_id not in verified:
                    _verify_source(source, source_reader)
                    verified.add(source.source_id)
                result.append(item)
            return tuple(result)

    def has_registered_passage(self, corpus_id: str, passage_id: str) -> bool:
        """Presence only, before tool admission; never evidence of source integrity."""
        with self.transaction() as connection:
            self._manifest(connection, corpus_id)
            return (
                connection.execute(
                    text("SELECT 1 FROM passages WHERE corpus_id=:corpus AND passage_id=:id"),
                    {"corpus": corpus_id, "id": passage_id},
                ).scalar_one_or_none()
                is not None
            )

    def get_passage(self, corpus_id: str, passage_id: str, source_reader: SourceReader) -> Passage:
        with self.transaction() as connection:
            manifest = self._manifest(connection, corpus_id)
            row = (
                connection.execute(
                    text(
                        "SELECT record,record_hash FROM passages "
                        "WHERE corpus_id=:corpus AND passage_id=:id"
                    ),
                    {"corpus": corpus_id, "id": passage_id},
                )
                .mappings()
                .first()
            )
            if row is None:
                raise StorageError("passage_unavailable")
            passage = _decoded(Passage, row["record"], row["record_hash"])
            if passage.passage_id != passage_id:
                raise StorageError("journal_integrity")
            _verify_source(_member(manifest, passage), source_reader)
            return passage

    def _task(self, connection: Connection, task_id: str, owner_id: str) -> TaskRecord:
        row = (
            connection.execute(
                text(
                    "SELECT record,record_hash,status,corpus_id FROM tasks "
                    "WHERE task_id=:task AND owner_id=:owner"
                ),
                {"task": task_id, "owner": owner_id},
            )
            .mappings()
            .first()
        )
        if row is None:
            raise StorageError("task_unavailable")
        task = _decoded(TaskRecord, row["record"], row["record_hash"])
        if (
            task.task_id != task_id
            or task.owner_id != owner_id
            or task.status != row["status"]
            or task.request.corpus_id != row["corpus_id"]
        ):
            raise StorageError("journal_integrity")
        return task

    def get_task(self, task_id: str, owner_id: str) -> TaskRecord:
        with self.transaction() as connection:
            return self._task(connection, task_id, owner_id)

    def claim_task(self, task_id: str, owner_id: str) -> TaskRecord:
        with self.transaction(write=True) as connection:
            task = self._task(connection, task_id, owner_id)
            if task.status != "queued":
                raise StorageError("task_already_started")
            changed = TaskRecord.model_validate(
                task.model_dump()
                | {
                    "status": "running",
                    "step": task.step + 1,
                }
            )
            self._save_task(connection, changed)
            self._event(connection, task_id, "running")
            return changed

    def save_checkpoint(
        self, task_id: str, owner_id: str, digest: str, publish: Callable[[], None]
    ) -> TaskRecord:
        with self.transaction(write=True) as connection:
            task = self._task(connection, task_id, owner_id)
            from research_assistant.retention import assert_artifacts_available

            assert_artifacts_available(self.path.parent, task)
            if task.status not in ACTIVE:
                raise StorageError("task_inactive")
            changed = TaskRecord.model_validate(
                task.model_dump() | {"checkpoint_hash": digest, "step": task.step + 1}
            )
            publish()
            self._save_task(connection, changed)
            self._event(connection, task_id, "checkpoint_saved")
            return changed

    def recover_task(self, task_id: str, owner_id: str) -> TaskRecord:
        """Called under the exclusive execution lock after checkpoint compatibility checks."""
        with self.transaction(write=True) as connection:
            task = self._task(connection, task_id, owner_id)
            if task.status not in ACTIVE or task.status == "queued":
                raise StorageError("task_inactive")
            if not task.workflow_supported:
                raise StorageError("checkpoint_incompatible")
            if datetime.now(UTC) >= task.deadline_at:
                raise StorageError("deadline_exhausted")
            changed = TaskRecord.model_validate(
                task.model_dump() | {"status": "running", "step": task.step + 1}
            )
            self._save_task(connection, changed)
            self._event(connection, task_id, "explicit_resume")
            return changed

    def publish_task_result(
        self,
        task_id: str,
        owner_id: str,
        *,
        status: TaskStatus,
        report_hash: str,
        manifest_hash: str,
        evidence_ids: tuple[str, ...],
        publish: Callable[[], None],
        code: str | None = None,
        requires_active_deadline: bool = False,
    ) -> TaskRecord:
        """Serialize publication with cancellation; unreferenced CAS objects are never reports."""
        with self.transaction(write=True) as connection:
            task = self._task(connection, task_id, owner_id)
            from research_assistant.retention import assert_artifacts_available

            assert_artifacts_available(self.path.parent, task)
            diagnostic = task.status == "failed" and status == "failed" and task.report_hash is None
            if status not in {"completed", "partial", "failed"} or (
                status not in TRANSITIONS.get(task.status, set()) and not diagnostic
            ):
                raise StorageError("task_inactive")
            if (status == "completed" or requires_active_deadline) and (
                datetime.now(UTC) >= task.deadline_at
            ):
                raise StorageError("deadline_exhausted")
            changed = TaskRecord.model_validate(
                task.model_dump()
                | {
                    "status": status,
                    "step": task.step + 1,
                    "last_error_code": code,
                    "report_hash": report_hash,
                    "manifest_hash": manifest_hash,
                    "evidence_ids": evidence_ids,
                }
            )
            publish()
            if (status == "completed" or requires_active_deadline) and (
                datetime.now(UTC) >= task.deadline_at
            ):
                raise StorageError("deadline_exhausted")
            self._save_task(connection, changed)
            self._event(connection, task_id, "report_published")
            return changed

    def create_task(
        self, task: TaskRecord, *, publish: Callable[[], None] | None = None
    ) -> TaskRecord:
        body, digest = _encoded(task)
        if task.status != "queued" or task.step != 0:
            raise StorageError("invalid_initial_task")
        with self.transaction(write=True) as connection:
            owner = connection.execute(
                text("SELECT owner_id FROM tasks WHERE task_id=:id"), {"id": task.task_id}
            ).scalar_one_or_none()
            if owner is not None:
                if owner != task.owner_id:
                    raise StorageError("task_conflict")
                previous = self._task(connection, task.task_id, task.owner_id)
                if _root(previous) != _root(task):
                    raise StorageError("task_conflict")
                return previous
            manifest = self._manifest(connection, task.request.corpus_id)
            if task.execution_context is not None and (
                task.execution_context.corpus_hash != text_sha256(canonical_json(manifest))
            ):
                raise StorageError("root_context_mismatch")
            if publish is not None:
                publish()
            connection.execute(
                text(
                    "INSERT INTO tasks(task_id,owner_id,corpus_id,status,record,record_hash) "
                    "VALUES(:task,:owner,:corpus,:status,:body,:digest)"
                ),
                {
                    "task": task.task_id,
                    "owner": task.owner_id,
                    "corpus": task.request.corpus_id,
                    "status": task.status,
                    "body": body,
                    "digest": digest,
                },
            )
            self._event(connection, task.task_id, "queued")
            return task

    def _event(self, connection: Connection, task_id: str, kind: str) -> None:
        connection.execute(
            text("INSERT INTO task_events(task_id,kind) VALUES(:task,:kind)"),
            {"task": task_id, "kind": kind},
        )

    def _save_task(self, connection: Connection, task: TaskRecord) -> None:
        body, digest = _encoded(task)
        connection.execute(
            text(
                "UPDATE tasks SET status=:status,record=:body,record_hash=:digest WHERE task_id=:id"
            ),
            {"status": task.status, "body": body, "digest": digest, "id": task.task_id},
        )

    def transition_task(
        self,
        task_id: str,
        owner_id: str,
        status: TaskStatus,
        *,
        code: str | None = None,
        requires_active_deadline: bool = False,
    ) -> TaskRecord:
        with self.transaction(write=True) as connection:
            task = self._task(connection, task_id, owner_id)
            if requires_active_deadline:
                if task.status not in ACTIVE or task.status == "queued":
                    raise StorageError("task_inactive")
                if datetime.now(UTC) >= task.deadline_at:
                    raise StorageError("deadline_exhausted")
            if task.status == status:
                return task
            if status not in TRANSITIONS.get(task.status, set()):
                raise StorageError("invalid_transition")
            try:
                changed = TaskRecord.model_validate(
                    task.model_dump()
                    | {
                        "status": status,
                        "step": task.step + 1,
                        "last_error_code": code,
                    }
                )
            except ValueError:
                raise StorageError("invalid_record") from None
            self._save_task(connection, changed)
            self._event(connection, task_id, status)
            return changed

    def task_events(self, task_id: str, owner_id: str) -> tuple[str, ...]:
        with self.transaction() as connection:
            self._task(connection, task_id, owner_id)
            rows = (
                connection.execute(
                    text("SELECT kind FROM task_events WHERE task_id=:task ORDER BY event_id"),
                    {"task": task_id},
                )
                .scalars()
                .all()
            )
            return tuple(str(item) for item in rows)
