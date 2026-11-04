"""Passive installed-package checks; explicit fixture inputs, no model or storage work."""

import argparse
import asyncio
import contextlib
import hashlib
import importlib.metadata
import io
import json
import os
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

VERSIONS = (
    "langchain",
    "langchain-core",
    "langgraph",
    "langchain-ollama",
    "ollama",
    "jinja2",
    "pydantic",
    "mcp",
    "tokenizers",
)


def identity_snapshot() -> dict[str, Any]:
    """Comparable source/installed data; no model assets or current qualification required."""
    from research_assistant.agent_capabilities import (
        CapabilityQualification,
        SynthesisCapabilityQualification,
    )
    from research_assistant.agent_evidence import InvestigationResult
    from research_assistant.agent_readiness import CounterQualification
    from research_assistant.agent_state import InvestigationCheckpoint, SavedCall
    from research_assistant.agent_tokens import counter_probe_wires
    from research_assistant.code_identity import (
        default_agent_check_plan,
        default_agent_policy,
        default_agent_profile,
        default_capability_plan,
        default_model_profile,
        default_required_gaps_profile,
        lock_hash,
        package_hash,
    )
    from research_assistant.contracts import TaskRecord, text_sha256
    from research_assistant.single_readiness import public_single_recipe
    from research_assistant.tracing import RunProvenance, record_schema_hash

    recipe = public_single_recipe()
    profiles = {
        "model": default_model_profile(),
        "legacy_agent": default_agent_profile(),
        "required_gaps": default_required_gaps_profile(),
        "native_plan": default_capability_plan(),
        "copy_policy": default_agent_policy(),
        "agent_plan": default_agent_check_plan(),
    }
    return {
        "code_hash": package_hash(),
        "lock_hash": lock_hash(),
        "recipe_hash": recipe.identity_hash,
        "binding_hash": recipe.binding.identity_hash,
        "profile_hash": recipe.binding.profile_hash,
        "schemas": {
            model.__name__: record_schema_hash(model)
            for model in (
                InvestigationCheckpoint,
                SavedCall,
                InvestigationResult,
                TaskRecord,
                RunProvenance,
                CounterQualification,
                CapabilityQualification,
                SynthesisCapabilityQualification,
            )
        },
        "legacy_wires": {
            name: text_sha256(wire) for name, wire in counter_probe_wires(recipe.model_tag).items()
        },
        "wires": {
            name: text_sha256(wire)
            for name, wire in counter_probe_wires(
                recipe.model_tag, finish_policy=recipe.binding.policy
            ).items()
        },
        "packaged_files": {
            name: hashlib.sha256(path.read_bytes()).hexdigest() for name, path in profiles.items()
        },
        "versions": {name: importlib.metadata.version(name) for name in VERSIONS},
    }


