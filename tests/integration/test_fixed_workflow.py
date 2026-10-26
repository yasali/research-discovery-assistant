"""Fixed pipeline checks use controlled responses, never scientific-quality labels."""

import hashlib
import json
from datetime import date, timedelta

import httpx
import pytest
import pytest_asyncio

from research_assistant.acquisition import TopicConfig, collect_metadata
from research_assistant.adapters.model import ModelAdapter
from research_assistant.adapters.sources import SafeFetcher
from research_assistant.budgets import BudgetError
from research_assistant.config import Settings
from research_assistant.contracts import ResearchRequest, RootLimits
from research_assistant.corpus import freeze_collection
from research_assistant.evidence import ByteCounter
from research_assistant.retrieval import build_index
from research_assistant.storage import StorageError
from research_assistant.workflow import FixedWorkflow


class Counter(ByteCounter):
    name = "fixture-counter"
    model_tag = "fixture-model"
    expected_digest = "0" * 64
    profile_hash = "1" * 64
    runtime_version = "0.40.11"
    template_hash = hashlib.sha256(b"fixture-template").hexdigest()

    def validate_assets(self):
        pass


@pytest_asyncio.fixture
async def prepared(tmp_path):
    async def resolver(host):
        return ("93.184.216.34",)

    payload = {
        "meta": {"next_cursor": None},
        "results": [
            {
                "id": "https://openalex.org/W1",
                "title": "Synthetic evaluation methods",
                "abstract_inverted_index": None,
            }
        ],
    }
    state = await collect_metadata(
        TopicConfig(topic="Synthetic", search="evaluation", cutoff_date=date(2026, 10, 26)),
        tmp_path / "raw",
        limit=1,
        fetcher=SafeFetcher(
            transport=httpx.MockTransport(lambda req: httpx.Response(200, json=payload)),
            resolver=resolver,
        ),
    )
    corpus = freeze_collection(tmp_path, state.collection_id)
    build_index(tmp_path, corpus.corpus_id)
    return tmp_path, corpus


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "outcome",
    [
        "partial",
        "bad_citation",
        "empty",
        "no_capacity",
        "no_tools",
        "late_cancel",
        "source_change",
        "overrun",
        "deadline",
        "unknown_usage",
    ],
)
async def test_fixed_pipeline_returns_honest_report_and_owned_hashes(prepared, outcome):
    data, corpus = prepared
    settings = Settings(data_dir=data, model_tag="fixture-model", expected_model_digest="0" * 64)
    chats = []

    def respond(req):
        path = req.url.path
        if path == "/api/version":
            body = {"version": "0.40.11"}
        elif path == "/api/tags":
            body = {"models": [{"name": "fixture-model", "digest": "0" * 64}]}
        elif path == "/api/show":
            body = {
                "template": "fixture-template",
                "template_source": "gguf_chat_template",
                "capabilities": ["completion"],
                "model_info": {"tokenizer.ggml.model": "gpt2", "qwen3.context_length": 262144},
            }
        else:
            chats.append(req)
            packet = json.loads(json.loads(req.content)["messages"][1]["content"])
            key = packet["passages"][0]["passage_id"] if outcome != "bad_citation" else "fabricated"
            content = {
                "completeness": "partial",
                "findings": [
                    {
                        "claim": "The supplied title is synthetic evaluation metadata.",
                        "evidence_ids": [key],
                        "level": "metadata",
                    }
                ],
                "gaps": ["No full-text methods supplied."],
            }
            if outcome == "late_cancel":
                service.store.transition_task(task.task_id, "owner:1", "cancelled")
            if outcome == "source_change":
                raw = next((data / "raw").glob("collection-*/objects/*.bin"))
                raw.write_bytes(b"changed")
            if outcome == "deadline":
                service.ledger.clock = lambda: task.deadline_at + timedelta(seconds=1)
            body = {
                "model": "fixture-model",
                "done": True,
                "done_reason": "stop",
                "message": {"role": "assistant", "content": json.dumps(content)},
                "prompt_eval_count": len(req.content) + 513 if outcome == "overrun" else 100,
                "eval_count": 40,
            }
            if outcome == "unknown_usage":
                body.pop("eval_count")
        return httpx.Response(200, json=body)

    counter = Counter()
    model = ModelAdapter(
        settings, counter=counter, transport=httpx.MockTransport(respond), qualification_mode=True
    )
    service = FixedWorkflow(settings, counter=counter, model=model)
    request = ResearchRequest(
        question="unmatchableword" if outcome == "empty" else "evaluation methods",
        corpus_id=corpus.corpus_id,
    )
    task = service.create_task(
        request,
        "owner:1",
        limits=(
            RootLimits(max_model_calls=0)
            if outcome == "no_capacity"
            else RootLimits(max_tool_attempts=0)
            if outcome == "no_tools"
            else None
        ),
    )
    if outcome == "late_cancel":
        with pytest.raises(BudgetError, match="task_inactive"):
            await service.execute(task.task_id, "owner:1")
        assert service.store.get_task(task.task_id, "owner:1").status == "cancelled"
        with pytest.raises(StorageError, match="report_unavailable"):
            service.read_report(task.task_id, "owner:1")
        return
    report = await service.execute(task.task_id, "owner:1")
    assert report.status == ("failed" if outcome in {"source_change", "overrun"} else "partial")
    assert report.gaps
    assert report.semantic_review == "unreviewed"
    assert len(chats) == (0 if outcome in {"empty", "no_capacity", "no_tools"} else 1)
    if outcome == "partial":
        assert report.findings and report.citations
    if outcome == "bad_citation":
        assert not report.findings and report.error_code == "unsupplied_citation"
    if outcome == "no_capacity":
        assert not report.findings and report.error_code == "budget_exhausted"
    if outcome == "deadline":
        assert not report.findings and report.error_code == "deadline_exhausted"
    if outcome == "unknown_usage":
        assert not report.findings and report.error_code == "model_usage_unavailable"
        assert service.ledger.usage(task.task_id, "owner:1").unresolved == 1
    saved = service.read_report(task.task_id, "owner:1")
    assert saved == report
    with pytest.raises(StorageError, match="task_unavailable"):
        service.read_report(task.task_id, "other-owner")
    with pytest.raises(StorageError, match="task_already_started"):
        await service.execute(task.task_id, "owner:1")
    root = service.store.get_task(task.task_id, "owner:1")
    assert root.report_hash and root.manifest_hash
    assert service.ledger.usage(task.task_id, "owner:1").model_calls == len(chats)
    if outcome == "partial":
        for path in (service.directory(task.task_id) / "objects").glob("*.json"):
            original = path.read_bytes()
            path.write_bytes(original + b" ")
            with pytest.raises(StorageError, match="artifact_integrity"):
                service.read_report(task.task_id, "owner:1")
            path.write_bytes(original)
        assert service.read_report(task.task_id, "owner:1") == report
