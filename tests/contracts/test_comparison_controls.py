"""Comparison output controls over fixture HTTP, never actual-model acceptance."""

import json

import httpx
import pytest
from integration.test_fixed_workflow import Counter
from integration.test_fixed_workflow import prepared as prepared
from test_agent_readiness import response_for

from research_assistant.adapters.model import ModelAdapter
from research_assistant.api import create_app
from research_assistant.cli import parser
from research_assistant.config import Settings
from research_assistant.contracts import ResearchRequest, RootLimits, canonical_json, text_sha256
from research_assistant.corpus import source_reader
from research_assistant.evidence import pack_evidence
from research_assistant.storage import StorageError
from research_assistant.workflow import FixedWorkflow


class Crash(BaseException):
    pass


def fixture_workflow(prepared, cap=None):
    data, corpus = prepared
    settings = Settings(data_dir=data, model_tag="fixture-model", expected_model_digest="0" * 64)
    chats = []
    drift = []

    def serve(request):
        raw = response_for(request.url.path)
        if request.url.path == "/api/chat":
            chats.append(json.loads(request.content))
            if drift:
                drift[0]()
            raw.update(prompt_eval_count=100, eval_count=20)
            raw["message"] = {
                "role": "assistant",
                "content": json.dumps({"completeness": "insufficient", "gaps": ["Fixture only."]}),
            }
        return httpx.Response(200, json=raw)

    counter = Counter()
    model = ModelAdapter(
        settings, counter=counter, transport=httpx.MockTransport(serve), qualification_mode=True
    )
    runner = FixedWorkflow(settings, counter=counter, model=model, comparison_output_limit=cap)
    return runner, corpus, chats, drift


@pytest.mark.parametrize("cap", [True, 0, -1, 513, 4000, "512"])
def test_comparison_cap_is_strict_and_constructor_is_passive(tmp_path, cap):
    data = tmp_path / "absent"
    with pytest.raises(ValueError, match="invalid_comparison_output_limit"):
        FixedWorkflow(Settings(data_dir=data), comparison_output_limit=cap)
    assert not data.exists()


def test_valid_comparison_construction_does_not_provision(tmp_path):
    data = tmp_path / "absent"
    FixedWorkflow(Settings(data_dir=data), comparison_output_limit=512)
    assert not data.exists()


@pytest.mark.asyncio
async def test_default_configuration_bytes_remain_and_comparison_cap_is_root_bound(prepared):
    default, corpus, _, _ = fixture_workflow(prepared)
    compare, _, _, _ = fixture_workflow(prepared, 512)
    request = ResearchRequest(question="evaluation", corpus_id=corpus.corpus_id)
    a = default.create_task(request, "owner:1")
    b = compare.create_task(request, "owner:1")
    assert a.configuration_hash == text_sha256(
        default.settings.model_dump_json() + canonical_json(a.limits)
    )
    assert b.configuration_hash != a.configuration_hash and a.limits == b.limits == RootLimits()
    assert b.execution_context.configuration_hash == b.configuration_hash
    assert (b.deadline_at - b.created_at).total_seconds() == 120


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "cap,ceiling,expected", [(None, 4000, 4000), (512, 4000, 512), (512, 256, 256)]
)
async def test_actual_wire_packet_provenance_and_ledger_keep_the_selected_cap(
    prepared, cap, ceiling, expected
):
    runner, corpus, chats, _ = fixture_workflow(prepared, cap)
    task = runner.create_task(
        ResearchRequest(question="evaluation", corpus_id=corpus.corpus_id),
        "owner:1",
        limits=RootLimits(max_output_tokens=ceiling),
    )
    report = await runner.execute(task.task_id, task.owner_id)
    assert report.status == "partial" and report.error_code is None
    assert len(chats) == 1 and chats[0]["options"]["num_predict"] == expected
    provenance = runner.read_provenance(task.task_id, task.owner_id)
    assert provenance.model_options["num_predict"] == expected
    bundle = runner.export_bundle(task.task_id, task.owner_id)
    model = next(r for r in bundle.reservations if r.kind == "model")
    assert model.output_reserved == expected and model.actual_output == 20
    assert bundle.task.limits.max_output_tokens == ceiling and bundle.journal_usage.unresolved == 0
    assert FixedWorkflow(runner.settings).read_report(task.task_id, task.owner_id) == report


@pytest.mark.asyncio
@pytest.mark.parametrize("created_cap,executing_cap", [(None, 512), (512, None)])
async def test_wrong_cap_cannot_claim_a_queued_root(prepared, created_cap, executing_cap):
    original, corpus, _, _ = fixture_workflow(prepared, created_cap)
    wrong, _, chats, _ = fixture_workflow(prepared, executing_cap)
    task = original.create_task(
        ResearchRequest(question="evaluation", corpus_id=corpus.corpus_id), "owner:1"
    )
    with pytest.raises(StorageError, match="checkpoint_incompatible"):
        await wrong.execute(task.task_id, task.owner_id)
    assert wrong.store.get_task(task.task_id, task.owner_id) == task and not chats
    assert wrong.ledger.usage(task.task_id, task.owner_id).model_calls == 0


