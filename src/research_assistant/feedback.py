"""Owned immutable feedback and explicit development reviews; never training or source evidence."""

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from research_assistant.config import Settings
from research_assistant.contracts import ResearchReport, TaskRecord, canonical_json, text_sha256
from research_assistant.coordinate_api import CoordinateService
from research_assistant.corpus import source_reader
from research_assistant.evaluation import MaterialClaim, material_claims
from research_assistant.execution import ResearchWorkflow
from research_assistant.personal_contracts import (
    FeedbackInput,
    FeedbackReview,
    FeedbackReviewInput,
    FeedbackSourceBinding,
    FeedbackSubmission,
    RegressionDraft,
    RegressionDraftInput,
    RegressionExport,
    RetentionPin,
)
from research_assistant.personal_storage import (
    PersonalDatabase,
    PersonalError,
    decode,
    encode,
    identity,
)
from research_assistant.retention import ReportRetentionService, artifact_snapshot
from research_assistant.storage import Store

SCHEMA = (
    "CREATE TABLE feedback (feedback_id TEXT PRIMARY KEY, owner_id TEXT NOT NULL, "
    "idempotency_key TEXT NOT NULL, payload TEXT NOT NULL, payload_hash TEXT NOT NULL, "
    "record TEXT NOT NULL, record_hash TEXT NOT NULL, UNIQUE(owner_id,idempotency_key))",
    "CREATE TABLE reviews (review_id TEXT PRIMARY KEY, owner_id TEXT NOT NULL, "
    "feedback_id TEXT NOT NULL REFERENCES feedback(feedback_id), version INTEGER NOT NULL, "
    "record TEXT NOT NULL, record_hash TEXT NOT NULL, UNIQUE(owner_id,feedback_id,version))",
    "CREATE TABLE drafts (draft_id TEXT NOT NULL, owner_id TEXT NOT NULL, "
    "feedback_id TEXT NOT NULL REFERENCES feedback(feedback_id), version INTEGER NOT NULL, "
    "record TEXT NOT NULL, record_hash TEXT NOT NULL, PRIMARY KEY(draft_id,version), "
    "UNIQUE(owner_id,feedback_id,version))",
    "CREATE TABLE exports (export_id TEXT PRIMARY KEY, owner_id TEXT NOT NULL, "
    "draft_id TEXT NOT NULL, "
    "version INTEGER NOT NULL, record TEXT NOT NULL, record_hash TEXT NOT NULL, "
    "FOREIGN KEY(draft_id,version) REFERENCES drafts(draft_id,version))",
)


