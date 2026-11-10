"""Comparison admission and scheduling fixtures; never model or human-review evidence."""

import asyncio
import copy
import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest

from research_assistant.budgets import Reservation, _usage
from research_assistant.config import Settings
from research_assistant.contracts import ModelIdentity, RootLimits, canonical_json, text_sha256
from research_assistant.storage import StorageError

ROOT = Path(__file__).resolve().parents[2]
PLAN = ROOT / "configs/investigate-development.json"


def module():
    from research_assistant import investigate_comparison

    return investigate_comparison


def test_original_definition_and_exact_serial_schedule():
    m = module()
    definition = m._parent(PLAN)
    slots = m.schedule(definition)
    assert len(slots) == 15 and len({s["slot"] for s in slots}) == 15
    assert [s["arm"] for s in slots[:4]] == [
        "matched_fixed",
        "single_baseline",
        "single_baseline",
        "matched_fixed",
    ]
    assert all(s["arm"] == "single_description_variant" for s in slots[10:])
    assert all(s["status"] == "not_started" and s["usage"] is None for s in slots)


def test_changed_parent_rejected_before_reading_dependencies(tmp_path, monkeypatch):
    m = module()
    path = tmp_path / "configs/investigate-development.json"
    path.parent.mkdir()
    plan = json.loads(PLAN.read_text())
    plan["frozen_file_sha256"] = {"evals/held-out.jsonl": "0" * 64}
    path.write_text(json.dumps(plan))
    reads = []
    original = m.read_regular

    def read(p, limit):
        reads.append(p)
        return original(p, limit)

    monkeypatch.setattr(m, "read_regular", read)
    with pytest.raises(m.ComparisonError, match="comparison_parent_changed"):
        m.load_definition(path)
    assert reads == [path]


def test_passive_check_without_manifest_never_provisions(tmp_path, monkeypatch):
    m = module()
    monkeypatch.setattr(Path, "mkdir", lambda *a, **k: pytest.fail("mkdir"))
    settings = Settings(data_dir=tmp_path / "absent")
    result = m.check_comparison(settings, PLAN)
    assert result["status"] == "blocked"
    assert result["reason"] == "comparison_manifest_required"
    assert result["parent_plan_hash"] == m.PARENT_HASH
    assert not settings.data_dir.exists()


@pytest.mark.parametrize("relative", ["../escape.json", "/tmp/escape.json", "nested/../../x"])
def test_input_references_cannot_escape_before_read(tmp_path, relative):
    m = module()
    reference = m.FileReference(path=relative, sha256="0" * 64)
    with pytest.raises(m.ComparisonError, match="comparison_input_path"):
        m.read_reference(tmp_path, reference)


def test_input_symlink_is_rejected_even_inside_directory(tmp_path):
    m = module()
    inputs = tmp_path / "experiments/investigate-comparison-inputs"
    inputs.mkdir(parents=True)
    (inputs / "real.json").write_text("{}")
    (inputs / "link.json").symlink_to(inputs / "real.json")
    with pytest.raises(m.ComparisonError, match="comparison_input_path"):
        m.read_reference(tmp_path, m.FileReference(path="link.json", sha256=text_sha256("{}")))


def test_reference_hash_checked_before_json_parse(tmp_path):
    m = module()
    inputs = tmp_path / "experiments/investigate-comparison-inputs"
    inputs.mkdir(parents=True)
    (inputs / "bad.json").write_text("not-json")
    with pytest.raises(m.ComparisonError, match="comparison_input_changed"):
        m.read_reference(tmp_path, m.FileReference(path="bad.json", sha256="0" * 64))


def prediction():
    m = module()
    return {
        "kind": "prediction",
        "parent_plan_hash": m.PARENT_HASH,
        "recorded_at": datetime.now(UTC).isoformat(),
        "attributed_to": "Fixture reviewer",
        "tool_use": "I predict an extra passage read when search returns relevant passages.",
        "cited_evidence": "I expect the same evidence IDs but more explicit inspection.",
        "latency": "I expect additional latency from another bounded tool call.",
        "retrospective": False,
    }


