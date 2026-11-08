"""Synthetic reserved selected-Fixed pipeline; no actual native/model acceptance."""

import importlib.util
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest
from integration.test_fixed_workflow import Counter
from integration.test_fixed_workflow import prepared as prepared
from test_agent_readiness import response_for

from research_assistant.code_identity import lock_hash, package_hash
from research_assistant.comparison_admission import fixed_binding_hash
from research_assistant.config import Settings
from research_assistant.contracts import (
    FixedPaperRequest,
    ModelIdentity,
    canonical_json,
    text_sha256,
)
from research_assistant.retrieval import _checked_index
from research_assistant.single_readiness import single_settings_hash
from research_assistant.tracing import verify_bundle

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def operator():
    spec = importlib.util.spec_from_file_location(
        "selected_trials_pipeline_fixture", ROOT / "scripts/selected_preparation_trials.py"
    )
    m = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = m
    spec.loader.exec_module(m)
    return m


@pytest.fixture
def selected(operator, prepared, monkeypatch):
    m = operator
    data, corpus = prepared
    counter = Counter()
    calls = []
    changes = {"blocked": False, "fault": None}
    settings = Settings(
        data_dir=data.resolve(),
        model_tag=counter.model_tag,
        expected_model_digest=counter.expected_digest,
    )
    request = FixedPaperRequest(
        question="Synthetic evaluation", corpus_id=corpus.corpus_id, paper_ids=("openalex:W1",)
    )
    scope = m.SelectedFixedScope(
        schema_version="selected-fixed-trial-scope-v1",
        arm=m.ARMS[0],
        protocol_sha256="a" * 64,
        attempt_id="a" * 32,
        request_hash=text_sha256(canonical_json(request)),
        code_hash=package_hash(),
        lock_hash=lock_hash(),
        settings_hash=single_settings_hash(settings),
        corpus_hash=text_sha256(canonical_json(corpus)),
        index_hash=_checked_index(data, corpus.corpus_id).index_hash,
        binding_hash=fixed_binding_hash(),
        profile_hash=counter.profile_hash,
    )
    identity = ModelIdentity(
        model_tag=counter.model_tag,
        digest=counter.expected_digest,
        runtime_version=counter.runtime_version,
        template_hash=counter.template_hash,
        template_source="gguf_chat_template",
        context_tokens=262144,
        tokenizer_model="gpt2",
    )

    def require():
        if changes["blocked"]:
            raise m.ComparisonAdmissionError("synthetic_frozen_input_changed")

    frozen = SimpleNamespace(
        run=SimpleNamespace(
            settings=settings, fixed_scope=scope, model_identity=identity, agents=()
        ),
        protocol=SimpleNamespace(fixed_request=request),
        require=require,
    )

    def serve(req):
        body = response_for(req.url.path)
        if req.url.path == "/api/show" and changes["fault"] == "changed":
            changes["blocked"] = True
        if req.url.path == "/api/chat":
            wire = json.loads(req.content)
            calls.append(wire)
            if changes["fault"] == "unknown":
                return httpx.Response(503, json={"error": "synthetic"})
            if changes["fault"] == "cancelled":
                raise m.asyncio.CancelledError
            packet = json.loads(wire["messages"][1]["content"])
            body.update(prompt_eval_count=100, eval_count=20)
            body["message"] = {
                "role": "assistant",
                "content": json.dumps(
                    {
                        "completeness": "partial",
                        "findings": [
                            {
                                "claim": "Synthetic metadata only",
                                "evidence_ids": [packet["passages"][0]["passage_id"]],
                                "level": "metadata",
                            }
                        ],
                        "gaps": ["Synthetic fixture only"],
                    }
                ),
            }
        if req.url.path == "/api/chat" and changes["fault"] == "private":
            body["message"]["thinking"] = "Synthetic private field, excluded from retained output"
        return httpx.Response(200, json=body)

    runner = m.SelectedFixedRunner(frozen, counter, httpx.MockTransport(serve))
    monkeypatch.setattr(m, "workspace", lambda: data.resolve())
    return SimpleNamespace(
        m=m, runner=runner, frozen=frozen, calls=calls, changes=changes, request=request
    )


