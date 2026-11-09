"""Pure Coordinate portable verification; never provisions storage or dispatches IO."""

from research_assistant.agent_evidence import all_tools
from research_assistant.comparison_manifest import checked_record
from research_assistant.contracts import CorpusManifest, Passage, canonical_json, text_sha256
from research_assistant.coordinate_contracts import (
    CoordinateBundle,
    CoordinateCheckpoint,
    WorkerEvidence,
    WorkerSnapshot,
)
from research_assistant.coordinate_evidence import CoordinateEvidence, CoordinateJoin
from research_assistant.evidence import EvidenceError, _member
from research_assistant.research_tools import PassagePayload, PassageSearchPayload


class _PortableEvidence(CoordinateEvidence):
    def __init__(self, bundle: CoordinateBundle):
        self.task, self.plan, self.corpus = bundle.task, bundle.plan, bundle.corpus

    def manifest(self) -> CorpusManifest:
        return self.corpus

    def _sources(self, snapshot: WorkerSnapshot, manifest: CorpusManifest) -> tuple[Passage, ...]:
        # Portable verification checks embedded supplied bytes and source identities. It does
        # not assert access to original raw files or semantic correctness of those excerpts.
        passages: dict[str, Passage] = {}
        for tool in all_tools(snapshot.result):
            payload = tool.result.payload
            selected = (
                payload.passages
                if isinstance(payload, PassageSearchPayload)
                else (payload.passage,)
                if isinstance(payload, PassagePayload)
                else ()
            )
            for passage in selected:
                _member(passage, manifest, {p.paper_id for p in manifest.papers})
                if passage.passage_id in passages and passages[passage.passage_id] != passage:
                    raise EvidenceError("coordinate_conflicting_source")
                passages[passage.passage_id] = passage
        return tuple(passages.values())


def verify_coordinate_bundle(bundle: CoordinateBundle) -> CoordinateJoin:
    try:
        bundle = checked_record(CoordinateBundle, canonical_json(bundle).encode())
        task, plan = bundle.task, bundle.plan
        objects = {o.sha256: o.body for o in bundle.objects}
        if (
            task.checkpoint_hash is None
            or task.report_hash is None
            or task.manifest_hash is None
            or task.status != bundle.report.status
            or task.report_hash != text_sha256(canonical_json(bundle.report))
            or task.manifest_hash != bundle.provenance.identity_hash
            or bundle.report.run_manifest_hash != task.manifest_hash
            or bundle.captured_at < task.created_at
            or bundle.report.corpus_id != bundle.corpus.corpus_id
        ):
            raise ValueError("published identity")
        checkpoint = CoordinateCheckpoint.model_validate_json(objects[task.checkpoint_hash])
        if (
            checkpoint.phase != "terminal"
            or bundle.provenance.checkpoint_hash != checkpoint.identity_hash
        ):
            raise ValueError("terminal checkpoint")
        required = {task.checkpoint_hash, task.report_hash, task.manifest_hash}
        if objects[task.report_hash] != canonical_json(bundle.report) or objects[
            task.manifest_hash
        ] != canonical_json(bundle.provenance):
            raise ValueError("published objects")
        pairs = []
        for slot in checkpoint.slots:
            if slot.snapshot_hash is None or slot.evidence_hash is None:
                raise ValueError("missing worker")
            snapshot = WorkerSnapshot.model_validate_json(objects[slot.snapshot_hash])
            evidence = WorkerEvidence.model_validate_json(objects[slot.evidence_hash])
            required.update((slot.snapshot_hash, slot.evidence_hash))
            pairs.append((snapshot, evidence))
        if set(objects) != required:
            raise ValueError("object closure")
        expected = _PortableEvidence(bundle).join(checkpoint, tuple(pairs), bundle.reservations)
        if expected.report != bundle.report or expected.provenance != bundle.provenance:
            raise ValueError("reconstructed report")
        if task.evidence_ids != tuple(c.passage_id for c in expected.report.citations):
            raise ValueError("root evidence inventory")
        if plan.identity_hash != checkpoint.plan_hash:
            raise ValueError("plan binding")
        return expected
    except (ValueError, KeyError, TypeError) as error:
        raise EvidenceError("coordinate_bundle_integrity") from error
