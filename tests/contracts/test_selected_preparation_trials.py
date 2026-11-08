"""Selected preparation boundary fixtures, never actual qualification or model quality."""

import importlib.util
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts/selected_preparation_trials.py"


@pytest.fixture
def operator():
    spec = importlib.util.spec_from_file_location("selected_trials_fixture", SCRIPT)
    m = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = m
    spec.loader.exec_module(m)
    return m


@pytest.fixture
def fixed_scope(operator):
    return operator.SelectedFixedScope(
        schema_version="selected-fixed-trial-scope-v1",
        arm="selected_fixed_report2048",
        protocol_sha256="a" * 64,
        attempt_id="a" * 32,
        request_hash="b" * 64,
        code_hash="c" * 64,
        lock_hash="d" * 64,
        settings_hash="e" * 64,
        corpus_hash="f" * 64,
        index_hash="0" * 64,
        binding_hash="1" * 64,
        profile_hash="2" * 64,
    )


def test_selected_scope_cannot_impersonate_old_comparison(operator, fixed_scope):
    from research_assistant.comparison_manifest import ComparisonPreparationScope

    assert len(fixed_scope.identity_hash) == 64
    with pytest.raises(ValueError):
        ComparisonPreparationScope.model_validate_json(operator.canonical_json(fixed_scope))
    body = fixed_scope.model_dump(mode="json")
    body["arm"] = "matched_fixed_report2048"
    with pytest.raises(ValueError):
        operator.SelectedFixedScope.model_validate(body)


@pytest.mark.parametrize(
    "fault", ["scope", "request", "owner", "deadline", "configuration", "evaluation"]
)
def test_selected_root_pure_identity_and_deadline(operator, fixed_scope, fault):
    m = operator
    from research_assistant.contracts import (
        ExecutionContext,
        FixedPaperRequest,
        ModelIdentity,
        TaskRecord,
        canonical_json,
        text_sha256,
    )

    request = FixedPaperRequest(
        question="Synthetic", corpus_id="corpus:fixture", paper_ids=("paper:one",)
    )
    scope = fixed_scope.model_copy(update={"request_hash": text_sha256(canonical_json(request))})
    identity = ModelIdentity(
        model_tag="fixture",
        digest="0" * 64,
        runtime_version="fixture",
        template_hash="1" * 64,
        template_source="gguf_chat_template",
        context_tokens=24000,
        tokenizer_model="gpt2",
    )
    binding = m.SelectedRoot(
        schema_version="selected-fixed-root-v1",
        scope=scope,
        root_id=m.root_id(scope),
        base_configuration_hash="2" * 64,
        model_identity=identity,
        evidence_kind="fixture",
    )
    now = m.datetime.now(m.UTC)
    task = TaskRecord(
        task_id=binding.root_id,
        owner_id=m.OWNER,
        request=request,
        created_at=now,
        deadline_at=now + m.timedelta(seconds=120),
        configuration_hash=binding.identity_hash,
        execution_context=ExecutionContext(
            trace_id="trace:" + text_sha256(binding.root_id)[:32],
            request_hash=scope.request_hash,
            configuration_hash=binding.identity_hash,
            code_hash=scope.code_hash,
            lock_hash=scope.lock_hash,
            corpus_hash=scope.corpus_hash,
            expected_model_tag=identity.model_tag,
            expected_model_digest=identity.digest,
        ),
    )
    m.verify_selected_root(binding, task, scope.profile_hash)
    if fault == "scope":
        binding = binding.model_copy(
            update={"scope": scope.model_copy(update={"attempt_id": "b" * 32})}
        )
    elif fault == "request":
        task = task.model_copy(
            update={"request": request.model_copy(update={"paper_ids": ("paper:other",)})}
        )
    elif fault == "owner":
        task = task.model_copy(update={"owner_id": "local-comparison-check"})
    elif fault == "deadline":
        task = task.model_copy(update={"deadline_at": now + m.timedelta(seconds=121)})
    elif fault == "configuration":
        task = task.model_copy(update={"configuration_hash": "f" * 64})
    else:
        task = task.model_copy(update={"execution_context": None})
    with pytest.raises(ValueError):
        m.verify_selected_root(binding, task, scope.profile_hash)


