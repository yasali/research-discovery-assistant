"""Passive manifest/attribution controls. All declarations here are synthetic fixtures."""

import hashlib
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from research_assistant.comparison_manifest import (
    ARMS,
    ComparisonAdmissionError,
    ComparisonArmQualifications,
    ComparisonCacheBackend,
    ComparisonExecutionManifest,
    ComparisonPrediction,
    ComparisonReference,
    ComparisonSourceReview,
    NativeQualificationReferences,
    checked_record,
    load_supported_plan,
    read_bound,
    verify_attributed_inputs,
)
from research_assistant.comparison_qualification import ComparisonQualificationScope
from research_assistant.conditional_description import PROPOSAL_HASH, description_binding
from research_assistant.contracts import ModelIdentity, canonical_json
from research_assistant.single_readiness import public_single_recipe

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def inputs(tmp_path):
    recipe = public_single_recipe()
    now = datetime.now(UTC)

    def save(name, value):
        raw = value if isinstance(value, bytes) else canonical_json(value).encode()
        (tmp_path / name).write_bytes(raw)
        return ComparisonReference(path=name, sha256=hashlib.sha256(raw).hexdigest())

    proposal = save(
        "proposal.json",
        (
            ROOT / "experiments/supported-comparison-proposals/20261105-v1/proposal.json"
        ).read_bytes(),
    )
    identity = ModelIdentity(
        model_tag=recipe.model_tag,
        digest=recipe.model_digest,
        runtime_version=recipe.runtime_version,
        template_hash=recipe.template_hash,
        template_source="gguf_chat_template",
        context_tokens=24000,
        tokenizer_model="gpt2",
    )
    common = dict(
        proposal_hash=PROPOSAL_HASH,
        attributed_to="Controlled fixture reviewer",
        recorded_at=now - timedelta(seconds=1),
    )
    prediction = save(
        "prediction.json",
        ComparisonPrediction(
            **common,
            kind="prediction",
            tool_use="Synthetic prospective tool-use prediction.",
            cited_evidence="Synthetic prospective evidence prediction.",
            latency="Synthetic prospective latency prediction.",
            retrospective=False,
        ),
    )
    source = save(
        "source.json",
        ComparisonSourceReview(
            **common,
            kind="source_readiness",
            corpus_hash=recipe.corpus_hash,
            task_ids=("dev-01", "dev-04", "dev-06", "dev-11", "dev-13"),
            scope_and_limitations=(
                "Synthetic source/scope fixture; no actual source review is claimed."
            ),
            ready_for_development_exercise=True,
        ),
    )
    cache = save(
        "cache.json",
        ComparisonCacheBackend(
            **common,
            kind="cache_backend_conditions",
            corpus_hash=recipe.corpus_hash,
            conditions=(
                "Synthetic cache/backend fixture; no actual residency observation is claimed."
            ),
            same_resident_model=True,
            frozen_source_cache=True,
            concurrent_requests=1,
            implicit_warmup=False,
        ),
    )
    quals = []
    for arm in ARMS:
        native = None
        if arm != ARMS[0]:
            binding = recipe.binding if arm == ARMS[1] else description_binding()
            native = NativeQualificationReferences(
                scope=ComparisonQualificationScope(
                    schema_version="supported-comparison-qualification-v1",
                    proposal_hash=PROPOSAL_HASH,
                    attempt_id=("a" if arm == ARMS[1] else "b") * 32,
                    arm=arm,
                    binding_hash=binding.identity_hash,
                    profile_hash=binding.profile_hash,
                    code_hash="1" * 64,
                    lock_hash="2" * 64,
                    settings_hash="3" * 64,
                ),
                counter="4" * 64,
                research="5" * 64,
                synthesis="6" * 64,
            )
        quals.append(
            ComparisonArmQualifications(
                arm=arm,
                native=native,
                trial=ComparisonReference(path=arm + ".json", sha256="0" * 64),
            )
        )
    manifest = ComparisonExecutionManifest(
        schema_version="supported-comparison-execution-v1",
        proposal=proposal,
        attempt_id="c" * 32,
        frozen_at=now,
        code_hash="1" * 64,
        lock_hash="2" * 64,
        settings_hash="3" * 64,
        corpus_hash=recipe.corpus_hash,
        index_hash="4" * 64,
        model_identity=identity,
        prediction=prediction,
        source_review=source,
        cache_backend=cache,
        qualifications=tuple(quals),
    )
    return tmp_path, manifest, save


