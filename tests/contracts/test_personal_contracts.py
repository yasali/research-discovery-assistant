"""Personal records never extend native schemas or turn notes into source evidence."""

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

import pytest
from pydantic import TypeAdapter, ValidationError

from research_assistant.contracts import canonical_json


def personal():
    from research_assistant import personal_contracts

    return personal_contracts


def test_existing_native_and_coordinate_schemas_remain_unchanged():
    from research_assistant.agent_evidence import InvestigationResult
    from research_assistant.agent_state import InvestigationCheckpoint
    from research_assistant.contracts import (
        ResearchInput,
        ResearchReport,
        ResearchRequest,
        TaskRecord,
    )
    from research_assistant.coordinate_contracts import (
        CoordinateBundle,
        CoordinatePlan,
        CoordinateProvenance,
        CoordinateSubmission,
        WorkerEvidence,
    )
    from research_assistant.tracing import PortableRunBundle, RunProvenance

    m = personal()
    assert m.PreferenceReference
    models = [
        ResearchRequest,
        ResearchReport,
        TaskRecord,
        InvestigationResult,
        InvestigationCheckpoint,
        RunProvenance,
        PortableRunBundle,
        CoordinateSubmission,
        CoordinatePlan,
        WorkerEvidence,
        CoordinateProvenance,
        CoordinateBundle,
    ]
    schemas = {c.__name__: c.model_json_schema() for c in models}
    schemas["ResearchInput"] = TypeAdapter(ResearchInput).json_schema()
    observed = {
        n: hashlib.sha256(json.dumps(s, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        for n, s in schemas.items()
    }
    assert observed == json.loads(
        (Path(__file__).parents[1] / "fixtures/personal_legacy_schemas.json").read_text()
    )


@pytest.mark.parametrize("value", [True, False])
def test_strict_false_and_sparse_null_survive_roundtrip(value):
    m = personal()
    draft = m.PersonalDraft.model_validate_json(
        json.dumps(
            {
                "corpus_id": "corpus:1",
                "explicit": {"filters": {"year_from": None, "full_text_only": value}},
            }
        )
    )
    body = json.loads(draft.model_dump_json())
    assert body["explicit"] == {"filters": {"year_from": None, "full_text_only": value}}
    restored = m.PersonalDraft.model_validate_json(draft.model_dump_json())
    assert restored.explicit.filters.model_fields_set == {"year_from", "full_text_only"}
    assert restored.explicit.model_fields_set == {"filters"}


@pytest.mark.parametrize("value", [0, 1, "false", None])
def test_full_text_boolean_is_not_coerced(value):
    m = personal()
    with pytest.raises(ValidationError):
        m.ExplicitFilters.model_validate_json(json.dumps({"full_text_only": value}))


@pytest.mark.parametrize("value", ["", " ", " q", "q ", "q" * 1601])
def test_topic_requires_exact_bounded_nonblank_text(value):
    m = personal()
    with pytest.raises(ValidationError):
        TypeAdapter(m.PreferenceValue).validate_json(json.dumps({"kind": "topic", "value": value}))


@pytest.mark.parametrize(
    "data",
    [
        {"year_from": 999},
        {"year_to": 10000},
        {"year_from": True},
        {"year_from": 2025, "year_to": 2020},
    ],
)
def test_saved_date_bounds_are_validated(data):
    m = personal()
    with pytest.raises(ValidationError):
        TypeAdapter(m.PreferenceValue).validate_json(
            json.dumps({"kind": "publication_dates", **data})
        )


@pytest.mark.parametrize("field", ["owner_id", "model", "provider", "limits", "permission", "mode"])
def test_save_payload_cannot_supply_authority(field):
    m = personal()
    with pytest.raises(ValidationError):
        m.PreferenceSave.model_validate_json(
            json.dumps(
                {
                    "preference": {"kind": "full_text_only", "value": False},
                    field: "forged",
                }
            )
        )


@pytest.mark.parametrize("question", ["", " ", None])
def test_explicit_empty_question_cannot_resurrect_saved_topic(question):
    m = personal()
    with pytest.raises(ValidationError):
        m.PersonalDraft.model_validate_json(
            json.dumps({"corpus_id": "corpus:1", "explicit": {"question": question}})
        )


def test_selected_references_are_distinct_bounded_and_strict():
    m = personal()
    ref = {"preference_id": "pref:1", "version": 1}
    for selected in ([ref, ref], [ref | {"preference_id": f"pref:{i}"} for i in range(5)]):
        with pytest.raises(ValidationError):
            m.PersonalDraft.model_validate_json(
                json.dumps({"corpus_id": "corpus:1", "selected": selected})
            )
    with pytest.raises(ValidationError):
        m.PreferenceReference(preference_id="pref:1", version=True)


def test_native_mode_paper_and_worker_constraints_remain_explicit():
    m = personal()
    for body in (
        {"mode": "single", "paper_ids": ["paper:1"]},
        {"mode": "fixed", "worker_count": 2},
        {"mode": "coordinate", "worker_count": 0},
        {"mode": "coordinate", "worker_count": True},
    ):
        with pytest.raises(ValidationError):
            m.PersonalDraft.model_validate_json(json.dumps({"corpus_id": "corpus:1", **body}))


def test_preferences_have_versioned_identity_without_duplicate_payload_hash_fields():
    m = personal()
    now = datetime.now(UTC)
    value = m.PreferenceRecord(
        preference_id="pref:1",
        owner_id="owner:1",
        version=1,
        created_at=now,
        updated_at=now,
        preference=m.FullTextPreference(value=False),
    )
    assert value.identity_hash == hashlib.sha256(canonical_json(value).encode()).hexdigest()
    changed = value.model_copy(update={"version": 2})
    assert value.identity_hash != changed.identity_hash


def test_feedback_input_is_bounded_and_cannot_assert_review_or_identity():
    m = personal()
    body = {
        "task_id": "task:1",
        "report_hash": "a" * 64,
        "claim_id": "claim:1",
        "source_passage_ids": ["passage:1"],
        "note": "Unsupported within supplied context",
        "idempotency_key": "key:1",
    }
    value = m.FeedbackInput.model_validate_json(json.dumps(body))
    assert value.note == body["note"]
    for extra in (
        {"owner_id": "other"},
        {"verification_status": "verified"},
        {"reviewer_id": "human"},
        {"training_approved": True},
    ):
        with pytest.raises(ValidationError):
            m.FeedbackInput.model_validate_json(json.dumps(body | extra))
    for change in (
        {"note": "x" * 4001},
        {"source_passage_ids": []},
        {"source_passage_ids": ["passage:1", "passage:1"]},
    ):
        with pytest.raises(ValidationError):
            m.FeedbackInput.model_validate_json(json.dumps(body | change))


def test_review_and_draft_cannot_claim_scientific_or_benchmark_acceptance():
    m = personal()
    body = {
        "expected_version": 0,
        "outcome": "accepted_for_development",
        "source_passage_ids": ["passage:1"],
        "note": "Review for a development draft only",
    }
    assert (
        m.FeedbackReviewInput.model_validate_json(json.dumps(body)).outcome
        == "accepted_for_development"
    )
    with pytest.raises(ValidationError):
        m.FeedbackReviewInput.model_validate_json(
            json.dumps(body | {"outcome": "scientifically_verified"})
        )
    with pytest.raises(ValidationError):
        m.RegressionDraftInput.model_validate_json(
            json.dumps(
                {
                    "expected_review_version": 1,
                    "expected_version": 0,
                    "expected_behavior": "Retain missing-context gap",
                    "write_to_benchmark": True,
                }
            )
        )


def test_retention_tombstone_has_consistent_durable_phase_and_fixed_retained_data_notice():
    m = personal()
    now = datetime.now(UTC)
    body = {
        "task_id": "task:1",
        "owner_id": "owner:1",
        "root_hash": "a" * 64,
        "created_at": now.isoformat(),
        "status": "retained",
    }
    policy = m.ReportRetention.model_validate_json(json.dumps(body))
    assert "historical request" in policy.retained_data and "reservations" in policy.retained_data
    for extra in (
        {"status": "deleted"},
        {"status": "deletion_pending"},
        {"purpose": "qualification"},
    ):
        with pytest.raises(ValidationError):
            m.ReportRetention.model_validate_json(json.dumps(body | extra))
    with pytest.raises(ValidationError):
        m.ReportDeletionInput.model_validate_json(
            json.dumps({"expected_root_hash": "a" * 64, "owner_id": "other"})
        )


def test_personal_imports_cannot_provision_or_dispatch(tmp_path):
    import os
    import subprocess
    import sys

    script = """
import sys
attempts = []
def deny(event, args):
    if event in {"os.mkdir", "sqlite3.connect", "socket.connect", "subprocess.Popen"}:
        attempts.append(event)
        raise RuntimeError(event)
sys.addaudithook(deny)
from research_assistant import personal_contracts
assert personal_contracts.PersonalDraft
assert attempts == []
"""
    result = subprocess.run(
        [sys.executable, "-B", "-c", script],
        cwd=tmp_path,
        env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize(
    "path",
    [
        "../state.sqlite3",
        "objects/../source.json",
        "source.xml",
        "coordinate/execution.lock",
        "objects/" + "a" * 63 + ".json",
    ],
)
def test_retention_rejects_payloads_outside_exact_allowlist(path):
    m = personal()
    now = datetime.now(UTC)
    with pytest.raises(ValidationError):
        m.ReportRetention(
            task_id="task:1",
            owner_id="owner:1",
            root_hash="a" * 64,
            created_at=now,
            status="deletion_pending",
            pending_at=now,
            payloads=(path,),
        )