def verify(fixture: Path, expected_source: str, expected_lock: str) -> dict[str, Any]:
    """Deny and record even swallowed side-effect attempts throughout package import/checks."""
    sys.dont_write_bytecode = True
    forbidden: list[str] = []
    asset_roots = tuple(
        p.resolve() / "models"
        for p in (
            Path.cwd() / "data",
            Path.cwd() / "absent-scope-data",
            fixture / "corrupt",
            fixture / "stale",
        )
    )

    def guard(event: str, args: tuple[Any, ...]) -> None:
        reason = None
        if event == "open":
            flags = args[2]
            if isinstance(flags, int) and flags & (
                os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND
            ):
                reason = "file_write"
            if isinstance(args[0], (str, bytes, os.PathLike)):
                if any(
                    Path(os.fsdecode(args[0])).resolve().is_relative_to(root)
                    for root in asset_roots
                ):
                    reason = "model_asset_read"
        if event in {
            "os.mkdir",
            "os.rename",
            "os.remove",
            "os.link",
            "os.symlink",
            "sqlite3.connect",
            "socket.connect",
            "subprocess.Popen",
        }:
            reason = event
        if reason:
            forbidden.append(reason)
            raise AssertionError("unexpected passive side effect: " + reason)

    sys.addaudithook(guard)
    import httpx

    import research_assistant
    from research_assistant.api import create_app
    from research_assistant.cli import main
    from research_assistant.code_identity import default_required_gaps_profile
    from research_assistant.config import Settings
    from research_assistant.contracts import ResearchRequest, RootLimits, TaskRecord
    from research_assistant.execution import public_modes, require_single_acceptance
    from research_assistant.finish_policies import synthesis_result, synthesis_runtime
    from research_assistant.runtime_readiness import (
        SCOPED_WORKFLOW,
        binding_for_task,
        runtime_readiness,
        scoped_configuration_hash,
        verify_runtime_readiness,
    )
    from research_assistant.single_readiness import (
        SingleReadinessScope,
        public_single_recipe,
        readiness_result,
        readiness_scope_from_result,
        require_current_scope,
        require_public_root_limits,
        scoped_readiness_root,
        single_settings_hash,
    )
    from research_assistant.storage import StorageError
    from research_assistant.tracing import PortableRunBundle, verify_bundle

    prefix = Path(sys.prefix).resolve()
    assert Path(research_assistant.__file__).resolve().is_relative_to(prefix)
    assert default_required_gaps_profile().resolve().is_relative_to(prefix)
    expected = json.loads((fixture / "snapshot.json").read_bytes())
    actual = identity_snapshot()
    assert actual == expected["identity"]
    assert actual["code_hash"] == expected_source and actual["lock_hash"] == expected_lock
    assert actual["schemas"]["InvestigationCheckpoint"] == (
        "d2a173b63747e2aa3c93892809c4c0feb3362f4fd7f340c0b02d8f97e642c8dd"
    )
    assert readiness_result(None) == {} and runtime_readiness(None, binding=None) == {}
    assert scoped_readiness_root(Path("qualifications"), None) == Path("qualifications")
    assert not Path("data").exists()
    recipe = public_single_recipe()
    frozen = SingleReadinessScope.model_validate(expected["frozen_scope"])
    assert frozen.identity_hash == expected["frozen_scope_hash"]
    try:
        require_current_scope(frozen, Settings())
    except ValueError:
        pass
    else:
        raise AssertionError("old execution scope accepted")
    assert (
        readiness_scope_from_result(
            synthesis_result(recipe.binding) | readiness_result(frozen, binding=recipe.binding)
        )
        == frozen
    )
    settings = Settings(data_dir=Path.cwd() / "absent-scope-data")
    alias = settings.model_copy(
        update={"data_dir": Path.cwd() / "missing" / ".." / "absent-scope-data"}
    )
    assert single_settings_hash(settings) == single_settings_hash(alias)
    scope = SingleReadinessScope(
        schema_version="single-readiness-scope-v1",
        purpose=recipe.version,
        attempt_id="1" * 32,
        code_hash=expected_source,
        lock_hash=expected_lock,
        settings_hash=single_settings_hash(settings),
        recipe_hash=recipe.identity_hash,
    )
    require_current_scope(scope, settings)
    base = "a" * 64
    now = datetime.now(UTC)
    task = TaskRecord(
        task_id="task:passive-metadata",
        owner_id="local-user",
        request=ResearchRequest(
            question="Metadata fixture only", corpus_id=recipe.corpus_id, mode="single"
        ),
        created_at=now,
        deadline_at=now + timedelta(seconds=120),
        workflow_version=SCOPED_WORKFLOW,
        configuration_hash=scoped_configuration_hash(base, scope),
    )
    declaration = binding_for_task(task, scope, base)
    assert declaration is not None
    runtime: dict[str, str | None] = {}
    runtime.update(synthesis_runtime(recipe.binding))
    runtime.update(runtime_readiness(declaration, binding=recipe.binding))
    assert (
        verify_runtime_readiness(
            runtime,
            task,
            code_hash=expected_source,
            lock_hash=expected_lock,
            profile_hash=recipe.binding.profile_hash,
            expected_model_tag=recipe.model_tag,
            expected_model_digest=recipe.model_digest,
        )
        == declaration
    )
    assert (
        binding_for_task(task.model_copy(update={"workflow_version": "single-v1"}), None, base)
        is None
    )
    assert require_public_root_limits(RootLimits(max_model_calls=9)).max_model_calls == 9
    try:
        require_public_root_limits(RootLimits(max_model_calls=11))
    except ValueError:
        pass
    else:
        raise AssertionError("increased public ceiling")
    closed_modes = public_modes(Settings())
    assert closed_modes == {
        "default": "fixed",
        "fixed": {"enabled": True},
        "single": {"enabled": False, "reason": "single_mode_not_ready"},
    }
    for name in ("corrupt", "stale"):
        assert public_modes(Settings(data_dir=fixture / name)) == closed_modes
    try:
        require_single_acceptance()
    except StorageError:
        pass
    else:
        raise AssertionError("baseline comparison barrier opened")
    output = io.StringIO()
    with contextlib.redirect_stdout(output):
        try:
            main(["--help"])
        except SystemExit as error:
            assert error.code == 0
    assert "modes" in output.getvalue()
    output = io.StringIO()
    with contextlib.redirect_stdout(output):
        assert main(["doctor", "--json"]) == 0
    assert json.loads(output.getvalue())["model"]["state"] == "not_checked"
    output = io.StringIO()
    with contextlib.redirect_stdout(output):
        assert main(["modes", "--json"]) == 0
    assert json.loads(output.getvalue()) == public_modes(Settings())

    async def controls() -> None:
        app = create_app(Settings())
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://localhost"
        ) as client:
            assert (await client.get("/")).status_code == 200
            assert (await client.get("/static/app.js")).status_code == 200
            assert (await client.get("/api/modes")).json() == public_modes(Settings())
            response = await client.post(
                "/api/tasks",
                json={
                    "question": "Denied fixture",
                    "corpus_id": recipe.corpus_id,
                    "mode": "single",
                },
            )
            assert (
                response.status_code == 409 and response.json()["error"] == "single_mode_not_ready"
            )
            assert not app.state.jobs

    asyncio.run(controls())
    reports = {}
    for row in expected["bundles"]:
        name = row["file"]
        assert name == Path(name).name and name.endswith(".bundle.json")
        body = (fixture / name).read_bytes()
        assert hashlib.sha256(body).hexdigest() == row["sha256"]
        bundle = PortableRunBundle.model_validate_json(body)
        report = verify_bundle(bundle)
        reports[row["checkpoint"]] = {
            "completeness": report.completeness,
            "semantic_review": report.semantic_review,
            "findings": len(report.findings),
            "citations": len(report.citations),
            "gaps": len(report.gaps),
            "usage": bundle.journal_usage.model_dump(mode="json"),
        }
        assert reports[row["checkpoint"]] == row["expected"]
    assert not Path("data").exists() and not settings.data_dir.exists() and not forbidden
    return {
        "status": "passed",
        "identity": actual,
        "historical_bundles": reports,
        "frozen_scope_hash": frozen.identity_hash,
        "current_scope_configuration_runtime_roundtrip": "passed_metadata_only",
        "legacy_absence": readiness_result(None),
        "availability": public_modes(Settings()),
        "side_effect_attempts": forbidden,
        "provider_requests": 0,
        "source_requests": 0,
        "database_access": 0,
        "model_asset_loads": 0,
        "qualification_or_activation_writes": 0,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixtures", required=True, type=Path)
    parser.add_argument("--expected-source", required=True)
    parser.add_argument("--expected-lock", required=True)
    arguments = parser.parse_args()
    print(
        json.dumps(
            verify(arguments.fixtures, arguments.expected_source, arguments.expected_lock),
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
