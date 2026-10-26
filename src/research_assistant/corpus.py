"""Freeze collected source records into immutable, explicitly unreviewed development snapshots."""

import re
from pathlib import Path

from research_assistant.acquisition import (
    MAX_STATE_BYTES,
    CollectionCheckpoint,
    _write_atomic,
    read_raw,
    read_regular,
)
from research_assistant.adapters.records import NormalizedPaper
from research_assistant.adapters.sources import SourceError
from research_assistant.contracts import (
    CorpusManifest,
    Identifier,
    Record,
    Sha256,
    SourceSnapshot,
    canonical_json,
    text_sha256,
)
from research_assistant.storage import SourceReader, Store, migrate


class CorpusOrigin(Record):
    corpus_id: Identifier
    collection_id: str
    manifest_hash: Sha256


def group_versions(records: tuple[NormalizedPaper, ...]) -> tuple[NormalizedPaper, ...]:
    """Retain provider versions; group shared DOI identities without merging similar titles."""
    counts: dict[str, int] = {}
    for item in records:
        if item.paper.doi:
            counts[item.paper.doi] = counts.get(item.paper.doi, 0) + 1
    result = []
    for item in records:
        doi = item.paper.doi
        if doi and counts[doi] > 1:
            paper = item.paper.model_copy(
                update={
                    "version_group_id": f"doi:{doi}",
                    "version_relation_evidence": (
                        f"Shared normalized DOI: {doi}; distinct provider snapshots retained"
                    ),
                }
            )
            item = item.model_copy(update={"paper": paper})
        result.append(item)
    return tuple(result)


def collection_path(data_dir: Path, collection_id: str) -> Path:
    if not re.fullmatch(r"collection-[0-9a-f]{24}", collection_id):
        raise SourceError("invalid_collection_id")
    return data_dir / "raw" / collection_id


def corpus_path(data_dir: Path, corpus_id: str) -> Path:
    return data_dir / "corpora" / text_sha256(corpus_id)


def freeze_collection(data_dir: Path, collection_id: str) -> CorpusManifest:
    directory = collection_path(data_dir, collection_id)
    try:
        state = CollectionCheckpoint.model_validate_json(
            read_regular(directory / "collection.json", MAX_STATE_BYTES)
        )
    except ValueError:
        raise SourceError("cache_integrity") from None
    if state.collection_id != collection_id or state.status not in {"complete", "partial"}:
        raise SourceError("collection_not_ready")
    if not state.records or not state.pages:
        raise SourceError("empty_collection")
    records = group_versions(state.records)
    identity = text_sha256(
        canonical_json(state.topic) + "".join(canonical_json(item) for item in records)
    )
    corpus_id = f"corpus:{identity}"
    manifest = CorpusManifest(
        corpus_id=corpus_id,
        created_at=max(source.acquired_at for item in records for source in item.sources),
        topic=state.topic.topic,
        cutoff_date=state.topic.cutoff_date,
        papers=tuple(item.paper for item in records),
        sources=tuple(source for item in records for source in item.sources),
        parser_versions=tuple(
            sorted(
                {
                    source.parser_version
                    for item in state.records
                    for source in item.sources
                    if source.parser_version is not None
                }
            )
        ),
        configuration_hash=text_sha256(canonical_json(state.topic)),
    )
    passages = tuple(
        section.passage(corpus_id, item.paper.paper_id, item.paper.version_id)
        for item in state.records
        for section in item.sections
    )

    def reader(source: SourceSnapshot) -> bytes:
        if source.content_hash is None:
            raise SourceError("source_unavailable")
        return read_raw(directory, source.content_hash)

    destination = corpus_path(data_dir, corpus_id)
    body = canonical_json(manifest).encode()
    origin = CorpusOrigin(
        corpus_id=corpus_id, collection_id=collection_id, manifest_hash=text_sha256(body.decode())
    )
    _write_atomic(destination / "manifest.json", body, immutable=True)
    _write_atomic(destination / "origin.json", canonical_json(origin).encode(), immutable=True)
    path = data_dir / "state.sqlite3"
    migrate(path)
    Store(path).publish_corpus(manifest, passages, reader)
    return manifest


def source_reader(data_dir: Path, manifest: CorpusManifest) -> SourceReader:
    try:
        origin = CorpusOrigin.model_validate_json(
            read_regular(corpus_path(data_dir, manifest.corpus_id) / "origin.json", 65_536)
        )
    except ValueError:
        raise SourceError("corpus_origin_invalid") from None
    if origin.corpus_id != manifest.corpus_id or origin.manifest_hash != text_sha256(
        canonical_json(manifest)
    ):
        raise SourceError("corpus_origin_invalid")
    directory = collection_path(data_dir, origin.collection_id)

    def read(source: SourceSnapshot) -> bytes:
        if source.content_hash is None:
            raise SourceError("source_unavailable")
        return read_raw(directory, source.content_hash)

    return read