@pytest.mark.parametrize(
    "field,value",
    [
        ("retrospective", True),
        ("tool_use", "approve"),
        ("cited_evidence", " "),
        ("recorded_at", (datetime.now(UTC) + timedelta(days=1)).isoformat()),
    ],
)
def test_approval_or_retrospective_prediction_is_not_learning_evidence(field, value):
    m = module()
    body = prediction() | {field: value}
    with pytest.raises((m.ComparisonError, ValueError)):
        m.validate_prediction(json.dumps(body).encode(), datetime.now(UTC))


def test_attributed_prediction_is_consistency_only():
    m = module()
    body = m.validate_prediction(json.dumps(prediction()).encode(), datetime.now(UTC))
    assert body.attributed_to == "Fixture reviewer"


def test_cli_comparison_check_is_passive_and_run_requires_manifest(tmp_path, capsys):
    from research_assistant.cli import main, parser

    config = tmp_path / "settings.toml"
    config.write_text(f'data_dir = "{tmp_path / "absent"}"\n')
    assert main(["comparison-check", "--plan", str(PLAN), "--settings", str(config)]) == 1
    assert json.loads(capsys.readouterr().out)["reason"] == "comparison_manifest_required"
    with pytest.raises(SystemExit):
        parser().parse_args(["comparison-run", "--plan", str(PLAN)])
    assert not (tmp_path / "absent").exists()


def test_manifest_cannot_override_limits_or_acceptance():
    m = module()
    with pytest.raises(ValueError):
        m.ExecutionManifest.model_validate_json(json.dumps({"allow_fixture": True}))


def test_plan_outcomes_remain_unmodified_by_schedule():
    m = module()
    definition = m._parent(PLAN)
    before = copy.deepcopy(definition.body)
    m.schedule(definition)[0]["status"] = "starting"
    assert definition.body == before


@pytest.fixture
def manifest_inputs(tmp_path, monkeypatch):
    m = module()
    plan = tmp_path / "configs/investigate-development.json"
    plan.parent.mkdir()
    plan.write_bytes(PLAN.read_bytes())
    definition = m._parent(plan)
    # This fixture exercises gates after execution identity under the historical epoch.
    # The explicit LangGraph dependency changes today's lock hash without changing that
    # immutable comparison plan. Simulate its original installed lock only in this fixture;
    # production still rejects the real current/historical mismatch (tested below).
    historical_lock = definition.body["frozen_context"]["lock_hash"]
    monkeypatch.setattr(m, "lock_hash", lambda: historical_lock)
    inputs = tmp_path / m.INPUTS
    inputs.mkdir(parents=True)
    settings = Settings(data_dir=tmp_path / "absent")

    def write(name, body):
        path = inputs / name
        raw = json.dumps(body).encode()
        path.write_bytes(raw)
        return {"path": name, "sha256": text_sha256(raw.decode())}

    attributed = {
        "parent_plan_hash": m.PARENT_HASH,
        "recorded_at": datetime.now(UTC).isoformat(),
        "attributed_to": "Fixture reviewer",
        "corpus_hash": definition.body["frozen_context"]["corpus_hash"],
    }
    body = {
        "schema_version": "investigate-comparison-execution-v1",
        "parent_plan_hash": m.PARENT_HASH,
        "code_hash": m.package_hash(),
        "lock_hash": m.lock_hash(),
        "settings_hash": text_sha256(canonical_json(settings)),
        "prediction": write("prediction.json", prediction()),
        "source_review": write(
            "sources.json",
            attributed
            | {
                "kind": "source_readiness",
                "task_ids": m.TASK_IDS,
                "scope_and_limitations": (
                    "Fixture source-scope statement only; no human or semantic qualification."
                ),
                "ready_for_development_exercise": True,
            },
        ),
        "cache_backend": write(
            "cache.json",
            attributed
            | {
                "kind": "cache_backend_conditions",
                "conditions": (
                    "Fixture condition statement only; no model process or warmth was observed."
                ),
                "same_resident_model": True,
                "frozen_source_cache": True,
                "concurrent_requests": 1,
                "implicit_warmup": False,
            },
        ),
        "variant_profile": write(
            "profile.json", definition.body["one_variable"]["expected_derived_variant_profile"]
        ),
        "qualifications": {key: "0" * 64 for key in m.ReceiptHashes.model_fields},
        "frozen_at": datetime.now(UTC).isoformat(),
    }
    manifest = inputs / "execution.json"
    manifest.write_text(json.dumps(body))
    # This fixture isolates manifest gates from unavailable historical local artifacts.
    # Parent authentication remains real; source/qualification gates are NOT accepted.
    monkeypatch.setattr(m, "load_definition", m._parent)
    return settings, plan, manifest, definition, body, write