class FeedbackStore(PersonalDatabase):
    def __init__(self, path: Path) -> None:
        super().__init__(path, 0x52444642, SCHEMA)

    @staticmethod
    def _feedback(row: sqlite3.Row) -> FeedbackSubmission:
        record = decode(FeedbackSubmission, row["record"], row["record_hash"])
        if (
            record.feedback_id,
            record.owner_id,
            record.request.idempotency_key,
            canonical_json(record.request),
            record.payload_hash,
        ) != (
            row["feedback_id"],
            row["owner_id"],
            row["idempotency_key"],
            row["payload"],
            row["payload_hash"],
        ):
            raise PersonalError("personal_integrity")
        return record

    def _get(
        self, db: sqlite3.Connection | None, feedback_id: str, owner_id: str
    ) -> FeedbackSubmission:
        identity(feedback_id)
        identity(owner_id)
        row = (
            None
            if db is None
            else db.execute(
                "SELECT * FROM feedback WHERE feedback_id=? AND owner_id=?", (feedback_id, owner_id)
            ).fetchone()
        )
        if row is None:
            raise PersonalError("personal_unavailable")
        return self._feedback(row)

    def _retry(
        self, db: sqlite3.Connection | None, request: FeedbackInput, owner_id: str
    ) -> FeedbackSubmission | None:
        row = (
            None
            if db is None
            else db.execute(
                "SELECT * FROM feedback WHERE owner_id=? AND idempotency_key=?",
                (identity(owner_id), request.idempotency_key),
            ).fetchone()
        )
        if row is None:
            return None
        record = self._feedback(row)
        if (
            row["payload"] != canonical_json(request)
            or record.payload_hash != request.identity_hash
        ):
            raise PersonalError("personal_idempotency_conflict")
        return record

    def retry(self, request: FeedbackInput, owner_id: str) -> FeedbackSubmission | None:
        identity(owner_id)
        with self.transaction() as db:
            return self._retry(db, request, owner_id)

    def get(self, feedback_id: str, owner_id: str) -> FeedbackSubmission:
        with self.transaction() as db:
            return self._get(db, feedback_id, owner_id)

    def list(self, owner_id: str) -> tuple[FeedbackSubmission, ...]:
        identity(owner_id)
        with self.transaction() as db:
            if db is None:
                return ()
            return tuple(
                self._feedback(row)
                for row in db.execute(
                    "SELECT * FROM feedback WHERE owner_id=? ORDER BY rowid", (owner_id,)
                )
            )

    def _reviews(
        self, db: sqlite3.Connection, feedback: FeedbackSubmission
    ) -> tuple[FeedbackReview, ...]:
        result: list[FeedbackReview] = []
        for row in db.execute(
            "SELECT * FROM reviews WHERE feedback_id=? AND owner_id=? ORDER BY version",
            (feedback.feedback_id, feedback.owner_id),
        ):
            value = decode(FeedbackReview, row["record"], row["record_hash"])
            if (
                value.review_id,
                value.owner_id,
                value.feedback_id,
                value.version,
                value.feedback_hash,
                value.previous_hash,
            ) != (
                row["review_id"],
                feedback.owner_id,
                feedback.feedback_id,
                len(result) + 1,
                feedback.identity_hash,
                result[-1].identity_hash if result else None,
            ):
                raise PersonalError("personal_integrity")
            if (
                row["owner_id"] != value.owner_id
                or row["version"] != value.version
                or not set(value.request.source_passage_ids).issubset(
                    feedback.request.source_passage_ids
                )
            ):
                raise PersonalError("personal_integrity")
            result.append(value)
        return tuple(result)

    def reviews(self, feedback_id: str, owner_id: str) -> tuple[FeedbackReview, ...]:
        with self.transaction() as db:
            feedback = self._get(db, feedback_id, owner_id)
            assert db is not None
            return self._reviews(db, feedback)

    def _drafts(
        self, db: sqlite3.Connection, feedback: FeedbackSubmission
    ) -> tuple[RegressionDraft, ...]:
        reviews = {r.identity_hash: r for r in self._reviews(db, feedback)}
        result: list[RegressionDraft] = []
        for row in db.execute(
            "SELECT * FROM drafts WHERE feedback_id=? AND owner_id=? ORDER BY version",
            (feedback.feedback_id, feedback.owner_id),
        ):
            value = decode(RegressionDraft, row["record"], row["record_hash"])
            review = reviews.get(value.review_hash)
            if (
                value.owner_id,
                value.feedback_id,
                value.feedback_hash,
                value.version,
                value.previous_hash,
            ) != (
                feedback.owner_id,
                feedback.feedback_id,
                feedback.identity_hash,
                len(result) + 1,
                result[-1].identity_hash if result else None,
            ) or (value.draft_id, value.owner_id, value.feedback_id, value.version) != (
                row["draft_id"],
                row["owner_id"],
                row["feedback_id"],
                row["version"],
            ):
                raise PersonalError("personal_integrity")
            if (
                review is None
                or review.request.outcome != "accepted_for_development"
                or (review.review_id, review.version) != (value.review_id, value.review_version)
                or (result and result[0].draft_id != value.draft_id)
            ):
                raise PersonalError("personal_integrity")
            result.append(value)
        return tuple(result)

    def drafts(self, feedback_id: str, owner_id: str) -> tuple[RegressionDraft, ...]:
        with self.transaction() as db:
            feedback = self._get(db, feedback_id, owner_id)
            assert db is not None
            return self._drafts(db, feedback)

    def _draft(
        self, db: sqlite3.Connection | None, draft_id: str, version: int, owner_id: str
    ) -> RegressionDraft:
        identity(draft_id)
        identity(owner_id)
        if type(version) is not int or version < 1:
            raise PersonalError("personal_unavailable")
        row = (
            None
            if db is None
            else db.execute(
                "SELECT * FROM drafts WHERE draft_id=? AND version=? AND owner_id=?",
                (draft_id, version, owner_id),
            ).fetchone()
        )
        if row is None:
            raise PersonalError("personal_unavailable")
        feedback = self._get(db, row["feedback_id"], owner_id)
        assert db is not None
        records = self._drafts(db, feedback)
        if version > len(records) or records[version - 1].draft_id != draft_id:
            raise PersonalError("personal_integrity")
        return records[version - 1]

    def get_draft(self, draft_id: str, version: int, owner_id: str) -> RegressionDraft:
        with self.transaction() as db:
            return self._draft(db, draft_id, version, owner_id)

    def get_export(self, export_id: str, owner_id: str) -> RegressionExport:
        identity(export_id)
        identity(owner_id)
        with self.transaction() as db:
            row = (
                None
                if db is None
                else db.execute(
                    "SELECT * FROM exports WHERE export_id=? AND owner_id=?", (export_id, owner_id)
                ).fetchone()
            )
            if row is None:
                raise PersonalError("personal_unavailable")
            value = decode(RegressionExport, row["record"], row["record_hash"])
            if (value.export_id, value.owner_id, value.draft.draft_id, value.draft.version) != (
                row["export_id"],
                row["owner_id"],
                row["draft_id"],
                row["version"],
            ) or value.draft != self._draft(db, row["draft_id"], row["version"], owner_id):
                raise PersonalError("personal_integrity")
            return value

    def _check(self, db: sqlite3.Connection) -> None:
        for row in db.execute("SELECT * FROM feedback"):
            record = self._feedback(row)
            self._drafts(db, record)  # Also validates every review and immutable predecessor.


