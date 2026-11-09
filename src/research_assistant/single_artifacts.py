"""Passive single-run verification, independent of current model assets or readiness."""

from pathlib import Path

from research_assistant.acquisition import read_regular
from research_assistant.adapters.sources import SourceError
from research_assistant.budgets import BudgetLedger, _usage
from research_assistant.contracts import ResearchReport, text_sha256
from research_assistant.corpus import source_reader
from research_assistant.retention import artifact_snapshot
from research_assistant.storage import ACTIVE, StorageError, Store
from research_assistant.tracing import (
    PortableObject,
    PortableRunBundle,
    RunProvenance,
    verify_bundle,
)


def read_object(data_dir: Path, task_id: str, digest: str) -> str:
    if len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):
        raise StorageError("artifact_integrity")
    path = data_dir / "runs" / text_sha256(task_id) / "objects" / (digest + ".json")
    try:
        body = read_regular(path, 8 * 1024 * 1024).decode()
        if text_sha256(body) != digest:
            raise ValueError()
        return body
    except (SourceError, ValueError):
        raise StorageError("artifact_integrity") from None


def export_bundle(data_dir: Path, task_id: str, owner_id: str) -> PortableRunBundle:
    task = Store(data_dir / "state.sqlite3").get_task(task_id, owner_id)
    with artifact_snapshot(data_dir, task):
        return _export_bundle(data_dir, task_id, owner_id)


def _export_bundle(data_dir: Path, task_id: str, owner_id: str) -> PortableRunBundle:
    store = Store(data_dir / "state.sqlite3")
    task = store.get_task(task_id, owner_id)
    if (
        (task.request.mode, task.workflow_version)
        not in {("single", "single-v1"), ("single", "single-scoped-v1")}
        or task.report_hash is None
        or task.manifest_hash is None
        or task.status in ACTIVE
        or task.status == "cancelled"
    ):
        raise StorageError("report_unavailable")
    try:
        report_body = read_object(data_dir, task_id, task.report_hash)
        prov_body = read_object(data_dir, task_id, task.manifest_hash)
        report = ResearchReport.model_validate_json(report_body)
        prov = RunProvenance.model_validate_json(prov_body)
        keys = [
            k
            for k in (
                prov.agent_trace_hash,
                prov.packet_object_hash,
                prov.response_object_hash,
                task.checkpoint_hash,
            )
            if k is not None
        ]
        objects = {task.report_hash: report_body, task.manifest_hash: prov_body}
        for key in keys:
            objects[key] = read_object(data_dir, task_id, key)
        manifest = store.get_manifest(task.request.corpus_id)
        reader = source_reader(data_dir, manifest)
        passages = tuple(
            store.get_passage(manifest.corpus_id, c.passage_id, reader) for c in report.citations
        )
        book = BudgetLedger(store)
        with store.transaction() as connection:
            reservations = book._reservations(connection, task_id)
            usage = _usage(reservations)
        bundle = PortableRunBundle(
            task=task,
            corpus=manifest,
            passages=passages,
            reservations=reservations,
            journal_usage=usage,
            objects=tuple(PortableObject(digest=k, text=v) for k, v in objects.items()),
        )
        verify_bundle(bundle)
        if len(bundle.model_dump_json().encode()) > 16 * 1024 * 1024:
            raise StorageError("bundle_capacity")
        return bundle
    except ValueError:
        raise StorageError("artifact_integrity") from None
