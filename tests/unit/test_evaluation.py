"""Scorer fixtures are arithmetic/software checks, not human research judgements."""

from datetime import UTC, date, datetime

import pytest

from research_assistant.config import Settings
from research_assistant.contracts import Citation, EvidenceItem, ResearchReport
from research_assistant.evaluation import (
    ClaimAudit,
    DevelopmentTask,
    EvaluationError,
    EvaluationPlan,
    RelevanceJudgement,
    material_claims,
    run_development,
    score_claims,
    score_ranking,
    score_recorded,
)
from research_assistant.workflow import FixedWorkflow

NOW = datetime(2026, 10, 26, tzinfo=UTC)


def reviewed_task():
    return DevelopmentTask(
        task_id="dev-fixture",
        split="dev",
        corpus_id="corpus:1",
        category="software_fixture",
        question="Synthetic evaluation",
        label_status="software_fixture",
        reviewer="fixture reviewer",
        reviewed_at=NOW,
        review_purpose="software_fixture",
        completion_criteria="Fixture only",
        pool_status="reviewed_frozen_adequate",
        pool_frozen_at=NOW,
        reviewed_relevance_pool=tuple(
            RelevanceJudgement(
                paper_id=f"paper:{index}",
                grade=grade,
                basis="Synthetic arithmetic fixture",
                reviewer="fixture reviewer",
                reviewed_at=NOW,
            )
            for index, grade in [(1, 2), (2, 1), (3, 0)]
        ),
    )


def report_fixture(sample_corpus, count):
    corpus, passages, _ = sample_corpus
    passage = passages[0]
    citation = Citation(
        passage_id=passage.passage_id,
        corpus_id=corpus.corpus_id,
        paper_id=passage.paper_id,
        version_id=passage.version_id,
        source_id=passage.source_id,
        source_type="full_text",
        locator=passage.locator,
        text_hash=passage.text_hash,
        excerpt=passage.text,
        producer_id="fixture",
        source_url=corpus.sources[0].origin_url,
    )
    return ResearchReport(
        task_id="task:fixture",
        corpus_id=corpus.corpus_id,
        trace_id="trace:fixture",
        status="partial",
        completeness="partial",
        gaps=("Synthetic fixture",),
        findings=tuple(
            EvidenceItem(
                claim=f"Fixture claim {index}",
                evidence_ids=(passage.passage_id,),
                level="full_text",
            )
            for index in range(count)
        ),
        citations=(citation,) if count else (),
        corpus_date=date(2026, 10, 26),
        run_manifest_hash="0" * 64,
    )


def test_ranking_reports_unjudged_results_instead_of_zero_relevance():
    task = reviewed_task()
    ideal = score_ranking(task, ("paper:1", "paper:2"))
    assert ideal.recall_at_10 == 1 and ideal.ndcg_at_10 == 1
    missing = score_ranking(task, ("paper:unknown", "paper:1"))
    assert missing.recall_at_10 is None and missing.ndcg_at_10 is None
    assert missing.judged_returned == 1 and missing.returned == 2
    assert missing.unavailable_reason == "unjudged_returned_papers"
    empty = score_ranking(task, ())
    assert empty.recall_at_10 == 0 and empty.ndcg_at_10 == 0


def test_empty_and_partial_claim_audits_have_explicit_denominators(sample_corpus):
    empty = score_claims(report_fixture(sample_corpus, 0), ())
    assert empty.precision is None and empty.audited == 0 and empty.total_material_claims == 0
    report = report_fixture(sample_corpus, 2)
    claims = material_claims(report)
    audit = ClaimAudit(
        task_id=report.task_id,
        report_hash=claims[0].report_hash,
        claim_id=claims[0].claim_id,
        judgement="supported",
        is_core=False,
        fabricated_core=False,
        reviewer="fixture reviewer",
        reviewed_at=NOW,
        purpose="software_fixture",
        source_basis="Synthetic fixture only",
        evidence_ids=claims[0].item.evidence_ids,
    )
    scored = score_claims(report, (audit,))
    assert scored.precision == 1 and scored.audited == 1 and scored.unaudited == 1
    assert (
        scored.semantic_acceptance == "not_assessed" and scored.review_basis == "software_fixture"
    )
    with pytest.raises(EvaluationError, match="invalid_claim_audit"):
        score_claims(report, (audit, audit))