@pytest.mark.asyncio
@pytest.mark.parametrize("fault", ["unknown", "cancelled", "none", "criteria", "changed"])
async def test_first_failure_consumes_batch_and_preserves_unstarted(
    operator, tmp_path, monkeypatch, fault
):
    m = operator
    calls = []
    checks = []
    scopes = [SimpleNamespace(arm=a, identity_hash=str(i) * 64) for i, a in enumerate(m.ARMS)]
    run = SimpleNamespace(invocation_id="a" * 32, model_dump=lambda **kw: {"fixture": True})

    def require():
        checks.append(True)
        if fault == "changed" and len(checks) > 1:
            raise m.ComparisonAdmissionError("selected_inputs_changed")

    frozen = SimpleNamespace(run=run, require=require, scopes=scopes)
    monkeypatch.setattr(
        m, "preflight", lambda *args: (frozen, [SimpleNamespace(scope=s) for s in scopes])
    )
    monkeypatch.setattr(m, "workspace", lambda: tmp_path)

    async def trial(*args, **kwargs):
        calls.append(True)
        if fault == "cancelled":
            raise m.asyncio.CancelledError
        if fault == "unknown":
            raise m.ComparisonAdmissionError("synthetic_unknown")
        return None if fault == "none" else object()

    monkeypatch.setattr(m, "run_trial", trial)
    monkeypatch.setattr(
        m,
        "verify_trial",
        lambda *args: (_ for _ in ()).throw(m.ComparisonAdmissionError("synthetic_criteria")),
    )
    result = await m.execute(tmp_path / "unused", "a" * 64)
    assert calls == [True] and [r["status"] for r in result["trials"]] == [
        "failed",
        "unstarted",
        "unstarted",
    ]
    with pytest.raises(ValueError, match="consumed"):
        await m.execute(tmp_path / "unused", "a" * 64)
    assert calls == [True]


def test_import_help_are_passive():
    import subprocess

    code = """
import os,runpy,sys
sys.dont_write_bytecode=True
effects=[]
def guard(event,args):
 flags=os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC|os.O_APPEND
 blocked=(event=='open' and isinstance(args[2],int) and args[2]&flags) or event in {
 'os.mkdir','os.rename','os.remove','os.link','socket.connect',
 'socket.getaddrinfo','subprocess.Popen','sqlite3.connect'}
 if blocked:effects.append(event);raise AssertionError(event)
sys.addaudithook(guard)
n=runpy.run_path('scripts/selected_preparation_trials.py')
try:n['main'](['--help'])
except SystemExit as e:assert e.code==0
else:raise AssertionError('help')
assert not effects
"""
    r = subprocess.run(
        [sys.executable, "-I", "-B", "-c", code], cwd=ROOT, capture_output=True, text=True
    )
    assert r.returncode == 0, r.stderr


@pytest.fixture
def document(operator, tmp_path):
    m = operator
    baseline = json.loads((ROOT / m.NATIVE["PREREQUISITES"]).read_bytes())
    settings = m.Settings(data_dir=tmp_path / "absent")
    baseline["settings"] = settings.model_dump(mode="json")
    baseline["settings_hash"] = m.single_settings_hash(settings)
    for a in baseline["arms"]:
        a["preparation_scope_template"]["settings_hash"] = baseline["settings_hash"]
    protocol = m.NATIVE["PreparationProtocol"].model_validate_json(
        m.encoded(
            {
                "schema_version": "selected-preparation-protocol-v1",
                "purpose": "selected_preparation_prerequisites_only",
                "native_reference": {
                    "path": m.NATIVE["PREREQUISITES"],
                    "sha256": m.NATIVE["PREREQUISITES_HASH"],
                },
                "code_hash": "c" * 64,
                "lock_hash": baseline["lock_hash"],
                "settings_hash": baseline["settings_hash"],
                "settings": settings.model_dump(mode="json"),
                "fixed_request": {
                    "question": "Synthetic",
                    "corpus_id": baseline["pilot"]["corpus_id"],
                    "paper_ids": ["paper:synthetic"],
                },
                "agent_request": {
                    "question": "Synthetic",
                    "corpus_id": baseline["pilot"]["corpus_id"],
                    "mode": "single",
                },
                "limits": m.RootLimits().model_dump(mode="json"),
            }
        )
    )
    fixed = baseline["arms"][0]
    body = {
        "schema_version": "selected-preparation-trials-run-v1",
        "envelope": "selected-fixed-two-agents-original-ceilings-v1",
        "invocation_id": "0" * 32,
        "operator_sha256": m.digest(SCRIPT.read_bytes()),
        "protocol": {
            "path": "protocol.json",
            "sha256": m.digest(m.canonical_json(protocol).encode()),
        },
        "native_run": {"path": "native.json", "sha256": "b" * 64},
        "database_preimage": {"path": "before.sqlite3", "sha256": "d" * 64},
        "requested_by": "Synthetic fixture only",
        "settings": settings.model_dump(mode="json"),
        "model_identity": {
            "model_tag": "fixture",
            "digest": "0" * 64,
            "runtime_version": "fixture",
            "template_hash": "1" * 64,
            "template_source": "gguf_chat_template",
            "context_tokens": 24000,
            "tokenizer_model": "gpt2",
        },
        "fixed_scope": {
            "schema_version": "selected-fixed-trial-scope-v1",
            "arm": m.ARMS[0],
            "protocol_sha256": m.digest(m.canonical_json(protocol).encode()),
            "attempt_id": "1" * 32,
            "request_hash": m.text_sha256(m.canonical_json(protocol.fixed_request)),
            "code_hash": protocol.code_hash,
            "lock_hash": protocol.lock_hash,
            "settings_hash": protocol.settings_hash,
            "corpus_hash": baseline["pilot"]["corpus_hash"],
            "index_hash": baseline["pilot"]["index_hash"],
            "binding_hash": fixed["binding_hash"],
            "profile_hash": fixed["profile_hash"],
        },
        "agents": [],
    }
    for a, nonce in zip(baseline["arms"][1:], "23", strict=True):
        scope = dict(
            a["preparation_scope_template"],
            attempt_id=nonce * 32,
            code_hash=protocol.code_hash,
            native_chain_hash=nonce * 64,
        )
        body["agents"].append(
            {"scope": scope, "native": {"path": nonce + ".json", "sha256": nonce * 64}}
        )
    native = SimpleNamespace(
        protocol=m.ComparisonReference.model_validate(body["protocol"]), settings=settings
    )
    return body, protocol, baseline, native


