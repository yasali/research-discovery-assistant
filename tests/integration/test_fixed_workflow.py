"""Fixed pipeline checks use controlled responses, never scientific-quality labels."""

import asyncio
import hashlib
import json
import threading
from datetime import date, datetime, timedelta

import httpx
import pytest
import pytest_asyncio

from research_assistant.acquisition import TopicConfig, collect_metadata
from research_assistant.adapters.model import ModelAdapter
from research_assistant.adapters.sources import SafeFetcher
from research_assistant.api import create_app
from research_assistant.budgets import BudgetError
from research_assistant.config import Settings
from research_assistant.contracts import ResearchRequest, RootLimits
from research_assistant.corpus import freeze_collection
from research_assistant.evidence import ByteCounter
from research_assistant.export import markdown_report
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
        "publication_deadline",
        "provider_error",
        "profile_change",
        "complete_missing_context",
    ],
)
async def test_fixed_pipeline_returns_honest_report_and_owned_hashes(
    prepared, outcome, monkeypatch
):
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
            if outcome == "provider_error":
                return httpx.Response(500, json={"error": "secret-canary: provider diagnostic"})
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
            if outcome == "complete_missing_context":
                content["completeness"] = "complete"
                content["gaps"] = []
            if outcome == "late_cancel":
                service.store.transition_task(task.task_id, "owner:1", "cancelled")
            if outcome == "source_change":
                raw = next((data / "raw").glob("collection-*/objects/*.bin"))
                raw.write_bytes(b"changed")
            if outcome == "deadline":
                service.ledger.clock = lambda: task.deadline_at + timedelta(seconds=1)
            if outcome == "publication_deadline":

                class PublicationTime(datetime):
                    @classmethod
                    def now(cls, tz=None):
                        return task.deadline_at + timedelta(seconds=1)

                monkeypatch.setattr("research_assistant.storage.datetime", PublicationTime)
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
    if outcome == "profile_change":
        original_checkpoint = service._save_checkpoint

        def change_profile(checkpoint, owner):
            original_checkpoint(checkpoint, owner)
            if checkpoint.next_stage == "generate":
                counter.profile_hash = "2" * 64

        monkeypatch.setattr(service, "_save_checkpoint", change_profile)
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
        diagnostic = service.diagnostic_trace(task.task_id, "owner:1")
        assert (
            diagnostic.context.trace_id and diagnostic.context.expected_model_tag == "fixture-model"
        )
        assert diagnostic.reservations[0].kind == "tool"
        observations = [
            item.model_identity for item in diagnostic.reservations if item.kind == "model"
        ]
        assert len(observations) == 1 and observations[0].digest == "0" * 64
        assert "supplied title" not in diagnostic.model_dump_json()
        with pytest.raises(StorageError, match="report_unavailable"):
            service.read_report(task.task_id, "owner:1")
        return
    report = await service.execute(task.task_id, "owner:1")
    assert report.status == ("failed" if outcome in {"source_change", "overrun"} else "partial")
    assert report.gaps
    assert report.semantic_review == "unreviewed"
    assert len(chats) == (
        0 if outcome in {"empty", "no_capacity", "no_tools", "profile_change"} else 1
    )
    if outcome == "profile_change":
        assert not report.findings and report.error_code == "model_profile_changed"
    if outcome == "partial":
        assert report.findings and report.citations
    if outcome == "bad_citation":
        assert not report.findings and report.error_code == "unsupplied_citation"
    if outcome == "complete_missing_context":
        assert not report.findings and report.error_code == "incomplete_context"
        assert any("No non-abstract full-text passage supplied" in gap for gap in report.gaps)
    if outcome == "no_capacity":
        assert not report.findings and report.error_code == "budget_exhausted"
    if outcome in {"deadline", "publication_deadline"}:
        assert not report.findings and report.error_code == "deadline_exhausted"
    if outcome == "unknown_usage":
        assert not report.findings and report.error_code == "model_usage_unavailable"
        assert service.ledger.usage(task.task_id, "owner:1").unresolved == 1
    if outcome == "provider_error":
        assert not report.findings
        assert (
            "secret-canary" not in service.export_bundle(task.task_id, "owner:1").model_dump_json()
        )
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
        provenance = json.loads(service._object(task.task_id, root.manifest_hash).read_bytes())
        from research_assistant.tracing import verify_bundle

        assert verify_bundle(service.export_bundle(task.task_id, "owner:1")) == report
        for digest in (
            root.report_hash,
            root.manifest_hash,
            provenance["packet_object_hash"],
            provenance["response_object_hash"],
        ):
            path = service._object(task.task_id, digest)
            original = path.read_bytes()
            path.write_bytes(original + b" ")
            with pytest.raises(StorageError, match="artifact_integrity"):
                service.read_report(task.task_id, "owner:1")
            path.write_bytes(original)
        assert service.read_report(task.task_id, "owner:1") == report


