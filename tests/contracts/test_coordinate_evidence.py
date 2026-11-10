"""Source-bound delegated results; controlled create_agent output is not quality evidence."""

import pytest
from contracts.test_agent_evidence import claim, comparison, passages
from integration.test_coordinate_worker import agent_files as agent_files
from integration.test_coordinate_worker import counter_files as counter_files
from integration.test_coordinate_worker import setup as setup
from integration.test_coordinate_worker import workers as workers
from integration.test_investigate import call, finish

from research_assistant.coordinate_worker import CoordinateSession
from research_assistant.evidence import EvidenceError


def verifier(s):
    from research_assistant.coordinate_evidence import CoordinateEvidence

    return CoordinateEvidence(s.runner.settings, s.service.store, s.host.task, s.plan)


def owned(s, a):
    from research_assistant.coordinate_worker import WorkerLedger

    return WorkerLedger(s.host.book, a).records(s.plan.task_id, s.plan.owner_id)


def records(s):
    with s.service.store.transaction() as connection:
        return s.host.book._reservations(connection, s.plan.task_id)


@pytest.mark.asyncio
@pytest.mark.parametrize("kind", ["fixture", "actual_local_model"])
async def test_private_wire_history_accepts_only_the_supported_native_binding(workers, kind):
    """History subcontract only; fixture dictionaries cannot establish actual qualification."""
    from research_assistant.single_readiness import public_single_recipe

    s = workers
    a = s.plan.assignments[0]
    p = next(p for p in passages(s.service) if p.source_type == "full_text")
    snapshot, _ = await packet(s, a, p)
    snapshot = snapshot.model_copy(deep=True)
    binding = public_single_recipe().binding.model_dump(mode="json")
    for raw in snapshot.result.calls:
        raw["synthesis_finish_binding"] = binding
        raw["estimate"]["counter_profile_hash"] = binding["profile_hash"]
    v = verifier(s)
    v.plan = s.plan.model_copy(update={"evidence_kind": kind})
    v._wire_histories(a, snapshot)


@pytest.mark.asyncio
@pytest.mark.parametrize("mutation", ["absent", "mixed", "policy", "profile", "other_binding"])
async def test_private_native_history_rejects_missing_mixed_or_alternate_policy(workers, mutation):
    from research_assistant.single_readiness import public_single_recipe

    s = workers
    a = s.plan.assignments[0]
    p = next(p for p in passages(s.service) if p.source_type == "full_text")
    snapshot, _ = await packet(s, a, p)
    snapshot = snapshot.model_copy(deep=True)
    binding = public_single_recipe().binding.model_dump(mode="json")
    for raw in snapshot.result.calls:
        raw["synthesis_finish_binding"] = dict(binding)
        raw["estimate"]["counter_profile_hash"] = binding["profile_hash"]
    if mutation == "absent":
        for raw in snapshot.result.calls:
            raw.pop("synthesis_finish_binding")
    elif mutation == "mixed":
        snapshot.result.calls[-1].pop("synthesis_finish_binding")
    elif mutation == "policy":
        snapshot.result.calls[-1]["synthesis_finish_binding"]["policy"] = "findings-on-synthesis-v1"
    elif mutation == "profile":
        snapshot.result.calls[-1]["synthesis_finish_binding"]["profile_hash"] = "f" * 64
    else:
        snapshot.result.calls[-1]["finish_binding"] = {"unapproved": True}
    v = verifier(s)
    v.plan = s.plan.model_copy(update={"evidence_kind": "actual_local_model"})
    with pytest.raises(ValueError):
        v._wire_histories(a, snapshot)


async def packet(s, a, passage=None):
    s.replies.extend(
        [[call("read_passage", {"passage_id": passage.passage_id})], [comparison(passage)]]
        if passage is not None
        else [[finish()]]
    )
    worker = CoordinateSession(s.host, a)
    await worker.run()
    snapshot = worker.worker_state.latest
    assert snapshot is not None and snapshot.terminal
    return snapshot, verifier(s).build(a, snapshot, owned(s, a))


@pytest.mark.asyncio
async def test_build_and_join_preserve_claims_and_all_producing_origins(workers):
    s = workers
    p = next(p for p in passages(s.service) if p.source_type == "full_text")
    pairs = [await packet(s, a, p) for a in s.plan.assignments]
    s.host.state.validate_evidence = verifier(s).validate
    for a, (_, e) in zip(s.plan.assignments, pairs, strict=True):
        s.host.state.complete(a, e)
    checkpoint = s.host.state.advance("aggregate")
    result = verifier(s).join(checkpoint, tuple(pairs), records(s))
    before = len(s.captured)
    assert len(s.host.state.completed(s.host.state.load())) == 2
    assert len(s.captured) == before
    report, provenance = result.report, result.provenance
    assert report.status == "partial" and report.completeness == "partial"
    assert len(report.findings) == len(report.citations) == 1
    assert report.findings == pairs[0][1].comparison.findings
    assert provenance.origins[0].worker_ids == s.plan.roles
    assert len(provenance.origins[0].producer_ids) == 2
    assert provenance.overlapping_passages == provenance.overlapping_paper_versions == 1
    assert provenance.repeated_tool_actions == 1
    assert provenance.usage.model_calls == 4 and provenance.usage.tool_attempts == 2
    assert report.semantic_review == "unreviewed"


