"""Finite check driver fixtures do not qualify an actual agent or scientific quality."""

import asyncio
import json
import shutil
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest
from integration.test_investigate import call
from integration.test_investigate import setup as setup
from test_agent_readiness import response_for
from test_agent_tokens import agent_files as agent_files
from test_tokenizer import counter_files as counter_files

from research_assistant.adapters.model import ModelError
from research_assistant.contracts import RootLimits, canonical_json, text_sha256
from research_assistant.corpus import source_reader


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "style",
    [
        "baseline",
        "compact-v1",
        "synthesis-1024-v1",
        "synthesis-2048-v1",
        "findings-v1",
        "conditional",
        "conditional-limits",
        "conditional-gaps",
        "conditional-required-gaps",
    ],
)
@pytest.mark.parametrize("fault", ["none", "unknown", "publication", "cancelled"])
async def test_one_driver_root_retains_trace_report_and_usage_but_fixture_cannot_pass(
    setup, agent_files, tmp_path, monkeypatch, fault, style
):
    import research_assistant.agent_check as module
    from research_assistant.agent_check import run_agent_check

    runner, service, _, _, _, _, _ = setup
    assets, base, profile = agent_files
    finish_view = "full"
    conditional = style in (
        "conditional",
        "conditional-limits",
        "conditional-gaps",
        "conditional-required-gaps",
    )
    selected_policy = {
        "conditional-limits": "findings-on-synthesis-limits-v1",
        "conditional-gaps": "findings-on-synthesis-gaps-v1",
        "conditional-required-gaps": "findings-on-synthesis-required-gaps-v1",
    }.get(style, "findings-on-synthesis-v1")
    if conditional:
        from research_assistant.finish_policies import SynthesisCounterProfile

        value = SynthesisCounterProfile.from_baseline(
            json.loads(profile.read_bytes()), policy=selected_policy
        )
        profile = profile.with_name("synthesis-profile.json")
        profile.write_text(canonical_json(value))
        style = "synthesis-2048-v1"
    if style == "findings-v1":
        from research_assistant.agent_tokens import agent_tool_definitions

        finish_view, style = "findings-v1", "synthesis-2048-v1"
        value = json.loads(profile.read_bytes())
        value["tool_schema_sha256"] = text_sha256(
            json.dumps(
                agent_tool_definitions(finish_view=finish_view),
                sort_keys=True,
                ensure_ascii=False,
                separators=(",", ":"),
            )
        )
        profile = profile.with_name("candidate-profile.json")
        profile.write_text(json.dumps(value))
    shutil.copytree(assets / "models", service.data_dir / "models")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(
        module, "load_agent_qualification", lambda *a, **k: SimpleNamespace(identity=None)
    )
    monkeypatch.setattr(
        module, "load_capability_qualification", lambda *a, **k: SimpleNamespace(identity=None)
    )
    manifest = service.store.get_manifest(service.context.corpus_id)
    passage = next(
        p
        for p in service.store.list_passages(
            manifest.corpus_id, source_reader(service.data_dir, manifest)
        )
        if p.source_type == "full_text"
    )
    plan = tmp_path / "check.json"
    plan.write_text(
        json.dumps(
            {
                "schema_version": "single-agent-check-v1",
                "purpose": "public_development_actual_agent_check",
                "corpus_id": manifest.corpus_id,
                "corpus_hash": text_sha256(canonical_json(manifest)),
                "question": "Read the requested fixture passage, then finish partial.",
                "limits": RootLimits().model_dump(mode="json"),
            }
        )
    )
    if fault == "publication":
        from research_assistant.storage import StorageError

        def reject_publication(*args, **kwargs):
            raise StorageError("synthetic_publish_failure")

        monkeypatch.setattr(module.InvestigationRunner, "_publish", reject_publication)
    chats = []

    def serve(request):
        raw = response_for(request.url.path)
        if request.url.path == "/api/chat":
            chats.append(request)
            decision = (
                call("read_passage", {"passage_id": passage.passage_id})
                if len(chats) == 1
                else call(
                    "ModelComparison",
                    {
                        "completeness": "partial",
                        "findings": [
                            {
                                "claim": "Fixture only",
                                "evidence_ids": [passage.passage_id],
                                "level": "full_text",
                            }
                        ],
                        "gaps": ["Fixture scope"],
                    },
                )
            )
            if fault == "unknown":
                decision = call("shell", {"command": "denied"})
            if fault == "cancelled":
                raise asyncio.CancelledError()
            raw.update(prompt_eval_count=100, eval_count=20)
            raw["message"] = {"role": "assistant", "content": "", "tool_calls": [decision]}
        return httpx.Response(200, json=raw)

    result = await run_agent_check(
        runner.settings,
        base,
        profile,
        plan,
        runner.capability_plan,
        runner.policy_path,
        transport=httpx.MockTransport(serve),
        synthesis_style=style,
        **({"finish_view": finish_view} if finish_view != "full" else {}),
        **({"finish_policy": selected_policy} if conditional else {}),
    )
    assert not result["actual_agent_check_passed"] and result["evidence_kind"] == "fixture"
    if conditional:
        assert result["synthesis_finish_binding"]["policy"] == selected_policy
        assert Path(result["record"]).parts[:3] == (
            "experiments",
            "synthesis-finish-variants",
            result["synthesis_finish_binding_hash"],
        )
    if finish_view != "full":
        assert result["finish_binding"]["view"] == finish_view
        assert Path(result["record"]).parts[:3] == (
            "experiments",
            "finish-schema-variants",
            result["finish_binding_hash"],
        )
    if style != "baseline":
        from research_assistant.investigate import COMPACT_FINAL, FINAL

        assert result["synthesis_style"] == style
        assert result["synthesis_instruction_hash"] == text_sha256(
            FINAL + COMPACT_FINAL if style == "compact-v1" else FINAL
        )
        assert result["synthesis_output_limit"] == (
            2048 if style == "synthesis-2048-v1" else 1024 if style == "synthesis-1024-v1" else 512
        )
        assert result["acceptance_scope"] == "separate_candidate_not_baseline_or_frozen_comparison"
    else:
        assert "synthesis_style" not in result and "acceptance_scope" not in result
    directory = Path(result["record"]).parent
    assert (directory / "observation.json").is_file()
    if fault == "none":
        assert result["checks_passed"] and len(chats) == 2
        assert result["usage"]["model_calls"] == 2 and result["usage"]["tool_attempts"] == 1
        assert result["usage"]["unresolved"] == 0 and result["report_status"] == "partial"
        assert (directory / "bundle.json").is_file()
    elif fault == "publication":
        assert result["status"] == "failed" and result["error"] == "synthetic_publish_failure"
        assert result["usage"]["model_calls"] == 2 and result["bundle_hash"] is None
    elif fault == "unknown":
        assert not result["checks_passed"] and result["error"] == "agent_unknown_tool"
        assert result["usage"]["model_calls"] == 1 and result["usage"]["tool_attempts"] == 0
        assert (directory / "bundle.json").is_file()
    else:
        assert result["status"] == "cancelled" and result["error"] == "task_cancelled"
        assert result["usage"]["unresolved"] == 1 and result["usage"]["model_calls"] == 1
        assert result["task_status"] == "cancelled"
    assert service.store.get_manifest(manifest.corpus_id) == manifest
    assert result["limits"] == RootLimits().model_dump(mode="json")