@pytest.mark.asyncio
async def test_selected_pipeline_is_owned_reserved_and_cannot_qualify_as_actual(selected):
    c = selected
    trial = await c.m.run_trial(c.frozen, c.runner)
    bundle = c.m.checked_record(
        c.m.PortableRunBundle, c.m.read_bound(c.m.workspace(), trial.bundle, 16777216)
    )
    report = verify_bundle(bundle)
    assert report.citations and len(c.calls) == 1
    observations = list(
        c.m.trial_directory(c.runner.settings, c.runner.scope).glob("model-observations/*.json")
    )
    assert len(observations) == 1
    observed = json.loads(observations[0].read_text())
    assert observed["reported_counts"] == {"prompt_eval_count": 100, "eval_count": 20}
    assert observed["evidence_kind"] == "fixture"
    assert c.calls[0]["options"]["num_predict"] == 2048
    assert bundle.task.request == c.request and bundle.task.owner_id == c.m.OWNER
    assert bundle.task.deadline_at - bundle.task.created_at == c.m.timedelta(seconds=120)
    assert bundle.journal_usage.model_calls == 1 and bundle.journal_usage.tool_attempts == 2
    assert any(r.operation_id.endswith(":paper-selection") for r in bundle.reservations)
    assert all(r.state == "settled" and r.retry_of is None for r in bundle.reservations)
    provenance = c.runner.read_provenance(bundle.task.task_id, bundle.task.owner_id)
    assert "supported_comparison_root" not in provenance.host_runtime
    assert "selected_preparation_root" in provenance.host_runtime
    with pytest.raises(ValueError, match="selected_actual_trial_required"):
        c.m.verify_trial(c.runner, trial)
    with pytest.raises(ValueError, match="consumed"):
        await c.m.run_trial(c.frozen, c.runner)
    assert len(c.calls) == 1
    with pytest.raises(ValueError, match="resume_forbidden"):
        await c.runner.resume(bundle.task.task_id, bundle.task.owner_id)


@pytest.mark.asyncio
@pytest.mark.parametrize("fault", ["changed", "unknown", "cancelled", "private"])
async def test_changed_or_uncertain_request_never_retries_or_resets_root(selected, fault):
    c = selected
    c.changes["fault"] = fault
    await c.m.run_trial(c.frozen, c.runner)
    task = c.runner.store.get_task(c.runner.root_binding.root_id, c.m.OWNER)
    usage = c.runner.ledger.usage(task.task_id, task.owner_id)
    assert len(c.calls) == (0 if fault == "changed" else 1)
    assert usage.model_calls == 1
    assert task.deadline_at == task.created_at + c.m.timedelta(seconds=120)
    assert task.status in {"failed", "partial", "cancelled"}
    if fault == "unknown":
        assert usage.unresolved == 1
    if fault == "private":
        observations = list(
            c.m.trial_directory(c.runner.settings, c.runner.scope).glob("model-observations/*.json")
        )
        assert len(observations) == 1
        assert "thinking" not in json.loads(observations[0].read_text())["public_message"]
        assert usage.input_tokens == 100 and usage.output_tokens == 20 and usage.unresolved == 0
    with pytest.raises(ValueError):
        await c.m.run_trial(c.frozen, c.runner)
    assert len(c.calls) <= 1


@pytest.mark.asyncio
async def test_changed_original_intent_blocks_next_tool_before_reservation(selected):
    c = selected
    task = c.runner.create_bound_task()
    c.runner.store.transition_task(task.task_id, task.owner_id, "running")
    intent = c.m.trial_directory(c.runner.settings, c.runner.scope) / "intent.json"
    intent.write_text("{}")
    actions = []
    with pytest.raises(ValueError):
        await c.runner._tool(task, "synthetic-next-tool", lambda: actions.append(True), [])
    assert not actions
    usage = c.runner.ledger.usage(task.task_id, task.owner_id)
    assert usage.tool_attempts == 0 and usage.model_calls == 0
