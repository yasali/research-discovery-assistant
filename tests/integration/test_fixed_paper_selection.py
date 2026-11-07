"""Independent synthetic selection cases; no IDs or model outcomes from the failed trial."""

import json

import httpx
import pytest
from integration.test_fixed_workflow import Counter
from test_retrieval import library as library

from research_assistant.adapters.model import ModelAdapter
from research_assistant.config import Settings
from research_assistant.contracts import FixedPaperRequest, ResearchFilters, RootLimits
from research_assistant.tracing import verify_bundle
from research_assistant.workflow import FixedWorkflow


def runner(library):
    data, corpus_id = library
    settings = Settings(
        data_dir=data.resolve(), model_tag="fixture-model", expected_model_digest="0" * 64
    )
    packets = []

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
            packet = json.loads(json.loads(request.content)["messages"][1]["content"])
            packets.append(packet)
            body = {
                "model": "fixture-model",
                "done": True,
                "done_reason": "stop",
                "message": {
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
                            "gaps": ["Synthetic metadata fixture only."],
                        }
                    ),
                },
                "prompt_eval_count": 100,
                "eval_count": 20,
            }
        return httpx.Response(200, json=body)

    counter = Counter()
    model = ModelAdapter(
        settings, counter=counter, transport=httpx.MockTransport(respond), qualification_mode=True
    )
    return FixedWorkflow(settings, counter=counter, model=model), corpus_id, packets


@pytest.mark.asyncio
async def test_explicit_selection_bypasses_ranking_preserves_order_and_original_budget(
    library, monkeypatch
):
    service, corpus, packets = runner(library)
    monkeypatch.setattr(
        service.retriever,
        "search_papers",
        lambda *args, **kwargs: pytest.fail("selection used keyword ranking"),
    )
    request = FixedPaperRequest(
        question="evaluation astronomy", corpus_id=corpus, paper_ids=("openalex:W3", "openalex:W1")
    )
    task = service.create_task(request, "owner:selection")
    report = await service.execute(task.task_id, task.owner_id)
    assert [p["paper_id"] for p in packets[0]["papers"]] == list(request.paper_ids)
    assert {p["paper_id"] for p in packets[0]["passages"]} == set(request.paper_ids)
    bundle = service.export_bundle(task.task_id, task.owner_id)
    assert verify_bundle(bundle) == report and report.citations
    assert bundle.task.request.paper_ids == request.paper_ids
    assert bundle.task.created_at == task.created_at and bundle.task.deadline_at == task.deadline_at
    assert bundle.journal_usage.model_calls == 1 and bundle.journal_usage.tool_attempts == 3
    assert sum(r.operation_id.endswith(":paper-selection") for r in bundle.reservations) == 1
    assert not any(r.retry_of for r in bundle.reservations)


@pytest.mark.asyncio
@pytest.mark.parametrize("fault", ["unknown", "filter", "budget"])
async def test_denied_selection_never_substitutes_or_dispatches_model(library, fault):
    service, corpus, packets = runner(library)
    ids = ("paper:outside-corpus",) if fault == "unknown" else ("openalex:W1",)
    filters = ResearchFilters(year_from=2024) if fault == "filter" else ResearchFilters()
    task = service.create_task(
        FixedPaperRequest(question="evaluation", corpus_id=corpus, paper_ids=ids, filters=filters),
        "owner:selection",
        limits=RootLimits(max_tool_attempts=0) if fault == "budget" else None,
    )
    report = await service.execute(task.task_id, task.owner_id)
    assert not packets and not report.findings and not report.citations
    assert (
        report.error_code
        == {
            "unknown": "unregistered_paper",
            "filter": "selection_filter_conflict",
            "budget": "budget_exhausted",
        }[fault]
    )
    usage = service.ledger.usage(task.task_id, task.owner_id)
    assert usage.model_calls == 0 and usage.tool_attempts == (0 if fault == "budget" else 1)