async def interrupted(prepared, monkeypatch, *, forged=False):
    runner, corpus, chats, _ = fixture_workflow(prepared, 512)
    task = runner.create_task(
        ResearchRequest(question="evaluation", corpus_id=corpus.corpus_id), "owner:1"
    )
    save = runner._save_checkpoint

    def stop(checkpoint, owner):
        if checkpoint.next_stage == "generate":
            if forged:
                old = checkpoint.packet
                packet = pack_evidence(
                    old.request,
                    corpus,
                    producer_id=old.producer_id,
                    paper_ids=tuple(p.paper_id for p in old.papers),
                    candidate_ids=old.candidate_ids,
                    read_passage=lambda key: runner.store.get_passage(
                        corpus.corpus_id, key, source_reader(runner.settings.data_dir, corpus)
                    ),
                    model_tag=old.model_tag,
                    input_limit=old.input_limit,
                    output_limit=4000,
                    counter=runner.counter,
                )
                checkpoint = checkpoint.model_copy(update={"packet": packet})
            save(checkpoint, owner)
            raise Crash()
        save(checkpoint, owner)

    monkeypatch.setattr(runner, "_save_checkpoint", stop)
    with pytest.raises(Crash):
        await runner.execute(task.task_id, task.owner_id)
    return runner, task, chats


@pytest.mark.asyncio
async def test_resume_requires_same_cap_and_reuses_saved_search_and_packet(prepared, monkeypatch):
    runner, original, chats = await interrupted(prepared, monkeypatch)
    before = runner.ledger.usage(original.task_id, original.owner_id)
    wrong = FixedWorkflow(runner.settings, counter=runner.counter, model=runner.model)
    for method in [wrong.validate_resume, wrong._resume_context]:
        with pytest.raises(StorageError, match="checkpoint_incompatible"):
            method(original.task_id, original.owner_id)
    assert not chats and runner.ledger.usage(original.task_id, original.owner_id) == before
    correct = FixedWorkflow(
        runner.settings, counter=runner.counter, model=runner.model, comparison_output_limit=512
    )
    report = await correct.resume(original.task_id, original.owner_id)
    after = correct.store.get_task(original.task_id, original.owner_id)
    assert report.error_code is None and len(chats) == 1
    assert after.deadline_at == original.deadline_at and after.limits == original.limits
    assert (
        correct.ledger.usage(original.task_id, original.owner_id).tool_attempts
        == before.tool_attempts
    )


@pytest.mark.asyncio
async def test_rehashed_checkpoint_cannot_raise_the_bound_cap(prepared, monkeypatch):
    runner, task, chats = await interrupted(prepared, monkeypatch, forged=True)
    before = runner.ledger.usage(task.task_id, task.owner_id)
    correct = FixedWorkflow(
        runner.settings, counter=runner.counter, model=runner.model, comparison_output_limit=512
    )
    with pytest.raises(StorageError, match="checkpoint_incompatible"):
        correct.validate_resume(task.task_id, task.owner_id)
    assert not chats and correct.ledger.usage(task.task_id, task.owner_id) == before


@pytest.mark.asyncio
@pytest.mark.parametrize("when", ["before_generation", "after_response"])
async def test_configuration_drift_cannot_dispatch_or_publish_and_keeps_usage(
    prepared, monkeypatch, when
):
    runner, corpus, chats, drift = fixture_workflow(prepared, 512)
    task = runner.create_task(
        ResearchRequest(question="evaluation", corpus_id=corpus.corpus_id), "owner:1"
    )

    def change():
        runner._comparison_output_limit = None

    if when == "after_response":
        drift.append(change)
    else:
        save = runner._save_checkpoint

        def mutate(checkpoint, owner):
            save(checkpoint, owner)
            if checkpoint.next_stage == "generate":
                change()

        monkeypatch.setattr(runner, "_save_checkpoint", mutate)
    with pytest.raises(StorageError, match="checkpoint_incompatible"):
        await runner.execute(task.task_id, task.owner_id)
    saved = runner.store.get_task(task.task_id, task.owner_id)
    usage = runner.ledger.usage(task.task_id, task.owner_id)
    assert saved.status == "failed" and saved.report_hash is None
    assert len(chats) == usage.model_calls == int(when == "after_response")
    assert usage.output_tokens == (20 if when == "after_response" else 0)


@pytest.mark.asyncio
async def test_public_request_settings_and_cli_cannot_select_the_host_cap(tmp_path):
    with pytest.raises(ValueError):
        Settings.model_validate({"comparison_output_limit": 512})
    with pytest.raises(SystemExit):
        parser().parse_args(
            [
                "run",
                "--query",
                "evaluation",
                "--corpus",
                "missing",
                "--comparison-output-limit",
                "512",
            ]
        )
    data = tmp_path / "absent"
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=create_app(Settings(data_dir=data))),
        base_url="http://localhost",
    ) as c:
        response = await c.post(
            "/api/tasks",
            json={"question": "evaluation", "corpus_id": "missing", "comparison_output_limit": 512},
        )
        assert response.status_code == 422
    assert not data.exists()