def test_fabricated_core_fails_even_when_most_claims_are_supported(sample_corpus):
    report = report_fixture(sample_corpus, 100)
    audits = tuple(
        ClaimAudit(
            task_id=report.task_id,
            report_hash=claim.report_hash,
            claim_id=claim.claim_id,
            judgement="contradicted" if index == 0 else "supported",
            is_core=index == 0,
            fabricated_core=index == 0,
            reviewer="fixture reviewer",
            reviewed_at=NOW,
            purpose="software_fixture",
            source_basis="Synthetic fixture only",
            evidence_ids=claim.item.evidence_ids,
        )
        for index, claim in enumerate(material_claims(report))
    )
    scored = score_claims(report, audits)
    assert scored.precision == 0.99 and scored.fabricated_core_failure
    assert scored.task_success is False


@pytest.mark.asyncio
@pytest.mark.parametrize("allow_fixture", [False, True])
async def test_unreviewed_dev_labels_stop_before_dispatch_or_output(
    tmp_path, monkeypatch, allow_fixture
):
    runner = FixedWorkflow(Settings(data_dir=tmp_path / "absent"))

    def forbidden(*args, **kwargs):
        raise AssertionError("Unreviewed tasks cannot create or dispatch a research run")

    monkeypatch.setattr(runner, "create_task", forbidden)
    # Keep this contract independent of the real development set's human review progress.
    # With allow_fixture=True, the first row is admitted but the second must still block
    # the entire file before any root is created. These are synthetic states only.
    unreviewed = DevelopmentTask(
        task_id="dev-unreviewed-fixture",
        split="dev",
        corpus_id="corpus:1",
        category="software_fixture",
        question="Synthetic task awaiting review",
        label_status="agent_proposed_pending_human_review",
    )
    tasks_path = tmp_path / "synthetic-review-states.jsonl"
    tasks_path.write_text(reviewed_task().model_dump_json() + "\n" + unreviewed.model_dump_json())
    plan = EvaluationPlan(
        tasks_path=tasks_path,
        output_dir=tmp_path / "evaluation-output",
    )
    with pytest.raises(EvaluationError, match="labels_unreviewed"):
        await run_development(runner, plan, "local-user", allow_fixture=allow_fixture)
    assert not plan.output_dir.exists() and not runner.settings.data_dir.exists()


def test_audit_score_is_separate_and_bound_to_the_exact_report(sample_corpus, tmp_path):
    import json

    report = report_fixture(sample_corpus, 1)
    claim = material_claims(report)[0]
    audit = ClaimAudit(
        task_id=report.task_id,
        report_hash=claim.report_hash,
        claim_id=claim.claim_id,
        judgement="supported",
        is_core=False,
        fabricated_core=False,
        reviewer="fixture reviewer",
        reviewed_at=NOW,
        purpose="software_fixture",
        source_basis="Synthetic fixture only",
        evidence_ids=claim.item.evidence_ids,
    )

    class FixtureRunner:
        def read_report(self, key, owner):
            assert key == report.task_id
            return report

        def directory(self, key):
            return tmp_path / "recorded" / "fixture"

    path = tmp_path / "audit.jsonl"
    path.write_text(audit.model_dump_json() + "\n")
    result = score_recorded(FixtureRunner(), report.task_id, "fixture-owner", path)
    saved = tmp_path / "recorded" / "fixture" / "audits" / f"{result['score_artifact_hash']}.json"
    assert json.loads(saved.read_text())["score"]["precision"] == 1
    assert result["score"]["semantic_acceptance"] == "not_assessed"
    assert result["score"]["review_basis"] == "software_fixture"
    assert report.semantic_review == "unreviewed"
    path.write_text(audit.model_copy(update={"report_hash": "1" * 64}).model_dump_json() + "\n")
    with pytest.raises(EvaluationError, match="invalid_claim_audit"):
        score_recorded(FixtureRunner(), report.task_id, "fixture-owner", path)


