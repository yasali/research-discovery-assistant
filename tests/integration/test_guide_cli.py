"""Guide command parity uses original scopes and a separately running real SDK server."""

import asyncio
import json
import sys

import pytest
from sqlalchemy import text

from research_assistant.cli import main, parser
from research_assistant.config import Settings
from research_assistant.contracts import ResearchRequest, RootLimits
from research_assistant.mcp_tools import private_mcp
from research_assistant.research_tools import normalized_result
from research_assistant.storage import StorageError


def settings_file(tmp_path):
    path = tmp_path / "guide-settings.toml"
    path.write_text("data_dir = " + json.dumps(str(tmp_path)) + "\n")
    return path


def test_mcp_and_guide_alias_help_do_not_provision(tmp_path, capsys):
    with pytest.raises(SystemExit) as exc:
        main(["mcp", "--help"])
    assert exc.value.code == 0
    assert "--corpus" in capsys.readouterr().out
    assert not list(tmp_path.iterdir())
    args = parser().parse_args(["run", "--mode", "coordinated", "--task", "task:1"])
    assert args.mode == "coordinated" and args.task == "task:1"


@pytest.mark.parametrize(
    "extra",
    [
        ["--query", "new"],
        ["--corpus", "corpus:other"],
        ["--year-from", "2000"],
        ["--paper", "paper:1"],
        ["--workers", "3"],
    ],
)
def test_original_task_alias_refuses_new_request_fields_before_work(tmp_path, extra):
    with pytest.raises(SystemExit) as exc:
        main(["run", "--task", "task:1", *extra, "--settings", str(tmp_path / "absent.toml")])
    assert exc.value.code == 2 and not list(tmp_path.iterdir())


@pytest.mark.parametrize("mode", ["coordinate", "coordinated"])
def test_coordinate_run_alias_preserves_closed_gate(tmp_path, capsys, mode):
    settings = settings_file(tmp_path)
    assert (
        main(
            [
                "run",
                "--mode",
                mode,
                "--query",
                "Question",
                "--corpus",
                "corpus:missing",
                "--settings",
                str(settings),
            ]
        )
        == 1
    )
    assert json.loads(capsys.readouterr().err)["error"] == "coordinate_mode_not_ready"
    assert not (tmp_path / "state.sqlite3").exists()


@pytest.mark.asyncio
async def test_existing_queued_owned_task_executes_without_new_root_or_reset(
    tmp_path, tool_service, capsys
):
    from research_assistant.execution import ResearchWorkflow

    workflow = ResearchWorkflow(Settings(data_dir=tmp_path))
    manifest = tool_service.store.get_manifest(tool_service.context.corpus_id)
    task = workflow.create_task(
        ResearchRequest(question="unmatchableword", corpus_id=manifest.corpus_id),
        "local-user",
        limits=RootLimits(max_model_calls=0),
    )
    settings = settings_file(tmp_path)
    result = await asyncio.to_thread(
        main, ["run", "--task", task.task_id, "--settings", str(settings)]
    )
    assert result == 0
    report = json.loads(capsys.readouterr().out)
    assert report["task_id"] == task.task_id
    current = workflow.store.get_task(task.task_id, task.owner_id)
    assert (current.request, current.limits, current.created_at, current.deadline_at) == (
        task.request,
        task.limits,
        task.created_at,
        task.deadline_at,
    )
    with workflow.store.transaction() as db:
        assert (
            db.execute(text("SELECT count(*) FROM tasks WHERE owner_id='local-user'")).scalar_one()
            == 1
        )
    usage = workflow.ledger.usage(task.task_id, task.owner_id)
    assert usage.model_calls == 0
    assert (
        await asyncio.to_thread(main, ["run", "--task", task.task_id, "--settings", str(settings)])
        == 1
    )
    capsys.readouterr()
    assert workflow.ledger.usage(task.task_id, task.owner_id) == usage