def test_complete_fixture_records_cannot_bypass_actual_agent_gate(manifest_inputs, monkeypatch):
    m = module()
    settings, plan, manifest, *_ = manifest_inputs
    monkeypatch.setattr(m, "_workflows", lambda *a: pytest.fail("constructed runtime"))
    monkeypatch.setattr(Path, "mkdir", lambda *a, **k: pytest.fail("mkdir"))
    assert m.check_comparison(settings, plan, manifest)["reason"] == "single_mode_not_ready"
    assert not settings.data_dir.exists()


def test_current_lock_cannot_reuse_frozen_historical_comparison(manifest_inputs, monkeypatch):
    m = module()
    settings, plan, manifest, definition, *_ = manifest_inputs
    # Isolate changed-lock rejection from the checkout's dependency metadata. The project
    # may legitimately restore the historical lock; this test still supplies a different one.
    current = "f" * 64 if definition.body["frozen_context"]["lock_hash"] != "f" * 64 else "e" * 64
    assert current != definition.body["frozen_context"]["lock_hash"]
    monkeypatch.setattr(m, "lock_hash", lambda: current)
    monkeypatch.setattr(m, "_workflows", lambda *a: pytest.fail("constructed runtime"))
    assert m.check_comparison(settings, plan, manifest)["reason"] == "comparison_execution_identity"
    assert not settings.data_dir.exists()


@pytest.mark.parametrize("field", ["code_hash", "lock_hash", "settings_hash", "parent_plan_hash"])
def test_stale_execution_identity_blocks_before_runtime(manifest_inputs, monkeypatch, field):
    m = module()
    settings, plan, manifest, _, body, _ = manifest_inputs
    body[field] = "f" * 64
    manifest.write_text(json.dumps(body))
    monkeypatch.setattr(m, "_workflows", lambda *a: pytest.fail("runtime"))
    assert m.check_comparison(settings, plan, manifest)["reason"] == "comparison_execution_identity"


@pytest.mark.parametrize(
    "which", ["prediction", "source_review", "cache_backend", "variant_profile"]
)
def test_changed_attributed_input_is_rejected(manifest_inputs, which):
    m = module()
    settings, plan, manifest, _, body, _ = manifest_inputs
    target = manifest.parent / body[which]["path"]
    target.write_bytes(target.read_bytes() + b" ")
    assert m.check_comparison(settings, plan, manifest)["reason"] == "comparison_input_changed"
    assert not settings.data_dir.exists()


def test_duplicate_manifest_fields_and_unknown_override_are_rejected(manifest_inputs):
    m = module()
    settings, plan, manifest, _, body, _ = manifest_inputs
    manifest.write_text(json.dumps(body)[:-1] + ', "code_hash": "' + body["code_hash"] + '"}')
    assert m.check_comparison(settings, plan, manifest)["reason"] == "comparison_input_invalid"
    manifest.write_text(json.dumps(body | {"allow_fixture": True}))
    assert m.check_comparison(settings, plan, manifest)["reason"] == "comparison_input_invalid"


def test_manifest_outside_inputs_and_symlinked_input_directory_are_rejected(manifest_inputs):
    m = module()
    settings, plan, manifest, _, body, _ = manifest_inputs
    outside = plan.parent / "outside.json"
    outside.write_text(json.dumps(body))
    assert m.check_comparison(settings, plan, outside)["reason"] == "comparison_input_path"
    original = manifest.parent
    moved = original.with_name("elsewhere")
    original.rename(moved)
    original.symlink_to(moved, target_is_directory=True)
    assert m.check_comparison(settings, plan, manifest)["reason"] == "comparison_input_path"


def test_frozen_prompt_drift_is_not_an_execution_code_update(manifest_inputs, monkeypatch):
    import research_assistant.investigate as runtime

    m = module()
    settings, plan, manifest, *_ = manifest_inputs
    monkeypatch.setattr(runtime, "FINAL", runtime.FINAL + "changed")
    assert m.check_comparison(settings, plan, manifest)["reason"] == "comparison_protocol_changed"


