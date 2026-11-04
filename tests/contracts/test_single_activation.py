"""Bounded public proof metadata; fixtures never authorize real activation."""

from pathlib import Path

import pytest

from research_assistant.config import Settings
from research_assistant.execution import public_modes, require_single_acceptance
from research_assistant.single_activation import (
    ArtifactReference,
    SingleActivationProof,
    load_single_activation,
)
from research_assistant.storage import StorageError


@pytest.mark.parametrize(
    "path", ["../escape", "/absolute", "a/../b", "a//b", "./relative", "", "a\\b"]
)
def test_reference_paths_are_strict_and_never_fetch_arbitrary_files(path):
    with pytest.raises(ValueError):
        ArtifactReference(name="agent_result", kind="experiment", path=path, sha256="0" * 64)


def test_missing_activation_is_passive_and_baseline_gate_stays_closed(tmp_path, monkeypatch):
    settings = Settings(data_dir=tmp_path / "absent")

    def denied(*a, **k):
        pytest.fail("missing proof attempted provisioning")

    monkeypatch.setattr(Path, "mkdir", denied)
    with pytest.raises(StorageError, match="single_mode_not_ready"):
        load_single_activation(settings)
    with pytest.raises(StorageError, match="single_mode_not_ready"):
        require_single_acceptance()
    assert public_modes(settings)["single"]["enabled"] is False
    assert not settings.data_dir.exists()


@pytest.mark.parametrize(
    "body",
    [
        b"{}",
        b"null",
        b"[]",
        b'{"scope":null}',
        b'{"schema_version":"public-single-activation-v1","approved":true}',
    ],
)
def test_blanket_approval_or_generic_flags_never_form_an_activation(body):
    with pytest.raises(ValueError):
        SingleActivationProof.model_validate_json(body)


@pytest.mark.parametrize("field", ["scope", "profile", "owner_id", "host_budget", "activation"])
def test_request_cannot_supply_trusted_admission_metadata(field):
    from research_assistant.contracts import ResearchRequest

    with pytest.raises(ValueError):
        ResearchRequest.model_validate_json(
            '{"question":"Fixture","corpus_id":"corpus:fixture","mode":"single","'
            + field
            + '":"untrusted"}'
        )


def test_cli_modes_missing_data_is_passive(tmp_path, capsys, monkeypatch):
    from research_assistant.cli import main

    settings_path = tmp_path / "settings.toml"
    absent = tmp_path / "absent"
    settings_path.write_text('data_dir = "' + str(absent) + '"\n')

    def denied(*a, **k):
        pytest.fail("mode check provisioned local state or model")

    monkeypatch.setattr(Path, "mkdir", denied)
    monkeypatch.setattr("research_assistant.agent_tokens.AgentCounter.__init__", denied)
    monkeypatch.setattr("research_assistant.storage.Store.transaction", denied)
    assert main(["modes", "--settings", str(settings_path), "--json"]) == 0
    assert '"enabled": false' in capsys.readouterr().out
    assert not absent.exists()


@pytest.mark.parametrize("fault", ["missing", "duplicate", "order", "scope_hash", "recipe"])
def test_exact_proof_envelope_rejects_incomplete_or_rebound_references(tmp_path, fault):
    import json

    from research_assistant.code_identity import lock_hash, package_hash
    from research_assistant.single_activation import _NAMES
    from research_assistant.single_readiness import (
        SingleReadinessScope,
        public_single_recipe,
        single_settings_hash,
    )

    recipe = public_single_recipe()
    scope = SingleReadinessScope(
        schema_version="single-readiness-scope-v1",
        purpose=recipe.version,
        attempt_id="1" * 32,
        code_hash=package_hash(),
        lock_hash=lock_hash(),
        settings_hash=single_settings_hash(Settings(data_dir=tmp_path)),
        recipe_hash=recipe.identity_hash,
    )
    body = {
        "schema_version": "public-single-activation-v1",
        "recipe_hash": recipe.identity_hash,
        "scope": scope.model_dump(mode="json"),
        "scope_hash": scope.identity_hash,
        "references": [
            {"name": name, "kind": "data", "path": "fixture/" + name, "sha256": "0" * 64}
            for name in sorted(_NAMES)
        ],
    }
    # Parsing a synthetic envelope alone never grants admission or creates proof files.
    SingleActivationProof.model_validate_json(json.dumps(body))
    if fault == "missing":
        body["references"].pop()
    elif fault == "duplicate":
        body["references"][0] = body["references"][1]
    elif fault == "order":
        body["references"].reverse()
    elif fault == "scope_hash":
        body["scope_hash"] = "0" * 64
    else:
        body["recipe_hash"] = "0" * 64
    with pytest.raises(ValueError):
        SingleActivationProof.model_validate_json(json.dumps(body))