@pytest.mark.asyncio
async def test_public_cli_mcp_real_client_preserves_direct_payload_and_charges_new_host_root(
    tool_service, tmp_path, monkeypatch
):
    import research_assistant.mcp_tools as module
    from research_assistant.budgets import BudgetLedger
    from research_assistant.contracts import TaskRecord
    from research_assistant.storage import _decoded

    service = tool_service
    corpus_id = service.context.corpus_id
    paper_id = service.store.get_manifest(corpus_id).papers[0].paper_id
    direct = normalized_result(
        await service.execute("get_paper", {"paper_id": paper_id}, operation_id="direct:guide")
    )
    settings = settings_file(tmp_path)
    monkeypatch.setattr(
        module,
        "_command",
        lambda _: [
            sys.executable,
            "-I",
            "-m",
            "research_assistant",
            "mcp",
            "--corpus",
            corpus_id,
            "--settings",
            str(settings),
        ],
    )
    async with private_mcp(service) as client:
        assert client.initialization.server_info.name == "research-discovery-assistant"
        assert len(client.tools) == 5
        assert await client.call_tool("get_paper", {"paper_id": paper_id}) == direct
        assert client.sent_methods == [
            "initialize",
            "notifications/initialized",
            "tools/list",
            "tools/call",
        ]
    assert client.process.returncode is not None
    with service.store.transaction() as db:
        rows = db.execute(
            text("SELECT record,record_hash FROM tasks WHERE owner_id=:owner"),
            {"owner": "local-user"},
        ).all()
    assert len(rows) == 1
    root = _decoded(TaskRecord, rows[0][0], rows[0][1])
    assert root.limits == RootLimits(max_model_calls=0) and root.status == "cancelled"
    usage = BudgetLedger(service.store).usage(root.task_id, root.owner_id)
    assert (
        usage.tool_attempts == 1
        and usage.model_calls == usage.input_tokens == usage.output_tokens == usage.unresolved == 0
    )
    assert (
        service.ledger.usage(service.context.task_id, service.context.owner_id).tool_attempts == 1
    )
    with pytest.raises(StorageError):
        service.store.get_task(root.task_id, "owner:foreign")


@pytest.mark.asyncio
@pytest.mark.parametrize("case", ["foreign", "mode", "active", "stale", "evaluation"])
async def test_existing_task_rejections_preserve_original_root_and_journal(
    tool_service, tmp_path, capsys, case, monkeypatch
):
    from research_assistant.contracts import EvaluationBinding
    from research_assistant.execution import ResearchWorkflow

    workflow = ResearchWorkflow(Settings(data_dir=tmp_path))
    owner = "owner:foreign" if case == "foreign" else "local-user"
    options = {}
    if case == "evaluation":
        options["evaluation"] = EvaluationBinding(
            evaluation_id="evaluation:fixture",
            development_task_id="development:fixture",
            repetition=1,
            taskset_hash="1" * 64,
            source_task_file_hash="2" * 64,
            review_basis="software_fixture",
        )
    if case == "stale":
        # Fixture simulates an older producer, before the current CLI reads the root.
        workflow.code_hash = "3" * 64
        monkeypatch.setattr(workflow, "_assert_code", lambda: None)
    task = workflow.create_task(
        ResearchRequest(question="unmatchableword", corpus_id=tool_service.context.corpus_id),
        owner,
        limits=RootLimits(max_model_calls=0),
        **options,
    )
    if case == "active":
        workflow.store.claim_task(task.task_id, owner)
    before = workflow.store.get_task(task.task_id, owner)
    usage = workflow.ledger.usage(task.task_id, owner)
    settings = settings_file(tmp_path)
    args = ["run", "--task", task.task_id, "--settings", str(settings)]
    if case == "mode":
        args += ["--mode", "single"]
    assert await asyncio.to_thread(main, args) == 1
    error = json.loads(capsys.readouterr().err)["error"]
    assert (
        error
        == {
            "foreign": "task_unavailable",
            "mode": "task_mode_mismatch",
            "active": "task_inactive",
            "stale": "checkpoint_incompatible",
            "evaluation": "evaluation_task_requires_evaluator",
        }[case]
    )
    assert workflow.store.get_task(task.task_id, owner) == before
    assert workflow.ledger.usage(task.task_id, owner) == usage