@pytest.fixture
def scheduled_fixture(manifest_inputs, monkeypatch):
    m = module()
    settings, plan, manifest_path, definition, body, _ = manifest_inputs
    controls = {"failure": None, "after": None}
    roots, calls = {}, []
    output = definition.root / "experiments/investigate-comparison" / m.PARENT_HASH

    class Runner:
        model_output_limit = 512

        def __init__(self, arm):
            self.arm = arm
            self.store = SimpleNamespace(get_task=lambda key, owner: roots[key])

        def create_task(self, request, owner, *, limits, evaluation):
            saved = json.loads((output / "results.json").read_text())
            row = next(row for row in saved["outcomes"] if row["status"] == "starting")
            assert len(saved["outcomes"]) == 15 and row["root_id"] is None
            assert row["root_link"] == "uncertain_until_create_returns"
            assert limits == RootLimits() and owner == "local-user"
            assert (
                evaluation.taskset_hash
                == definition.body["task_selection"]["selected_taskset_hash"]
            )
            assert (
                evaluation.source_task_file_hash
                == definition.body["task_selection"]["source_task_file_hash"]
            )
            assert request.mode == ("fixed" if self.arm == "matched_fixed" else "single")
            root = SimpleNamespace(
                task_id=f"task:fixture-{len(roots)}",
                status="queued",
                report_hash=None,
                manifest_hash=None,
                last_error_code=None,
            )
            roots[root.task_id] = root
            calls.append((self.arm, evaluation.development_task_id))
            if controls["failure"] == "lost_root_link":
                raise StorageError("fixture_create_result_lost")
            return root

        async def execute(self, task_id, owner):
            rows = json.loads((output / "results.json").read_text())["outcomes"]
            assert any(row["root_id"] == task_id and row["status"] == "queued" for row in rows)
            root = roots[task_id]
            root.status = "running"
            if controls["failure"] == "cancelled":
                raise asyncio.CancelledError()
            if controls["failure"] == "exception":
                raise RuntimeError("synthetic-private-provider-payload")
            root.status = "partial"
            root.report_hash = "1" * 64
            if controls["after"]:
                controls["after"]()
            return SimpleNamespace()

        def cancel(self, task_id, owner):
            roots[task_id].status = "cancelled"

        def diagnostic_trace(self, task_id, owner):
            uncertain = controls["failure"] == "uncertain"
            overrun = controls["failure"] == "overrun"
            reservation = Reservation(
                task_id=task_id,
                operation_id="fixture-call",
                kind="model",
                input_reserved=100,
                output_reserved=512,
                actual_input=None if uncertain else 101 if overrun else 50,
                actual_output=None if uncertain else 10,
                state="uncertain" if uncertain else "settled",
                outcome="ok",
            )
            return SimpleNamespace(usage=_usage((reservation,)), reservations=(reservation,))

    runners = {
        arm: Runner(arm)
        for arm in ("matched_fixed", "single_baseline", "single_description_variant")
    }
    prepared = m.Prepared(
        definition,
        m.ExecutionManifest.model_validate_json(manifest_path.read_bytes()),
        manifest_path,
        text_sha256(manifest_path.read_text()),
        settings,
        runners,
    )
    checks = []

    def prepare(*args):
        checks.append(True)
        if controls["failure"] == "recheck" and len(checks) == 3:
            raise m.ComparisonError("comparison_source_changed")
        return prepared

    # Offline scheduling only: qualification and actual-agent acceptance are deliberately
    # replaced internally. No public bypass, actual model, or human readiness claim.
    monkeypatch.setattr(m, "prepare_comparison", prepare)
    monkeypatch.setattr(m, "material_claims", lambda report: ())
    return settings, plan, manifest_path, controls, calls, output, roots, checks


