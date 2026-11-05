"""Matched Fixed fixture boundaries only; no actual qualification or research acceptance."""

import importlib
import json

import httpx
import pytest
from integration.test_fixed_workflow import Counter
from integration.test_fixed_workflow import prepared as prepared
from test_agent_readiness import response_for

from research_assistant.adapters.model import ModelAdapter
from research_assistant.budgets import BudgetError
from research_assistant.config import Settings
from research_assistant.contracts import ResearchRequest, RootLimits, canonical_json, text_sha256
from research_assistant.corpus import source_reader
from research_assistant.evidence import pack_evidence
from research_assistant.storage import StorageError
from research_assistant.workflow import FixedWorkflow


def module():
    return importlib.import_module("research_assistant.supported_fixed")


def binding():
    return module().FixedReportBinding(
        schema_version="supported-fixed-report-v1",
        proposal_hash="92e27c4b1c6c62080bae975e3dd8a3b890dc28c2c9aa8eac7ef9fea8cfab05ec",
        report_output=2048,
        generation_policy="one-report-no-retry-v1",
    )


def fixture_workflow(prepared, outcome="ok"):
    data, corpus = prepared
    settings = Settings(data_dir=data, model_tag="fixture-model", expected_model_digest="0" * 64)
    chats = []
    changes = []

    def serve(request):
        raw = response_for(request.url.path)
        if request.url.path == "/api/chat":
            chats.append(json.loads(request.content))
            if changes:
                changes[0]()
            if outcome == "unknown":
                return httpx.Response(500, json={"error": "fixture server failure"})
            raw.update(prompt_eval_count=100, eval_count=20)
            raw["message"] = {
                "role": "assistant",
                "content": json.dumps({"completeness": "insufficient", "gaps": ["Fixture only"]}),
            }
        return httpx.Response(200, json=raw)

    counter = Counter()
    model = ModelAdapter(
        settings, counter=counter, transport=httpx.MockTransport(serve), qualification_mode=True
    )
    workflow = module().SupportedFixedWorkflow(
        settings, binding=binding(), counter=counter, model=model
    )
    return workflow, corpus, chats, changes


def test_constructor_and_binding_are_passive(tmp_path, monkeypatch):
    from pathlib import Path

    def denied(*args, **kwargs):
        pytest.fail("construction provisioned or performed IO")

    monkeypatch.setattr(Path, "mkdir", denied)
    monkeypatch.setattr("sqlite3.connect", denied)
    workflow = module().SupportedFixedWorkflow(
        Settings(data_dir=tmp_path / "absent"), binding=binding()
    )
    assert workflow.model_output_limit == 2048
    assert not (tmp_path / "absent").exists()


@pytest.mark.parametrize("value", [True, False, 512, 2048.0, "2048", 4000])
def test_binding_output_is_exact_integer(value):
    body = binding().model_dump()
    body["report_output"] = value
    with pytest.raises(ValueError):
        module().FixedReportBinding.model_validate(body)


@pytest.mark.parametrize("field", ["proposal_hash", "schema_version", "generation_policy"])
def test_binding_rejects_other_protocol_identity(field):
    body = binding().model_dump()
    body[field] = "other"
    with pytest.raises(ValueError):
        module().FixedReportBinding.model_validate(body)


def test_copied_binding_cannot_skip_validation_or_add_authority(tmp_path, monkeypatch):
    def denied(*args, **kwargs):
        pytest.fail("invalid binding reached storage")

    monkeypatch.setattr("research_assistant.storage.Store.__init__", denied)
    forged = binding().model_copy(update={"report_output": 4000})
    with pytest.raises(ValueError):
        module().SupportedFixedWorkflow(Settings(data_dir=tmp_path), binding=forged)
    body = binding().model_dump() | {"approved": True}
    with pytest.raises(ValueError):
        module().FixedReportBinding.model_validate(body)