class FeedbackService:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.journal = Store(settings.data_dir / "state.sqlite3")
        self.records = FeedbackStore(settings.data_dir / "personal/feedback.sqlite3")
        self.retention = ReportRetentionService(settings.data_dir, self.journal)
        self.workflow = ResearchWorkflow(settings)
        self.coordinate = CoordinateService(settings)

    def list(self, owner_id: str) -> tuple[FeedbackSubmission, ...]:
        return self.records.list(owner_id)

    def get(self, feedback_id: str, owner_id: str) -> FeedbackSubmission:
        return self.records.get(feedback_id, owner_id)

    def inspect(self, feedback_id: str, owner_id: str) -> dict[str, object]:
        with self.records.transaction() as db:
            feedback = self.records._get(db, feedback_id, owner_id)
            assert db is not None
            return {
                "feedback": feedback.model_dump(mode="json"),
                "reviews": [r.model_dump(mode="json") for r in self.records._reviews(db, feedback)],
                "drafts": [r.model_dump(mode="json") for r in self.records._drafts(db, feedback)],
            }

    def reviews(self, feedback_id: str, owner_id: str) -> tuple[FeedbackReview, ...]:
        return self.records.reviews(feedback_id, owner_id)

    def drafts(self, feedback_id: str, owner_id: str) -> tuple[RegressionDraft, ...]:
        return self.records.drafts(feedback_id, owner_id)

    def _report(self, task_id: str, owner_id: str) -> tuple[TaskRecord, ResearchReport]:
        task = self.journal.get_task(task_id, owner_id)
        report = (
            self.coordinate.read(task_id, owner_id).report
            if task.workflow_version == "coordinate-v1"
            else self.workflow.read_report(task_id, owner_id)
        )
        if (
            task.report_hash != text_sha256(canonical_json(report))
            or report.run_manifest_hash != task.manifest_hash
        ):
            raise PersonalError("personal_report_binding")
        return task, report

    def claims(self, task_id: str, owner_id: str) -> tuple[MaterialClaim, ...]:
        task = self.journal.get_task(task_id, owner_id)
        with artifact_snapshot(self.settings.data_dir, task):
            return material_claims(self._report(task_id, owner_id)[1])

    def _binding(
        self, request: FeedbackInput, owner_id: str
    ) -> tuple[TaskRecord, MaterialClaim, tuple[FeedbackSourceBinding, ...]]:
        task, report = self._report(request.task_id, owner_id)
        if task.report_hash != request.report_hash:
            raise PersonalError("personal_report_binding")
        claim = next((c for c in material_claims(report) if c.claim_id == request.claim_id), None)
        if claim is None:
            raise PersonalError("personal_claim_binding")
        if not set(request.source_passage_ids).issubset(claim.item.evidence_ids):
            raise PersonalError("personal_source_binding")
        manifest = self.journal.get_manifest(task.request.corpus_id)
        citations = {c.passage_id: c for c in report.citations}
        reader = source_reader(self.settings.data_dir, manifest)
        bindings = []
        for passage_id in request.source_passage_ids:
            passage = self.journal.get_passage(manifest.corpus_id, passage_id, reader)
            cited = citations.get(passage_id)
            if cited is None or (
                cited.source_id,
                cited.paper_id,
                cited.version_id,
                cited.text_hash,
                cited.excerpt,
                cited.locator,
            ) != (
                passage.source_id,
                passage.paper_id,
                passage.version_id,
                passage.text_hash,
                passage.text,
                passage.locator,
            ):
                raise PersonalError("personal_source_binding")
            bindings.append(
                FeedbackSourceBinding(
                    passage_id=passage_id,
                    corpus_id=passage.corpus_id,
                    paper_id=passage.paper_id,
                    version_id=passage.version_id,
                    source_id=passage.source_id,
                    source_type=passage.source_type,
                    text_hash=passage.text_hash,
                )
            )
        return task, claim, tuple(bindings)

    @contextmanager
    def _write(
        self, task_id: str, owner_id: str, *, provision: bool = False
    ) -> Iterator[tuple[TaskRecord, sqlite3.Connection]]:
        with self.retention.operation(task_id, owner_id, wait_seconds=10) as task:
            with self.journal.transaction(write=True) as root:
                task = self.journal._task(root, task_id, owner_id)
                with self.records.transaction(write=True, provision=provision) as db:
                    if db is None:
                        raise PersonalError("personal_unavailable")
                    self.records._check(db)
                    yield task, db

    def submit(self, request: FeedbackInput, owner_id: str) -> FeedbackSubmission:
        identity(owner_id)
        request = FeedbackInput.model_validate_json(canonical_json(request))
        previous = self.records.retry(request, owner_id)
        if previous is not None:
            return (
                previous  # Exact committed retries never revalidate original source availability.
            )
        with self._write(request.task_id, owner_id, provision=True) as (task, db):
            previous = self.records._retry(db, request, owner_id)
            if previous is not None:
                return previous
            task, claim, sources = self._binding(request, owner_id)
            assert task.manifest_hash is not None
            value = FeedbackSubmission(
                feedback_id="feedback:" + uuid4().hex,
                owner_id=owner_id,
                created_at=datetime.now(UTC),
                request=request,
                payload_hash=request.identity_hash,
                workflow_version=task.workflow_version,
                manifest_hash=task.manifest_hash,
                corpus_id=task.request.corpus_id,
                claim_location=claim.location,
                sources=sources,
            )
            body, digest = encode(value)
            self.retention._pin_under_journal(
                task,
                RetentionPin(
                    kind="feedback",
                    record_id=value.feedback_id,
                    record_hash=digest,
                    created_at=value.created_at,
                ),
            )
            db.execute(
                "INSERT INTO feedback VALUES(?,?,?,?,?,?,?)",
                (
                    value.feedback_id,
                    owner_id,
                    request.idempotency_key,
                    canonical_json(request),
                    request.identity_hash,
                    body,
                    digest,
                ),
            )
            return value

    def _revalidate(self, feedback: FeedbackSubmission, owner_id: str) -> None:
        task, claim, sources = self._binding(feedback.request, owner_id)
        if (
            feedback.workflow_version,
            feedback.manifest_hash,
            feedback.corpus_id,
            feedback.claim_location,
            feedback.sources,
        ) != (
            task.workflow_version,
            task.manifest_hash,
            task.request.corpus_id,
            claim.location,
            sources,
        ):
            raise PersonalError("personal_source_binding")

    def review(
        self, feedback_id: str, request: FeedbackReviewInput, owner_id: str
    ) -> FeedbackReview:
        request = FeedbackReviewInput.model_validate_json(canonical_json(request))
        original = self.get(feedback_id, owner_id)
        with self._write(original.request.task_id, owner_id) as (task, db):
            feedback = self.records._get(db, feedback_id, owner_id)
            reviews = self.records._reviews(db, feedback)
            if request.expected_version != len(reviews):
                raise PersonalError("personal_stale")
            if not set(request.source_passage_ids).issubset(feedback.request.source_passage_ids):
                raise PersonalError("personal_source_binding")
            self._revalidate(feedback, owner_id)
            value = FeedbackReview(
                review_id="review:" + uuid4().hex,
                feedback_id=feedback_id,
                feedback_hash=feedback.identity_hash,
                owner_id=owner_id,
                reviewer_id=owner_id,
                created_at=datetime.now(UTC),
                version=len(reviews) + 1,
                previous_hash=reviews[-1].identity_hash if reviews else None,
                request=request,
            )
            body, digest = encode(value)
            db.execute(
                "INSERT INTO reviews VALUES(?,?,?,?,?,?)",
                (value.review_id, owner_id, feedback_id, value.version, body, digest),
            )
            return value

    def draft(
        self, feedback_id: str, request: RegressionDraftInput, owner_id: str
    ) -> RegressionDraft:
        request = RegressionDraftInput.model_validate_json(canonical_json(request))
        original = self.get(feedback_id, owner_id)
        with self._write(original.request.task_id, owner_id) as (task, db):
            feedback = self.records._get(db, feedback_id, owner_id)
            reviews = self.records._reviews(db, feedback)
            if not reviews or reviews[-1].request.outcome != "accepted_for_development":
                raise PersonalError("personal_review_required")
            review = reviews[-1]
            drafts = self.records._drafts(db, feedback)
            if request.expected_review_version != review.version or request.expected_version != len(
                drafts
            ):
                raise PersonalError("personal_stale")
            self._revalidate(feedback, owner_id)
            value = RegressionDraft(
                draft_id=drafts[0].draft_id if drafts else "regression:" + uuid4().hex,
                owner_id=owner_id,
                feedback_id=feedback_id,
                feedback_hash=feedback.identity_hash,
                review_id=review.review_id,
                review_hash=review.identity_hash,
                review_version=review.version,
                created_at=datetime.now(UTC),
                version=len(drafts) + 1,
                previous_hash=drafts[-1].identity_hash if drafts else None,
                request=request,
            )
            body, digest = encode(value)
            self.retention._pin_under_journal(
                task,
                RetentionPin(
                    kind="development_regression",
                    record_id=value.draft_id + ":v" + str(value.version),
                    record_hash=digest,
                    created_at=value.created_at,
                ),
            )
            db.execute(
                "INSERT INTO drafts VALUES(?,?,?,?,?,?)",
                (value.draft_id, owner_id, feedback_id, value.version, body, digest),
            )
            return value

    def export(self, draft_id: str, version: int, owner_id: str) -> RegressionExport:
        original = self.records.get_draft(draft_id, version, owner_id)
        feedback = self.get(original.feedback_id, owner_id)
        with self._write(feedback.request.task_id, owner_id) as (task, db):
            draft = self.records._draft(db, draft_id, version, owner_id)
            feedback = self.records._get(db, draft.feedback_id, owner_id)
            reviews = self.records._reviews(db, feedback)
            if (
                not reviews
                or reviews[-1].identity_hash != draft.review_hash
                or reviews[-1].request.outcome != "accepted_for_development"
            ):
                raise PersonalError("personal_review_required")
            self._revalidate(feedback, owner_id)
            value = RegressionExport(
                export_id="export:" + uuid4().hex,
                owner_id=owner_id,
                created_at=datetime.now(UTC),
                draft=draft,
                feedback=feedback,
                review=reviews[-1],
                content_hash=draft.identity_hash,
            )
            body, digest = encode(value)
            db.execute(
                "INSERT INTO exports VALUES(?,?,?,?,?,?)",
                (value.export_id, owner_id, draft.draft_id, draft.version, body, digest),
            )
            return value
