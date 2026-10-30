"""Per-producing-call evidence contracts over the installed framework with HTTP fixtures."""

import json

import pytest
from integration.test_investigate import call, finish
from integration.test_investigate import setup as setup
from test_agent_tokens import agent_files as agent_files
from test_tokenizer import counter_files as counter_files

from research_assistant.contracts import RootLimits
from research_assistant.evidence import EvidenceError
from research_assistant.storage import StorageError


def passages(service):
    from research_assistant.corpus import source_reader

    manifest = service.store.get_manifest(service.context.corpus_id)
    return service.store.list_passages(
        manifest.corpus_id, source_reader(service.data_dir, manifest)
    )


def claim(passage, level=None):
    return {
        "claim": "Synthetic evidence only",
        "evidence_ids": [passage.passage_id],
        "level": level or passage.source_type,
    }


def comparison(passage, completeness="partial", level=None):
    return call(
        "ModelComparison",
        {
            "completeness": completeness,
            "findings": [claim(passage, level)],
            "gaps": ["Fixture scope only"],
        },
    )


@pytest.mark.asyncio
async def test_packet_is_bound_to_exact_wire_and_delivered_passages(setup):
    from research_assistant.agent_evidence import validate_agent_comparison

    runner, service, replies, _, _, _, _ = setup
    passage = next(p for p in passages(service) if p.source_type == "full_text")
    replies.extend(
        [[call("read_passage", {"passage_id": passage.passage_id})], [comparison(passage)]]
    )
    result = await runner.propose("task:tools", "owner:tools")
    assert len(result.evidence_packets) == 2
    earlier, final = result.evidence_packets
    manifest = service.store.get_manifest(service.context.corpus_id)
    with pytest.raises(EvidenceError, match="unsupplied_citation"):
        validate_agent_comparison(result.finish, earlier, manifest)
    checked = validate_agent_comparison(result.finish, final, manifest)
    assert checked.citations[0].excerpt == passage.text
    assert checked.citations[0].producer_id == final.producer_id
    assert final.prompt_hash == result.calls[-1]["estimate"]["request_hash"]
    assert not earlier.passages and final.passages == (passage,)
    damaged = final.model_dump(mode="json")
    wire = json.loads(damaged["wire_json"])
    wire["messages"][-1]["content"] = "{}"
    damaged["wire_json"] = json.dumps(wire)
    from research_assistant.agent_evidence import AgentEvidencePacket

    with pytest.raises(ValueError):
        AgentEvidencePacket.model_validate_json(json.dumps(damaged))


@pytest.mark.asyncio
@pytest.mark.parametrize("tool", ["get_paper", "fetch_permitted_text"])
async def test_metadata_and_access_references_do_not_donate_citable_passages(setup, tool):
    runner, service, replies, _, _, _, _ = setup
    passage = next(p for p in passages(service) if p.source_type == "full_text")
    replies.extend([[call(tool, {"paper_id": passage.paper_id})], [comparison(passage)]])
    report = await runner.execute("task:tools", "owner:tools")
    assert report.status == "partial" and report.error_code == "unsupplied_citation"
    assert not report.findings and not report.comparison_rows and not report.citations


@pytest.mark.asyncio
async def test_validated_rows_preserve_conditions_units_denominator_and_uncertainty(setup):
    runner, service, replies, _, _, _, _ = setup
    passage = next(p for p in passages(service) if p.source_type == "full_text")
    cell = claim(passage)
    cell.update(qualifiers=["Synthetic split only"], uncertainty="Not evaluated")
    row = {
        "paper_id": passage.paper_id,
        "version_id": passage.version_id,
        "method": cell,
        "dataset_population": cell,
        "evaluation_split": cell,
        "metric": cell,
        "reported_result": cell,
        "units": "synthetic units",
        "denominator": "three folds",
        "uncertainty": cell,
        "limitations": [cell],
    }
    replies.extend(
        [
            [call("read_passage", {"passage_id": passage.passage_id})],
            [
                call(
                    "ModelComparison",
                    {
                        "completeness": "partial",
                        "comparison_rows": [row],
                        "gaps": ["Not comparable to other studies"],
                    },
                )
            ],
        ]
    )
    report = await runner.execute("task:tools", "owner:tools")
    assert report.status == "partial" and report.error_code is None
    assert report.comparison_rows[0].model_dump(mode="json") == row
    assert report.citations[0].text_hash == passage.text_hash
    assert report.semantic_review == "unreviewed"
    assert runner.read_report("task:tools", "owner:tools") == report
    bundle = runner.export_bundle("task:tools", "owner:tools")
    from research_assistant.tracing import verify_bundle

    assert verify_bundle(bundle) == report
    assert bundle.journal_usage.model_calls == 2 and bundle.journal_usage.tool_attempts == 1


