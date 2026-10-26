"""Bounded, resumable metadata collection with credential-free receipts and immutable raw bytes."""

import hashlib
import json
import math
import os
import stat
import tempfile
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any, Literal, NoReturn, Self

from pydantic import Field, model_validator

from research_assistant.adapters.openalex import PARSER_VERSION, normalize_work
from research_assistant.adapters.records import NormalizedPaper
from research_assistant.adapters.sources import SafeFetcher, SourceError
from research_assistant.contracts import NonBlank, Record, Sha256, canonical_json, text_sha256

MAX_STATE_BYTES = 32 * 1024 * 1024


class TopicConfig(Record):
    schema_version: Literal["topic-v1"] = "topic-v1"
    topic: NonBlank
    search: NonBlank
    cutoff_date: date
    pilot_metadata_limit: int = Field(default=50, ge=1, le=1000)
    pilot_full_text_target: int = Field(default=5, ge=1, le=1000)
    metadata_target: int = Field(default=300, ge=1, le=1000)
    full_text_target: int = Field(default=30, ge=1, le=1000)
    evaluation_access: Literal["frozen"] = "frozen"
    source_review: NonBlank = "docs/source-review.md"

    @model_validator(mode="after")
    def pilot_within_target(self) -> Self:
        if (
            self.pilot_metadata_limit > self.metadata_target
            or self.pilot_full_text_target > self.full_text_target
        ):
            raise ValueError("pilot exceeds target")
        return self


class PageReceipt(Record):
    raw_hash: Sha256
    acquired_at: datetime
    cursor: str = Field(max_length=8192)
    result_count: int = Field(ge=0, le=100)
    next_cursor: str | None = Field(default=None, max_length=8192)


class CollectionIssue(Record):
    code: NonBlank
    provider_id: str | None = Field(default=None, max_length=128)


class CollectionCheckpoint(Record):
    schema_version: Literal["collection-v1"] = "collection-v1"
    collection_id: str
    topic: TopicConfig
    requested_limit: int = Field(ge=1, le=1000)
    parser_version: Literal["openalex-v1"] = PARSER_VERSION
    status: Literal["collecting", "complete", "partial", "blocked"] = "collecting"
    records: tuple[NormalizedPaper, ...] = Field(default=(), max_length=1000)
    pages: tuple[PageReceipt, ...] = Field(default=(), max_length=100)
    issues: tuple[CollectionIssue, ...] = Field(default=(), max_length=2000)
    raw_records_seen: int = Field(default=0, ge=0, le=1000)
    request_attempts: int = Field(default=0, ge=0, le=100)
    next_cursor: str | None = Field(default="*", max_length=8192)
    pending: bool = False
    last_response_hash: Sha256 | None = None
    last_error: NonBlank | None = None
    retryable: bool = False
    retry_not_before: datetime | None = None


def read_regular(path: Path, maximum: int) -> bytes:
    try:
        descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(descriptor, "rb") as stream:
            info = os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_size > maximum:
                raise OSError("file bound")
            data = stream.read(maximum + 1)
            if len(data) != info.st_size or len(data) > maximum:
                raise OSError("file changed")
            return data
    except OSError:
        raise SourceError("cache_unavailable") from None


def _write_atomic(path: Path, data: bytes, *, immutable: bool = False) -> None:
    temporary: Path | None = None
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(
            dir=path.parent, prefix=".pending-", delete=False
        ) as stream:
            temporary = Path(stream.name)
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        if immutable:
            try:
                os.link(temporary, path)
            except FileExistsError:
                if read_regular(path, len(data)) != data:
                    raise SourceError("cache_integrity") from None
        else:
            os.replace(temporary, path)
    except OSError:
        raise SourceError("cache_unavailable") from None
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def write_raw(directory: Path, raw: bytes) -> str:
    digest = hashlib.sha256(raw).hexdigest()
    _write_atomic(directory / "objects" / f"{digest}.bin", raw, immutable=True)
    return digest


def read_raw(directory: Path, digest: str) -> bytes:
    if len(digest) != 64 or any(char not in "0123456789abcdef" for char in digest):
        raise SourceError("cache_integrity")
    raw = read_regular(directory / "objects" / f"{digest}.bin", 20 * 1024 * 1024)
    if hashlib.sha256(raw).hexdigest() != digest:
        raise SourceError("cache_integrity")
    return raw


def load_topic(path: Path) -> TopicConfig:
    try:
        return TopicConfig.model_validate_json(read_regular(path, 65_536))
    except ValueError:
        raise SourceError("invalid_topic_configuration") from None


def collection_directory(topic: TopicConfig, limit: int, output: Path) -> Path:
    identity = text_sha256(f"{canonical_json(topic)}:{limit}:{PARSER_VERSION}")
    return output / f"collection-{identity[:24]}"


def _save(path: Path, state: CollectionCheckpoint) -> None:
    body = canonical_json(state).encode("utf-8")
    if len(body) > MAX_STATE_BYTES:
        raise SourceError("collection_too_large")
    _write_atomic(path, body)


def _changed(state: CollectionCheckpoint, **values: Any) -> CollectionCheckpoint:
    return CollectionCheckpoint.model_validate(state.model_dump() | values)


