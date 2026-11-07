"""Checkout trial boundary fixtures; no actual provider or source IO."""

import asyncio
import importlib.util
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts/prospective_preparation_trials.py"


@pytest.fixture
def operator():
    spec = importlib.util.spec_from_file_location("prospective_trial_fixture", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def document(operator, tmp_path):
    m = operator
    prerequisite = json.loads((ROOT / m.PREREQUISITES).read_bytes())
    prerequisite["settings"]["data_dir"] = str(tmp_path / "absent-data")
    body = {
        "schema_version": "prospective-preparation-trials-run-v1",
        "envelope": "T093-fixed-and-two-agent-trials-v1",
        "invocation_id": "0" * 32,
        "operator_sha256": m.digest(SCRIPT.read_bytes()),
        "prerequisites_sha256": m.PREREQUISITES_HASH,
        "requested_by": "Controlled fixture only",
        "settings": prerequisite["settings"],
        "model_identity": json.loads(
            (ROOT / "docs/evidence/investigate/restored-native-qualification.json").read_bytes()
        )["model_identity"],
        "trials": [],
    }
    for arm, nonce in zip(prerequisite["arms"], "abc", strict=True):
        scope = dict(arm["preparation_scope_template"], attempt_id=nonce * 32)
        ref = None
        if arm["arm"] != m.ARMS[0]:
            scope["native_chain_hash"] = nonce * 64
            ref = {"path": nonce + ".json", "sha256": nonce * 64}
        body["trials"].append({"scope": scope, "native": ref})
    return body, prerequisite


def checked(m, body, prerequisite):
    raw = m.encoded(body).encode()
    return m.validate_document(raw, m.digest(raw), prerequisite)


def test_exact_three_roots_without_budget_override(operator, document):
    body, prerequisite = document
    run = checked(operator, body, prerequisite)
    assert tuple(t.scope.arm for t in run.trials) == operator.ARMS
    assert not run.settings.data_dir.exists()


@pytest.mark.parametrize(
    "fault", ["order", "nonce", "budget", "profile", "native", "coercion", "hash"]
)
def test_changed_declaration_denied(operator, document, fault):
    body, prerequisite = document
    if fault == "order":
        body["trials"].reverse()
    elif fault == "nonce":
        body["trials"][1]["scope"]["attempt_id"] = body["invocation_id"]
    elif fault == "budget":
        body["max_model_calls"] = 22
    elif fault == "profile":
        body["trials"][2]["scope"]["profile_hash"] = "0" * 64
    elif fault == "native":
        body["trials"][1]["native"] = None
    elif fault == "coercion":
        body["model_identity"]["context_tokens"] = "262144"
    raw = operator.encoded(body).encode()
    with pytest.raises(ValueError):
        operator.validate_document(
            raw, "f" * 64 if fault == "hash" else operator.digest(raw), prerequisite
        )
    assert not Path(body["settings"]["data_dir"]).exists()


@pytest.mark.parametrize("fault", ["operator", "declaration", "prerequisites", "code", "native"])
def test_changed_producing_input_stops_before_root(
    operator, document, tmp_path, monkeypatch, fault
):
    m = operator
    body, prerequisite = document
    harness = tmp_path / "operator.py"
    harness.write_bytes(b"# controlled harness\n")
    body["operator_sha256"] = m.digest(harness.read_bytes())
    for trial in body["trials"][1:]:
        scope = dict(trial["scope"])
        for key in ("corpus_hash", "index_hash", "native_chain_hash"):
            scope.pop(key)
        scope["schema_version"] = "supported-comparison-qualification-v1"
        raw = m.encoded(
            {"scope": scope, "counter": "a" * 64, "research": "b" * 64, "synthesis": "c" * 64}
        ).encode()
        native = m.checked_record(m.NativeQualificationReferences, raw)
        trial["scope"]["native_chain_hash"] = native.identity_hash
        trial["native"]["sha256"] = m.digest(raw)
        (tmp_path / trial["native"]["path"]).write_bytes(raw)
    run = checked(m, body, prerequisite)
    declaration = tmp_path / "run.json"
    raw = m.encoded(body).encode()
    declaration.write_bytes(raw)
    target = tmp_path / m.PREREQUISITES
    target.parent.mkdir(parents=True)
    target.write_bytes((ROOT / m.PREREQUISITES).read_bytes())
    monkeypatch.setattr(m, "__file__", str(harness))
    monkeypatch.setattr(m, "workspace", lambda: tmp_path)
    monkeypatch.setattr(m, "package_hash", lambda: run.trials[0].scope.code_hash)
    monkeypatch.setattr(m, "lock_hash", lambda: run.trials[0].scope.lock_hash)
    monkeypatch.setattr(m, "single_settings_hash", lambda _: run.trials[0].scope.settings_hash)
    frozen = m.FrozenInputs(declaration, m.digest(raw), run)
    frozen.require()
    if fault == "operator":
        harness.write_bytes(b"# changed\n")
    elif fault == "declaration":
        declaration.write_bytes(raw + b" ")
    elif fault == "prerequisites":
        target.write_bytes(b"{}")
    elif fault == "code":
        monkeypatch.setattr(m, "package_hash", lambda: "f" * 64)
    else:
        (tmp_path / run.trials[1].native.path).write_bytes(b"{}")
    with pytest.raises(m.ComparisonAdmissionError, match="inputs_changed|reference_changed"):
        frozen.require()
    assert not run.settings.data_dir.exists()


@pytest.mark.asyncio
@pytest.mark.parametrize("fault", ["none", "unknown", "cancelled", "criteria", "changed"])
async def test_first_failure_consumes_and_stops_all_dependents(
    operator, document, tmp_path, monkeypatch, fault
):
    m = operator
    body, prerequisite = document
    run = checked(m, body, prerequisite)
    calls = []
    checks = []

    def require():
        checks.append(True)
        if fault == "changed" and len(checks) > 1:
            raise m.ComparisonAdmissionError("trial_operator_inputs_changed")

    frozen = SimpleNamespace(run=run, require=require)
    monkeypatch.setattr(
        m, "preflight", lambda *args: (frozen, [SimpleNamespace(scope=t.scope) for t in run.trials])
    )
    monkeypatch.setattr(m, "workspace", lambda: tmp_path)

    async def trial(authority, *, reference_root, resume):
        assert reference_root == tmp_path and resume is False
        calls.append(authority.scope.arm)
        if fault == "cancelled":
            raise asyncio.CancelledError
        if fault == "unknown":
            raise m.ComparisonAdmissionError("synthetic_unknown")
        return None if fault == "none" else object()

    def verify(*args):
        raise m.ComparisonAdmissionError("comparison_agent_trial_criteria")

    monkeypatch.setattr(m, "run_comparison_preparation_trial", trial)
    monkeypatch.setattr(m, "verify_trial", verify)
    result = await m.execute(tmp_path / "unused", "a" * 64)
    assert calls == [m.ARMS[0]]
    assert result["status"] == "stopped"
    assert [r["status"] for r in result["trials"]] == ["failed", "unstarted", "unstarted"]
    with pytest.raises(m.ComparisonAdmissionError, match="consumed"):
        await m.execute(tmp_path / "unused", "a" * 64)
    assert calls == [m.ARMS[0]]
