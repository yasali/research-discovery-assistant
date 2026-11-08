"""Offline policy proposal fixtures; no generation, qualification or semantic acceptance."""

import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
import pytest_asyncio
from integration.test_fixed_workflow import prepared as prepared
from integration.test_selected_trial_pipeline import operator as operator
from integration.test_selected_trial_pipeline import selected as selected

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts/prepare_fixed_policy_proposal.py"


@pytest.fixture
def proposer():
    spec = importlib.util.spec_from_file_location("fixed_policy_proposal_fixture", SCRIPT)
    m = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = m
    spec.loader.exec_module(m)
    return m


@pytest_asyncio.fixture
async def proposal_input(selected, proposer):
    c = selected
    m = proposer
    trial = await c.m.run_trial(c.frozen, c.runner)
    bundle = c.m.checked_record(
        c.m.PortableRunBundle, c.m.read_bound(c.m.workspace(), trial.bundle, 16777216)
    )
    view = m.REVIEW["inspect_bundle"](bundle)
    p = view["supplied_passages"][0]
    reference = m.ComparisonReference(
        path="data/qualifications/selected-preparation-trials/" + "a" * 64 + "/bundle.json",
        sha256="b" * 64,
    )
    draft = m.REVIEW["ReviewDraft"].model_validate_json(
        m.encoded(
            {
                "schema_version": "selected-report-review-draft-v1",
                "origin": "agent_authored_review",
                "state": "agent_draft_unreviewed",
                "author": "Synthetic coding agent",
                "bundle": reference.model_dump(),
                "finding": {
                    "claim": "Synthetic metadata only",
                    "evidence_ids": [p["passage_id"]],
                    "level": p["evidence_level"],
                },
                "quotes": [
                    {
                        "passage_id": p["passage_id"],
                        "text": p["text"],
                        "sha256": m.text_sha256(p["text"]),
                    }
                ],
            }
        )
    )
    context = m.ComparisonReference(path="docs/source-review.md", sha256="c" * 64)
    draft_ref = m.ComparisonReference(
        path="experiments/synthetic/v1/draft.json",
        sha256=m.digest(m.canonical_json(draft).encode()),
    )
    approval = m.ContinuationReceipt(
        schema_version="fixed-policy-continuation-v1",
        user_message="approve and continue",
        context=context,
        draft=draft_ref,
        source_quote_hashes=tuple(q.sha256 for q in draft.quotes),
        scope="offline_proposal_preparation",
        semantic_verdict="not_explicitly_stated",
        generation_authorized=False,
    )
    basis = m.ProposalBasis(
        schema_version="fixed-policy-basis-v1",
        bundle=reference,
        draft=draft_ref,
        context=context,
        approval=m.ComparisonReference(
            path="experiments/synthetic/v1/continuation.json",
            sha256=m.digest(m.canonical_json(approval).encode()),
        ),
        counter_profile=m.ComparisonReference(path="configs/model-profile.json", sha256="d" * 64),
        settings=c.runner.settings,
        code_hash=m.package_hash(),
        lock_hash=m.lock_hash(),
    )
    return SimpleNamespace(
        m=m,
        basis=basis,
        approval=approval,
        bundle=bundle,
        draft=draft,
        counter=c.runner.counter,
        c=c,
    )