@pytest.mark.asyncio
@pytest.mark.parametrize("fault", ["unread", "level", "version", "complete_metadata"])
async def test_invalid_evidence_discards_all_generated_conclusions(setup, fault):
    runner, service, replies, _, _, _, _ = setup
    all_passages = passages(service)
    read = next(p for p in all_passages if p.source_type == "metadata")
    selected = (
        next(p for p in all_passages if p.source_type == "full_text") if fault == "unread" else read
    )
    answer = comparison(
        selected,
        completeness="complete" if fault == "complete_metadata" else "partial",
        level="full_text" if fault == "level" else None,
    )
    if fault == "version":
        answer = call(
            "ModelComparison",
            {
                "completeness": "partial",
                "comparison_rows": [
                    {
                        "paper_id": read.paper_id,
                        "version_id": "wrong-version",
                        "method": claim(read),
                    }
                ],
                "gaps": ["Fixture"],
            },
        )
    replies.extend([[call("read_passage", {"passage_id": read.passage_id})], [answer]])
    report = await runner.execute("task:tools", "owner:tools")
    assert report.status == "partial" and report.error_code in {
        "unsupplied_citation",
        "evidence_level_mismatch",
        "wrong_paper_version",
        "incomplete_context",
    }
    assert not report.findings and not report.comparison_rows and not report.disagreements
    assert all(c.producer_id.startswith("host:") for c in report.citations)


@pytest.mark.asyncio
async def test_synthesis_exhaustion_publishes_evidence_inventory_without_model_conclusions(setup):
    runner, _, _, captured, configure, _, _ = setup
    configure(RootLimits(max_model_calls=0))
    report = await runner.execute("task:tools", "owner:tools")
    assert report.status == "partial" and report.completeness == "insufficient"
    assert report.error_code == "agent_synthesis_exhausted" and not report.findings
    assert not captured and not report.citations
    assert runner.read_report("task:tools", "owner:tools") == report


@pytest.mark.asyncio
async def test_source_change_after_read_cannot_publish_model_claims_or_changed_excerpts(
    setup, monkeypatch
):
    from research_assistant.acquisition import SourceError
    from research_assistant.storage import Store

    runner, service, replies, _, _, _, _ = setup
    passage = next(p for p in passages(service) if p.source_type == "full_text")
    replies.extend(
        [[call("read_passage", {"passage_id": passage.passage_id})], [comparison(passage)]]
    )
    original = Store.get_passage

    def changed(self, *args, **kwargs):
        if service.ledger.usage("task:tools", "owner:tools").model_calls >= 2:
            raise SourceError("cache_integrity")
        return original(self, *args, **kwargs)

    monkeypatch.setattr(Store, "get_passage", changed)
    report = await runner.execute("task:tools", "owner:tools")
    assert report.status == "failed" and report.error_code == "source_integrity"
    assert not report.citations and not report.findings


@pytest.mark.asyncio
async def test_cancelled_root_never_publishes_a_finish(setup):
    runner, service, replies, _, _, mutate, _ = setup
    replies.append([finish()])
    mutate[0] = lambda raw: service.store.transition_task("task:tools", "owner:tools", "cancelled")
    with pytest.raises(StorageError, match="task_inactive"):
        await runner.execute("task:tools", "owner:tools")
    assert service.store.get_task("task:tools", "owner:tools").report_hash is None


@pytest.mark.asyncio
async def test_rehashed_provenance_cannot_relabel_the_producing_call(setup):
    from research_assistant.contracts import ResearchReport, TaskRecord, canonical_json, text_sha256
    from research_assistant.tracing import PortableObject, RunProvenance, verify_bundle

    runner, service, replies, _, _, _, _ = setup
    passage = next(p for p in passages(service) if p.source_type == "full_text")
    replies.extend(
        [[call("read_passage", {"passage_id": passage.passage_id})], [comparison(passage)]]
    )
    report = await runner.execute("task:tools", "owner:tools")
    bundle = runner.export_bundle("task:tools", "owner:tools")
    objects = {o.digest: o.text for o in bundle.objects}
    old = bundle.task.manifest_hash
    provenance = RunProvenance.model_validate_json(objects.pop(old))
    changed = RunProvenance.model_validate(provenance.model_dump() | {"producer_id": "model:other"})
    body = canonical_json(changed)
    digest = text_sha256(body)
    objects[digest] = body
    objects.pop(bundle.task.report_hash)
    changed_report = ResearchReport.model_validate(
        report.model_dump() | {"run_manifest_hash": digest}
    )
    body = canonical_json(changed_report)
    report_hash = text_sha256(body)
    objects[report_hash] = body
    changed_task = TaskRecord.model_validate(
        bundle.task.model_dump() | {"manifest_hash": digest, "report_hash": report_hash}
    )
    damaged = bundle.model_copy(
        update={
            "task": changed_task,
            "objects": tuple(PortableObject(digest=k, text=v) for k, v in objects.items()),
        }
    )
    with pytest.raises(StorageError, match="bundle_integrity"):
        verify_bundle(damaged)