@pytest.mark.asyncio
async def test_task_api_creates_once_and_reads_saved_export(prepared):
    data, corpus = prepared
    settings = Settings(data_dir=data)
    service = FixedWorkflow(settings)
    # Host limits deliberately remove inference; the request cannot change them.
    original_create = service.create_task

    def create(request, owner_id, *, on_admit=None):
        return original_create(
            request, owner_id, limits=RootLimits(max_model_calls=0), on_admit=on_admit
        )

    service.create_task = create
    app = create_app(settings, workflow=service)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://127.0.0.1:8002"
    ) as client:
        payload = {"question": "evaluation methods", "corpus_id": corpus.corpus_id}
        bad = await client.post("/api/tasks", json=payload | {"owner_id": "chosen-by-client"})
        assert bad.status_code == 422
        assert (
            await client.post("/api/tasks", json=payload | {"execution_context": {}})
        ).status_code == 422
        for headers in (
            {"Origin": "https://elsewhere.invalid"},
            {"Host": "elsewhere.invalid"},
            {"Sec-Fetch-Site": "cross-site"},
        ):
            denied = await client.post("/api/tasks", json=payload, headers=headers)
            assert denied.status_code == 403
        assert (await client.post("/api/tasks", content="{}")).status_code == 415
        response = await client.post("/api/tasks", json=payload)
        assert response.status_code == 202
        task_id = response.json()["task_id"]
        from research_assistant.retention import ReportRetentionService

        notice = ReportRetentionService(data, service.store).get(task_id, "local-user")
        assert notice is not None and notice.purpose == "public_user_report"
        assert service.store.get_task(task_id, "local-user").limits.max_model_calls == 0
        await app.state.jobs[task_id]
        for _ in range(2):
            status = (await client.get(f"/api/tasks/{task_id}")).json()
            assert status["status"] == "partial" and status["report"] is not None
            assert status["usage"]["model_calls"] == 0
        exported = await client.get(f"/api/tasks/{task_id}/export")
        assert exported.status_code == 200
        assert exported.headers["content-type"].startswith("text/markdown")
        assert "Synthesis unavailable" in exported.text
        assert status["report"]["run_manifest_hash"] in exported.text
        trace = await client.get(f"/api/tasks/{task_id}/trace")
        assert hashlib.sha256(trace.content).hexdigest() == status["report"]["run_manifest_hash"]
        assert trace.json()["schema_version"] == "fixed-run-v2"
        portable = await client.get(f"/api/tasks/{task_id}/export?format=bundle")
        assert portable.status_code == 200
        from research_assistant.tracing import PortableRunBundle, verify_bundle

        assert (
            verify_bundle(PortableRunBundle.model_validate_json(portable.content)).task_id
            == task_id
        )
        assert (await client.get("/api/tasks/unknown")).status_code == 404


@pytest.mark.asyncio
async def test_markdown_preserves_dimensions_and_escapes_untrusted_text(prepared):
    from research_assistant.contracts import ComparisonRow, EvidenceItem, ResearchReport

    data, corpus = prepared
    service = FixedWorkflow(Settings(data_dir=data))
    task = service.create_task(
        ResearchRequest(
            question="evaluation <script>alert(1)</script> [link](https://evil.invalid)",
            corpus_id=corpus.corpus_id,
        ),
        "owner:1",
        limits=RootLimits(max_model_calls=0),
    )
    report = await service.execute(task.task_id, "owner:1")
    citation = report.citations[0]
    claim = EvidenceItem(
        claim="Illustrative fixture only",
        evidence_ids=(citation.passage_id,),
        level="inference",
        qualifiers=("Not comparable",),
        uncertainty="Interval not supplied",
    )
    illustrated = ResearchReport.model_validate(
        report.model_dump()
        | {
            "comparison_rows": (
                ComparisonRow(
                    paper_id=citation.paper_id,
                    version_id=citation.version_id,
                    reported_result=claim,
                    units="percentage points",
                    denominator="12 synthetic items",
                    limitations=(claim,),
                ),
            ),
            "disagreements": (claim,),
        }
    )
    output = markdown_report(illustrated, task, service.ledger.usage(task.task_id, "owner:1"))
    for expected in (
        "percentage points",
        "12 synthetic items",
        "Not comparable",
        "inference",
        "Interval not supplied",
        citation.text_hash,
        "unreviewed",
    ):
        assert expected in output
    assert "<script>" not in output and "[link](" not in output


