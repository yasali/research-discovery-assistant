"""Explicit payload retention, journal preservation, anchored paths and interruption recovery."""

import hashlib
from datetime import UTC, datetime

import pytest
import pytest_asyncio
from integration.test_fixed_workflow import prepared as prepared

from research_assistant.config import Settings
from research_assistant.contracts import ResearchRequest, RootLimits, text_sha256
from research_assistant.personal_contracts import ReportDeletionInput, RetentionPin
from research_assistant.retention import ReportRetentionService, artifact_snapshot, root_hash
from research_assistant.storage import StorageError
from research_assistant.workflow import FixedWorkflow, _exclusive_task


@pytest_asyncio.fixture
async def terminal(prepared):
    data, corpus = prepared
    workflow = FixedWorkflow(Settings(data_dir=data))
    retention = ReportRetentionService(data, workflow.store)
    task = workflow.create_task(
        ResearchRequest(question="evaluation methods", corpus_id=corpus.corpus_id),
        "owner:1",
        limits=RootLimits(max_model_calls=0),
        on_admit=retention.issue,
    )
    report = await workflow.execute(task.task_id, task.owner_id)
    assert report.status == "partial" and report.error_code == "budget_exhausted"
    task = workflow.store.get_task(task.task_id, task.owner_id)
    return workflow, retention, task, report


def request(task):
    return ReportDeletionInput(expected_root_hash=root_hash(task))


def files(directory):
    return {
        p.relative_to(directory).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in directory.rglob("*")
        if p.is_file()
    }


