"""Small independent personal databases: passive reads and explicit atomic provisioning."""

import fcntl
import os
import sqlite3
import stat
import time
from collections.abc import Iterator
from contextlib import closing, contextmanager
from pathlib import Path
from uuid import uuid4

from pydantic import TypeAdapter

from research_assistant.contracts import Identifier, Record, canonical_json, text_sha256


class PersonalError(RuntimeError):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def identity(value: str) -> str:
    try:
        return TypeAdapter(Identifier).validate_python(value, strict=True)
    except ValueError:
        raise PersonalError("personal_identity") from None


def decode[T: Record](kind: type[T], body: object, digest: object) -> T:
    try:
        if not isinstance(body, str) or text_sha256(body) != digest:
            raise ValueError("hash")
        return kind.model_validate_json(body)
    except (ValueError, TypeError):
        raise PersonalError("personal_integrity") from None


def encode(record: Record) -> tuple[str, str]:
    body = canonical_json(record)
    decode(type(record), body, text_sha256(body))
    return body, text_sha256(body)


def safe_path(path: Path, *, file: bool = True) -> bool:
    """Reject linked components and SQLite sidecars before opening; never create here."""
    for component in reversed((path, *path.parents)):
        try:
            info = component.lstat()
        except FileNotFoundError:
            continue
        if stat.S_ISLNK(info.st_mode):
            raise PersonalError("personal_unsafe_path")
        if component != path or not file:
            if not stat.S_ISDIR(info.st_mode):
                raise PersonalError("personal_unsafe_path")
        elif not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise PersonalError("personal_unsafe_path")
    if file:
        for suffix in ("-journal", "-wal", "-shm"):
            companion = Path(str(path) + suffix)
            try:
                info = companion.lstat()
            except FileNotFoundError:
                # A valid concurrent writer may already have removed its rollback journal.
                continue
            if stat.S_ISLNK(info.st_mode):
                raise PersonalError("personal_unsafe_path")
            if suffix in {"-wal", "-shm"}:
                raise PersonalError("personal_schema_incompatible")
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                raise PersonalError("personal_unsafe_path")
    return path.exists()


class PersonalDatabase:
    def __init__(self, path: Path, application_id: int, schema: tuple[str, ...]) -> None:
        self.path = path.absolute()
        self.application_id = application_id
        self.schema = schema

    @contextmanager
    def _parent_lease(self, *, exclusive: bool = False) -> Iterator[bool]:
        """Lease the existing directory inode; reads neither create a file nor repair storage."""
        parent = self.path.parent
        if not safe_path(parent, file=False):
            yield False
            return
        descriptor = os.open(parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            opened, current = os.fstat(descriptor), parent.stat()
            if not stat.S_ISDIR(opened.st_mode) or (opened.st_dev, opened.st_ino) != (
                current.st_dev,
                current.st_ino,
            ):
                raise PersonalError("personal_unsafe_path")
            deadline = time.monotonic() + 10
            while True:
                try:
                    fcntl.flock(
                        descriptor, (fcntl.LOCK_EX if exclusive else fcntl.LOCK_SH) | fcntl.LOCK_NB
                    )
                    break
                except BlockingIOError:
                    if time.monotonic() >= deadline:
                        raise PersonalError("personal_storage_failed") from None
                    time.sleep(0.005)
            safe_path(parent, file=False)
            yield True
        finally:
            os.close(descriptor)

    @property
    def storage_present(self) -> bool:
        try:
            with self._parent_lease() as present:
                return present and safe_path(self.path)
        except OSError:
            raise PersonalError("personal_storage_failed") from None

    def _provision(self) -> None:
        with self._parent_lease() as present:
            if present and safe_path(self.path):
                return
        safe_path(self.path.parent, file=False)
        self.path.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
        with self._parent_lease(exclusive=True) as present:
            if not present:
                raise PersonalError("personal_storage_failed")
            if safe_path(self.path):
                return
            temporary = self.path.parent / (".personal-" + uuid4().hex + ".sqlite3")
            fd = os.open(temporary, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
            os.close(fd)
            try:
                with closing(sqlite3.connect(temporary, isolation_level=None)) as connection:
                    connection.execute("PRAGMA synchronous=FULL")
                    connection.execute("BEGIN IMMEDIATE")
                    for statement in self.schema:
                        connection.execute(statement)
                    connection.execute(f"PRAGMA application_id={self.application_id}")
                    connection.execute("PRAGMA user_version=1")
                    connection.commit()
                try:
                    os.link(temporary, self.path, follow_symlinks=False)
                except FileExistsError:
                    pass  # Another explicit writer published a complete schema first.
            finally:
                temporary.unlink()
            directory = os.open(self.path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
            try:
                os.fsync(directory)
            finally:
                os.close(directory)

    @contextmanager
    def transaction(
        self, *, write: bool = False, provision: bool = False
    ) -> Iterator[sqlite3.Connection | None]:
        try:
            if provision:
                if not write:
                    raise PersonalError("personal_explicit_write_required")
                self._provision()
            with self._parent_lease() as present:
                if not present or not safe_path(self.path):
                    yield None
                    return
                connection = None
                try:
                    before = self.path.stat()
                    if before.st_size == 0 or before.st_size > 32 * 1024 * 1024:
                        raise PersonalError("personal_integrity")
                    connection = sqlite3.connect(
                        self.path.as_uri() + ("?mode=rw" if write else "?mode=ro"),
                        uri=True,
                        timeout=10,
                        isolation_level=None,
                    )
                    after = self.path.stat()
                    if (before.st_dev, before.st_ino) != (after.st_dev, after.st_ino):
                        raise PersonalError("personal_unsafe_path")
                    safe_path(self.path)
                    connection.row_factory = sqlite3.Row
                    connection.execute("PRAGMA trusted_schema=OFF")
                    connection.execute("PRAGMA foreign_keys=ON")
                    connection.execute(
                        "PRAGMA synchronous=FULL" if write else "PRAGMA query_only=ON"
                    )
                    if write:
                        connection.execute("PRAGMA secure_delete=ON")
                    connection.execute("BEGIN IMMEDIATE" if write else "BEGIN")
                    if (
                        connection.execute("PRAGMA application_id").fetchone()[0]
                        != self.application_id
                        or connection.execute("PRAGMA user_version").fetchone()[0] != 1
                        or connection.execute("PRAGMA journal_mode").fetchone()[0] != "delete"
                    ):
                        raise PersonalError("personal_schema_incompatible")
                    tables = tuple(
                        row[0]
                        for row in connection.execute(
                            "SELECT sql FROM sqlite_master WHERE sql IS NOT NULL ORDER BY name"
                        )
                    )
                    if sorted(tables) != sorted(self.schema):
                        raise PersonalError("personal_schema_incompatible")
                    yield connection
                    connection.commit()
                finally:
                    if connection is not None:
                        connection.close()
        except (OSError, sqlite3.Error):
            raise PersonalError("personal_storage_failed") from None