@pytest.mark.asyncio
async def test_tool_completion_after_producing_reservation_is_not_supplied_evidence(setup):
    from datetime import timedelta

    from research_assistant.agent_evidence import verify_trace
    from research_assistant.budgets import BudgetLedger, Reservation

    runner, service, replies, _, _, _, _ = setup
    passage = next(p for p in passages(service) if p.source_type == "full_text")
    replies.extend(
        [[call("read_passage", {"passage_id": passage.passage_id})], [comparison(passage)]]
    )
    result = await runner.propose("task:tools", "owner:tools")
    book = BudgetLedger(service.store)
    with service.store.transaction() as connection:
        records = book._reservations(connection, "task:tools")
    final = next(r for r in records if r.operation_id == result.evidence_packets[-1].operation_id)
    changed = tuple(
        Reservation.model_validate(
            r.model_dump() | {"reconciled_at": final.created_at + timedelta(seconds=1)}
        )
        if r.kind == "tool"
        else r
        for r in records
    )
    with pytest.raises(EvidenceError, match="agent_trace_integrity"):
        verify_trace(
            result,
            service.store.get_task("task:tools", "owner:tools"),
            service.store.get_manifest(service.context.corpus_id),
            changed,
        )


def test_conservative_abstract_label_keeps_full_text_provenance(sample_corpus):
    from research_assistant.contracts import (
        Citation,
        EvidenceItem,
        ParagraphLocator,
        ResearchReport,
    )

    manifest, stored, _ = sample_corpus
    p = stored[0]
    citation = Citation(
        passage_id=p.passage_id,
        corpus_id=p.corpus_id,
        paper_id=p.paper_id,
        version_id=p.version_id,
        source_id=p.source_id,
        source_type="full_text",
        locator=ParagraphLocator(section="ABSTRACT", paragraph_id="abstract"),
        text_hash=p.text_hash,
        excerpt=p.text,
        producer_id="model:fixture",
    )
    report = ResearchReport(
        task_id="task:fixture",
        corpus_id=p.corpus_id,
        trace_id="trace:fixture",
        status="partial",
        completeness="partial",
        findings=(
            EvidenceItem(
                claim="Abstract-only fixture", evidence_ids=(p.passage_id,), level="abstract"
            ),
        ),
        gaps=("No methods supplied",),
        citations=(citation,),
        corpus_date=manifest.created_at.date(),
        run_manifest_hash="0" * 64,
    )
    assert report.findings[0].level == "abstract" and report.citations[0].source_type == "full_text"


@pytest.mark.parametrize("reverse", [False, True])
def test_every_citation_must_match_level_even_when_last_citation_is_permitted(
    sample_corpus, reverse
):
    from research_assistant.contracts import (
        Citation,
        EvidenceItem,
        ParagraphLocator,
        ResearchReport,
    )

    manifest, stored, _ = sample_corpus
    p = stored[0]
    citations = tuple(
        Citation(
            passage_id=f"passage:{i}",
            corpus_id=p.corpus_id,
            paper_id=p.paper_id,
            version_id=p.version_id,
            source_id=p.source_id,
            source_type="full_text",
            locator=ParagraphLocator(section=section, paragraph_id=str(i)),
            text_hash=p.text_hash,
            excerpt=p.text,
            producer_id="model:fixture",
        )
        for i, section in enumerate(("Methods", "ABSTRACT"))
    )
    if reverse:
        citations = tuple(reversed(citations))
    with pytest.raises(ValueError, match="evidence level differs"):
        ResearchReport(
            task_id="task:fixture",
            corpus_id=p.corpus_id,
            trace_id="trace:fixture",
            status="partial",
            completeness="partial",
            findings=(
                EvidenceItem(
                    claim="Must reject methods as abstract",
                    evidence_ids=tuple(c.passage_id for c in citations),
                    level="abstract",
                ),
            ),
            gaps=("Fixture",),
            citations=citations,
            corpus_date=manifest.created_at.date(),
            run_manifest_hash="0" * 64,
        )