@pytest.mark.asyncio
async def test_explicit_delete_preserves_journal_sources_models_request_and_lock_inode(terminal):
    workflow, retention, task, report = terminal
    root = workflow.directory(task.task_id)
    lock_inode = (root / "execution.lock").stat().st_ino
    sentinel = workflow.settings.data_dir / "models/sentinel.bin"
    sentinel.parent.mkdir(exist_ok=True)
    sentinel.write_bytes(b"never delete models")
    protected = {
        name: files(workflow.settings.data_dir / name) for name in ("raw", "corpora", "models")
    }
    before_db = workflow.store.path.read_bytes()
    events = workflow.store.task_events(task.task_id, task.owner_id)
    usage = workflow.ledger.usage(task.task_id, task.owner_id)
    assert workflow.read_report(task.task_id, task.owner_id) == report
    assert retention.get(task.task_id, task.owner_id).status == "retained"
    deleted = retention.delete(task.task_id, task.owner_id, request(task))
    assert deleted.status == "deleted" and deleted.payloads
    assert all(not (root / name).exists() for name in deleted.payloads)
    assert (root / "execution.lock").stat().st_ino == lock_inode
    assert workflow.store.path.read_bytes() == before_db
    assert workflow.store.get_task(task.task_id, task.owner_id) == task
    assert workflow.store.task_events(task.task_id, task.owner_id) == events
    assert workflow.ledger.usage(task.task_id, task.owner_id) == usage
    assert protected == {name: files(workflow.settings.data_dir / name) for name in protected}
    status = workflow.inspect(task.task_id, task.owner_id)
    assert status["report"] is None and status["checkpoint_available"] is False
    assert status["retention"]["status"] == "deleted"
    assert status["request"]["question"] == task.request.question
    for read in (
        workflow.read_report,
        workflow.read_provenance,
        workflow.export_bundle,
        workflow.read_trace_document,
    ):
        with pytest.raises(StorageError, match="report_artifacts_deleted"):
            read(task.task_id, task.owner_id)
    assert retention.delete(task.task_id, task.owner_id, request(task)) == deleted


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "fault", ["foreign", "wrong_root", "protected", "active", "lock_busy", "reader_busy"]
)
async def test_refusal_has_no_filesystem_or_journal_effects(terminal, fault):
    workflow, retention, task, _ = terminal
    root = workflow.directory(task.task_id)
    owner = task.owner_id
    deletion = request(task)
    if fault == "foreign":
        owner = "owner:other"
    elif fault == "wrong_root":
        deletion = ReportDeletionInput(expected_root_hash="0" * 64)
    elif fault == "protected":
        retention.pin(
            task.task_id,
            owner,
            RetentionPin(
                kind="feedback",
                record_id="feedback:fixture",
                record_hash="a" * 64,
                created_at=datetime.now(UTC),
            ),
        )
    elif fault == "active":
        with workflow.store.transaction(write=True) as db:
            workflow.store._save_task(db, task.model_copy(update={"status": "running"}))
    before, db_before = files(root), workflow.store.path.read_bytes()
    if fault == "lock_busy":
        with _exclusive_task(root / "execution.lock"):
            with pytest.raises(StorageError):
                retention.delete(task.task_id, owner, deletion)
    elif fault == "reader_busy":
        # Deletion cannot upgrade an existing read lease in this context.
        with artifact_snapshot(workflow.settings.data_dir, task):
            with pytest.raises(StorageError):
                retention.delete(task.task_id, owner, deletion)
    else:
        with pytest.raises(StorageError):
            retention.delete(task.task_id, owner, deletion)
    assert files(root) == before and workflow.store.path.read_bytes() == db_before


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "fault",
    [
        "root_link",
        "objects_link",
        "payload_link",
        "hardlink",
        "unexpected_root",
        "unexpected_object",
        "unexpected_personal",
        "unexpected_coordinate",
    ],
)
async def test_unexpected_or_linked_layout_is_never_deleted(terminal, fault, tmp_path):
    workflow, retention, task, _ = terminal
    root = workflow.directory(task.task_id)
    sentinel = tmp_path / "protected-source.bin"
    sentinel.write_bytes(b"protected source")
    payload = next((root / "objects").iterdir())
    if fault == "root_link":
        moved = root.with_name(root.name + "-real")
        root.rename(moved)
        root.symlink_to(moved, target_is_directory=True)
    elif fault == "objects_link":
        (root / "objects").rename(root / "real-objects")
        (root / "objects").symlink_to(root / "real-objects", target_is_directory=True)
    elif fault == "payload_link":
        payload.unlink()
        payload.symlink_to(sentinel)
    elif fault == "hardlink":
        payload.unlink()
        payload.hardlink_to(sentinel)
    elif fault == "unexpected_root":
        (root / "source.xml").write_text("not disposable")
    elif fault == "unexpected_object":
        (root / "objects/not-a-cas-object.json").write_text("not disposable")
    elif fault == "unexpected_personal":
        (root / "personal/source.xml").write_text("not disposable")
    else:
        (root / "coordinate").mkdir()
        (root / "coordinate/evaluation-labels.json").write_text("synthetic protected sentinel")
    before, db_before = files(root), workflow.store.path.read_bytes()
    with pytest.raises(StorageError):
        retention.delete(task.task_id, task.owner_id, request(task))
    assert files(root) == before and workflow.store.path.read_bytes() == db_before
    assert sentinel.read_bytes() == b"protected source"


@pytest.mark.asyncio
async def test_interrupted_delete_is_durably_pending_and_only_explicit_retry_finishes(
    terminal, monkeypatch
):
    import research_assistant.retention as module

    workflow, retention, task, _ = terminal
    real_unlink = module._unlink_payload
    removed = []

    def interrupt(*args):
        if removed:
            raise OSError("interrupted unlink")
        real_unlink(*args)
        removed.append(True)

    monkeypatch.setattr(module, "_unlink_payload", interrupt)
    with pytest.raises(StorageError):
        retention.delete(task.task_id, task.owner_id, request(task))
    pending = retention.get(task.task_id, task.owner_id)
    assert pending.status == "deletion_pending" and pending.pending_at and not pending.deleted_at
    before = files(workflow.directory(task.task_id))
    with pytest.raises(StorageError, match="report_artifacts_deleted"):
        workflow.read_report(task.task_id, task.owner_id)
    assert files(workflow.directory(task.task_id)) == before
    monkeypatch.setattr(module, "_unlink_payload", real_unlink)
    done = retention.delete(task.task_id, task.owner_id, request(task))
    assert done.status == "deleted" and done.pending_at == pending.pending_at
    assert done.payloads == pending.payloads


