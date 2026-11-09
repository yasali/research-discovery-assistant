"""Explicit structured CLI actions with no caller-selected identity or implicit execution."""

import json

import pytest
from contracts.test_personal_feedback import original as original
from contracts.test_personal_feedback import prepared as prepared

from research_assistant.cli import main


def config(tmp_path):
    path = tmp_path / "settings.toml"
    data = tmp_path / "personal-cli-data"
    path.write_text("data_dir = " + json.dumps(str(data)) + "\n")
    return path, data


def payload(tmp_path, value):
    path = tmp_path / "input.json"
    path.write_text(json.dumps(value))
    return path


def invoke(args, capsys):
    result = main(args)
    streams = capsys.readouterr()
    return result, json.loads(streams.out or streams.err)


def test_cli_missing_lists_and_preview_are_passive(tmp_path, capsys):
    settings, data = config(tmp_path)
    for command, key in [("preferences", "preferences"), ("feedback", "feedback")]:
        result, value = invoke(["personal", command, "list", "--settings", str(settings)], capsys)
        assert result == 0 and value[key] == []
    draft = payload(
        tmp_path,
        {
            "corpus_id": "corpus:preview",
            "explicit": {
                "question": "Exact literal",
                "filters": {"year_from": None, "full_text_only": False},
            },
        },
    )
    result, preview = invoke(
        ["personal", "preview", "--input", str(draft), "--settings", str(settings)], capsys
    )
    assert result == 0 and preview["request"]["question"] == "Exact literal"
    assert preview["request"]["filters"]["full_text_only"] is False
    assert not data.exists()


def test_cli_save_inspect_edit_delete_purge_and_strict_authority(tmp_path, capsys):
    settings, data = config(tmp_path)
    source = payload(tmp_path, {"preference": {"kind": "topic", "value": "Exact saved topic"}})
    result, saved = invoke(
        ["personal", "preferences", "save", "--input", str(source), "--settings", str(settings)],
        capsys,
    )
    assert result == 0 and saved["version"] == 1
    key = saved["preference_id"]
    before = (data / "personal/preferences.sqlite3").stat().st_ino
    assert (
        invoke(
            ["personal", "preferences", "get", "--preference", key, "--settings", str(settings)],
            capsys,
        )[1]
        == saved
    )
    source = payload(
        tmp_path, {"expected_version": 1, "preference": {"kind": "topic", "value": "Changed topic"}}
    )
    result, changed = invoke(
        [
            "personal",
            "preferences",
            "edit",
            "--preference",
            key,
            "--input",
            str(source),
            "--settings",
            str(settings),
        ],
        capsys,
    )
    assert result == 0 and changed["version"] == 2
    source = payload(tmp_path, {"expected_version": 2})
    assert (
        invoke(
            [
                "personal",
                "preferences",
                "delete",
                "--preference",
                key,
                "--input",
                str(source),
                "--settings",
                str(settings),
            ],
            capsys,
        )[0]
        == 0
    )
    assert invoke(["personal", "preferences", "purge", "--settings", str(settings)], capsys)[0] == 0
    assert (data / "personal/preferences.sqlite3").stat().st_ino == before
    source = payload(
        tmp_path, {"preference": {"kind": "full_text_only", "value": False}, "owner_id": "other"}
    )
    assert (
        invoke(
            [
                "personal",
                "preferences",
                "save",
                "--input",
                str(source),
                "--settings",
                str(settings),
            ],
            capsys,
        )[0]
        == 1
    )


@pytest.mark.parametrize("mode", ["single", "coordinate"])
def test_cli_personal_run_preserves_unavailable_mode_gates(tmp_path, capsys, mode):
    settings, data = config(tmp_path)
    draft = {
        "mode": mode,
        "corpus_id": "corpus:preview",
        "explicit": {"question": "Exact question"},
    }
    source = payload(tmp_path, draft)
    result, preview = invoke(
        ["personal", "preview", "--input", str(source), "--settings", str(settings)], capsys
    )
    assert result == 0
    source = payload(tmp_path, {"draft": draft, "preview_hash": preview["preview_hash"]})
    result, failed = invoke(
        ["personal", "run", "--input", str(source), "--settings", str(settings)], capsys
    )
    assert result == 1 and failed["error"] == mode + "_mode_not_ready"
    assert not data.exists()


def test_cli_never_accepts_owner_override(tmp_path):
    settings, data = config(tmp_path)
    with pytest.raises(SystemExit) as exc:
        main(["personal", "preferences", "list", "--owner", "foreign", "--settings", str(settings)])
    assert exc.value.code == 2 and not data.exists()


@pytest.mark.asyncio
async def test_cli_owned_feedback_review_and_development_export_end_to_end(
    original, tmp_path, capsys
):
    from research_assistant.contracts import ResearchRequest
    from research_assistant.retention import ReportRetentionService

    service, workflow, previous, report, captured = original
    task = workflow.create_task(
        ResearchRequest(question=previous.request.question, corpus_id=previous.request.corpus_id),
        "local-user",
        on_admit=ReportRetentionService(service.settings.data_dir, workflow.store).public_admission,
    )
    await workflow.execute(task.task_id, task.owner_id)
    settings = tmp_path / "cli-owned.toml"
    settings.write_text(
        "data_dir = "
        + json.dumps(str(service.settings.data_dir))
        + '\nmodel_tag = "fixture-model"\nexpected_model_digest = "'
        + "0" * 64
        + '"\n'
    )
    suffix = ["--settings", str(settings)]
    result, claims = invoke(["personal", "claims", "--task", task.task_id, *suffix], capsys)
    assert result == 0 and claims["claims"]
    claim = claims["claims"][0]
    source = payload(
        tmp_path,
        {
            "task_id": task.task_id,
            "report_hash": claim["report_hash"],
            "claim_id": claim["claim_id"],
            "source_passage_ids": claim["item"]["evidence_ids"],
            "note": "Explicit CLI development note",
            "idempotency_key": "cli:key",
        },
    )
    result, saved = invoke(
        ["personal", "feedback", "submit", "--input", str(source), *suffix], capsys
    )
    assert result == 0 and saved["verification_status"] == "unverified"
    source = payload(
        tmp_path,
        {
            "expected_version": 0,
            "outcome": "accepted_for_development",
            "source_passage_ids": claim["item"]["evidence_ids"],
            "note": "Attributed local software review",
        },
    )
    result, review = invoke(
        [
            "personal",
            "feedback",
            "review",
            "--feedback",
            saved["feedback_id"],
            "--input",
            str(source),
            *suffix,
        ],
        capsys,
    )
    assert result == 0 and review["version"] == 1
    source = payload(
        tmp_path,
        {
            "expected_review_version": 1,
            "expected_version": 0,
            "expected_behavior": "Retain conditions and exact citations",
        },
    )
    result, draft = invoke(
        [
            "personal",
            "feedback",
            "draft",
            "--feedback",
            saved["feedback_id"],
            "--input",
            str(source),
            *suffix,
        ],
        capsys,
    )
    assert result == 0 and draft["approval"] == "draft_unapproved"
    result, exported = invoke(
        ["personal", "drafts", "export", "--draft", draft["draft_id"], "--version", "1", *suffix],
        capsys,
    )
    assert result == 0 and exported["purpose"] == "development_only"
    assert exported["feedback"] == saved and exported["review"] == review
    assert (
        invoke(["personal", "exports", "get", "--export", exported["export_id"], *suffix], capsys)[
            1
        ]
        == exported
    )
    assert len(captured) == 2  # Only the two setup fixture reports; CLI feedback never infers.