@pytest.mark.asyncio
@pytest.mark.parametrize("denial", ["qualification", "corpus", "limits"])
async def test_preflight_denial_creates_no_run_or_root(
    setup, agent_files, tmp_path, monkeypatch, denial
):
    import research_assistant.agent_check as module

    runner, service, _, _, _, _, _ = setup
    assets, base, profile = agent_files
    shutil.copytree(assets / "models", service.data_dir / "models")
    monkeypatch.chdir(tmp_path)
    manifest = service.store.get_manifest(service.context.corpus_id)
    record = {
        "schema_version": "single-agent-check-v1",
        "purpose": "public_development_actual_agent_check",
        "corpus_id": manifest.corpus_id,
        "corpus_hash": text_sha256(canonical_json(manifest)),
        "question": "Fixture only",
        "limits": RootLimits().model_dump(mode="json"),
    }
    if denial == "corpus":
        record["corpus_hash"] = "0" * 64
    if denial == "limits":
        record["limits"]["max_model_calls"] = 11

    def reject(*args, **kwargs):
        raise ModelError("agent_native_capability_not_qualified")

    monkeypatch.setattr(
        module, "load_agent_qualification", lambda *a, **k: SimpleNamespace(identity=None)
    )
    monkeypatch.setattr(
        module,
        "load_capability_qualification",
        reject if denial == "qualification" else lambda *a, **k: SimpleNamespace(identity=None),
    )
    plan = tmp_path / "check.json"
    plan.write_text(json.dumps(record))
    before = service.store.get_task("task:tools", "owner:tools")
    with pytest.raises(ModelError):
        await module.run_agent_check(
            runner.settings,
            base,
            profile,
            plan,
            runner.capability_plan,
            runner.policy_path,
            transport=httpx.MockTransport(lambda r: pytest.fail("denied driver dispatched")),
        )
    assert not Path("experiments").exists()
    assert service.store.get_task("task:tools", "owner:tools") == before


def test_agent_check_help_is_passive(tmp_path, monkeypatch, capsys):
    from research_assistant.cli import main

    monkeypatch.chdir(tmp_path)
    with pytest.raises(SystemExit) as exit:
        main(["agent-smoke", "--help"])
    assert exit.value.code == 0 and "agent-smoke" in capsys.readouterr().out
    assert not Path("data").exists() and not Path("experiments").exists()