def test_cli_rejects_other_splits_before_reading_any_task_file(tmp_path):
    from research_assistant.cli import main

    with pytest.raises(SystemExit) as stopped:
        main(["eval", "--split", "heldout", "--config", str(tmp_path / "not-opened.json")])
    assert stopped.value.code == 2 and not tuple(tmp_path.iterdir())


def test_claim_export_covers_cells_disagreements_and_result_context(sample_corpus):
    from research_assistant.contracts import ComparisonRow

    report = report_fixture(sample_corpus, 1)
    item = report.findings[0]
    row = ComparisonRow(
        paper_id="paper:1",
        version_id="v1",
        method=item,
        metric=item,
        reported_result=item,
        limitations=(item,),
        units="percentage points",
        denominator="12 synthetic items",
    )
    illustrated = ResearchReport.model_validate(
        report.model_dump()
        | {
            "findings": (),
            "disagreements": (item,),
            "comparison_rows": (row,),
        }
    )
    claims = material_claims(illustrated)
    assert len(claims) == 5 and len({claim.claim_id for claim in claims}) == 5
    result = next(claim for claim in claims if claim.location.endswith("reported_result"))
    assert result.units == "percentage points" and result.denominator == "12 synthetic items"
    assert result.paper_id == "paper:1" and result.version_id == "v1"


@pytest.mark.asyncio
async def test_entire_label_set_is_checked_before_starting_first_run(tmp_path):
    first = reviewed_task()
    second = first.model_copy(
        update={
            "task_id": "dev-pending",
            "label_status": "agent_proposed_pending_human_review",
            "review_purpose": "agent_proposal",
        }
    )
    path = tmp_path / "dev.jsonl"
    path.write_text(first.model_dump_json() + "\n" + second.model_dump_json() + "\n")
    runner = FixedWorkflow(Settings(data_dir=tmp_path / "absent"))
    plan = EvaluationPlan(tasks_path=path, output_dir=tmp_path / "outputs")
    with pytest.raises(EvaluationError, match="labels_unreviewed"):
        await run_development(runner, plan, "local-user", allow_fixture=True)
    assert not runner.settings.data_dir.exists() and not plan.output_dir.exists()


@pytest.fixture
def saved_reviews(sample_corpus, tmp_path):
    report = report_fixture(sample_corpus, 2)
    claim = material_claims(report)[0]
    audit = ClaimAudit(
        task_id=report.task_id,
        report_hash=claim.report_hash,
        claim_id=claim.claim_id,
        judgement="supported",
        is_core=False,
        fabricated_core=False,
        reviewer="fixture reviewer <script>untrusted</script>",
        reviewed_at=NOW,
        purpose="software_fixture",
        source_basis="Synthetic context, not a human judgement",
        evidence_ids=claim.item.evidence_ids,
    )

    class FixtureRunner:
        def read_report(self, key, owner):
            from research_assistant.storage import StorageError

            if owner != "fixture-owner" or key != report.task_id:
                raise StorageError("task_unavailable")
            return report

        def directory(self, key):
            assert key == report.task_id
            return tmp_path / "recorded"

    runner = FixtureRunner()

    def record(item=audit):
        path = tmp_path / "input.jsonl"
        path.write_text(item.model_dump_json() + "\n")
        return score_recorded(runner, report.task_id, "fixture-owner", path)

    return runner, report, audit, record