@pytest.mark.asyncio
async def test_cancel_remains_responsive_while_prompt_is_packed(prepared):
    data, corpus = prepared
    entered, release = threading.Event(), threading.Event()

    class SlowCounter(Counter):
        def count(self, wire):
            entered.set()
            assert release.wait(3)
            return super().count(wire)

    settings = Settings(data_dir=data, model_tag="fixture-model", expected_model_digest="0" * 64)
    counter = SlowCounter()
    service = FixedWorkflow(settings, counter=counter)
    app = create_app(settings, workflow=service)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://127.0.0.1:8002"
    ) as client:
        response = await client.post(
            "/api/tasks", json={"question": "evaluation methods", "corpus_id": corpus.corpus_id}
        )
        key = response.json()["task_id"]
        job = app.state.jobs[key]
        try:
            assert await asyncio.to_thread(entered.wait, 2)
            # Packing is read-only worker-thread work; it cannot block host cancellation.
            cancelled = await asyncio.wait_for(
                client.post(f"/api/tasks/{key}/cancel", json={}), timeout=1
            )
            assert cancelled.status_code == 200 and cancelled.json()["status"] == "cancelled"
        finally:
            release.set()
        with pytest.raises(asyncio.CancelledError):
            await job
        status = (await client.get(f"/api/tasks/{key}")).json()
        assert status["status"] == "cancelled" and status["report"] is None
        assert status["usage"]["model_calls"] == 0
        assert (await client.get(f"/api/tasks/{key}/export")).status_code == 404


