"""Portable diagnostics verify artifacts; they never certify scientific source support."""

import json
from datetime import date

import httpx
import pytest

from research_assistant.acquisition import TopicConfig, collect_metadata
from research_assistant.adapters.sources import SafeFetcher
from research_assistant.config import Settings
from research_assistant.contracts import ResearchRequest, RootLimits, TaskRecord
from research_assistant.corpus import freeze_collection
from research_assistant.retrieval import build_index
from research_assistant.storage import StorageError
from research_assistant.tracing import PortableRunBundle, verify_bundle
from research_assistant.workflow import FixedWorkflow


@pytest.mark.asyncio
async def test_bundle_survives_without_database_but_detects_tampering(tmp_path, capsys):
    async def resolver(host):
        return ("93.184.216.34",)

    payload = {
        "meta": {"next_cursor": None},
        "results": [{"id": "https://openalex.org/W1", "title": "Synthetic evaluation methods"}],
    }
    acquired = await collect_metadata(
        TopicConfig(topic="Portable fixture", search="evaluation", cutoff_date=date(2026, 10, 26)),
        tmp_path / "raw",
        limit=1,
        fetcher=SafeFetcher(
            transport=httpx.MockTransport(lambda req: httpx.Response(200, json=payload)),
            resolver=resolver,
        ),
    )
    corpus = freeze_collection(tmp_path, acquired.collection_id)
    build_index(tmp_path, corpus.corpus_id)
    service = FixedWorkflow(Settings(data_dir=tmp_path))
    task = service.create_task(
        ResearchRequest(question="evaluation", corpus_id=corpus.corpus_id),
        "local-user",
        limits=RootLimits(max_model_calls=0),
    )
    report = await service.execute(task.task_id, "local-user")
    bundle = service.export_bundle(task.task_id, "local-user")
    portable = PortableRunBundle.model_validate_json(bundle.model_dump_json())
    assert verify_bundle(portable) == report
    incompatible = portable.model_copy(
        update={
            "task": TaskRecord.model_validate(
                portable.task.model_dump() | {"workflow_version": "future-v2"}
            )
        }
    )
    with pytest.raises(StorageError, match="bundle_integrity"):
        verify_bundle(incompatible)
    assert portable.source_verification == "original_assets_required_for_raw_source_recheck"
    assert portable.journal_usage.model_calls == 0
    manifest = json.loads(
        next(
            item.text for item in bundle.objects if item.digest == task_hash(service, task.task_id)
        )
    )
    assert manifest["schema_version"] == "fixed-run-v2"
    assert manifest["request_schema_hash"] and manifest["report_schema_hash"]
    assert manifest["parser_versions"]
    assert all(event["started_at"] is not None for event in manifest["events"])
    assert all(
        reservation.created_at and reservation.reconciled_at for reservation in bundle.reservations
    )
    # Verification does not need a journal or source cache; those assets remain separately pinned.
    (tmp_path / "state.sqlite3").rename(tmp_path / "offline.sqlite3")
    assert verify_bundle(portable) == report
    from research_assistant.cli import main

    saved = tmp_path / "portable.json"
    saved.write_text(portable.model_dump_json())
    assert main(["inspect-bundle", "--path", str(saved)]) == 0
    assert json.loads(capsys.readouterr().out)["status"] == "verified_artifact_consistency"
    assert not (tmp_path / "state.sqlite3").exists()
    damaged = json.loads(portable.model_dump_json())
    damaged["objects"][0]["text"] += " "
    with pytest.raises(ValueError):
        verify_bundle(PortableRunBundle.model_validate_json(json.dumps(damaged)))


def task_hash(service, key):
    return service.store.get_task(key, "local-user").manifest_hash


def test_loaded_workflow_rejects_code_drift_before_task_creation(tmp_path, monkeypatch):
    service = FixedWorkflow(Settings(data_dir=tmp_path / "absent"))
    captured = service.code_hash
    monkeypatch.setattr("research_assistant.workflow.package_hash", lambda: "0" * 64)
    with pytest.raises(StorageError, match="code_changed_restart_required"):
        service.create_task(
            ResearchRequest(question="evaluation", corpus_id="corpus:1"), "local-user"
        )
    assert captured != "0" * 64 and not (tmp_path / "absent").exists()
