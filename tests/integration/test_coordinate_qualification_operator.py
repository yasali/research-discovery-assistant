"""Prospective checkout operator contracts, using only isolated controlled fixtures."""

import importlib.util
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest
from contracts.test_coordinate_readiness import declaration as sample_declaration

from research_assistant.config import Settings
from research_assistant.contracts import canonical_json, text_sha256
from research_assistant.coordinate_readiness import qualification_directory


@pytest.fixture
def operator():
    path = Path(__file__).resolve().parents[2] / "scripts/coordinate_qualification.py"
    spec = importlib.util.spec_from_file_location("coordinate_operator_fixture", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


@pytest.mark.asyncio
@pytest.mark.parametrize("failure", [None, 1, 2])
async def test_once_only_serial_cases_stop_at_first_failure(operator, failure):
    seen = []

    async def run(number):
        seen.append(number)
        return "failed" if number == failure else "passed"

    assert await operator.sequence(run) == ("passed" if failure is None else "failed")
    assert seen == ([1] if failure == 1 else [1, 2])


@pytest.mark.asyncio
async def test_case_exception_cannot_start_follower(operator):
    seen = []

    async def run(number):
        seen.append(number)
        raise RuntimeError("controlled failure")

    with pytest.raises(RuntimeError):
        await operator.sequence(run)
    assert seen == [1]


def test_check_rejects_changed_operator_before_current_reader(operator, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(operator, "ROOT", tmp_path)

    def forbidden(*args):
        pytest.fail("changed operator reached proof reader")

    monkeypatch.setattr(operator, "_current", forbidden)
    with pytest.raises(ValueError, match="coordinate_operator_changed"):
        operator.check(Settings(data_dir=tmp_path / "data"), sample_declaration())
    assert not (tmp_path / "data").exists()


@pytest.mark.asyncio
async def test_consumed_attempt_never_creates_replacement_root(operator, tmp_path, monkeypatch):
    settings = Settings(data_dir=tmp_path / "data")
    declaration = sample_declaration()
    root = qualification_directory(settings, declaration)
    root.mkdir(parents=True)
    (root / "declaration.json").write_text(canonical_json(declaration))
    (root / "operator.py").write_bytes(operator.operator_bytes())
    (root / "sequence-start.json").write_text("original-consumed-marker")
    monkeypatch.setattr(operator, "check", lambda *args: None)

    def forbidden(*args):
        pytest.fail("consumed sequence constructed an execution host")

    monkeypatch.setattr(operator, "QualificationHost", forbidden)
    with pytest.raises(ValueError, match="coordinate_attempt_consumed"):
        await operator.execute(settings, declaration)
    assert (root / "sequence-start.json").read_text() == "original-consumed-marker"
    assert not (root / "intent-1.json").exists()


@pytest.mark.asyncio
async def test_observer_caches_unchanged_bytes_and_only_public_receipt(operator):
    guard = operator.HttpGuard(
        SimpleNamespace(ledger=SimpleNamespace(remaining_seconds=lambda *a: 10)), "task:fixture"
    )
    guard.host.settings = Settings()
    row = dict(
        method="POST",
        route="/api/chat",
        request_json="{}",
        request_hash=text_sha256("{}"),
        operation_id="model:fixture",
        started_at="2026-11-09T00:00:00Z",
    )
    guard.admit = lambda request: row
    payload = dict(
        model="fixture",
        done=True,
        done_reason="stop",
        prompt_eval_count=10,
        eval_count=2,
        message=dict(role="assistant", content="", tool_calls=[]),
    )
    raw = json.dumps(payload).encode()
    seen = []

    async def original(transport, request):
        seen.append(request)
        return httpx.Response(200, content=raw, request=request)

    response = await guard.observe(
        original, object(), httpx.Request("POST", "http://127.0.0.1:11434/api/chat", content=b"{}")
    )
    assert len(seen) == 1 and response.content == raw and response.json() == payload
    assert json.loads(row["public_completion_json"]) == payload
    assert not guard.denials


@pytest.mark.parametrize(
    "url,method,headers,body",
    [
        ("http://127.0.0.1:11434/api/pull", "POST", {}, b"{}"),
        ("http://example.org/api/tags", "GET", {}, b""),
        ("http://127.0.0.1:11434/api/tags?x=1", "GET", {}, b""),
        ("http://127.0.0.1:11434/api/tags", "GET", {"authorization": "forbidden"}, b""),
        ("http://127.0.0.1:11434/api/tags", "GET", {}, b"{}"),
        ("http://127.0.0.1:11434/api/show", "POST", {}, b'{"model":"other","verbose":false}'),
    ],
)
def test_guard_refuses_unknown_network_authority_or_model_request(
    operator, monkeypatch, url, method, headers, body
):
    monkeypatch.setattr(operator, "check", lambda *args: None)
    host = SimpleNamespace(
        settings=Settings(),
        declaration=sample_declaration(),
        task=lambda *args: SimpleNamespace(status="running"),
        ledger=SimpleNamespace(remaining_seconds=lambda *args: 10),
    )
    guard = operator.HttpGuard(host, "task:fixture")
    with pytest.raises(ValueError):
        guard.admit(httpx.Request(method, url, headers=headers, content=body))
    assert not guard.requests


def test_audit_journals_enforce_query_only(operator, tmp_path):
    from sqlalchemy import text
    from sqlalchemy.exc import OperationalError

    from research_assistant.storage import Store, migrate

    path = tmp_path / "state.sqlite3"
    migrate(path)
    before = path.read_bytes()
    with operator.read_only_journals():
        with Store(path).transaction() as db:
            assert db.execute(text("PRAGMA query_only")).scalar_one() == 1
            with pytest.raises(OperationalError):
                db.execute(text("CREATE TABLE forbidden (id INTEGER)"))
    assert path.read_bytes() == before