@pytest.mark.asyncio
async def test_only_system_content_changes_and_current_contract_rejects_candidate(proposal_input):
    c = proposal_input
    r = c.m.prepare_proposal(c.basis, c.approval, c.bundle, c.draft, c.counter)
    assert r["changed_paths"] == ["messages.0.content"]
    assert r["control_wire"] == c.m.REVIEW["records"](c.bundle)[2].wire_json
    assert r["current_packet_contract_rejects_candidate"] is True
    assert r["generation_authorized"] is False and r["semantic_verdict"] == "not_explicitly_stated"
    assert r["candidate_qualified"] is False and r["new_execution_performed"] is False
    assert len(c.c.calls) == 1
    assert c.draft.finding.claim not in c.m.POLICY_ADDITION
    assert all(q.text not in c.m.POLICY_ADDITION for q in c.draft.quotes)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "fault",
    [
        "quote",
        "scope",
        "semantic",
        "generation",
        "profile",
        "count",
        "budget",
        "model",
        "context",
        "code",
    ],
)
async def test_scope_or_counter_drift_cannot_become_an_executable_proposal(
    proposal_input, monkeypatch, fault
):
    c = proposal_input
    m = c.m
    basis = c.basis
    approval = c.approval
    counter = c.counter
    draft = c.draft
    if fault == "quote":
        approval = approval.model_copy(update={"source_quote_hashes": ("0" * 64,)})
    elif fault == "scope":
        approval = approval.model_copy(update={"scope": "live_experiment"})
    elif fault == "semantic":
        approval = approval.model_copy(update={"semantic_verdict": "supported"})
    elif fault == "generation":
        approval = approval.model_copy(update={"generation_authorized": True})
    elif fault == "profile":
        monkeypatch.setattr(counter, "profile_hash", "0" * 64)
    elif fault == "count":
        monkeypatch.setattr(counter, "count", lambda wire: 1)
    elif fault == "budget":
        original = counter.count
        monkeypatch.setattr(
            counter,
            "count",
            lambda wire: original(wire) if m.POLICY_ADDITION not in wire else 25000,
        )
    elif fault == "model":
        basis = basis.model_copy(
            update={"settings": basis.settings.model_copy(update={"model_tag": "different"})}
        )
    elif fault == "context":
        approval = approval.model_copy(
            update={"context": m.ComparisonReference(path="docs/other.md", sha256="0" * 64)}
        )
    else:
        monkeypatch.setattr(m, "package_hash", lambda: "0" * 64)
    with pytest.raises((ValueError, RuntimeError)):
        m.prepare_proposal(basis, approval, c.bundle, draft, counter)
    assert len(c.c.calls) == 1


@pytest.mark.asyncio
async def test_extra_execution_fields_and_coerced_records_are_denied(proposal_input):
    c = proposal_input
    m = c.m
    body = c.basis.model_dump(mode="json")
    body["attempt_id"] = "0" * 32
    with pytest.raises(ValueError):
        m.checked_record(m.ProposalBasis, m.encoded(body).encode())
    body = c.approval.model_dump(mode="json")
    body["user_message"] = " approve and continue "
    with pytest.raises(ValueError):
        m.checked_record(m.ContinuationReceipt, m.encoded(body).encode())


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
n=runpy.run_path('scripts/prepare_fixed_policy_proposal.py')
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
@pytest.mark.parametrize(
    "fault", ["user", "schema", "options", "system", "noncanonical", "extra-field"]
)
async def test_control_cannot_hide_other_changed_variables(proposal_input, fault):
    c = proposal_input
    m = c.m
    packet = m.REVIEW["records"](c.bundle)[2]
    body = m.decode(packet.wire_json.encode())
    if fault == "user":
        body["messages"][1]["role"] = "assistant"
    elif fault == "schema":
        body["format"] = {"type": "object"}
    elif fault == "options":
        body["options"]["num_predict"] = 4000
    elif fault == "system":
        body["messages"][0]["content"] = "Different policy"
    elif fault == "extra-field":
        body["tools"] = []
    raw = m.encoded(body) + (" " if fault == "noncanonical" else "")
    with pytest.raises(ValueError):
        m.paired_wires(raw)


@pytest.mark.asyncio
async def test_single_field_delta_is_exact_and_source_content_is_not_modified(proposal_input):
    c = proposal_input
    m = c.m
    packet = m.REVIEW["records"](c.bundle)[2]
    candidate, paths = m.paired_wires(packet.wire_json)
    control = m.decode(packet.wire_json.encode())
    changed = m.decode(candidate.encode())
    assert paths == ["messages.0.content"]
    assert changed["messages"][1] == control["messages"][1]
    assert (
        changed["messages"][0]["content"] == control["messages"][0]["content"] + m.POLICY_ADDITION
    )
    for name in ["model", "format", "options", "think", "stream"]:
        assert changed[name] == control[name]