@pytest.mark.parametrize(
    "fault",
    [
        "order",
        "nonce",
        "budget",
        "fixed-request",
        "fixed-profile",
        "agent-profile",
        "protocol",
        "coercion",
        "hash",
        "extra",
    ],
)
def test_three_root_declaration_is_strict_and_preserves_original_scope(operator, document, fault):
    m = operator
    body, protocol, baseline, native = document
    raw = m.encoded(body).encode()
    m.validate_document(raw, m.digest(raw), protocol, baseline, native)
    if fault == "order":
        body["agents"].reverse()
    elif fault == "nonce":
        body["agents"][0]["scope"]["attempt_id"] = body["fixed_scope"]["attempt_id"]
    elif fault == "budget":
        body["maximum_model_calls"] = 22
    elif fault == "fixed-request":
        body["fixed_scope"]["request_hash"] = "0" * 64
    elif fault == "fixed-profile":
        body["fixed_scope"]["profile_hash"] = "0" * 64
    elif fault == "agent-profile":
        body["agents"][0]["scope"]["profile_hash"] = "0" * 64
    elif fault == "protocol":
        body["protocol"]["sha256"] = "0" * 64
    elif fault == "coercion":
        body["model_identity"]["context_tokens"] = "24000"
    elif fault == "extra":
        body["fixed_scope"]["evaluation"] = {"review_basis": "human_source_review"}
    raw = m.encoded(body).encode()
    with pytest.raises(ValueError):
        m.validate_document(
            raw, "0" * 64 if fault == "hash" else m.digest(raw), protocol, baseline, native
        )
    assert not protocol.settings.data_dir.exists()


@pytest.mark.asyncio
@pytest.mark.parametrize("route", ["/api/version", "/api/tags", "/api/show", "/api/chat"])
async def test_agent_frozen_guard_runs_before_any_existing_adapter_rpc(
    operator, monkeypatch, route
):
    m = operator
    events = []
    from integration.test_fixed_workflow import Counter

    def blocked():
        events.append("frozen")
        raise m.ComparisonAdmissionError("synthetic_changed")

    async def denied(*args, **kwargs):
        pytest.fail("changed declaration reached old adapter")

    monkeypatch.setattr(m._ComparisonAdapter, "_json", denied)
    authority = SimpleNamespace(
        settings=m.Settings(model_tag="fixture-model", expected_model_digest="0" * 64)
    )
    adapter = m.FrozenAgentAdapter(
        authority, None, counter=Counter(), frozen=SimpleNamespace(require=blocked)
    )
    with pytest.raises(ValueError, match="synthetic_changed"):
        await adapter._json(None, "POST", route)
    assert events == ["frozen"]


