"""Passive source-review fixtures; quotes/schema checks never confer semantic acceptance."""

import importlib.util
import json
import sys
from pathlib import Path

import pytest
import pytest_asyncio
from integration.test_fixed_workflow import prepared as prepared
from integration.test_selected_trial_pipeline import operator as operator
from integration.test_selected_trial_pipeline import selected as selected

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts/inspect_selected_report.py"


@pytest.fixture
def inspector():
    spec = importlib.util.spec_from_file_location("selected_report_review_fixture", SCRIPT)
    m = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = m
    spec.loader.exec_module(m)
    return m


@pytest_asyncio.fixture
async def reviewed_input(selected, inspector):
    c = selected
    trial = await c.m.run_trial(c.frozen, c.runner)
    bundle = c.m.checked_record(
        c.m.PortableRunBundle, c.m.read_bound(c.m.workspace(), trial.bundle, 16777216)
    )
    view = inspector.inspect_bundle(bundle)
    return c, inspector, bundle, view


@pytest.mark.asyncio
async def test_exact_model_context_and_output_are_available_without_new_execution(reviewed_input):
    c, m, bundle, view = reviewed_input
    assert view["selected_paper_ids"] == list(c.request.paper_ids)
    assert view["question"] == c.request.question
    assert view["supplied_passages"] and view["public_model_output"]["findings"]
    assert view["original_journal_and_raw_source_authentication"] == "not_performed"
    assert (
        view["semantic_review"] == "not_performed"
        and view["readiness_or_acceptance_granted"] is False
    )
    assert len(c.calls) == 1


def draft_for(m, view):
    p = view["supplied_passages"][0]
    quote = p["text"][:40]
    return {
        "schema_version": "selected-report-review-draft-v1",
        "origin": "agent_authored_review",
        "state": "agent_draft_unreviewed",
        "author": "Synthetic coding agent",
        "bundle": {
            "path": "data/qualifications/selected-preparation-trials/" + "a" * 64 + "/bundle.json",
            "sha256": "b" * 64,
        },
        "finding": {
            "claim": "Synthetic metadata claim",
            "evidence_ids": [p["passage_id"]],
            "level": p["evidence_level"],
            "qualifiers": [],
            "uncertainty": None,
        },
        "quotes": [{"passage_id": p["passage_id"], "text": quote, "sha256": m.text_sha256(quote)}],
    }


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "fault", ["quote", "hash", "id", "level", "duplicate", "authority", "coercion", "bundle"]
)
async def test_draft_tampering_cannot_grant_unsupported_scope_or_acceptance(reviewed_input, fault):
    c, m, bundle, view = reviewed_input
    body = draft_for(m, view)
    reference = m.ComparisonReference.model_validate(body["bundle"])
    raw = m.encoded(body).encode()
    draft = m.checked_record(m.ReviewDraft, raw)
    m.check_draft(bundle, reference, draft)
    if fault == "quote":
        body["quotes"][0]["text"] = "Absent source words"
        body["quotes"][0]["sha256"] = m.text_sha256("Absent source words")
    elif fault == "hash":
        body["quotes"][0]["sha256"] = "0" * 64
    elif fault == "id":
        body["finding"]["evidence_ids"] = ["passage:unsupplied"]
        body["quotes"][0]["passage_id"] = "passage:unsupplied"
    elif fault == "level":
        body["finding"]["level"] = "full_text"
    elif fault == "duplicate":
        body["quotes"].append(body["quotes"][0])
    elif fault == "authority":
        body["human_approved"] = True
    elif fault == "coercion":
        body["author"] = " Synthetic coding agent "
    else:
        body["bundle"]["sha256"] = "0" * 64
    raw = m.encoded(body).encode()
    with pytest.raises((ValueError, RuntimeError)):
        draft = m.checked_record(m.ReviewDraft, raw)
        m.check_draft(bundle, reference, draft)
    assert len(c.calls) == 1


