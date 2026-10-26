"""Explicit, bounded BioC imports produce a new collection; frozen snapshots never change."""

import fcntl
import hashlib
import os
import stat
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Literal, Self

from pydantic import AwareDatetime, Field, model_validator

from research_assistant.acquisition import (
    MAX_STATE_BYTES,
    CollectionCheckpoint,
    _write_atomic,
    read_raw,
    read_regular,
    write_raw,
)
from research_assistant.adapters.fulltext import PermittedText, parse_bioc
from research_assistant.adapters.records import NormalizedPaper, ParsedFullText
from research_assistant.adapters.sources import SafeFetcher, SourceError
from research_assistant.contracts import Record, Sha256, canonical_json, text_sha256
from research_assistant.corpus import collection_path


class TextImportRequest(Record):
    collection_id: str = Field(pattern=r"^collection-[0-9a-f]{24}$")
    permissions: tuple[PermittedText, ...] = Field(min_length=1, max_length=5)

    @model_validator(mode="after")
    def unique_papers(self) -> Self:
        if len({item.paper_id for item in self.permissions}) != len(self.permissions):
            raise ValueError("duplicate paper import")
        return self


class ImportedText(Record):
    permission: PermittedText
    parsed: ParsedFullText


class ImportReceipt(Record):
    request_hash: Sha256
    base_hash: Sha256
    collection_id: str = Field(pattern=r"^collection-[0-9a-f]{24}$")
    status: Literal["importing", "complete", "partial", "blocked"] = "importing"
    completed: tuple[ImportedText, ...] = Field(default=(), max_length=5)
    pending_paper: str | None = None
    error: str | None = None
    request_attempts: int = Field(default=0, ge=0, le=6)
    retries_used: int = Field(default=0, ge=0, le=1)
    retryable: bool | None = None
    retry_not_before: AwareDatetime | None = None
    reprocessed_from_cache: bool = False


def load_import_request(path: Path) -> TextImportRequest:
    try:
        return TextImportRequest.model_validate_json(read_regular(path, 65_536))
    except ValueError:
        raise SourceError("invalid_import_manifest") from None


def _save(path: Path, receipt: ImportReceipt) -> None:
    _write_atomic(path, canonical_json(receipt).encode())


def _publish(data_dir: Path, base: CollectionCheckpoint, receipt: ImportReceipt) -> None:
    """Copy original bytes and preserve all metadata and exact source identities."""
    destination = collection_path(data_dir, receipt.collection_id)
    original = collection_path(data_dir, base.collection_id)
    imported = {item.permission.paper_id: item.parsed for item in receipt.completed}
    records = []
    for item in base.records:
        for source in item.sources:
            if source.content_hash is not None:
                write_raw(destination, read_raw(original, source.content_hash))
        parsed = imported.get(item.paper.paper_id)
        if parsed is not None:
            # Re-read immutable original text before publishing an availability badge.
            if parsed.source.content_hash is None:
                raise SourceError("import_integrity")
            read_raw(destination, parsed.source.content_hash)
            item = NormalizedPaper(
                paper=item.paper.model_copy(
                    update={
                        "source_ids": (*item.paper.source_ids, parsed.source.source_id),
                        "full_text_status": "stored",
                    }
                ),
                sources=(*item.sources, parsed.source),
                sections=(*item.sections, *parsed.sections),
                normalization_issues=item.normalization_issues,
            )
        records.append(item)
    derived = CollectionCheckpoint.model_validate(
        base.model_dump()
        | {
            "collection_id": receipt.collection_id,
            "records": tuple(records),
            "status": "complete" if receipt.status == "complete" else "partial",
        }
    )
    _write_atomic(destination / "collection.json", canonical_json(derived).encode(), immutable=True)
    published = destination / "text-import.json"
    if published.exists():
        try:
            published_receipt = ImportReceipt.model_validate_json(
                read_regular(published, MAX_STATE_BYTES)
            )
        except ValueError:
            raise SourceError("import_integrity") from None
        if (
            "retryable" not in published_receipt.model_fields_set
            and receipt.status == "complete"
            and receipt.retryable in {None, False}
        ):
            # Earlier completed receipts did not store this now-irrelevant dispatch hint.
            published_receipt = published_receipt.model_copy(
                update={"retryable": receipt.retryable}
            )
        if published_receipt != receipt:
            raise SourceError("import_integrity")
    else:
        _write_atomic(published, canonical_json(receipt).encode(), immutable=True)