@pytest.mark.asyncio
async def test_missing_eligibility_and_evaluation_binding_are_protected_by_default(terminal):
    workflow, retention, task, _ = terminal
    path = workflow.directory(task.task_id) / "personal/retention.json"
    path.unlink()
    before = files(workflow.directory(task.task_id))
    assert retention.get(task.task_id, task.owner_id) is None
    with pytest.raises(StorageError, match="report_retention_protected"):
        retention.delete(task.task_id, task.owner_id, request(task))
    with pytest.raises(StorageError):
        retention.issue(task)  # Cannot retroactively bless a completed root.
    assert files(workflow.directory(task.task_id)) == before


@pytest.mark.asyncio
async def test_failed_diagnostic_and_checkpoint_cannot_recreate_deleted_payloads(terminal):
    workflow, retention, task, _ = terminal
    with workflow.store.transaction(write=True) as db:
        failed = task.model_copy(
            update={
                "status": "failed",
                "report_hash": None,
                "manifest_hash": None,
                "last_error_code": "fixture_failure",
            }
        )
        workflow.store._save_task(db, failed)
    retention.delete(task.task_id, task.owner_id, request(task))
    called = []
    with pytest.raises(StorageError, match="report_artifacts_deleted"):
        workflow.store.publish_task_result(
            task.task_id,
            task.owner_id,
            status="failed",
            report_hash="a" * 64,
            manifest_hash="b" * 64,
            evidence_ids=(),
            publish=lambda: called.append(True),
        )
    with pytest.raises(StorageError, match="report_artifacts_deleted"):
        workflow.store.save_checkpoint(
            task.task_id, task.owner_id, "c" * 64, lambda: called.append(True)
        )
    assert not called


def test_retention_import_and_foreign_reads_are_passive(tmp_path, sample_task):
    data = tmp_path / "absent"
    service = ReportRetentionService(data)
    with pytest.raises(StorageError):
        service.get(sample_task.task_id, "owner:other")
    assert not data.exists()


@pytest.mark.asyncio
@pytest.mark.parametrize("damage", ["root_hash", "owner_id", "status", "notice"])
async def test_tampered_retention_companion_fails_closed_without_repair(terminal, damage):
    import json

    workflow, retention, task, _ = terminal
    path = workflow.directory(task.task_id) / "personal/retention.json"
    data = json.loads(path.read_text())
    if damage == "root_hash":
        data["root_hash"] = "a" * 64
    elif damage == "owner_id":
        data["owner_id"] = "owner:foreign"
    elif damage == "status":
        data["status"] = "deleted"
    else:
        data["retained_data"] = "All personal history erased"
    path.write_text(json.dumps(data))
    before = files(workflow.directory(task.task_id))
    for action in (
        lambda: retention.get(task.task_id, task.owner_id),
        lambda: workflow.read_report(task.task_id, task.owner_id),
        lambda: retention.delete(task.task_id, task.owner_id, request(task)),
    ):
        with pytest.raises(StorageError, match="report_retention_integrity"):
            action()
    assert files(workflow.directory(task.task_id)) == before


@pytest.mark.asyncio
async def test_report_pin_is_idempotent_and_conflicting_identity_is_refused(terminal):
    workflow, retention, task, _ = terminal
    pin = RetentionPin(
        kind="feedback",
        record_id="feedback:fixture",
        record_hash="a" * 64,
        created_at=datetime.now(UTC),
    )
    saved = retention.pin(task.task_id, task.owner_id, pin)
    assert saved.protections == (pin,)
    assert retention.pin(task.task_id, task.owner_id, pin) == saved
    with pytest.raises(StorageError, match="report_retention_pin_conflict"):
        retention.pin(task.task_id, task.owner_id, pin.model_copy(update={"record_hash": "b" * 64}))
    assert retention.get(task.task_id, task.owner_id) == saved