@pytest.mark.asyncio
async def test_default_and_legacy_bytes_stay_and_new_binding_is_root_bound(prepared):
    runner, corpus, _, _ = fixture_workflow(prepared)
    limits = RootLimits()
    default = FixedWorkflow(runner.settings)
    legacy = FixedWorkflow(runner.settings, comparison_output_limit=512)
    base = runner.settings.model_dump_json() + canonical_json(limits)
    assert default.configuration_hash(limits) == text_sha256(base)
    assert legacy.configuration_hash(limits) == text_sha256(base + ":comparison_output_limit:512")
    assert len({r.configuration_hash(limits) for r in (default, legacy, runner)}) == 3
    with pytest.raises(ValueError):
        FixedWorkflow(runner.settings, comparison_output_limit=2048)
    task = runner.create_task(
        ResearchRequest(question="evaluation", corpus_id=corpus.corpus_id), "o"
    )
    assert task.configuration_hash == runner.configuration_hash(limits)
    assert task.execution_context.configuration_hash == task.configuration_hash
    assert task.limits == limits


@pytest.mark.asyncio
@pytest.mark.parametrize("ceiling,expected", [(4000, 2048), (256, 256)])
async def test_actual_fixture_wire_reservation_provenance_and_old_readers(
    prepared, ceiling, expected
):
    runner, corpus, chats, _ = fixture_workflow(prepared)
    task = runner.create_task(
        ResearchRequest(question="evaluation", corpus_id=corpus.corpus_id),
        "o",
        limits=RootLimits(max_output_tokens=ceiling),
    )
    report = await runner.execute(task.task_id, "o")
    assert report.error_code is None and len(chats) == 1
    assert chats[0]["options"]["num_predict"] == expected
    provenance = runner.read_provenance(task.task_id, "o")
    assert provenance.model_options["num_predict"] == expected
    bundle = runner.export_bundle(task.task_id, "o")
    model = next(r for r in bundle.reservations if r.kind == "model")
    assert model.output_reserved == expected and model.actual_output == 20
    assert bundle.journal_usage.model_calls == 1 and bundle.journal_usage.unresolved == 0
    assert FixedWorkflow(runner.settings).read_report(task.task_id, "o") == report


@pytest.mark.asyncio
async def test_widened_limits_rejected_before_task_creation(prepared, monkeypatch):
    runner, corpus, chats, _ = fixture_workflow(prepared)
    monkeypatch.setattr(runner.store, "create_task", lambda *a, **k: pytest.fail("created"))
    with pytest.raises(StorageError, match="supported_fixed_root_ceiling"):
        runner.create_task(
            ResearchRequest(question="evaluation", corpus_id=corpus.corpus_id),
            "o",
            limits=RootLimits(max_output_tokens=4001),
        )
    assert not chats


@pytest.mark.asyncio
@pytest.mark.parametrize("wrong", ["default", "legacy", "binding"])
async def test_wrong_workflow_cannot_claim_queued_root(prepared, wrong):
    runner, corpus, chats, _ = fixture_workflow(prepared)
    task = runner.create_task(
        ResearchRequest(question="evaluation", corpus_id=corpus.corpus_id), "o"
    )
    if wrong == "binding":
        runner._binding_json = canonical_json(binding()).replace("2048", "4000")
        other = runner
    else:
        other = FixedWorkflow(
            runner.settings, comparison_output_limit=512 if wrong == "legacy" else None
        )
    with pytest.raises(StorageError, match="checkpoint_incompatible"):
        await other.execute(task.task_id, "o")
    assert runner.store.get_task(task.task_id, "o") == task
    assert not chats and runner.ledger.usage(task.task_id, "o").model_calls == 0


@pytest.mark.asyncio
async def test_unknown_failure_keeps_charge_and_never_sends_second_generation(prepared):
    runner, corpus, chats, _ = fixture_workflow(prepared, "unknown")
    task = runner.create_task(
        ResearchRequest(question="evaluation", corpus_id=corpus.corpus_id), "o"
    )
    report = await runner.execute(task.task_id, "o")
    usage = runner.ledger.usage(task.task_id, "o")
    assert len(chats) == 1 and report.error_code == "model_http_error"
    assert usage.model_calls == 1 and usage.unresolved == 1 and usage.output_tokens == 2048