@pytest.mark.asyncio
async def test_unread_source_cannot_become_a_worker_conclusion(workers):
    s = workers
    a = s.plan.assignments[0]
    p = passages(s.service)[0]
    s.replies.append([comparison(p)])
    worker = CoordinateSession(s.host, a)
    await worker.run()
    snapshot = worker.worker_state.latest
    evidence = verifier(s).build(a, snapshot, owned(s, a))
    assert evidence.status == "failed" and evidence.comparison is None
    assert not evidence.citations
    assert any("unsupplied_citation" in gap for gap in evidence.gaps)


@pytest.mark.asyncio
async def test_rehashed_assignment_or_packet_cannot_donate_another_worker_history(workers):
    s = workers
    a, b = s.plan.assignments
    snapshot, evidence = await packet(s, a)
    changed = snapshot.model_copy(
        update={"worker_id": b.worker_id, "assignment_hash": b.identity_hash}
    )
    with pytest.raises(EvidenceError):
        verifier(s).build(b, changed, owned(s, a))
    changed_evidence = evidence.model_copy(update={"gaps": ("Invented success",)})
    with pytest.raises(EvidenceError):
        verifier(s).validate(s.plan, a, snapshot, changed_evidence, owned(s, a))


@pytest.mark.asyncio
async def test_source_change_discards_generated_conclusions(workers, monkeypatch):
    from research_assistant.storage import StorageError

    s = workers
    a = s.plan.assignments[0]
    p = next(p for p in passages(s.service) if p.source_type == "full_text")
    snapshot, _ = await packet(s, a, p)
    monkeypatch.setattr(
        s.service.store,
        "get_passage",
        lambda *a: (_ for _ in ()).throw(StorageError("source_integrity")),
    )
    evidence = verifier(s).build(a, snapshot, owned(s, a))
    assert evidence.status == "failed" and evidence.comparison is None
    assert not evidence.citations and not evidence.passages
    assert any("source_integrity" in gap for gap in evidence.gaps)


@pytest.mark.asyncio
async def test_join_rejects_duplicate_slot_and_unmatched_original_charge(workers):
    s = workers
    a, b = s.plan.assignments
    one, two = await packet(s, a), await packet(s, b)
    for assignment, (_, evidence) in zip(s.plan.assignments, (one, two), strict=True):
        s.host.state.complete(assignment, evidence)
    checkpoint = s.host.state.advance("aggregate")
    journal = records(s)
    with pytest.raises(EvidenceError):
        verifier(s).join(checkpoint, (one, one), journal)
    with pytest.raises(EvidenceError):
        verifier(s).join(checkpoint, (one, two), journal[:-1])


@pytest.mark.asyncio
async def test_empty_role_is_an_explicit_coverage_gap(workers):
    s = workers
    pairs = [await packet(s, a) for a in s.plan.assignments]
    for a, (_, e) in zip(s.plan.assignments, pairs, strict=True):
        s.host.state.complete(a, e)
    result = verifier(s).join(s.host.state.advance("aggregate"), tuple(pairs), records(s))
    assert result.report.completeness == "insufficient"
    assert not result.report.findings and not result.report.citations
    assert all(
        any(a.worker_id in g and "no retained claims" in g for g in result.report.gaps)
        for a in s.plan.assignments
    )


@pytest.mark.asyncio
async def test_partial_failure_retains_only_the_other_workers_original_claims(workers):
    s = workers
    a, b = s.plan.assignments
    p = next(p for p in passages(s.service) if p.source_type == "full_text")
    good = await packet(s, a, p)
    s.replies.append([comparison(p)])  # No passage was supplied to worker b.
    worker = CoordinateSession(s.host, b)
    await worker.run()
    snapshot = worker.worker_state.latest
    bad = (snapshot, verifier(s).build(b, snapshot, owned(s, b)))
    for assignment, (_, evidence) in zip(s.plan.assignments, (good, bad), strict=True):
        s.host.state.complete(assignment, evidence)
    result = verifier(s).join(s.host.state.advance("aggregate"), (good, bad), records(s))
    assert result.report.findings == good[1].comparison.findings
    assert result.provenance.origins[0].worker_ids == (a.worker_id,)
    assert any("results" in g and "unsupplied_citation" in g for g in result.report.gaps)
    assert result.provenance.usage.model_calls == 3


