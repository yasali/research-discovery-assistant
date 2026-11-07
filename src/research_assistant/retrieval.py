"""Separate bounded literal paper/passage ranking over a verified immutable SQLite index."""

import hashlib
import re
import sqlite3
import tempfile
import time
import unicodedata
from collections.abc import Callable
from pathlib import Path

from pydantic import Field

from research_assistant.acquisition import _write_atomic, read_regular
from research_assistant.adapters.sources import SourceError
from research_assistant.contracts import (
    CorpusManifest,
    Identifier,
    PaperRecord,
    Passage,
    Record,
    ResearchFilters,
    Sha256,
    canonical_json,
    text_sha256,
)
from research_assistant.corpus import corpus_path, source_reader
from research_assistant.storage import SourceReader, Store

PROFILE = "lexical-v1"


class IndexManifest(Record):
    corpus_id: Identifier
    corpus_hash: Sha256
    index_hash: Sha256
    profile: str = PROFILE
    sqlite_version: str
    paper_count: int = Field(ge=0)
    passage_count: int = Field(ge=0)


class PaperHit(Record):
    paper: PaperRecord
    score: float
    reason: str


def _matches_filters(paper: PaperRecord, filters: ResearchFilters) -> bool:
    year = paper.publication_date.year if paper.publication_date else None
    return (
        (filters.year_from is None or year is not None and year >= filters.year_from)
        and (filters.year_to is None or year is not None and year <= filters.year_to)
        and (not filters.article_types or paper.article_type in filters.article_types)
        and (not filters.full_text_only or paper.full_text_status == "stored")
    )


def literal_query(question: str) -> str:
    if not isinstance(question, str) or len(question) > 2000:
        raise SourceError("invalid_query")
    terms = tuple(dict.fromkeys(re.findall(r"[^\W_]+", unicodedata.normalize("NFKC", question))))[
        :32
    ]
    return " OR ".join('"' + term.replace('"', '""') + '"' for term in terms)


def build_index(data_dir: Path, corpus_id: str) -> IndexManifest:
    store = Store(data_dir / "state.sqlite3")
    manifest = store.get_manifest(corpus_id)
    passages = store.list_passages(corpus_id, source_reader(data_dir, manifest))
    destination = corpus_path(data_dir, corpus_id)
    existing = destination / "index.json"
    if existing.exists():
        return _checked_index(data_dir, corpus_id)
    destination.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination, prefix=".index-") as temporary:
        path = Path(temporary) / "index.sqlite3"
        with sqlite3.connect(path) as connection:
            connection.execute(
                "CREATE VIRTUAL TABLE papers_fts USING "
                "fts5(paper_id UNINDEXED,title,abstract,full_text)"
            )
            connection.execute(
                "CREATE VIRTUAL TABLE passages_fts USING fts5("
                "passage_id UNINDEXED,paper_id UNINDEXED,source_type UNINDEXED,section,body)"
            )
            for paper in sorted(manifest.papers, key=lambda item: item.paper_id):
                selected = tuple(item for item in passages if item.paper_id == paper.paper_id)
                abstract = "\n".join(
                    item.text for item in selected if item.source_type == "abstract"
                )
                full_text = "\n".join(
                    item.text for item in selected if item.source_type == "full_text"
                )
                connection.execute(
                    "INSERT INTO papers_fts VALUES(?,?,?,?)",
                    (paper.paper_id, paper.title, abstract, full_text),
                )
            for item in passages:
                section = getattr(item.locator, "section", "metadata")
                connection.execute(
                    "INSERT INTO passages_fts VALUES(?,?,?,?,?)",
                    (item.passage_id, item.paper_id, item.source_type, section, item.text),
                )
        raw = read_regular(path, 64 * 1024 * 1024)
    receipt = IndexManifest(
        corpus_id=corpus_id,
        corpus_hash=text_sha256(canonical_json(manifest)),
        index_hash=hashlib.sha256(raw).hexdigest(),
        sqlite_version=sqlite3.sqlite_version,
        paper_count=len(manifest.papers),
        passage_count=len(passages),
    )
    _write_atomic(destination / "index.sqlite3", raw, immutable=True)
    _write_atomic(existing, canonical_json(receipt).encode(), immutable=True)
    return receipt


def _checked_index(data_dir: Path, corpus_id: str) -> IndexManifest:
    directory = corpus_path(data_dir, corpus_id)
    try:
        index = IndexManifest.model_validate_json(read_regular(directory / "index.json", 65_536))
    except ValueError:
        raise SourceError("index_integrity") from None
    manifest = Store(data_dir / "state.sqlite3").get_manifest(corpus_id)
    if (
        index.corpus_id != corpus_id
        or index.profile != PROFILE
        or index.corpus_hash != text_sha256(canonical_json(manifest))
        or hashlib.sha256(read_regular(directory / "index.sqlite3", 64 * 1024 * 1024)).hexdigest()
        != index.index_hash
    ):
        raise SourceError("index_integrity")
    return index