def test_saved_reviews_are_separate_report_bound_read_only_records(saved_reviews, monkeypatch):
    import json
    from pathlib import Path

    from research_assistant.evaluation import read_recorded_reviews

    runner, report, audit, record = saved_reviews
    first = record()
    second = record(audit.model_copy(update={"judgement": "contradicted"}))
    directory = runner.directory(report.task_id) / "audits"
    before = {p.name: p.read_bytes() for p in directory.iterdir()}

    def forbidden(*args, **kwargs):
        raise AssertionError("Review inspection must not write or provision")

    monkeypatch.setattr(Path, "mkdir", forbidden)
    monkeypatch.setattr(Path, "write_bytes", forbidden)
    monkeypatch.setattr(Path, "write_text", forbidden)
    result = read_recorded_reviews(runner, report.task_id, "fixture-owner")
    assert result["report_hash"] == material_claims(report)[0].report_hash
    assert result["report_semantic_review"] == "unreviewed"
    assert result["total_material_claims"] == 2
    rows = result["records"]
    assert len(rows) == 2
    assert {r["score_artifact_hash"] for r in rows} == {
        first["score_artifact_hash"],
        second["score_artifact_hash"],
    }
    assert {r["score"]["supported"] for r in rows} == {0, 1}
    assert all(r["score"]["audited"] == 1 and r["score"]["unaudited"] == 1 for r in rows)
    assert all(r["score"]["review_basis"] == "software_fixture" for r in rows)
    assert all(r["score"]["task_success"] is None and r["task_review"] is None for r in rows)
    assert all(r["audits"][0]["reviewer"] == audit.reviewer for r in rows)
    assert before == {p.name: p.read_bytes() for p in directory.iterdir()}
    assert json.loads(next(iter(before.values())))["report_hash"] == result["report_hash"]


def test_absent_reviews_do_not_create_directory_and_owner_check_comes_first(saved_reviews):
    from research_assistant.evaluation import read_recorded_reviews
    from research_assistant.storage import StorageError

    runner, report, _, _ = saved_reviews
    assert read_recorded_reviews(runner, report.task_id, "fixture-owner")["records"] == []
    assert not runner.directory(report.task_id).exists()
    with pytest.raises(StorageError, match="task_unavailable"):
        read_recorded_reviews(runner, report.task_id, "other-owner")


@pytest.mark.parametrize(
    "mutation",
    ["bytes", "score", "report", "task", "claim", "extra_field", "schema", "review_binding"],
)
def test_saved_reviews_reject_corruption_and_rehashed_invalid_records(saved_reviews, mutation):
    import hashlib
    import json

    from research_assistant.evaluation import read_recorded_reviews

    runner, report, _, record = saved_reviews
    result = record()
    directory = runner.directory(report.task_id) / "audits"
    path = directory / f"{result['score_artifact_hash']}.json"
    raw = path.read_bytes()
    if mutation == "bytes":
        path.write_bytes(raw + b" ")
    else:
        body = json.loads(raw)
        if mutation == "score":
            body["score"]["supported"] = 0
        elif mutation == "report":
            body["report_hash"] = "a" * 64
        elif mutation == "task":
            body["task_id"] = "other-task"
        elif mutation == "claim":
            body["audits"][0]["claim_id"] = "claim:other"
        elif mutation == "extra_field":
            body["invented_acceptance"] = True
        elif mutation == "schema":
            body["schema_version"] = "unknown"
        elif mutation == "review_binding":
            body["review_file_hash"] = "b" * 64
        changed = json.dumps(body).encode()
        path.unlink()
        (directory / (hashlib.sha256(changed).hexdigest() + ".json")).write_bytes(changed)
    with pytest.raises(EvaluationError, match="invalid_review_artifact"):
        read_recorded_reviews(runner, report.task_id, "fixture-owner")