@pytest.mark.asyncio
async def test_unknown_reservations_remain_after_cancelled_task_artifact_deletion(prepared):
    data, corpus = prepared
    workflow = FixedWorkflow(Settings(data_dir=data))
    retention = ReportRetentionService(data, workflow.store)
    task = workflow.create_task(
        ResearchRequest(question="evaluation", corpus_id=corpus.corpus_id),
        "owner:1",
        on_admit=retention.issue,
    )
    workflow.store.claim_task(task.task_id, task.owner_id)
    workflow.ledger.reserve(
        task.task_id, task.owner_id, "fixture:unknown", "model", input_tokens=100, output_tokens=50
    )
    workflow.ledger.reconcile(task.task_id, task.owner_id, "fixture:unknown", outcome="fatal_error")
    workflow.cancel(task.task_id, task.owner_id)
    payload = workflow.directory(task.task_id) / "objects" / (text_sha256("fixture") + ".json")
    payload.parent.mkdir()
    payload.write_text("fixture")
    with workflow.store.transaction() as connection:
        before = workflow.ledger._reservations(connection, task.task_id)
    usage = workflow.ledger.usage(task.task_id, task.owner_id)
    assert before and before[0].state == "uncertain" and usage.unresolved == 1
    retention.delete(task.task_id, task.owner_id, request(task))
    with workflow.store.transaction() as connection:
        assert workflow.ledger._reservations(connection, task.task_id) == before
    assert workflow.ledger.usage(task.task_id, task.owner_id) == usage
    assert not payload.exists()


@pytest.mark.asyncio
async def test_new_payload_after_interruption_is_not_silently_added_to_deletion_plan(
    terminal, monkeypatch
):
    import research_assistant.retention as module

    workflow, retention, task, _ = terminal
    real = module._unlink_payload

    def stop(*args):
        raise OSError("interrupted")

    monkeypatch.setattr(module, "_unlink_payload", stop)
    with pytest.raises(StorageError):
        retention.delete(task.task_id, task.owner_id, request(task))
    path = workflow.directory(task.task_id) / "objects" / (text_sha256("new fixture") + ".json")
    path.write_text("new fixture")
    before = files(workflow.directory(task.task_id))
    monkeypatch.setattr(module, "_unlink_payload", real)
    with pytest.raises(StorageError, match="report_retention_layout"):
        retention.delete(task.task_id, task.owner_id, request(task))
    assert files(workflow.directory(task.task_id)) == before


@pytest.mark.asyncio
async def test_only_exact_coordinate_and_readiness_payloads_are_eligible(terminal):
    workflow, retention, task, _ = terminal
    root = workflow.directory(task.task_id)
    extra = ["readiness.json", "coordinate/plan.json", "coordinate/objects/" + "a" * 64 + ".json"]
    for name in extra:
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("controlled companion fixture")
    notice = retention.delete(task.task_id, task.owner_id, request(task))
    assert set(extra).issubset(notice.payloads)
    assert all(not (root / name).exists() for name in extra)


def _delete_child(data_dir, task_id, owner_id, expected, results, crash=False):
    import os

    import research_assistant.retention as module

    if crash:
        original = module._unlink_payload

        def exit_after_first(*args):
            original(*args)
            os._exit(17)

        module._unlink_payload = exit_after_first
    try:
        ReportRetentionService(data_dir).delete(
            task_id, owner_id, ReportDeletionInput(expected_root_hash=expected)
        )
        results.put("deleted")
    except StorageError as exc:
        results.put(exc.code)


@pytest.mark.asyncio
async def test_independent_process_cannot_delete_during_shared_saved_read(terminal):
    import multiprocessing

    workflow, retention, task, _ = terminal
    ctx = multiprocessing.get_context("spawn")
    results = ctx.Queue()
    process = ctx.Process(
        target=_delete_child,
        args=(workflow.settings.data_dir, task.task_id, task.owner_id, root_hash(task), results),
    )
    with artifact_snapshot(workflow.settings.data_dir, task):
        process.start()
        process.join(10)
        if process.is_alive():
            process.terminate()
            process.join()
            pytest.fail("deletion did not fail promptly against a reader")
        assert process.exitcode == 0 and results.get(timeout=2) == "task_busy"
        assert retention.get(task.task_id, task.owner_id).status == "retained"
    results.close()
    results.join_thread()
    assert retention.delete(task.task_id, task.owner_id, request(task)).status == "deleted"