class Retriever:
    def __init__(
        self,
        data_dir: Path,
        *,
        reader_factory: Callable[[CorpusManifest], SourceReader] | None = None,
    ) -> None:
        self.data_dir = data_dir
        self.store = Store(data_dir / "state.sqlite3")
        self.reader_factory = reader_factory

    def _reader(self, manifest: CorpusManifest) -> SourceReader:
        return (
            self.reader_factory(manifest)
            if self.reader_factory
            else source_reader(self.data_dir, manifest)
        )

    def _query(
        self, corpus_id: str, sql: str, params: tuple[object, ...]
    ) -> list[tuple[object, ...]]:
        _checked_index(self.data_dir, corpus_id)
        path = (corpus_path(self.data_dir, corpus_id) / "index.sqlite3").resolve()
        deadline = time.monotonic() + 2.0
        try:
            connection = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True, timeout=1.0)
            try:
                connection.set_progress_handler(lambda: int(time.monotonic() >= deadline), 1000)
                return connection.execute(sql, params).fetchall()
            finally:
                connection.close()
        except sqlite3.Error:
            raise SourceError("retrieval_failed") from None

    def search_papers(
        self,
        corpus_id: str,
        question: str,
        *,
        filters: ResearchFilters | None = None,
        limit: int = 10,
    ) -> tuple[PaperHit, ...]:
        if type(limit) is not int or not 1 <= limit <= 10:
            raise SourceError("invalid_result_limit")
        manifest = self.store.get_manifest(corpus_id)
        query = literal_query(question)
        if not query:
            return ()
        papers = {item.paper_id: item for item in manifest.papers}
        sources = {item.source_id: item for item in manifest.sources}
        reader = self._reader(manifest)
        filters = filters or ResearchFilters()
        rows = self._query(
            corpus_id,
            "SELECT paper_id,bm25(papers_fts,0.0,10.0,5.0,1.0) AS score FROM papers_fts "
            "WHERE papers_fts MATCH ? ORDER BY score,paper_id LIMIT 1000",
            (query,),
        )
        hits = []
        for identifier, score in rows:
            paper = papers.get(str(identifier))
            if paper is None:
                raise SourceError("index_integrity")
            if not _matches_filters(paper, filters):
                continue
            if isinstance(score, bool) or not isinstance(score, (int, float)):
                raise SourceError("index_integrity")
            for source_id in paper.source_ids:
                source = sources[source_id]
                if source.status == "stored":
                    reader(source)
            hits.append(
                PaperHit(
                    paper=paper,
                    score=float(score),
                    reason="Keyword match in title or stored source passages",
                )
            )
            if len(hits) == limit:
                break
        return tuple(hits)

    def select_papers(
        self,
        corpus_id: str,
        paper_ids: tuple[str, ...],
        *,
        filters: ResearchFilters | None = None,
    ) -> tuple[PaperHit, ...]:
        """Resolve explicit registered IDs; never replace missing or excluded papers."""
        if not 1 <= len(paper_ids) <= 5 or len(set(paper_ids)) != len(paper_ids):
            raise SourceError("invalid_paper_selection")
        manifest = self.store.get_manifest(corpus_id)
        papers = {paper.paper_id: paper for paper in manifest.papers}
        if not set(paper_ids) <= papers.keys():
            raise SourceError("unregistered_paper")
        selected = tuple(papers[key] for key in paper_ids)
        if any(not _matches_filters(paper, filters or ResearchFilters()) for paper in selected):
            raise SourceError("selection_filter_conflict")
        sources = {source.source_id: source for source in manifest.sources}
        reader = self._reader(manifest)
        for paper in selected:
            for key in paper.source_ids:
                if sources[key].status == "stored":
                    reader(sources[key])
        return tuple(
            PaperHit(paper=paper, score=0.0, reason="Explicitly selected registered paper")
            for paper in selected
        )

    def search_passages(
        self, corpus_id: str, paper_ids: tuple[str, ...], question: str, *, limit: int = 10
    ) -> tuple[Passage, ...]:
        if not 1 <= len(paper_ids) <= 5 or len(set(paper_ids)) != len(paper_ids):
            raise SourceError("invalid_paper_selection")
        if type(limit) is not int or not 1 <= limit <= 20:
            raise SourceError("invalid_result_limit")
        manifest = self.store.get_manifest(corpus_id)
        known = {paper.paper_id for paper in manifest.papers}
        if not set(paper_ids) <= known:
            raise SourceError("unregistered_paper")
        query = literal_query(question)
        if not query:
            return ()
        slots = ",".join("?" for _ in paper_ids)
        rows = self._query(
            corpus_id,
            "SELECT passage_id FROM passages_fts WHERE passages_fts MATCH ? "
            f"AND paper_id IN ({slots}) ORDER BY bm25(passages_fts),passage_id LIMIT ?",
            (query, *paper_ids, limit),
        )
        reader = self._reader(manifest)
        return tuple(self.store.get_passage(corpus_id, str(row[0]), reader) for row in rows)

    def paper_passages(self, corpus_id: str, paper_id: str) -> tuple[Passage, ...]:
        manifest = self.store.get_manifest(corpus_id)
        if paper_id not in {paper.paper_id for paper in manifest.papers}:
            raise SourceError("unregistered_paper")
        reader = self._reader(manifest)
        return self.store.list_passages(corpus_id, reader, paper_id=paper_id)
