"""Coverage reader against generated synthetic Fixed artifacts, with mocked HTTP only."""

import importlib.util
import json
import sys
from pathlib import Path

import httpx
import pytest
import pytest_asyncio
from integration.test_fixed_workflow import Counter
from integration.test_fixed_workflow import prepared as prepared

from research_assistant.adapters.model import ModelAdapter
from research_assistant.config import Settings
from research_assistant.contracts import ResearchRequest, canonical_json
from research_assistant.workflow import FixedWorkflow


@pytest.fixture
def inspector():
    path = Path(__file__).resolve().parents[2] / "scripts/inspect_preparation_coverage.py"
    spec = importlib.util.spec_from_file_location("coverage_integration_fixture", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


@pytest_asyncio.fixture
async def saved(prepared):
    data, corpus = prepared
    settings = Settings(data_dir=data, model_tag="fixture-model", expected_model_digest="0" * 64)

    def respond(request):
        if request.url.path == "/api/version":
            body = {"version": "0.40.11"}
        elif request.url.path == "/api/tags":
            body = {"models": [{"name": "fixture-model", "digest": "0" * 64}]}
        elif request.url.path == "/api/show":
            body = {
                "template": "fixture-template",
                "template_source": "gguf_chat_template",
                "capabilities": ["completion"],
                "model_info": {"tokenizer.ggml.model": "gpt2", "qwen3.context_length": 262144},
            }
        else:
            body = {
                "model": "fixture-model",
                "done": True,
                "done_reason": "stop",
                "message": {
                    "role": "assistant",
                    "content": json.dumps(
                        {
                            "completeness": "insufficient",
                            "gaps": ["Synthetic claim-free fixture only."],
                        }
                    ),
                },
                "prompt_eval_count": 100,
                "eval_count": 10,
            }
        return httpx.Response(200, json=body)

    counter = Counter()
    model = ModelAdapter(
        settings, counter=counter, transport=httpx.MockTransport(respond), qualification_mode=True
    )
    service = FixedWorkflow(settings, counter=counter, model=model)
    task = service.create_task(
        ResearchRequest(
            question="Inspect openalex:W1 evaluation methods", corpus_id=corpus.corpus_id
        ),
        "owner:fixture",
    )
    await service.execute(task.task_id, task.owner_id)
    return service.export_bundle(task.task_id, task.owner_id)


@pytest.mark.asyncio
async def test_valid_reader_distinguishes_supplied_evidence_from_claim_free_response(
    saved, inspector, tmp_path, monkeypatch, capsys
):
    result = inspector.inspect_bundle(saved)
    assert result["mentioned_registered_papers"][0]["coverage_stage"] == "supplied_to_model"
    assert result["report"]["citations"] == 0
    assert result["model_abstention_cause"] == "not_established"
    assert result["current_readiness_or_acceptance_granted"] is False
    assert result["original_journal_and_raw_source_authentication"] == "not_performed"
    path = tmp_path / "data/qualifications/supported-comparison-trials" / ("a" * 64) / "bundle.json"
    path.parent.mkdir(parents=True)
    path.write_text(canonical_json(saved))
    relative = path.relative_to(tmp_path).as_posix()
    monkeypatch.setattr(inspector, "workspace", lambda: tmp_path)
    assert (
        inspector.main(["--bundle", relative, "--sha256", inspector.digest(path.read_bytes())]) == 0
    )
    emitted = json.loads(capsys.readouterr().out)
    assert emitted["status"] == "inspected"
    assert "Synthetic claim-free fixture only" not in json.dumps(emitted)

    # A new hash around broken contents cannot turn them into verified evidence.
    broken = saved.model_copy(update={"objects": saved.objects[:-1]})
    path.write_text(canonical_json(broken))
    assert (
        inspector.main(["--bundle", relative, "--sha256", inspector.digest(path.read_bytes())]) == 2
    )


@pytest.mark.asyncio
async def test_missing_checkpoint_is_explicitly_unavailable(saved, inspector):
    no_checkpoint = saved.model_copy(
        update={
            "task": saved.task.model_copy(update={"checkpoint_hash": None}),
            "objects": tuple(o for o in saved.objects if o.digest != saved.task.checkpoint_hash),
        }
    )
    with pytest.raises(ValueError, match="coverage_evidence_missing"):
        inspector.inspect_bundle(no_checkpoint)


@pytest.mark.asyncio
@pytest.mark.parametrize("fault", ["configuration", "prompt", "identity"])
async def test_record_linkage_is_checked_after_portable_hash_layer(
    saved, inspector, monkeypatch, fault
):
    # Isolate the second validation layer; this object is deliberately NOT an authentic bundle.
    report = inspector.verify_bundle(saved)
    monkeypatch.setattr(inspector, "verify_bundle", lambda _: report)
    objects = []
    for obj in saved.objects:
        if obj.digest == saved.task.checkpoint_hash:
            body = json.loads(obj.text)
            if fault == "configuration":
                body["configuration_hash"] = "a" * 64
            elif fault == "prompt":
                body["generated"]["prompt_hash"] = "a" * 64
            else:
                body["generated"]["identity"]["digest"] = "a" * 64
            obj = obj.model_copy(update={"text": inspector.encoded(body)})
        objects.append(obj)
    with pytest.raises(ValueError, match="coverage_record_linkage"):
        inspector.inspect_bundle(saved.model_copy(update={"objects": tuple(objects)}))