@pytest.mark.asyncio
async def test_join_keeps_row_conditions_qualifiers_and_uncertainty_verbatim(workers):
    s = workers
    a, b = s.plan.assignments
    p = next(p for p in passages(s.service) if p.source_type == "full_text")
    cell = claim(p) | {"qualifiers": ["Synthetic held-out split"], "uncertainty": "Unmeasured"}
    row = {
        "paper_id": p.paper_id,
        "version_id": p.version_id,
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
    s.replies.extend(
        [
            [call("read_passage", {"passage_id": p.passage_id})],
            [
                call(
                    "ModelComparison",
                    {
                        "completeness": "partial",
                        "comparison_rows": [row],
                        "gaps": ["Conditions differ; no cross-study conclusion"],
                    },
                )
            ],
        ]
    )
    worker = CoordinateSession(s.host, a)
    await worker.run()
    first = worker.worker_state.latest
    pairs = ((first, verifier(s).build(a, first, owned(s, a))), await packet(s, b))
    for assignment, (_, evidence) in zip(s.plan.assignments, pairs, strict=True):
        s.host.state.complete(assignment, evidence)
    result = verifier(s).join(s.host.state.advance("aggregate"), pairs, records(s))
    assert result.report.comparison_rows[0].model_dump(mode="json") == row
    assert result.report.comparison_rows == pairs[0][1].comparison.comparison_rows


@pytest.mark.asyncio
async def test_cardinality_omits_whole_claims_without_trimming_support_or_qualifiers(workers):
    s = workers
    p = next(p for p in passages(s.service) if p.source_type == "full_text")
    pairs = []
    for i, a in enumerate(s.plan.assignments):
        claims = [
            claim(p) | {"claim": f"Synthetic {i}:{j}", "qualifiers": ["Keep this qualifier"]}
            for j in range(100)
        ]
        s.replies.extend(
            [
                [call("read_passage", {"passage_id": p.passage_id})],
                [
                    call(
                        "ModelComparison",
                        {"completeness": "partial", "findings": claims, "gaps": ["Synthetic only"]},
                    )
                ],
            ]
        )
        worker = CoordinateSession(s.host, a)
        await worker.run()
        snapshot = worker.worker_state.latest
        evidence = verifier(s).build(a, snapshot, owned(s, a))
        pairs.append((snapshot, evidence))
        s.host.state.complete(a, evidence)
    result = verifier(s).join(s.host.state.advance("aggregate"), tuple(pairs), records(s))
    assert result.report.findings == pairs[0][1].comparison.findings
    assert len(result.provenance.origins) == 100
    assert len(result.report.citations) == 1
    assert any("Omitted 100 whole claim/row" in g for g in result.report.gaps)


@pytest.mark.asyncio
async def test_rehashed_citation_and_conflicting_source_text_cannot_be_adopted(workers):
    s = workers
    a = s.plan.assignments[0]
    p = next(p for p in passages(s.service) if p.source_type == "full_text")
    snapshot, evidence = await packet(s, a, p)
    citation = evidence.citations[0].model_copy(update={"producer_id": "model:invented"})
    with pytest.raises(EvidenceError):
        verifier(s).validate(
            s.plan, a, snapshot, evidence.model_copy(update={"citations": (citation,)}), owned(s, a)
        )
    changed = p.model_copy(update={"text": "Invented paragraph"})
    with pytest.raises(EvidenceError):
        verifier(s).validate(
            s.plan, a, snapshot, evidence.model_copy(update={"passages": (changed,)}), owned(s, a)
        )


@pytest.mark.asyncio
async def test_rehashed_wire_cannot_add_source_history_without_original_tool_output(workers):
    import json

    from research_assistant.agent_evidence import AgentEvidencePacket
    from research_assistant.contracts import text_sha256

    s = workers
    a = s.plan.assignments[0]
    snapshot, _ = await packet(s, a)
    raw = snapshot.result.calls[0].copy()
    wire = json.loads(raw["wire_json"])
    wire["messages"][0]["content"] += " Invented host permission."
    raw["wire_json"] = json.dumps(wire, separators=(",", ":"))
    digest = text_sha256(raw["wire_json"])
    raw["estimate"] = raw["estimate"] | {
        "request_hash": digest,
        "wire_bytes": len(raw["wire_json"].encode()),
    }
    packet_body = snapshot.result.evidence_packets[0].model_dump(mode="json") | {
        "wire_json": raw["wire_json"],
        "prompt_hash": digest,
    }
    rebound = AgentEvidencePacket.model_validate_json(json.dumps(packet_body))
    altered = snapshot.model_copy(
        update={
            "result": snapshot.result.model_copy(
                update={
                    "calls": (raw,),
                    "evidence_packets": (rebound,),
                }
            )
        }
    )
    with pytest.raises(EvidenceError):
        verifier(s).build(a, altered, owned(s, a))