@pytest.mark.asyncio
async def test_structurally_valid_claim_is_still_semantically_unreviewed(reviewed_input):
    _, m, bundle, view = reviewed_input
    body = draft_for(m, view)
    body["finding"]["claim"] = (
        "Unsupported invented conclusion, used only to test separation of checks"
    )
    draft = m.checked_record(m.ReviewDraft, m.encoded(body).encode())
    result = m.check_draft(bundle, m.ComparisonReference.model_validate(body["bundle"]), draft)
    assert result["structural_and_exact_quote_checks"] == "passed"
    assert result["semantic_review"] == "not_performed" and result["actual_model_evidence"] is False
    assert result["readiness_or_acceptance_granted"] is False


@pytest.mark.asyncio
async def test_cli_hash_and_namespace_checks_before_database_or_network(
    reviewed_input, tmp_path, monkeypatch, capsys
):
    _, m, bundle, _ = reviewed_input
    relative = "data/qualifications/selected-preparation-trials/" + "a" * 64 + "/bundle.json"
    p = tmp_path / relative
    p.parent.mkdir(parents=True)
    p.write_text(m.canonical_json(bundle))
    monkeypatch.setattr(m, "workspace", lambda: tmp_path)
    assert m.main(["--bundle", relative, "--sha256", m.digest(p.read_bytes())]) == 0
    assert json.loads(capsys.readouterr().out)["status"] == "inspected"
    assert m.main(["--bundle", relative, "--sha256", "0" * 64]) == 2
    assert m.main(["--bundle", "../" + relative, "--sha256", m.digest(p.read_bytes())]) == 2
    assert (
        m.main(
            ["--bundle", relative, "--sha256", m.digest(p.read_bytes()), "--draft", "draft.json"]
        )
        == 2
    )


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
n=runpy.run_path('scripts/inspect_selected_report.py')
try:n['main'](['--help'])
except SystemExit as e:assert e.code==0
else:raise AssertionError('help')
assert not effects
"""
    r = subprocess.run(
        [sys.executable, "-I", "-B", "-c", code], cwd=ROOT, capture_output=True, text=True
    )
    assert r.returncode == 0, r.stderr


@pytest.mark.asyncio
@pytest.mark.parametrize("fault", ["duplicate-json", "human-state", "model-origin"])
async def test_draft_cannot_encode_implicit_review_or_duplicate_fields(reviewed_input, fault):
    _, m, _, view = reviewed_input
    body = draft_for(m, view)
    if fault == "human-state":
        body["state"] = "human_reviewed"
    elif fault == "model-origin":
        body["origin"] = "actual_local_model"
    raw = m.encoded(body).encode()
    if fault == "duplicate-json":
        raw = b'{"author":"Synthetic coding agent",' + raw[1:]
    with pytest.raises(ValueError):
        m.checked_record(m.ReviewDraft, raw)


@pytest.mark.asyncio
async def test_cli_rejects_symlinks_even_with_correct_hash(
    reviewed_input, tmp_path, monkeypatch, capsys
):
    _, m, bundle, _ = reviewed_input
    relative = "data/qualifications/selected-preparation-trials/" + "a" * 64 + "/bundle.json"
    target = tmp_path / "source.json"
    target.write_text(m.canonical_json(bundle))
    path = tmp_path / relative
    path.parent.mkdir(parents=True)
    path.symlink_to(target)
    monkeypatch.setattr(m, "workspace", lambda: tmp_path)
    assert m.main(["--bundle", relative, "--sha256", m.digest(target.read_bytes())]) == 2
    assert json.loads(capsys.readouterr().out)["error"] == "comparison_reference_path"


@pytest.mark.asyncio
async def test_context_linkage_cannot_be_replaced_by_a_different_request(reviewed_input):
    _, m, bundle, _ = reviewed_input
    task = bundle.task.model_copy(
        update={"request": bundle.task.request.model_copy(update={"question": "Changed request"})}
    )
    with pytest.raises((ValueError, RuntimeError)):
        m.inspect_bundle(bundle.model_copy(update={"task": task}))
