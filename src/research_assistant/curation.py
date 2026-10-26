"""Explicit pilot selection across cached collections, with immutable lineage and exclusions."""

import hashlib
from pathlib import Path
from typing import Literal

from pydantic import Field

from research_assistant.acquisition import (
    MAX_STATE_BYTES,
    CollectionCheckpoint,
    _write_atomic,
    read_raw,
    read_regular,
    write_raw,
)
from research_assistant.adapters.records import NormalizedPaper
from research_assistant.adapters.sources import SourceError
from research_assistant.contracts import (
    Identifier,
    NonBlank,
    Record,
    Sha256,
    canonical_json,
    text_sha256,
)
from research_assistant.corpus import collection_path


class CurationChoice(Record):
    collection_id: str = Field(pattern=r"^collection-[0-9a-f]{24}$")
    paper_ids: tuple[Identifier, ...] = Field(min_length=1, max_length=50)
    reason: NonBlank


class CurationRequest(Record):
    choices: tuple[CurationChoice, ...] = Field(min_length=1, max_length=5)
    max_records: int = Field(default=50, ge=1, le=50)


class ExcludedPaper(Record):
    collection_id: str
    paper_id: Identifier
    reason: NonBlank


class CurationReceipt(Record):
    collection_id: str
    request: CurationRequest
    parent_hashes: tuple[Sha256, ...]
    selected_count: int = Field(ge=1, le=50)
    excluded: tuple[ExcludedPaper, ...] = Field(max_length=5000)
    review_status: Literal["agent_selection_pending_human_review"] = (
        "agent_selection_pending_human_review"
    )


def load_curation(path: Path) -> CurationRequest:
    try:
        return CurationRequest.model_validate_json(read_regular(path, 65_536))
    except ValueError:
        raise SourceError("invalid_curation_manifest") from None


def curate_collections(data_dir: Path, request: CurationRequest) -> CurationReceipt:
    request = CurationRequest.model_validate(request)
    parents: list[CollectionCheckpoint] = []
    parent_hashes = []
    selected: list[NormalizedPaper] = []
    origins: dict[str, Path] = {}
    excluded: list[ExcludedPaper] = []
    seen = set()
    for choice in request.choices:
        directory = collection_path(data_dir, choice.collection_id)
        raw = read_regular(directory / "collection.json", MAX_STATE_BYTES)
        try:
            state = CollectionCheckpoint.model_validate_json(raw)
        except ValueError:
            raise SourceError("cache_integrity") from None
        if state.collection_id != choice.collection_id or state.status not in {
            "complete",
            "partial",
        }:
            raise SourceError("collection_not_ready")
        if parents and (state.topic.topic, state.topic.cutoff_date) != (
            parents[0].topic.topic,
            parents[0].topic.cutoff_date,
        ):
            raise SourceError("curation_scope_conflict")
        known = {item.paper.paper_id: item for item in state.records}
        if not set(choice.paper_ids) <= known.keys():
            raise SourceError("unregistered_curation_paper")
        for identifier in choice.paper_ids:
            if identifier in seen:
                raise SourceError("duplicate_curation_paper")
            seen.add(identifier)
            selected.append(known[identifier])
            for source in known[identifier].sources:
                if source.content_hash is not None:
                    origins.setdefault(source.content_hash, directory)
        excluded.extend(
            ExcludedPaper(
                collection_id=choice.collection_id,
                paper_id=item.paper.paper_id,
                reason=f"Not selected by explicit pilot curation: {choice.reason}",
            )
            for item in state.records
            if item.paper.paper_id not in choice.paper_ids
        )
        parents.append(state)
        parent_hashes.append(hashlib.sha256(raw).hexdigest())
    if len(selected) > request.max_records or len(selected) > parents[0].topic.metadata_target:
        raise SourceError("curation_record_limit")
    identity = text_sha256(canonical_json(request) + "".join(parent_hashes))
    collection_id = f"collection-{identity[:24]}"
    receipt = CurationReceipt(
        collection_id=collection_id,
        request=request,
        parent_hashes=tuple(parent_hashes),
        selected_count=len(selected),
        excluded=tuple(excluded),
    )
    checkpoint = CollectionCheckpoint(
        collection_id=collection_id,
        topic=parents[0].topic,
        requested_limit=len(selected),
        status="complete",
        records=tuple(sorted(selected, key=lambda item: item.paper.paper_id)),
        pages=tuple(page for item in parents for page in item.pages),
        raw_records_seen=sum(item.raw_records_seen for item in parents),
        request_attempts=sum(item.request_attempts for item in parents),
        next_cursor=None,
    )
    destination = collection_path(data_dir, collection_id)
    # Copy only verified original objects; no network, inference, or DB provisioning.
    for digest, origin in origins.items():
        write_raw(destination, read_raw(origin, digest))
    _write_atomic(destination / "curation.json", canonical_json(receipt).encode(), immutable=True)
    _write_atomic(
        destination / "collection.json", canonical_json(checkpoint).encode(), immutable=True
    )
    return receipt
