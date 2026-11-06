"""Operator scheduling/identity fixtures; no provider or real qualification IO."""

import importlib.util
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts/prospective_native_qualification.py"


@pytest.fixture
def operator():
    spec = importlib.util.spec_from_file_location("prospective_native_operator_fixture", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def document(operator, tmp_path):
    m = operator
    settings = m.Settings(data_dir=tmp_path / "absent-data")
    prerequisite = {
        "settings": settings.model_dump(mode="json"),
        "source_hash": "a" * 64,
        "lock_hash": "b" * 64,
        "settings_hash": m.single_settings_hash(settings),
        "proposal": {"sha256": "92e27c4b1c6c62080bae975e3dd8a3b890dc28c2c9aa8eac7ef9fea8cfab05ec"},
        "arms": [
            {"arm": arm, "binding_hash": binding * 64, "profile_hash": profile * 64}
            for arm, binding, profile in zip(m.ARMS, ("c", "d"), ("e", "f"), strict=True)
        ],
    }
    body = {
        "schema_version": "prospective-native-qualification-run-v1",
        "envelope": "T093-two-native-chains-5-10-3-128-v1",
        "invocation_id": "0" * 32,
        "operator_sha256": m.digest(SCRIPT.read_bytes()),
        "prerequisites_sha256": m.PREREQUISITES_HASH,
        "requested_by": "Controlled scheduling fixture only",
        "settings": settings.model_dump(mode="json"),
        "scopes": [
            {
                "schema_version": "supported-comparison-qualification-v1",
                "proposal_hash": prerequisite["proposal"]["sha256"],
                "attempt_id": nonce * 32,
                "arm": row["arm"],
                "binding_hash": row["binding_hash"],
                "profile_hash": row["profile_hash"],
                "code_hash": prerequisite["source_hash"],
                "lock_hash": prerequisite["lock_hash"],
                "settings_hash": prerequisite["settings_hash"],
            }
            for row, nonce in zip(prerequisite["arms"], ("a", "b"), strict=True)
        ],
    }
    return body, prerequisite


def checked(m, body, prerequisite):
    raw = m.encoded(body).encode()
    return m.validate_document(raw, m.digest(raw), prerequisite)


def test_exact_envelope_has_no_caller_budget_override(operator, document):
    body, prerequisite = document
    result = checked(operator, body, prerequisite)
    assert tuple(s.arm for s in result.scopes) == operator.ARMS
    assert operator.ENVELOPE_SECONDS == 2640
    assert not result.settings.data_dir.exists()


@pytest.mark.parametrize("fault", ["order", "nonce", "profile", "budget", "settings", "hash"])
def test_changed_or_widened_declaration_is_denied(operator, document, fault):
    body, prerequisite = document
    if fault == "order":
        body["scopes"].reverse()
    elif fault == "nonce":
        body["scopes"][1]["attempt_id"] = body["scopes"][0]["attempt_id"]
    elif fault == "profile":
        body["scopes"][1]["profile_hash"] = "0" * 64
    elif fault == "budget":
        body["max_model_calls"] = 37
    elif fault == "settings":
        body["settings"]["model_endpoint"] = "http://127.0.0.1:11435"
    raw = operator.encoded(body).encode()
    expected = "0" * 64 if fault == "hash" else operator.digest(raw)
    with pytest.raises(ValueError):
        operator.validate_document(raw, expected, prerequisite)
    assert not Path(body["settings"]["data_dir"]).exists()


@pytest.mark.parametrize("fault", ["operator", "declaration", "prerequisites", "code", "deadline"])
def test_changed_producing_file_is_denied(operator, document, tmp_path, monkeypatch, fault):
    m = operator
    body, prerequisite = document
    harness = tmp_path / "operator.py"
    harness.write_text("# Controlled operator bytes\n")
    body["operator_sha256"] = m.digest(harness.read_bytes())
    run = checked(m, body, prerequisite)
    raw = m.encoded(body).encode()
    declaration = tmp_path / "run.json"
    declaration.write_bytes(raw)
    target = tmp_path / m.PREREQUISITES
    target.parent.mkdir(parents=True)
    target.write_bytes((ROOT / m.PREREQUISITES).read_bytes())
    monkeypatch.setattr(m, "__file__", str(harness))
    monkeypatch.setattr(m, "workspace", lambda: tmp_path)
    monkeypatch.setattr(m, "package_hash", lambda: prerequisite["source_hash"])
    monkeypatch.setattr(m, "lock_hash", lambda: prerequisite["lock_hash"])
    frozen = m.FrozenInputs(declaration, m.digest(raw), run)
    frozen.require()
    if fault == "operator":
        harness.write_text("# Changed bytes\n")
    elif fault == "declaration":
        declaration.write_bytes(raw + b" ")
    elif fault == "prerequisites":
        target.write_bytes(b"{}")
    elif fault == "code":
        monkeypatch.setattr(m, "package_hash", lambda: "f" * 64)
    else:
        frozen.deadline = m.datetime.now(m.UTC) - m.timedelta(seconds=1)
    with pytest.raises(m.ComparisonAdmissionError, match="original_deadline|inputs_changed"):
        frozen.require()
    assert not run.settings.data_dir.exists()


@pytest.mark.asyncio
@pytest.mark.parametrize("fault", ["unknown", "cancelled", "fixture"])
async def test_failed_first_gate_consumes_operator_and_starts_no_dependents(
    operator, document, tmp_path, monkeypatch, fault
):
    import asyncio

    m = operator
    body, prerequisite = document
    run = checked(m, body, prerequisite)
    frozen = SimpleNamespace(run=run, deadline=None, require=lambda: None)
    monkeypatch.setattr(m, "preflight", lambda *args: (frozen, dict.fromkeys(m.ARMS)))
    monkeypatch.setattr(m, "workspace", lambda: tmp_path)
    calls = []

    class ControlledProducer:
        def __init__(self, *args, **kwargs):
            pass

        async def produce(self, phase, previous):
            calls.append((phase, previous))
            if fault == "cancelled":
                raise asyncio.CancelledError
            if fault == "fixture":
                return SimpleNamespace(evidence_kind="fixture")
            raise m.ComparisonAdmissionError("synthetic_unknown")

    async def sequence(settings, scope, counter, produce):
        for phase in m.PHASES:
            await produce(phase, None)
        pytest.fail("failed producer advanced")

    monkeypatch.setattr(m, "FrozenProducer", ControlledProducer)
    monkeypatch.setattr(m, "comparison_qualification_sequence", sequence)
    result = await m.execute(tmp_path / "declaration.json", "0" * 64)
    assert result["status"] == "stopped" and calls == [("counter", None)]
    assert result["phases"][0]["status"] == "failed"
    assert all(row["status"] == "unstarted" for row in result["phases"][1:])
    directory = m.output_directory(run)
    assert json.loads((directory / "result.json").read_bytes()) == result
    assert (directory / "claim.json").exists() and not run.settings.data_dir.exists()
    with pytest.raises(m.ComparisonAdmissionError, match="consumed"):
        await m.execute(tmp_path / "declaration.json", "0" * 64)
    assert calls == [("counter", None)]


def test_fresh_import_and_help_have_no_side_effects():
    import subprocess

    code = r"""
import os,runpy,sys
sys.dont_write_bytecode=True
attempts=[]
def guard(event,args):
    write_flags=os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC|os.O_APPEND
    blocked=(event=='open' and isinstance(args[2],int) and args[2]&write_flags)
    blocked=blocked or event in {
        'os.mkdir','os.rename','os.remove','os.link','socket.connect',
        'socket.getaddrinfo','subprocess.Popen','sqlite3.connect'
    }
    if blocked:attempts.append(event);raise AssertionError(event)
sys.addaudithook(guard)
namespace=runpy.run_path('scripts/prospective_native_qualification.py')
try:namespace['main'](['--help'])
except SystemExit as error:assert error.code==0
else:raise AssertionError('help failed')
assert not attempts
"""
    result = subprocess.run(
        [sys.executable, "-I", "-B", "-c", code],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert "check,execute" in result.stdout


@pytest.mark.asyncio
async def test_public_observation_survives_later_criterion_failure(
    operator, document, tmp_path, monkeypatch
):
    import httpx

    from research_assistant.comparison_qualification import ComparisonPhaseIntent

    m = operator
    body, prerequisite = document
    run = checked(m, body, prerequisite)
    monkeypatch.setattr(m, "workspace", lambda: tmp_path)
    frozen = SimpleNamespace(run=run, deadline=None, require=lambda: None)
    selected = m.FrozenProducer(
        run.settings,
        run.scopes[0],
        None,
        frozen=frozen,
        transport=httpx.MockTransport(lambda request: pytest.fail("unexpected IO")),
    )
    public = {
        "role": "assistant",
        "tool_calls": [{"function": {"name": "not_allowed", "arguments": {}}}],
    }
    observed = SimpleNamespace(model_dump=lambda **kwargs: {"public_message": public})

    async def model(self, *args):
        return observed

    monkeypatch.setattr(m.ComparisonQualificationProducer, "_model", model)
    now = m.datetime.now(m.UTC)
    intent = ComparisonPhaseIntent(
        schema_version="comparison-phase-intent-v1",
        scope_hash=run.scopes[0].identity_hash,
        claim_hash="0" * 64,
        phase="research",
        prerequisite_hash=None,
        evidence_kind="fixture",
        created_at=now,
        deadline_at=now + m.timedelta(seconds=600),
    )
    assert await selected._model(intent, None, None, "native-paper", "synthetic") is observed
    # Qualification can now reject not_allowed; the original public decision remains inspectable.
    path = m.output_directory(run) / "observations/single_required_gaps/research/native-paper.json"
    record = json.loads(path.read_bytes())
    assert record["probe"]["public_message"] == public and record["evidence_kind"] == "fixture"
    assert record["scope_hash"] == run.scopes[0].identity_hash
    assert not run.settings.data_dir.exists()