@pytest.mark.asyncio
async def test_all_fifteen_slots_execute_serially_without_filling_review_denominators(
    scheduled_fixture,
):
    m = module()
    settings, plan, manifest, _, calls, output, roots, checks = scheduled_fixture
    result = await m.run_comparison(settings, plan, manifest)
    assert result["status"] == "completed" and len(calls) == len(roots) == 15
    assert len(checks) == 16
    assert [arm for arm, _ in calls[:4]] == [
        "matched_fixed",
        "single_baseline",
        "single_baseline",
        "matched_fixed",
    ]
    assert all(arm == "single_description_variant" for arm, _ in calls[10:])
    assert all(
        row["status"] == "partial" and row["total_material_claims"] == 0
        for row in result["outcomes"]
    )
    assert all(row["usage"]["input_tokens"] == 50 for row in result["outcomes"])
    assert result["review"]["support_precision"] is None
    assert result["review"]["successful_tasks"] is None and result["review"]["reviewed_tasks"] == 0
    assert json.loads((output / "results.json").read_text()) == result
    with pytest.raises(m.ComparisonError, match="comparison_execution_already_claimed"):
        await m.run_comparison(settings, plan, manifest)
    assert len(roots) == 15


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "failure", ["uncertain", "overrun", "cancelled", "exception", "lost_root_link", "recheck"]
)
async def test_stop_retains_every_slot_original_usage_and_unknown_root_link(
    scheduled_fixture, failure
):
    m = module()
    settings, plan, manifest, controls, calls, _, _, _ = scheduled_fixture
    controls["failure"] = failure
    result = await m.run_comparison(settings, plan, manifest)
    assert result["status"] == "stopped" and len(result["outcomes"]) == 15
    assert len(calls) == 1
    first = result["outcomes"][0]
    if failure == "uncertain":
        assert first["usage"]["unresolved"] == 1
        assert first["usage"]["input_tokens"] == 100 and first["usage"]["output_tokens"] == 512
    elif failure == "overrun":
        assert first["usage"]["input_tokens"] == 101
    elif failure == "lost_root_link":
        assert first["root_id"] is None and first["usage"] is None
        assert first["root_link"] == "uncertain_until_create_returns"
    elif failure == "cancelled":
        assert first["status"] == "cancelled"
    assert all(row["status"] == "not_started" for row in result["outcomes"][2:])
    assert "synthetic-private-provider-payload" not in json.dumps(result)
    with pytest.raises(m.ComparisonError, match="comparison_execution_already_claimed"):
        await m.run_comparison(settings, plan, manifest)


@pytest.mark.asyncio
async def test_manifest_changed_between_slots_stops_before_next_root(scheduled_fixture):
    m = module()
    settings, plan, manifest, controls, calls, *_ = scheduled_fixture
    controls["after"] = lambda: manifest.write_text(manifest.read_text() + " ")
    result = await m.run_comparison(settings, plan, manifest)
    assert len(calls) == 1 and result["status"] == "stopped"
    assert result["outcomes"][1]["error"] == "comparison_input_changed"
    assert result["outcomes"][1]["root_id"] is None


@pytest.mark.parametrize("gate", ["cap", "source", "qualification", "imported_code"])
def test_preflight_rejections_never_create_roots_or_outputs(manifest_inputs, monkeypatch, gate):
    import research_assistant.execution as execution

    m = module()
    settings, plan, manifest, definition, _, _ = manifest_inputs
    calls = []

    def deny(code):
        def blocked(*args):
            raise m.ComparisonError(code)

        return blocked

    class PassiveRunner:
        model_output_limit = 4000 if gate == "cap" else 512

        def _assert_code(self):
            calls.append("code")
            if gate == "imported_code":
                raise StorageError("code_changed_restart_required")

    monkeypatch.setattr(execution, "require_single_acceptance", lambda: None)
    monkeypatch.setattr(m, "_workflows", lambda *a: {"matched_fixed": PassiveRunner()})
    monkeypatch.setattr(
        m,
        "_sources",
        deny("comparison_source_changed")
        if gate == "source"
        else lambda *a: calls.append("source"),
    )
    monkeypatch.setattr(m, "_qualifications", deny("agent_counter_not_qualified"))
    monkeypatch.setattr(Path, "mkdir", lambda *a, **k: pytest.fail("mkdir before admission"))
    result = m.check_comparison(settings, plan, manifest)
    assert (
        result["reason"]
        == {
            "cap": "comparison_output_cap",
            "source": "comparison_source_changed",
            "qualification": "agent_counter_not_qualified",
            "imported_code": "code_changed_restart_required",
        }[gate]
    )
    assert not (definition.root / "experiments/investigate-comparison").exists()
    assert not settings.data_dir.exists()