def _json_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def _reject_constant(value: str) -> NoReturn:
    raise ValueError("nonfinite JSON number")


async def collect_metadata(
    topic: TopicConfig,
    output: Path,
    *,
    limit: int,
    fetcher: SafeFetcher | None = None,
    api_key: str | None = None,
    retry_uncertain: bool = False,
) -> CollectionCheckpoint:
    if type(limit) is not int or not 1 <= limit <= topic.metadata_target:
        raise SourceError("invalid_collection_limit")
    directory = collection_directory(topic, limit, output)
    state_path = directory / "collection.json"
    identity = directory.name
    if state_path.exists():
        try:
            state = CollectionCheckpoint.model_validate_json(
                read_regular(state_path, MAX_STATE_BYTES)
            )
        except ValueError:
            raise SourceError("cache_integrity") from None
        if (
            state.collection_id != identity
            or state.topic != topic
            or state.requested_limit != limit
        ):
            raise SourceError("collection_scope_conflict")
        for receipt in state.pages:
            read_raw(directory, receipt.raw_hash)
        if state.status in {"complete", "partial"}:
            return state
        if state.retry_not_before is not None and datetime.now(UTC) < state.retry_not_before:
            return state
        if state.pending and not retry_uncertain:
            state = _changed(
                state, status="blocked", last_error="uncertain_request", retryable=False
            )
            _save(state_path, state)
            return state
        if (
            state.status == "blocked"
            and not state.retryable
            and state.last_error not in {"api_key_required", "uncertain_request"}
        ):
            return state
    else:
        state = CollectionCheckpoint(collection_id=identity, topic=topic, requested_limit=limit)
    client = fetcher or SafeFetcher()
    attempt_cap = min(100, math.ceil(limit / 100) + 1)
    while state.raw_records_seen < limit and state.next_cursor is not None:
        if state.pages and not api_key:
            state = _changed(
                state, status="blocked", last_error="api_key_required", retryable=False
            )
            break
        if state.request_attempts >= attempt_cap:
            state = _changed(
                state, status="blocked", last_error="collection_attempt_limit", retryable=False
            )
            break
        cursor = state.next_cursor
        if cursor is None:
            break
        params = {
            "search": topic.search,
            "filter": f"to_publication_date:{topic.cutoff_date.isoformat()}",
            "per_page": str(min(100, limit - state.raw_records_seen)),
            "cursor": cursor,
        }
        state = _changed(
            state,
            status="collecting",
            pending=True,
            request_attempts=state.request_attempts + 1,
            last_response_hash=None,
            last_error=None,
            retryable=False,
        )
        _save(state_path, state)  # Charge an attempt before DNS/network dispatch.
        try:
            raw = await client.get("openalex", "/works", params=params, api_key=api_key)
            digest = write_raw(directory, raw)
            acquired_at = datetime.now(UTC)
            state = _changed(state, last_response_hash=digest)
            _save(state_path, state)
            try:
                payload = json.loads(
                    raw, object_pairs_hook=_json_object, parse_constant=_reject_constant
                )
                works = payload["results"]
                next_cursor = payload["meta"].get("next_cursor")
                if not isinstance(works, list) or len(works) > int(params["per_page"]):
                    raise ValueError("result bound")
                if next_cursor is not None and (
                    not isinstance(next_cursor, str)
                    or not next_cursor
                    or len(next_cursor) > 8192
                    or next_cursor == cursor
                ):
                    raise ValueError("cursor")
            except (ValueError, KeyError, TypeError, AttributeError, RecursionError):
                raise SourceError("invalid_source_response") from None
            records = list(state.records)
            issues = list(state.issues)
            seen = {item.paper.paper_id for item in records}
            for work in works:
                try:
                    if not isinstance(work, dict):
                        raise SourceError("invalid_metadata")
                    record = normalize_work(work, raw, acquired_at)
                    paper = record.paper
                    if paper.paper_id in seen:
                        raise SourceError("duplicate_provider_id")
                    if (
                        paper.publication_date is not None
                        and paper.publication_date > topic.cutoff_date
                    ):
                        raise SourceError("out_of_scope_date")
                    seen.add(paper.paper_id)
                    records.append(record)
                except SourceError as error:
                    issues.append(CollectionIssue(code=error.code))
            receipt = PageReceipt(
                raw_hash=digest,
                acquired_at=acquired_at,
                cursor=cursor,
                next_cursor=next_cursor,
                result_count=len(works),
            )
            state = _changed(
                state,
                records=tuple(records),
                issues=tuple(issues),
                pages=state.pages + (receipt,),
                raw_records_seen=state.raw_records_seen + len(works),
                next_cursor=next_cursor,
                pending=False,
            )
            if not works:
                break
            _save(state_path, state)
        except SourceError as error:
            state = _changed(
                state,
                pending=False,
                status="blocked",
                last_error=error.code,
                retryable=error.retryable,
                retry_not_before=(
                    datetime.now(UTC) + timedelta(seconds=error.retry_after or 1.0)
                    if error.retryable and error.code == "rate_limited"
                    else None
                ),
            )
            _save(state_path, state)
            return state
    if state.status != "blocked":
        state = _changed(state, status="complete" if len(state.records) == limit else "partial")
    _save(state_path, state)
    return state