@contextmanager
def _exclusive_import(path: Path) -> Iterator[None]:
    descriptor: int | None = None
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        descriptor = os.open(path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
        if not stat.S_ISREG(os.fstat(descriptor).st_mode):
            raise SourceError("import_lock_unavailable")
        try:
            fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise SourceError("import_busy") from None
        yield
    except OSError:
        raise SourceError("import_lock_unavailable") from None
    finally:
        if descriptor is not None:
            os.close(descriptor)  # OS also releases the advisory lock after a crash.


async def import_texts(
    data_dir: Path,
    request: TextImportRequest,
    *,
    live: bool = False,
    fetcher: SafeFetcher | None = None,
    reparse_cached: str | None = None,
    retry_failed: bool = False,
) -> ImportReceipt:
    if reparse_cached is not None and retry_failed:
        raise SourceError("conflicting_import_actions")
    request = TextImportRequest.model_validate(request)
    raw = read_regular(
        collection_path(data_dir, request.collection_id) / "collection.json", MAX_STATE_BYTES
    )
    identity = text_sha256(canonical_json(request) + hashlib.sha256(raw).hexdigest())
    path = data_dir / "raw" / ".text-imports" / f"{identity}.json"
    if not live and not path.exists():
        raise SourceError("live_import_required")
    with _exclusive_import(path.with_suffix(".lock")):
        return await _import_texts(
            data_dir,
            request,
            live=live,
            fetcher=fetcher,
            reparse_cached=reparse_cached,
            retry_failed=retry_failed,
        )


async def _import_texts(
    data_dir: Path,
    request: TextImportRequest,
    *,
    live: bool = False,
    fetcher: SafeFetcher | None = None,
    reparse_cached: str | None = None,
    retry_failed: bool = False,
) -> ImportReceipt:
    request = TextImportRequest.model_validate(request)
    base_dir = collection_path(data_dir, request.collection_id)
    base_raw = read_regular(base_dir / "collection.json", MAX_STATE_BYTES)
    try:
        base = CollectionCheckpoint.model_validate_json(base_raw)
    except ValueError:
        raise SourceError("cache_integrity") from None
    if base.collection_id != request.collection_id or base.status not in {"complete", "partial"}:
        raise SourceError("collection_not_ready")
    papers = {item.paper.paper_id: item.paper for item in base.records}
    for permission in request.permissions:
        paper = papers.get(permission.paper_id)
        if (
            paper is None
            or paper.version_id != permission.version_id
            or paper.full_text_status == "stored"
            or permission.expected_doi is None
            or permission.expected_doi != paper.doi
        ):
            raise SourceError("unregistered_text_version")
    base_hash = hashlib.sha256(base_raw).hexdigest()
    request_hash = text_sha256(canonical_json(request) + base_hash)
    collection_id = f"collection-{request_hash[:24]}"
    receipt_path = data_dir / "raw" / ".text-imports" / f"{request_hash}.json"
    receipt: ImportReceipt | None = None
    if receipt_path.exists():
        try:
            receipt = ImportReceipt.model_validate_json(read_regular(receipt_path, MAX_STATE_BYTES))
        except ValueError:
            raise SourceError("import_integrity") from None
        if (receipt.request_hash, receipt.base_hash, receipt.collection_id) != (
            request_hash,
            base_hash,
            collection_id,
        ):
            raise SourceError("import_integrity")
        if reparse_cached is not None:
            if (
                receipt.status != "blocked"
                or receipt.error != "unusable_full_text"
                or len(request.permissions) != 1
                or receipt.completed
                or receipt.pending_paper is not None
            ):
                raise SourceError("cached_reparse_not_available")
            cached_raw = read_raw(collection_path(data_dir, collection_id), reparse_cached)
            permission = request.permissions[0]
            parsed = parse_bioc(cached_raw, permission, datetime.now(UTC))
            receipt = receipt.model_copy(
                update={
                    "completed": (ImportedText(permission=permission, parsed=parsed),),
                    "status": "complete",
                    "error": None,
                    "reprocessed_from_cache": True,
                }
            )
            _save(receipt_path, receipt)
            _publish(data_dir, base, receipt)
            return receipt
        if receipt.status in {"complete", "partial"}:
            _publish(data_dir, base, receipt)
            return receipt
        # An interrupted dispatch is uncertain; retry cannot manufacture an outcome.
        if receipt.pending_paper is not None:
            receipt = receipt.model_copy(update={"status": "blocked", "error": "uncertain_import"})
            _save(receipt_path, receipt)
            if retry_failed:
                raise SourceError("uncertain_import")
            return receipt
        if not retry_failed:
            return receipt
        if not live:
            raise SourceError("live_import_required")
        if receipt.retries_used >= 1:
            raise SourceError("import_retry_limit")
        # Older receipts lack retry metadata. Explicit recovery allows only known transient codes.
        eligible = receipt.retryable is True or (
            receipt.retryable is None
            and receipt.error
            in {"rate_limited", "source_timeout", "source_transport_error", "source_server_error"}
        )
        if receipt.status != "blocked" or not eligible or receipt.completed:
            raise SourceError("import_retry_not_available")
        if receipt.retry_not_before is not None and datetime.now(UTC) < receipt.retry_not_before:
            raise SourceError("retry_not_due")
        receipt = receipt.model_copy(
            update={
                "status": "importing",
                "error": None,
                "retries_used": receipt.retries_used + 1,
                "retryable": False,
                "retry_not_before": None,
            }
        )
    elif retry_failed:
        raise SourceError("import_retry_not_available")
    if reparse_cached is not None:
        raise SourceError("cached_reparse_not_available")
    if not live:
        raise SourceError("live_import_required")
    client = fetcher or SafeFetcher()
    if receipt is None:
        receipt = ImportReceipt(
            request_hash=request_hash, base_hash=base_hash, collection_id=collection_id
        )
    for permission in request.permissions:
        receipt = receipt.model_copy(
            update={
                "pending_paper": permission.paper_id,
                "request_attempts": receipt.request_attempts + 1,
            }
        )
        _save(receipt_path, receipt)  # Record the attempt before any network dispatch.
        try:
            raw = await client.fetch_permitted_text(permission, live=True)
            if raw is None:
                raise SourceError("source_unavailable")
            write_raw(collection_path(data_dir, collection_id), raw)
            parsed = parse_bioc(raw, permission, datetime.now(UTC))
            receipt = receipt.model_copy(
                update={
                    "pending_paper": None,
                    "completed": (
                        *receipt.completed,
                        ImportedText(permission=permission, parsed=parsed),
                    ),
                }
            )
            _save(receipt_path, receipt)
        except SourceError as error:
            receipt = receipt.model_copy(
                update={
                    "pending_paper": None,
                    "error": error.code,
                    "retryable": error.retryable,
                    "retry_not_before": (
                        datetime.now(UTC) + timedelta(seconds=error.retry_after or 1.0)
                        if error.code == "rate_limited" and error.retryable
                        else None
                    ),
                    "status": "partial" if receipt.completed else "blocked",
                }
            )
            _save(receipt_path, receipt)
            if receipt.completed:
                _publish(data_dir, base, receipt)
            return receipt
    receipt = receipt.model_copy(update={"status": "complete"})
    _save(receipt_path, receipt)
    _publish(data_dir, base, receipt)
    return receipt