@pytest.mark.parametrize(
    "fault",
    [
        "declaration",
        "operator",
        "protocol",
        "native",
        "native-script",
        "legacy-script",
        "database-preimage",
        "baseline",
        "code",
    ],
)
def test_frozen_input_changes_are_denied_before_root_creation(
    operator, document, tmp_path, monkeypatch, fault
):
    m = operator
    body, protocol, baseline, _ = document
    native_scopes = []
    for agent, nonce in zip(body["agents"], "ab", strict=True):
        row = dict(agent["scope"])
        for field in ["corpus_hash", "index_hash", "native_chain_hash"]:
            row.pop(field)
        row.update(schema_version="supported-comparison-qualification-v1", attempt_id=nonce * 32)
        scope = m.NATIVE["ComparisonQualificationScope"].model_validate(row)
        refs = m.NativeQualificationReferences(
            scope=scope, counter="d" * 64, research="e" * 64, synthesis="f" * 64
        )
        raw = m.canonical_json(refs).encode()
        agent["scope"]["native_chain_hash"] = refs.identity_hash
        agent["native"]["sha256"] = m.digest(raw)
        (tmp_path / agent["native"]["path"]).write_bytes(raw)
        native_scopes.append(scope)
    native = m.NATIVE["NativeRun"].model_validate_json(
        m.encoded(
            {
                "schema_version": "selected-preparation-native-run-v1",
                "envelope": "T093-two-native-chains-5-10-3-128-v1",
                "invocation_id": "c" * 32,
                "operator_sha256": m.NATIVE_SCRIPT_HASH,
                "protocol": body["protocol"],
                "requested_by": "Synthetic native references only",
                "settings": body["settings"],
                "scopes": [s.model_dump(mode="json") for s in native_scopes],
            }
        )
    )
    native_raw = m.canonical_json(native).encode()
    (tmp_path / "native.json").write_bytes(native_raw)
    body["native_run"]["sha256"] = m.digest(native_raw)
    (tmp_path / "before.sqlite3").write_bytes(b"Synthetic database bytes, never connected")
    body["database_preimage"]["sha256"] = m.digest((tmp_path / "before.sqlite3").read_bytes())
    (tmp_path / "protocol.json").write_text(m.canonical_json(protocol))
    harness = tmp_path / "harness.py"
    harness.write_text("# Controlled operator bytes\n")
    body["operator_sha256"] = m.digest(harness.read_bytes())
    raw = m.encoded(body).encode()
    declaration = tmp_path / "run.json"
    declaration.write_bytes(raw)
    run = m.validate_document(raw, m.digest(raw), protocol, baseline, native)
    for relative in [m.NATIVE_SCRIPT, m.LEGACY_SCRIPT, m.NATIVE["PREREQUISITES"]]:
        target = tmp_path / relative
        target.parent.mkdir(exist_ok=True, parents=True)
        target.write_bytes((ROOT / relative).read_bytes())
    monkeypatch.setattr(m, "__file__", str(harness))
    monkeypatch.setattr(m, "workspace", lambda: tmp_path)
    monkeypatch.setattr(m, "package_hash", lambda: protocol.code_hash)
    monkeypatch.setattr(m, "lock_hash", lambda: protocol.lock_hash)
    frozen = m.FrozenInputs(declaration, m.digest(raw), run, protocol)
    frozen.require()
    paths = {
        "declaration": declaration,
        "operator": harness,
        "protocol": tmp_path / "protocol.json",
        "native": tmp_path / "2.json",
        "native-script": tmp_path / m.NATIVE_SCRIPT,
        "legacy-script": tmp_path / m.LEGACY_SCRIPT,
        "baseline": tmp_path / m.NATIVE["PREREQUISITES"],
        "database-preimage": tmp_path / "before.sqlite3",
    }
    if fault == "code":
        monkeypatch.setattr(m, "package_hash", lambda: "0" * 64)
    else:
        paths[fault].write_bytes(paths[fault].read_bytes() + b" ")
    with pytest.raises(ValueError):
        frozen.require()
    assert not protocol.settings.data_dir.exists()


@pytest.mark.asyncio
@pytest.mark.parametrize("failed_index", [0, 1, 2, None])
async def test_batch_order_is_bounded_and_failure_preserves_passed_prefix(
    operator, tmp_path, monkeypatch, failed_index
):
    m = operator
    calls = []
    scopes = [SimpleNamespace(arm=a, identity_hash=str(i) * 64) for i, a in enumerate(m.ARMS)]
    run = SimpleNamespace(invocation_id="a" * 32, model_dump=lambda **kw: {"fixture": True})
    frozen = SimpleNamespace(run=run, require=lambda: None, scopes=scopes)
    runners = [SimpleNamespace(scope=s) for s in scopes]
    monkeypatch.setattr(m, "workspace", lambda: tmp_path)
    monkeypatch.setattr(m, "preflight", lambda *args: (frozen, runners))

    async def trial(frozen, runner):
        calls.append(runner.scope.arm)
        if failed_index is not None and runner.scope.arm == scopes[failed_index].arm:
            raise m.ComparisonAdmissionError("synthetic_stop")
        return SimpleNamespace(model_dump=lambda **kw: {"fixture_evidence": True})

    monkeypatch.setattr(m, "run_trial", trial)
    monkeypatch.setattr(m, "verify_trial", lambda *args: {"criteria": "synthetic_only"})
    result = await m.execute(tmp_path / "unused", "0" * 64)
    count = 3 if failed_index is None else failed_index + 1
    assert calls == list(m.ARMS[:count])
    assert [r["status"] for r in result["trials"]] == [
        "passed"
        if failed_index is None or i < failed_index
        else "failed"
        if i == failed_index
        else "unstarted"
        for i in range(3)
    ]
    assert result["comparison_public_activation_executed"] is False