def test_frozen_tracked_input_drift_is_checked_before_history(tmp_path):
    m = module()
    plan = tmp_path / "configs/investigate-development.json"
    plan.parent.mkdir()
    plan.write_bytes(PLAN.read_bytes())
    tasks = tmp_path / "evals/dev.jsonl"
    tasks.parent.mkdir()
    tasks.write_text("changed public development file")
    with pytest.raises(m.ComparisonError, match="comparison_frozen_input_changed"):
        m.load_definition(plan)


@pytest.mark.parametrize(
    "which,update",
    [
        ("source_review", {"task_ids": ["dev-01"]}),
        ("source_review", {"ready_for_development_exercise": False}),
        ("cache_backend", {"concurrent_requests": 2}),
        ("cache_backend", {"implicit_warmup": True}),
        ("cache_backend", {"corpus_hash": "f" * 64}),
    ],
)
def test_evidence_scope_and_backend_conditions_are_required(manifest_inputs, which, update):
    m = module()
    settings, plan, manifest, _, body, write = manifest_inputs
    path = manifest.parent / body[which]["path"]
    record = json.loads(path.read_text()) | update
    body[which] = write(path.name, record)
    manifest.write_text(json.dumps(body))
    assert m.check_comparison(settings, plan, manifest)["reason"] in {
        "comparison_evidence_scope",
        "comparison_input_invalid",
    }


@pytest.mark.asyncio
async def test_cancelled_parent_task_stops_scheduling_and_keeps_journal(scheduled_fixture):
    m = module()
    settings, plan, manifest, controls, calls, *_ = scheduled_fixture
    controls["failure"] = "cancelled"
    result = await m.run_comparison(settings, plan, manifest)
    first = result["outcomes"][0]
    assert len(calls) == 1 and first["status"] == "cancelled"
    assert first["usage"]["model_calls"] == 1 and first["usage"]["output_tokens"] == 10
    assert len(first["reservations"]) == 1


@pytest.mark.asyncio
async def test_existing_incomplete_claim_is_never_reexecuted(scheduled_fixture):
    m = module()
    settings, plan, manifest, _, calls, output, *_ = scheduled_fixture
    output.mkdir(parents=True)
    (output / "interrupted-intent").write_text("No root association was recovered.")
    with pytest.raises(m.ComparisonError, match="comparison_execution_already_claimed"):
        await m.run_comparison(settings, plan, manifest)
    assert calls == []


@pytest.fixture
def qualification_fixture(manifest_inputs, monkeypatch):
    import research_assistant.adapters.tokenizer as tokenizer
    from research_assistant.adapters.model import Qualification
    from research_assistant.agent_readiness import qualification_directory
    from research_assistant.agent_variants import BoundDescriptionVariant
    from research_assistant.evidence import CURRENT_PACKING_VERSION, SYSTEM_INSTRUCTION
    from research_assistant.execution import ResearchWorkflow

    m = module()
    settings, plan, manifest_path, definition, body, _ = manifest_inputs
    expected = definition.body["frozen_context"]["expected_model"]
    identity = ModelIdentity(
        model_tag=expected["tag"],
        digest=expected["digest"],
        runtime_version=expected["runtime"],
        template_hash=expected["template_hash"],
        template_source="gguf_chat_template",
        context_tokens=24000,
        tokenizer_model="gpt2",
    )
    monkeypatch.setattr(tokenizer, "QwenCounter", lambda *a: SimpleNamespace(profile_hash="a" * 64))
    fixed = Qualification(
        checked_at=datetime.now(UTC),
        identity=identity,
        counter_profile_hash="a" * 64,
        packing_version=CURRENT_PACKING_VERSION,
        schema_hash=m.schema_hash(),
        system_hash=text_sha256(SYSTEM_INSTRUCTION),
        probe_count=2,
        passed=True,
    )
    path = settings.data_dir / "models/research-qualification.json"
    path.parent.mkdir(parents=True)
    path.write_text(canonical_json(fixed))
    hashes = {"fixed": text_sha256(path.read_text())}
    workflows, loaders = {}, []
    for arm, prefix, variant in (
        ("single_baseline", "baseline", None),
        (
            "single_description_variant",
            "variant",
            BoundDescriptionVariant.load(plan, m.PARENT_HASH),
        ),
    ):
        counter = SimpleNamespace(description_variant=variant)
        directory = qualification_directory(settings, counter)
        directory.mkdir(parents=True, exist_ok=True)
        for kind in ("counter", "native"):
            raw = json.dumps({"checked_at": datetime.now(UTC).isoformat()})
            (
                directory / f"agent-{'counter' if kind == 'counter' else 'capability'}-active.json"
            ).write_text(raw)
            hashes[f"{prefix}_{kind}"] = text_sha256(raw)

        def qualify(selected=arm):
            loaders.append(selected)
            return SimpleNamespace(identity=identity)

        # Existing immutable counter/native result verification is the runner's contract;
        # this fixture stubs that loader only, to exercise the additional comparison pins.
        runner = SimpleNamespace(settings=settings, counter=counter, qualify=qualify)
        workflows[arm] = ResearchWorkflow(settings, investigation=runner)
    body["qualifications"] = hashes
    body["frozen_at"] = datetime.now(UTC).isoformat()
    manifest_path.write_text(json.dumps(body))
    manifest = m.ExecutionManifest.model_validate_json(manifest_path.read_bytes())
    prepared = m.Prepared(
        definition,
        manifest,
        manifest_path,
        text_sha256(manifest_path.read_text()),
        settings,
        workflows,
    )
    return prepared, loaders, identity