def test_passive_metadata_and_immutable_proposal(inputs):
    root, manifest, _ = inputs
    before = {p: p.read_bytes() for p in root.iterdir()}
    assert len(load_supported_plan(root, manifest.proposal).schedule) == 15
    verify_attributed_inputs(root, manifest)
    assert before == {p: p.read_bytes() for p in root.iterdir()}
    assert manifest.identity_hash != PROPOSAL_HASH


@pytest.mark.parametrize("fault", ["hash", "path", "symlink", "changed"])
def test_bound_inputs_cannot_redirect_or_drift(inputs, fault):
    root, manifest, _ = inputs
    ref = manifest.prediction
    if fault == "hash":
        ref = ref.model_copy(update={"sha256": "f" * 64})
    elif fault == "path":
        ref = ref.model_copy(update={"path": "../outside.json"})
    elif fault == "symlink":
        (root / "link.json").symlink_to(root / ref.path)
        ref = ref.model_copy(update={"path": "link.json"})
    else:
        (root / ref.path).write_bytes(b"{}")
    with pytest.raises((ComparisonAdmissionError, ValueError)):
        read_bound(root, ref)


@pytest.mark.parametrize(
    "fault", ["blank", "retrospective", "future", "scope", "task_ids", "cache", "numeric_flag"]
)
def test_blanket_approval_cannot_fill_attributed_requirements(inputs, fault):
    root, manifest, save = inputs
    key = (
        "prediction"
        if fault in {"blank", "retrospective", "future"}
        else "source_review"
        if fault in {"scope", "task_ids"}
        else "cache_backend"
    )
    ref = getattr(manifest, key)
    body = json.loads((root / ref.path).read_bytes())
    if fault == "blank":
        body["tool_use"] = " " * 30
    elif fault == "retrospective":
        body["retrospective"] = True
    elif fault == "future":
        body["recorded_at"] = (
            (manifest.frozen_at + timedelta(seconds=1)).isoformat().replace("+00:00", "Z")
        )
    elif fault == "scope":
        body["corpus_hash"] = "0" * 64
    elif fault == "task_ids":
        body["task_ids"] = ["dev-01"]
    elif fault == "cache":
        body["same_resident_model"] = False
    else:
        body["concurrent_requests"] = True
    raw = json.dumps(body, sort_keys=True, separators=(",", ":")).encode()
    updated = save(ref.path, raw)
    bad = manifest.model_copy(update={key: updated})
    with pytest.raises(ValueError):
        verify_attributed_inputs(root, bad)


@pytest.mark.parametrize("fault", ["duplicate", "extra", "arm_swap", "missing_arm", "old_format"])
def test_manifest_is_strict_and_has_independent_arm_inventory(inputs, fault):
    _, manifest, _ = inputs
    body = manifest.model_dump(mode="json")
    if fault == "extra":
        body["approved"] = True
    elif fault == "arm_swap":
        body["qualifications"][1]["native"]["scope"]["arm"] = "single_variant"
    elif fault == "missing_arm":
        body["qualifications"] = body["qualifications"][:-1]
    elif fault == "old_format":
        body["schema_version"] = "investigate-comparison-execution-v1"
    raw = json.dumps(body, separators=(",", ":")).encode()
    if fault == "duplicate":
        raw = b'{"attempt_id":"' + b"d" * 32 + b'",' + raw[1:]
    with pytest.raises(ValueError):
        checked_record(ComparisonExecutionManifest, raw)


def test_reported_physical_capacity_does_not_change_requested_context(inputs):
    from research_assistant.comparison_admission import verify_model

    _, manifest, _ = inputs
    physical = manifest.model_identity.model_copy(update={"context_tokens": 262144})
    verify_model(physical)
    with pytest.raises(ValueError):
        verify_model(physical.model_copy(update={"context_tokens": 23999}))
    from research_assistant.agent_tokens import counter_probe_wires

    wires = counter_probe_wires(
        physical.model_tag, finish_policy=public_single_recipe().binding.policy
    )
    assert all(json.loads(wire)["options"]["num_ctx"] == 24000 for wire in wires.values())