@pytest.mark.asyncio
async def test_complete_native_finish_publishes_only_after_structural_validation(setup):
    runner, service, replies, _, _, _, _ = setup
    passage = next(p for p in passages(service) if p.source_type == "full_text")
    replies.extend(
        [
            [call("read_passage", {"passage_id": passage.passage_id})],
            [comparison(passage, completeness="complete")],
        ]
    )
    report = await runner.execute("task:tools", "owner:tools")
    assert (
        report.status == "completed"
        and report.completeness == "complete"
        and report.error_code is None
    )
    assert report.citations[0].producer_id.startswith("model:agent:model:")
    assert runner.read_report("task:tools", "owner:tools") == report


@pytest.mark.asyncio
async def test_unsent_retrieved_passage_remains_host_inventory_when_synthesis_cannot_fit(
    setup, monkeypatch
):
    runner, service, replies, captured, _, _, _ = setup
    passage = next(p for p in passages(service) if p.source_type == "full_text")
    replies.append([call("read_passage", {"passage_id": passage.passage_id})])
    original = runner.counter.estimate

    def exhausted(wire):
        estimate = original(wire)
        if service.ledger.usage("task:tools", "owner:tools").tool_attempts:
            return estimate.model_copy(update={"estimated_input": 20001})
        return estimate

    monkeypatch.setattr(runner.counter, "estimate", exhausted)
    report = await runner.execute("task:tools", "owner:tools")
    assert report.status == "partial" and report.error_code == "agent_synthesis_exhausted"
    assert len(captured) == 1 and not report.findings and not report.comparison_rows
    assert report.citations[0].excerpt == passage.text
    assert report.citations[0].producer_id == "host:task:tools"
    assert runner.read_report("task:tools", "owner:tools") == report


@pytest.mark.asyncio
async def test_cancel_at_atomic_publication_boundary_leaves_no_report_reference(setup, monkeypatch):
    runner, service, replies, _, _, _, _ = setup
    replies.append([finish()])
    original = runner.store.publish_task_result

    def cancel(task_id, owner_id, **kwargs):
        service.store.transition_task(task_id, owner_id, "cancelled")
        return original(task_id, owner_id, **kwargs)

    monkeypatch.setattr(runner.store, "publish_task_result", cancel)
    with pytest.raises(StorageError, match="task_inactive"):
        await runner.execute("task:tools", "owner:tools")
    current = service.store.get_task("task:tools", "owner:tools")
    assert (
        current.status == "cancelled"
        and current.report_hash is None
        and current.manifest_hash is None
    )


@pytest.mark.asyncio
async def test_deadline_at_publication_discards_model_finish_and_keeps_host_inventory(
    setup, monkeypatch
):
    from datetime import timedelta

    import research_assistant.storage as storage

    runner, service, replies, _, _, _, _ = setup
    passage = next(p for p in passages(service) if p.source_type == "full_text")
    replies.extend(
        [
            [call("read_passage", {"passage_id": passage.passage_id})],
            [comparison(passage, completeness="complete")],
        ]
    )
    original = runner.store.publish_task_result

    class Expired:
        @classmethod
        def now(cls, tz):
            return service.store.get_task("task:tools", "owner:tools").deadline_at + timedelta(
                seconds=1
            )

    def expire(*args, **kwargs):
        monkeypatch.setattr(storage, "datetime", Expired)
        return original(*args, **kwargs)

    monkeypatch.setattr(runner.store, "publish_task_result", expire)
    report = await runner.execute("task:tools", "owner:tools")
    assert report.status == "partial" and report.error_code == "deadline_exhausted"
    assert not report.findings and not report.comparison_rows
    assert report.citations[0].producer_id == "host:task:tools"
    assert runner.read_report("task:tools", "owner:tools") == report


@pytest.mark.asyncio
async def test_recorded_estimate_cannot_diverge_from_the_reserved_allowance(setup):
    from research_assistant.agent_evidence import verify_trace
    from research_assistant.budgets import BudgetLedger

    runner, service, replies, _, _, _, _ = setup
    replies.append([finish()])
    result = await runner.propose("task:tools", "owner:tools")
    call_record = result.calls[0].copy()
    call_record["estimate"] = call_record["estimate"] | {
        "estimated_input": call_record["estimate"]["estimated_input"] + 1
    }
    changed = result.model_copy(update={"calls": (call_record,)})
    book = BudgetLedger(service.store)
    with service.store.transaction() as connection:
        reservations = book._reservations(connection, "task:tools")
    with pytest.raises(EvidenceError, match="agent_trace_integrity"):
        verify_trace(
            changed,
            service.store.get_task("task:tools", "owner:tools"),
            service.store.get_manifest(service.context.corpus_id),
            reservations,
        )