def test_all_five_receipts_must_match_and_both_loaders_are_consulted(qualification_fixture):
    m = module()
    prepared, loaders, _ = qualification_fixture
    m._qualifications(prepared)
    assert loaders == ["single_baseline", "single_description_variant"]


@pytest.mark.parametrize(
    "field", ["fixed", "baseline_counter", "baseline_native", "variant_counter", "variant_native"]
)
def test_each_qualification_pin_is_independently_required(qualification_fixture, field):
    m = module()
    prepared, _, _ = qualification_fixture
    hashes = prepared.manifest.qualifications.model_copy(update={field: "f" * 64})
    manifest = prepared.manifest.model_copy(update={"qualifications": hashes})
    with pytest.raises(
        m.ComparisonError, match="comparison_(fixed_not_qualified|qualification_changed)"
    ):
        m._qualifications(replace(prepared, manifest=manifest))


def test_matching_receipt_hashes_cannot_accept_a_different_agent_model(qualification_fixture):
    m = module()
    prepared, _, identity = qualification_fixture
    prepared.workflows["single_baseline"]._single().qualify = lambda: SimpleNamespace(
        identity=identity.model_copy(update={"digest": "f" * 64})
    )
    with pytest.raises(m.ComparisonError, match="comparison_model_identity"):
        m._qualifications(prepared)


@pytest.mark.parametrize("drift", [None, "corpus", "source", "index"])
def test_original_source_and_index_checks_are_passive(sample_corpus, tmp_path, monkeypatch, drift):
    import research_assistant.corpus as corpus_module
    import research_assistant.retrieval as retrieval
    from research_assistant.storage import Store

    m = module()
    corpus, passages, raw = sample_corpus
    definition = m._parent(PLAN)
    body = copy.deepcopy(definition.body)
    body["frozen_context"]["corpus_id"] = corpus.corpus_id
    body["frozen_context"]["corpus_hash"] = (
        "f" * 64 if drift == "corpus" else text_sha256(canonical_json(corpus))
    )
    prepared = SimpleNamespace(
        definition=replace(definition, body=body), settings=Settings(data_dir=tmp_path / "absent")
    )
    calls = []
    monkeypatch.setattr(Store, "get_manifest", lambda *a: corpus)
    monkeypatch.setattr(
        corpus_module,
        "source_reader",
        lambda *a: lambda source: b"changed" if drift == "source" else raw[source.source_id],
    )
    monkeypatch.setattr(Store, "list_passages", lambda *a: calls.append("passages") or passages)

    def index(*args):
        calls.append("index")
        if drift == "index":
            raise m.SourceError("index_integrity")

    monkeypatch.setattr(retrieval, "_checked_index", index)
    monkeypatch.setattr(
        Path, "mkdir", lambda *a, **k: pytest.fail("passive source check provisioned")
    )
    if drift:
        with pytest.raises((m.ComparisonError, m.SourceError)):
            m._sources(prepared)
    else:
        m._sources(prepared)
        assert calls == ["passages", "index"]