@pytest.mark.asyncio
@pytest.mark.parametrize("outcome", ["partial", "failed", "cancelled"])
async def test_fixture_evaluation_retains_every_outcome_and_unstarted_run(
    prepared, outcome, monkeypatch
):
    from datetime import UTC

    from research_assistant.evaluation import (
        DevelopmentTask,
        EvaluationOutcome,
        EvaluationPlan,
        RelevanceJudgement,
        compare_recorded,
        run_development,
    )

    data, corpus = prepared
    service = FixedWorkflow(Settings(data_dir=data))
    reviewed_at = datetime(2026, 10, 26, tzinfo=UTC)
    task = DevelopmentTask(
        task_id="dev-fixture",
        split="dev",
        corpus_id=corpus.corpus_id,
        category="software_fixture",
        question="evaluation",
        label_status="software_fixture",
        reviewer="fixture reviewer",
        reviewed_at=reviewed_at,
        review_purpose="software_fixture",
        completion_criteria="Software fixture only",
        pool_status="reviewed_frozen_adequate",
        pool_frozen_at=reviewed_at,
        reviewed_relevance_pool=(
            RelevanceJudgement(
                paper_id=corpus.papers[0].paper_id,
                grade=2,
                basis="Software fixture only",
                reviewer="fixture reviewer",
                reviewed_at=reviewed_at,
            ),
        ),
    )
    path = data / "dev.jsonl"
    path.write_text(task.model_dump_json() + "\n")
    if outcome != "partial":

        async def execute(key, owner):
            if outcome == "cancelled":
                service.cancel(key, owner)
                raise asyncio.CancelledError()
            service.store.transition_task(key, owner, "failed", code="fixture_failure")
            raise StorageError("fixture_failure")

        monkeypatch.setattr(service, "execute", execute)
    plan = EvaluationPlan(
        tasks_path=path,
        output_dir=data / "experiments",
        repetitions=2,
        limits=RootLimits(max_model_calls=0),
    )
    summary = await run_development(service, plan, "local-user", allow_fixture=True)
    records = tuple(
        EvaluationOutcome.model_validate_json(line)
        for line in (data / "experiments" / summary["evaluation_id"] / "outcomes.jsonl")
        .read_bytes()
        .splitlines()
    )
    assert len(records) == 2 and summary["planned_runs"] == 2
    assert summary["review_basis"] == "software_fixture"
    assert summary["supported_claim_precision"] is None and summary["audited_claims"] == 0
    assert summary["resources"]["model_calls"] == 0
    if outcome == "cancelled":
        assert tuple(item.status for item in records) == ("cancelled", "not_started")
        assert summary["attempted_runs"] == 1 and records[1].run_task_id is None
    else:
        assert tuple(item.status for item in records) == (outcome, outcome)
        assert summary["attempted_runs"] == 2
        comparison = compare_recorded(
            service, tuple(item.run_task_id for item in records), "local-user"
        )
        assert len(comparison["runs"]) == 2
        assert comparison["comparable"] == (outcome == "partial")
        if outcome == "partial":
            assert all(item.ranking.recall_at_10 == 1 for item in records)
            assert all(item.claim_score.precision is None for item in records)
            for item in records:
                binding = service.store.get_task(
                    item.run_task_id, "local-user"
                ).execution_context.evaluation
                assert binding.evaluation_id == summary["evaluation_id"]
                assert binding.taskset_hash == summary["taskset_hash"] and binding.split == "dev"
                assert (
                    service.read_provenance(
                        item.run_task_id, "local-user"
                    ).execution_context.evaluation
                    == binding
                )
            from research_assistant.tracing import PortableRunBundle, verify_bundle

            portable = service.export_bundle(records[0].run_task_id, "local-user")
            assert verify_bundle(portable).task_id == records[0].run_task_id
            changed = json.loads(portable.model_dump_json())
            changed["task"]["execution_context"]["evaluation"]["taskset_hash"] = "0" * 64
            with pytest.raises(StorageError, match="bundle_integrity"):
                verify_bundle(PortableRunBundle.model_validate_json(json.dumps(changed)))
            restricted = service.create_task(
                ResearchRequest(question=task.question, corpus_id=corpus.corpus_id),
                "local-user",
                limits=RootLimits(max_model_calls=0, max_tool_attempts=0),
            )
            await service.execute(restricted.task_id, "local-user")
            different = compare_recorded(
                service, (records[0].run_task_id, restricted.task_id), "local-user"
            )
            assert not different["comparable"]
            assert different["reason"] == "missing_or_different_controlled_conditions"


@pytest.mark.asyncio
async def test_queued_cancellation_has_read_only_trace_context_without_report(prepared, capsys):
    from research_assistant.cli import main

    data, corpus = prepared
    service = FixedWorkflow(Settings(data_dir=data))
    task = service.create_task(
        ResearchRequest(question="evaluation", corpus_id=corpus.corpus_id), "local-user"
    )
    service.cancel(task.task_id, "local-user")
    assert not service.directory(task.task_id).exists()
    settings = data / "trace-settings.toml"
    settings.write_text(f'data_dir = "{data}"\n')
    assert main(["trace", "--run", task.task_id, "--settings", str(settings)]) == 0
    assert json.loads(capsys.readouterr().out)["schema_version"] == "task-diagnostic-v1"
    assert not service.directory(task.task_id).exists()
    app = create_app(service.settings, workflow=service)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://127.0.0.1:8002"
    ) as client:
        response = await client.get(f"/api/tasks/{task.task_id}/trace")
        assert response.status_code == 200
        diagnostic = response.json()
        assert diagnostic["schema_version"] == "task-diagnostic-v1"
        assert diagnostic["status"] == "cancelled" and diagnostic["context"]["trace_id"]
        assert diagnostic["context"]["code_hash"] == service.code_hash
        assert diagnostic["usage"]["model_calls"] == 0
        assert "findings" not in diagnostic and "packet" not in diagnostic
        assert (await client.get(f"/api/tasks/{task.task_id}/export")).status_code == 404
    assert not service.directory(task.task_id).exists()