@pytest.mark.asyncio
@pytest.mark.parametrize("when", ["before_generation", "after_response"])
async def test_binding_drift_fences_dispatch_and_publication(prepared, monkeypatch, when):
    runner, corpus, chats, changes = fixture_workflow(prepared)
    task = runner.create_task(
        ResearchRequest(question="evaluation", corpus_id=corpus.corpus_id), "o"
    )

    def drift():
        runner._binding_json = canonical_json(binding()).replace("2048", "4000")

    if when == "after_response":
        changes.append(drift)
    else:
        search = runner.retriever.search_passages

        def changed(*args, **kwargs):
            result = search(*args, **kwargs)
            drift()
            return result

        monkeypatch.setattr(runner.retriever, "search_passages", changed)
    with pytest.raises(StorageError, match="checkpoint_incompatible"):
        await runner.execute(task.task_id, "o")
    saved = runner.store.get_task(task.task_id, "o")
    usage = runner.ledger.usage(task.task_id, "o")
    assert saved.report_hash is None and saved.deadline_at == task.deadline_at
    assert len(chats) == usage.model_calls == (1 if when == "after_response" else 0)
    if when == "after_response":
        assert usage.input_tokens == 100 and usage.output_tokens == 20 and usage.unresolved == 0


@pytest.mark.asyncio
async def test_cancel_during_fixture_response_retains_usage_without_publication(prepared):
    runner, corpus, chats, changes = fixture_workflow(prepared)
    task = runner.create_task(
        ResearchRequest(question="evaluation", corpus_id=corpus.corpus_id), "o"
    )
    changes.append(lambda: runner.cancel(task.task_id, "o"))
    with pytest.raises(BudgetError, match="task_inactive"):
        await runner.execute(task.task_id, "o")
    saved = runner.store.get_task(task.task_id, "o")
    usage = runner.ledger.usage(task.task_id, "o")
    assert saved.status == "cancelled" and saved.report_hash is None
    assert usage.model_calls == len(chats) == 1 and usage.output_tokens == 20
    assert saved.deadline_at == task.deadline_at


class Crash(BaseException):
    pass


@pytest.mark.asyncio
async def test_uncertain_generation_is_not_repeated_by_recovery(prepared):
    runner, corpus, chats, changes = fixture_workflow(prepared)
    task = runner.create_task(
        ResearchRequest(question="evaluation", corpus_id=corpus.corpus_id), "o"
    )

    def crash():
        raise Crash()

    changes.append(crash)
    with pytest.raises(Crash):
        await runner.execute(task.task_id, "o")
    before = runner.ledger.usage(task.task_id, "o")
    assert before.model_calls == before.unresolved == len(chats) == 1
    recovered = module().SupportedFixedWorkflow(
        runner.settings, binding=binding(), counter=runner.counter, model=runner.model
    )
    report = await recovered.resume(task.task_id, "o")
    after = recovered.ledger.usage(task.task_id, "o")
    assert report.error_code == "interrupted_operation" and len(chats) == 1
    assert (
        after == before
        and recovered.store.get_task(task.task_id, "o").deadline_at == task.deadline_at
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("forged", [False, True])
async def test_recovery_keeps_binding_original_deadline_and_overcap_rejection(
    prepared, monkeypatch, forged
):
    runner, corpus, chats, _ = fixture_workflow(prepared)
    task = runner.create_task(
        ResearchRequest(question="evaluation", corpus_id=corpus.corpus_id), "o"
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
        await runner.execute(task.task_id, "o")
    before = runner.ledger.usage(task.task_id, "o")
    recovered = module().SupportedFixedWorkflow(
        runner.settings, binding=binding(), counter=runner.counter, model=runner.model
    )
    with pytest.raises(StorageError, match="checkpoint_incompatible"):
        FixedWorkflow(runner.settings).validate_resume(task.task_id, "o")
    if forged:
        with pytest.raises(StorageError, match="checkpoint_incompatible"):
            recovered.validate_resume(task.task_id, "o")
        assert not chats and runner.ledger.usage(task.task_id, "o") == before
    else:
        report = await recovered.resume(task.task_id, "o")
        assert report.error_code is None and len(chats) == 1
        assert recovered.store.get_task(task.task_id, "o").deadline_at == task.deadline_at
        assert recovered.ledger.usage(task.task_id, "o").tool_attempts == before.tool_attempts