@pytest.mark.parametrize(
    "kind", ["file_symlink", "directory_symlink", "count_bound", "file_bound", "total_bound"]
)
def test_review_reads_reject_links_and_excess_records(saved_reviews, kind):
    from research_assistant.evaluation import read_recorded_reviews

    runner, report, _, record = saved_reviews
    record()
    directory = runner.directory(report.task_id) / "audits"
    path = next(directory.iterdir())
    if kind == "file_symlink":
        target = directory.parent / "other.json"
        path.rename(target)
        path.symlink_to(target)
    elif kind == "directory_symlink":
        target = directory.with_name("other")
        directory.rename(target)
        directory.symlink_to(target, target_is_directory=True)
    elif kind == "count_bound":
        for i in range(33):
            (directory / f"{i:064x}.json").write_text("{}")
    elif kind == "file_bound":
        path.write_bytes(b" " * (2 * 1024 * 1024 + 1))
    else:
        import hashlib

        raw = path.read_bytes()
        path.unlink()
        for i in range(5):
            padded = raw + b" " * (1800000 + i)
            (directory / (hashlib.sha256(padded).hexdigest() + ".json")).write_bytes(padded)
    with pytest.raises(EvaluationError, match="invalid_review_artifact"):
        read_recorded_reviews(runner, report.task_id, "fixture-owner")


@pytest.mark.parametrize("other_version", ["evidence-v3", "evidence-v2", None])
def test_recorded_comparison_keeps_packet_context_policy_controlled(
    sample_corpus, sample_task, other_version
):
    from types import SimpleNamespace

    from research_assistant.budgets import BudgetUsage
    from research_assistant.evaluation import compare_recorded
    from research_assistant.evidence import pack_evidence

    manifest, passages, _ = sample_corpus
    packet = pack_evidence(
        sample_task.request,
        manifest,
        producer_id="fixture",
        paper_ids=("paper:1",),
        candidate_ids=("passage:1",),
        read_passage=lambda key: passages[0],
        model_tag="fixture-model",
    )
    roots = ("task:first", "task:second")
    versions = {roots[0]: "evidence-v3", roots[1]: other_version}
    usage = BudgetUsage(
        tool_attempts=0, model_calls=0, input_tokens=0, output_tokens=0, unresolved=0
    )
    provenance = dict(
        corpus_hash="0" * 64,
        expected_model_tag="fixture-model",
        expected_model_digest="1" * 64,
        tools_version="frozen-search-v1",
        counter_profile_hash="2" * 64,
        model_schema_hash="3" * 64,
        schema_version="fixed-run-v2",
        code_hash="4" * 64,
        prompt_hash="5" * 64,
        published_at=None,
    )

    class FixtureRunner:
        store = SimpleNamespace(
            get_task=lambda key, owner: sample_task.model_copy(
                update={
                    "task_id": key,
                    "status": "partial",
                    "report_hash": "6" * 64,
                    "manifest_hash": "7" * 64,
                }
            )
        )
        ledger = SimpleNamespace(usage=lambda key, owner: usage)

        def read_report(self, key, owner):
            assert owner == "fixture-owner" and key in roots
            return report_fixture(sample_corpus, 1).model_copy(update={"task_id": key})

        def read_provenance(self, key, owner):
            return SimpleNamespace(
                **provenance, packet_object_hash="8" * 64 if versions[key] else None
            )

        def _read_object(self, key, digest, limit):
            assert digest == "8" * 64 and versions[key] is not None
            return (
                packet.model_copy(update={"packing_version": versions[key]})
                .model_dump_json()
                .encode()
            )

    compared = compare_recorded(FixtureRunner(), roots, "fixture-owner")
    assert compared["comparable"] is (other_version == "evidence-v3")
    assert tuple(row["packing_version"] for row in compared["runs"]) == (
        "evidence-v3",
        other_version,
    )
    if other_version == "evidence-v3":
        assert compared["shared_conditions"]["packing_version"] == "evidence-v3"
    else:
        assert compared["shared_conditions"] is None