@pytest.mark.asyncio
async def test_artifact_write_failure_keeps_journal_diagnostics(prepared, monkeypatch):
    from research_assistant.adapters.sources import SourceError

    data, corpus = prepared
    service = FixedWorkflow(Settings(data_dir=data))
    task = service.create_task(
        ResearchRequest(question="evaluation", corpus_id=corpus.corpus_id), "local-user"
    )

    def denied(*args):
        raise SourceError("cache_unavailable")

    monkeypatch.setattr(service, "_save_checkpoint", denied)
    with pytest.raises(SourceError, match="cache_unavailable"):
        await service.execute(task.task_id, "local-user")
    diagnostic = service.diagnostic_trace(task.task_id, "local-user")
    assert diagnostic.status == "failed" and diagnostic.error_code == "cache_unavailable"
    assert diagnostic.context.corpus_hash and diagnostic.context.expected_model_digest
    assert diagnostic.usage.model_calls == 0


@pytest.mark.asyncio
async def test_review_api_and_cli_read_separate_owned_records_without_dispatch(
    prepared, monkeypatch, capsys
):
    from research_assistant.cli import main
    from research_assistant.contracts import canonical_json, text_sha256
    from research_assistant.evaluation import TaskReview, score_recorded

    data, corpus = prepared
    settings = Settings(data_dir=data)
    runner = FixedWorkflow(settings)
    request = ResearchRequest(question="evaluation methods", corpus_id=corpus.corpus_id)
    task = runner.create_task(request, "local-user", limits=RootLimits(max_model_calls=0))
    report = await runner.execute(task.task_id, "local-user")
    foreign = runner.create_task(request, "other-owner", limits=RootLimits(max_model_calls=0))
    await runner.execute(foreign.task_id, "other-owner")
    app = create_app(settings, workflow=runner)
    url = f"/api/tasks/{task.task_id}/reviews"
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://127.0.0.1:8002"
    ) as client:
        empty = await client.get(url)
        assert empty.status_code == 200 and empty.json()["records"] == []
        assert not (runner.directory(task.task_id) / "audits").exists()
        assert (await client.get(f"/api/tasks/{foreign.task_id}/reviews")).status_code == 404
        assert (await client.get("/api/tasks/unknown/reviews")).status_code == 404
        audit_path = data / "fixture-audits.jsonl"
        audit_path.write_text("")
        review_path = data / "fixture-task-review.json"
        review_path.write_text(
            TaskReview(
                task_id=task.task_id,
                report_hash=text_sha256(canonical_json(report)),
                completed=False,
                missing_evidence_behavior=True,
                evidence_honesty=True,
                gaps_visible=True,
                reviewer="Synthetic fixture reviewer",
                reviewed_at=datetime.now().astimezone(),
                purpose="software_fixture",
                basis="Synthetic missing-context review only",
            ).model_dump_json()
        )
        scored = score_recorded(runner, task.task_id, "local-user", audit_path, review_path)
        settings_path = data / "fixture-settings.toml"
        settings_path.write_text(f'data_dir = "{data}"\n')
        before = {
            p: p.read_bytes() for p in runner.directory(task.task_id).rglob("*") if p.is_file()
        }

        def forbidden(*args, **kwargs):
            raise AssertionError("Review reads cannot dispatch or provision")

        monkeypatch.setattr(runner, "create_task", forbidden)
        monkeypatch.setattr(runner, "execute", forbidden)
        monkeypatch.setattr("research_assistant.evaluation._write_atomic", forbidden)
        monkeypatch.setattr("research_assistant.storage.migrate", forbidden)
        response = await client.get(url)
        assert response.status_code == 200
        assert response.headers["cache-control"] == "no-store"
        record = response.json()["records"][0]
        assert record["score_artifact_hash"] == scored["score_artifact_hash"]
        assert record["score"]["precision"] is None
        assert record["score"]["task_success"] is False
        assert record["score"]["review_basis"] == "software_fixture"
        assert response.json()["report_semantic_review"] == "unreviewed"
        assert main(["reviews", "--run", task.task_id, "--settings", str(settings_path)]) == 0
        assert json.loads(capsys.readouterr().out) == response.json()
        assert before == {
            p: p.read_bytes() for p in runner.directory(task.task_id).rglob("*") if p.is_file()
        }
        artifact = (
            runner.directory(task.task_id) / "audits" / (scored["score_artifact_hash"] + ".json")
        )
        artifact.write_bytes(artifact.read_bytes() + b" ")
        invalid = await client.get(url)
        assert invalid.status_code == 409 and invalid.json() == {"error": "invalid_review_artifact"}
        assert main(["reviews", "--run", task.task_id, "--settings", str(settings_path)]) == 1
        assert "invalid_review_artifact" in capsys.readouterr().err