@pytest.mark.asyncio
async def test_changed_selected_source_blocks_model(library):
    service, corpus, packets = runner(library)
    manifest = service.store.get_manifest(corpus)
    paper = next(p for p in manifest.papers if p.paper_id == "openalex:W1")
    source = next(s for s in manifest.sources if s.source_id == paper.source_ids[0])
    raw = next(
        service.settings.data_dir.glob(f"raw/collection-*/objects/{source.content_hash}.bin")
    )
    raw.write_bytes(b"Changed synthetic source")
    task = service.create_task(
        FixedPaperRequest(question="evaluation", corpus_id=corpus, paper_ids=(paper.paper_id,)),
        "owner:selection",
    )
    report = await service.execute(task.task_id, task.owner_id)
    assert not packets and not report.citations and report.status == "failed"
    assert service.ledger.usage(task.task_id, task.owner_id).model_calls == 0


@pytest.mark.asyncio
async def test_recovery_keeps_selection_root_deadline_and_does_not_repeat_selection(
    library, monkeypatch
):
    service, corpus, packets = runner(library)
    task = service.create_task(
        FixedPaperRequest(
            question="evaluation astronomy",
            corpus_id=corpus,
            paper_ids=("openalex:W3", "openalex:W1"),
        ),
        "owner:selection",
    )
    save = service._save_checkpoint

    class ControlledCrash(BaseException):
        pass

    def crash(checkpoint, owner):
        save(checkpoint, owner)
        if checkpoint.next_stage == "retrieve" and checkpoint.next_paper == 0:
            raise ControlledCrash

    monkeypatch.setattr(service, "_save_checkpoint", crash)
    with pytest.raises(ControlledCrash):
        await service.execute(task.task_id, task.owner_id)
    assert service.ledger.usage(task.task_id, task.owner_id).tool_attempts == 1
    monkeypatch.setattr(service, "_save_checkpoint", save)
    monkeypatch.setattr(
        service.retriever, "select_papers", lambda *a, **k: pytest.fail("repeated selection")
    )
    await service.resume(task.task_id, task.owner_id)
    saved = service.store.get_task(task.task_id, task.owner_id)
    assert saved.task_id == task.task_id and saved.deadline_at == task.deadline_at
    assert saved.request.paper_ids == task.request.paper_ids
    assert [p["paper_id"] for p in packets[0]["papers"]] == list(task.request.paper_ids)
    assert service.ledger.usage(task.task_id, task.owner_id).tool_attempts == 3


@pytest.mark.asyncio
async def test_api_propagates_selection_and_rejects_invalid_constraints(library):
    import asyncio

    from research_assistant.api import LOCAL_OWNER, create_app

    service, corpus, packets = runner(library)
    app = create_app(service.settings, workflow=service)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://localhost"
    ) as client:
        response = await client.post(
            "/api/tasks",
            json={"question": "astronomy", "corpus_id": corpus, "paper_ids": ["openalex:W3"]},
        )
        assert response.status_code == 202
        await asyncio.gather(*list(app.state.jobs.values()))
        task = service.store.get_task(response.json()["task_id"], LOCAL_OWNER)
        assert task.request.paper_ids == ("openalex:W3",)
        assert [p["paper_id"] for p in packets[0]["papers"]] == ["openalex:W3"]
        for fields in [
            {"paper_ids": ["openalex:W1", "openalex:W1"]},
            {"mode": "single", "paper_ids": ["openalex:W1"]},
        ]:
            rejected = await client.post(
                "/api/tasks", json={"question": "evaluation", "corpus_id": corpus, **fields}
            )
            assert rejected.status_code == 422
        assert len(packets) == 1


def test_cli_carries_repeated_explicit_papers(library, monkeypatch, capsys):
    from research_assistant import execution
    from research_assistant.cli import main

    service, corpus, packets = runner(library)
    monkeypatch.setattr(execution, "ResearchWorkflow", lambda settings: service)
    assert (
        main(
            [
                "run",
                "--query",
                "evaluation astronomy",
                "--corpus",
                corpus,
                "--paper",
                "openalex:W3",
                "--paper",
                "openalex:W1",
            ]
        )
        == 0
    )
    report = json.loads(capsys.readouterr().out)
    assert [p["paper_id"] for p in packets[0]["papers"]] == ["openalex:W3", "openalex:W1"]
    task = service.store.get_task(report["task_id"], "local-user")
    assert task.request.paper_ids == ("openalex:W3", "openalex:W1")