@pytest.mark.asyncio
async def test_process_exit_after_first_unlink_preserves_pending_and_original_journal(terminal):
    import multiprocessing

    workflow, retention, task, _ = terminal
    ctx = multiprocessing.get_context("spawn")
    results = ctx.Queue()
    before = workflow.store.path.read_bytes()
    process = ctx.Process(
        target=_delete_child,
        args=(
            workflow.settings.data_dir,
            task.task_id,
            task.owner_id,
            root_hash(task),
            results,
            True,
        ),
    )
    process.start()
    process.join(10)
    if process.is_alive():
        process.terminate()
        process.join()
        pytest.fail("crash fixture did not exit")
    assert process.exitcode == 17
    assert retention.get(task.task_id, task.owner_id).status == "deletion_pending"
    assert workflow.store.path.read_bytes() == before
    with pytest.raises(StorageError, match="report_artifacts_deleted"):
        workflow.export_bundle(task.task_id, task.owner_id)
    assert retention.delete(task.task_id, task.owner_id, request(task)).status == "deleted"
    assert workflow.store.get_task(task.task_id, task.owner_id) == task
    results.close()
    results.join_thread()


@pytest.mark.asyncio
async def test_generic_or_evaluation_admission_never_gets_implicit_eligibility(prepared):
    from research_assistant.contracts import EvaluationBinding

    data, corpus = prepared
    workflow = FixedWorkflow(Settings(data_dir=data))
    retention = ReportRetentionService(data, workflow.store)
    req = ResearchRequest(question="evaluation", corpus_id=corpus.corpus_id)
    generic = workflow.create_task(req, "owner:1")
    assert retention.get(generic.task_id, generic.owner_id) is None
    assert not workflow.directory(generic.task_id).exists()
    binding = EvaluationBinding(
        evaluation_id="evaluation:fixture",
        development_task_id="dev:fixture",
        repetition=1,
        taskset_hash="a" * 64,
        source_task_file_hash="b" * 64,
        review_basis="software_fixture",
    )
    with pytest.raises(StorageError, match="report_retention_protected"):
        workflow.create_task(req, "owner:1", evaluation=binding, on_admit=retention.issue)
    assert not (data / "runs").exists()


@pytest.mark.asyncio
async def test_owned_accounting_status_stays_available_while_payload_lock_is_busy(terminal):
    workflow, retention, task, _ = terminal
    with _exclusive_task(workflow.directory(task.task_id) / "execution.lock"):
        status = workflow.inspect(task.task_id, task.owner_id)
        assert status["task_id"] == task.task_id and status["execution_active"] is True
        assert status["report"] is None and status["artifact_snapshot_busy"] is True
        assert status["request"]["question"] == task.request.question
        assert status["usage"] == workflow.ledger.usage(task.task_id, task.owner_id).model_dump(
            mode="json"
        )


def test_retention_import_constructor_and_app_creation_are_passive(tmp_path):
    import os
    import subprocess
    import sys

    script = """
import sys
from pathlib import Path
attempts = []
def deny(event, args):
    if event in {"os.mkdir", "sqlite3.connect", "socket.connect", "subprocess.Popen"}:
        attempts.append(event)
        raise RuntimeError(event)
sys.addaudithook(deny)
from research_assistant.config import Settings
from research_assistant.retention import ReportRetentionService
from research_assistant.api import create_app
settings = Settings(data_dir=Path("absent"))
service = ReportRetentionService(settings.data_dir)
application = create_app(settings)
assert application and service
assert attempts == []
"""
    result = subprocess.run(
        [sys.executable, "-B", "-c", script],
        cwd=tmp_path,
        env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr
    assert list(tmp_path.iterdir()) == []


@pytest.mark.asyncio
async def test_operation_lease_preserves_caller_validation_error_and_releases_lock(terminal):
    from research_assistant.personal_storage import PersonalError

    workflow, retention, task, _ = terminal
    with pytest.raises(PersonalError, match="personal_stale"):
        with retention.operation(task.task_id, task.owner_id):
            raise PersonalError("personal_stale")
    assert retention.delete(task.task_id, task.owner_id, request(task)).status == "deleted"
