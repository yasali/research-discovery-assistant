"""Prospective qualification contracts: controlled software checks, never actual acceptance."""

import json
from datetime import UTC, datetime, timedelta

import pytest
from pydantic import ValidationError

from research_assistant.config import Settings
from research_assistant.contracts import canonical_json, text_sha256
from research_assistant.coordinate_contracts import CoordinateSubmission
from research_assistant.storage import StorageError


def declaration():
    from research_assistant.coordinate_readiness import CoordinateDeclaration

    return CoordinateDeclaration(
        schema_version="coordinate-qualification-declaration-v1",
        attempt_id="a" * 32,
        code_hash="1" * 64,
        lock_hash="2" * 64,
        settings_hash="3" * 64,
        single_proof_hash="4" * 64,
        operator_hash="5" * 64,
        submissions=tuple(
            CoordinateSubmission(
                question="Inspect supplied methods and results",
                corpus_id="corpus:pilot",
                worker_count=n,
            )
            for n in (1, 2)
        ),
    )


def test_declaration_exact_cases_and_revalidation():
    from research_assistant.coordinate_readiness import CoordinateDeclaration

    d = declaration()
    assert d.identity_hash == text_sha256(canonical_json(d))
    for submissions in (
        d.submissions[::-1],
        d.submissions[:1],
        (*d.submissions, d.submissions[1]),
        (d.submissions[0], d.submissions[1].model_copy(update={"question": "New"})),
    ):
        with pytest.raises(ValidationError):
            CoordinateDeclaration.model_validate_json(
                canonical_json(d.model_copy(update={"submissions": submissions}))
            )
    for extra in ({"passed": True}, {"owner_id": "local-user"}, {"allow_retry": True}):
        with pytest.raises(ValidationError):
            CoordinateDeclaration.model_validate_json(
                json.dumps({**d.model_dump(mode="json"), **extra})
            )


@pytest.mark.parametrize(
    "update",
    [
        {"method": "DELETE"},
        {"route": "/api/pull"},
        {"status": 500},
        {"finished_at": datetime(2000, 1, 1, tzinfo=UTC)},
    ],
)
def test_http_observation_refuses_unsupported_or_unsuccessful_calls(update):
    from research_assistant.coordinate_readiness import CoordinateHttp

    now = datetime.now(UTC)
    raw = dict(
        method="POST",
        route="/api/chat",
        status=200,
        started_at=now,
        finished_at=now + timedelta(seconds=1),
        request_hash=text_sha256("{}"),
        request_json="{}",
        operation_id="operation:1",
        public_completion_json="{}",
        response_hash="2" * 64,
    )
    CoordinateHttp.model_validate_json(json.dumps(raw, default=str))
    with pytest.raises(ValidationError):
        CoordinateHttp.model_validate_json(json.dumps({**raw, **update}, default=str))


def test_missing_or_forged_proof_never_provisions_or_enables(tmp_path):
    from research_assistant.coordinate_api import CoordinateService
    from research_assistant.coordinate_readiness import load_coordinate_activation

    settings = Settings(data_dir=tmp_path / "missing")
    with pytest.raises(StorageError, match="coordinate_mode_not_ready"):
        load_coordinate_activation(settings)
    assert not settings.data_dir.exists()
    root = settings.data_dir / "qualifications"
    root.mkdir(parents=True)
    path = root / "public-coordinate-active.json"
    path.write_text('{"passed":true,"enabled":true,"evidence_kind":"actual_local_model"}')
    before = {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}
    assert CoordinateService(settings).availability()["enabled"] is False
    assert {p: p.read_bytes() for p in root.rglob("*") if p.is_file()} == before
    assert not (settings.data_dir / "state.sqlite3").exists()


def test_publication_rejects_stale_declaration_before_writes_or_inference(tmp_path):
    from research_assistant.coordinate_readiness import publish_coordinate_activation

    settings = Settings(data_dir=tmp_path / "missing")
    with pytest.raises(StorageError, match="coordinate_mode_not_ready"):
        publish_coordinate_activation(settings, declaration(), b"operator", ())
    assert not settings.data_dir.exists()


def test_current_scope_rejects_stale_before_reading_single_or_storage(tmp_path, monkeypatch):
    import research_assistant.coordinate_readiness as module

    def forbidden(*args, **kwargs):
        pytest.fail("stale declaration reached native activation or storage")

    monkeypatch.setattr(module, "load_single_activation", forbidden)
    with pytest.raises(ValueError, match="coordinate_scope_changed"):
        module._current(Settings(data_dir=tmp_path / "absent"), declaration())
    assert not (tmp_path / "absent").exists()


@pytest.mark.parametrize("variant", ["missing", "different", "symlink"])
def test_dispatch_fence_refuses_missing_changed_or_symlinked_pointer(
    tmp_path, monkeypatch, variant
):
    import research_assistant.coordinate_readiness as module

    proof = module.CoordinateActivation(
        schema_version="public-coordinate-activation-v1",
        declaration=declaration(),
        case_hashes=("a" * 64, "b" * 64),
    )
    settings = Settings(data_dir=tmp_path)
    pointer = module.activation_path(settings)
    pointer.parent.mkdir()
    immutable = pointer.parent / "public-coordinate" / (proof.identity_hash + ".json")
    immutable.parent.mkdir()
    immutable.write_text(canonical_json(proof))
    monkeypatch.setattr(module, "_current", lambda *args: None)
    if variant == "different":
        pointer.write_text("{}")
    elif variant == "symlink":
        pointer.symlink_to(immutable)
    with pytest.raises(StorageError, match="coordinate_mode_not_ready"):
        module.require_same_coordinate_activation(settings, proof)
    # A dispatch-fence fixture alone cannot satisfy the full runtime activation reader.
    with pytest.raises(StorageError):
        module.load_coordinate_activation(settings)


def test_native_public_policy_rejects_foreign_owner_and_unqualified_count_without_storage(tmp_path):
    from research_assistant.coordinate_api import CoordinateService

    service = CoordinateService(Settings(data_dir=tmp_path / "absent"))
    for n, owner, code in (
        (2, "owner:other", "single_owner_not_supported"),
        (3, "local-user", "coordinate_worker_count_not_ready"),
    ):
        with pytest.raises(StorageError, match=code):
            service._validate_native_submission(
                CoordinateSubmission(
                    question="Inspect supplied evidence", corpus_id="corpus:pilot", worker_count=n
                ),
                owner,
            )
    assert not service.settings.data_dir.exists()
