"""Passive readiness identities; controlled contracts never qualify a model or activate a mode."""

import copy
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from pydantic import ValidationError

from research_assistant.agent_state import InvestigationCheckpoint
from research_assistant.code_identity import lock_hash, package_hash
from research_assistant.config import Settings
from research_assistant.contracts import RootLimits, canonical_json
from research_assistant.finish_policies import (
    SynthesisCounterProfile,
    SynthesisFinishBinding,
    synthesis_experiment_root,
    synthesis_result,
    synthesis_runtime,
)
from research_assistant.single_readiness import (
    PublicSingleRecipe,
    SingleReadinessScope,
    public_single_recipe,
    readiness_result,
    readiness_runtime,
    readiness_scope_from_result,
    readiness_scope_from_runtime,
    require_current_scope,
    require_public_root_limits,
    require_scope_match,
    scoped_readiness_root,
    single_settings_hash,
)
from research_assistant.tracing import record_schema_hash

ROOT = Path(__file__).resolve().parents[2]
EVIDENCE = json.loads(
    (ROOT / "docs/evidence/investigate/required-gaps-readiness-decision.json").read_bytes()
)


def encoded(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


@pytest.fixture
def scope():
    return SingleReadinessScope.model_validate(EVIDENCE["frozen_synthetic_scope_input"])


def test_frozen_recipe_scope_and_checkpoint_identities(scope):
    recipe = public_single_recipe()
    assert recipe.model_dump(mode="json") == EVIDENCE["fixed_recipe_prototype_body"]
    assert recipe.identity_hash == EVIDENCE["recipe_hash"]
    assert scope.identity_hash == EVIDENCE["prospective_scope_hash"]
    assert canonical_json(scope) == encoded(EVIDENCE["frozen_synthetic_scope_input"])
    assert SingleReadinessScope.model_validate_json(canonical_json(scope)) == scope
    assert recipe.binding == SynthesisFinishBinding.for_profile(
        SynthesisCounterProfile.model_validate_json(
            (ROOT / "configs/agent-synthesis-required-gaps-profile.json").read_bytes()
        )
    )
    assert record_schema_hash(InvestigationCheckpoint) == EVIDENCE["checkpoint_schema_hash"]
    assert "single_readiness_scope" not in recipe.binding.model_dump(mode="json")
    assert package_hash() != scope.code_hash  # Source addition stales T076; never rewrite its data.


@pytest.mark.parametrize("field", list(EVIDENCE["frozen_synthetic_scope_input"]))
@pytest.mark.parametrize("bad", [None, True, 1, 1.0, [], {}, "", "../escape", "A" * 64])
def test_scope_rejects_coercion_and_invalid_fields(scope, field, bad):
    value = scope.model_dump(mode="json") | {field: bad}
    with pytest.raises(ValidationError):
        SingleReadinessScope.model_validate_json(encoded(value))


@pytest.mark.parametrize("field", list(EVIDENCE["frozen_synthetic_scope_input"]))
def test_scope_has_no_implicit_identity_or_attempt(scope, field):
    value = scope.model_dump(mode="json")
    del value[field]
    with pytest.raises(ValidationError):
        SingleReadinessScope.model_validate(value)


@pytest.mark.parametrize("extra", ["owner", "model_endpoint", "approved"])
def test_scope_rejects_extra_authority(scope, extra):
    with pytest.raises(ValidationError):
        SingleReadinessScope.model_validate(scope.model_dump() | {extra: True})


@pytest.mark.parametrize(
    "field,bad",
    [
        ("version", "baseline"),
        ("style", "default"),
        ("research_output", 513),
        ("research_output", 512.0),
        ("final_output", 2048.0),
        ("final_output", True),
        ("capability_plan_hash", "0" * 64),
        ("copy_policy_hash", "0" * 64),
        ("agent_plan_hash", "0" * 64),
        ("corpus_id", "corpus:other"),
        ("corpus_hash", "0" * 64),
        ("model_tag", "other"),
        ("model_digest", "0" * 64),
        ("runtime_version", "other"),
        ("template_hash", "0" * 64),
        ("extra", True),
    ],
)
def test_recipe_is_fixed_and_not_a_configuration_surface(field, bad):
    value = public_single_recipe().model_dump(mode="json") | {field: bad}
    with pytest.raises(ValidationError):
        PublicSingleRecipe.model_validate_json(encoded(value))


def test_recipe_rejects_other_valid_binding_and_root_mutation():
    recipe = public_single_recipe()
    baseline = json.loads((ROOT / "configs/agent-profile.json").read_bytes())
    other = SynthesisFinishBinding.for_profile(
        SynthesisCounterProfile.from_baseline(baseline, policy="findings-on-synthesis-gaps-v1")
    )
    for change in (
        {"binding": other.model_dump(mode="json")},
        {"root_ceiling": RootLimits(max_model_calls=11).model_dump(mode="json")},
    ):
        with pytest.raises(ValidationError):
            PublicSingleRecipe.model_validate_json(encoded(recipe.model_dump(mode="json") | change))
    # Separate calls never share mutable nested output.
    value = recipe.model_dump(mode="json")
    value["binding"]["profile"]["message_guard"] = 99
    assert public_single_recipe().identity_hash == EVIDENCE["recipe_hash"]


def test_namespace_isolation_legacy_absence_and_no_creation(scope, tmp_path):
    binding = public_single_recipe().binding
    roots = [
        tmp_path / "absent/qualifications/synthesis-finish-variants" / binding.identity_hash,
        synthesis_experiment_root(binding),
    ]
    others = [
        SingleReadinessScope.model_validate(scope.model_dump() | {"attempt_id": "2" * 32}),
        SingleReadinessScope.model_validate(scope.model_dump() | {"code_hash": "f" * 64}),
    ]
    assert others[0].identity_hash == EVIDENCE["prospective_second_attempt_hash"]
    assert others[1].identity_hash == EVIDENCE["prospective_changed_code_hash"]
    for root in roots:
        assert scoped_readiness_root(root, None) == root
        paths = [scoped_readiness_root(root, s, binding=binding) for s in [scope, *others]]
        assert len(set(paths)) == 3
        assert paths[0] == root / "readiness-epochs" / scope.identity_hash
        assert not any(p.exists() for p in paths)
    assert not (tmp_path / "absent").exists()


@pytest.mark.parametrize("fault", ["missing_binding", "other_binding", "wrong_root", "copied"])
def test_scoped_path_never_accepts_wrong_pair_or_trusted_copy(scope, tmp_path, fault):
    binding = public_single_recipe().binding
    root = tmp_path / "synthesis-finish-variants" / binding.identity_hash
    if fault == "missing_binding":
        binding = None
    elif fault == "other_binding":
        binding = SynthesisFinishBinding.for_profile(
            SynthesisCounterProfile.model_validate_json(
                (ROOT / "configs/agent-synthesis-gaps-profile.json").read_bytes()
            )
        )
    elif fault == "wrong_root":
        root = tmp_path / "baseline"
    else:
        scope = scope.model_copy(update={"recipe_hash": "0" * 64})
    with pytest.raises(ValueError):
        scoped_readiness_root(root, scope, binding=binding)
    assert list(tmp_path.iterdir()) == []


def test_settings_normalization_and_current_freshness(scope, tmp_path, monkeypatch):
    import research_assistant.single_readiness as module

    monkeypatch.chdir(tmp_path)
    relative = Settings(data_dir=Path("missing/../data"))
    absolute = Settings(data_dir=tmp_path / "data")
    assert single_settings_hash(relative) == single_settings_hash(absolute)
    current = SingleReadinessScope.model_validate(
        scope.model_dump()
        | {
            "code_hash": package_hash(),
            "lock_hash": lock_hash(),
            "settings_hash": single_settings_hash(relative),
        }
    )
    assert require_current_scope(current, relative) == current
    with pytest.raises(ValueError, match="stale_readiness_scope"):
        require_current_scope(scope, relative)
    assert list(tmp_path.iterdir()) == []
    monkeypatch.setattr(module, "lock_hash", lambda: None)
    with pytest.raises(ValueError, match="stale_readiness_scope"):
        require_current_scope(current, relative)


@pytest.mark.parametrize("field", ["code_hash", "lock_hash", "settings_hash"])
def test_each_current_identity_is_required(scope, field, tmp_path):
    settings = Settings(data_dir=tmp_path / "data")
    value = scope.model_dump() | {
        "code_hash": package_hash(),
        "lock_hash": lock_hash(),
        "settings_hash": single_settings_hash(settings),
    }
    current = SingleReadinessScope.model_validate(value)
    stale = SingleReadinessScope.model_validate(value | {field: "f" * 64})
    assert require_current_scope(current, settings) == current
    with pytest.raises(ValueError, match="stale_readiness_scope"):
        require_current_scope(stale, settings)


@pytest.mark.parametrize(
    "field,value", [("model_tag", "other"), ("expected_model_digest", "f" * 64)]
)
def test_current_settings_cannot_declare_a_different_model_under_fixed_recipe(
    scope, field, value, tmp_path
):
    settings = Settings.model_validate({"data_dir": tmp_path / "absent", field: value})
    different_model = SingleReadinessScope.model_validate(
        scope.model_dump()
        | {
            "code_hash": package_hash(),
            "lock_hash": lock_hash(),
            "settings_hash": single_settings_hash(settings),
        }
    )
    with pytest.raises(ValueError, match="readiness_scope_settings"):
        require_current_scope(different_model, settings)
    assert not settings.data_dir.exists()


def test_absence_never_inserts_default_fields_or_changes_old_metadata():
    old = {"historical": "unchanged"}
    assert readiness_result(None) == readiness_runtime(None) == {}
    assert old | readiness_result(None) == old
    assert readiness_scope_from_result(old) is None
    assert readiness_scope_from_runtime(old) is None
    require_scope_match(None, None)


def test_portable_scope_roundtrips_without_current_freshness_or_asset_reads(scope, monkeypatch):
    import research_assistant.single_readiness as module

    binding = public_single_recipe().binding

    def denied(*args, **kwargs):
        pytest.fail("historical scope interpretation attempted current readiness or asset access")

    monkeypatch.setattr(module, "package_hash", denied)
    monkeypatch.setattr(module, "lock_hash", denied)
    monkeypatch.setattr("research_assistant.agent_tokens.read_regular", denied)
    result = synthesis_result(binding) | readiness_result(scope, binding=binding)
    runtime = synthesis_runtime(binding) | readiness_runtime(scope, binding=binding)
    assert readiness_scope_from_result(result) == scope
    assert readiness_scope_from_runtime(runtime) == scope
    assert runtime["single_readiness_scope"] == canonical_json(scope)
    assert result["single_readiness_scope"] == scope.model_dump(mode="json")
    require_scope_match(readiness_scope_from_result(result), scope)
    assert "single_readiness_scope" not in binding.model_dump(mode="json")


@pytest.mark.parametrize("channel", ["result", "runtime"])
@pytest.mark.parametrize(
    "fault",
    ["no_body", "no_hash", "null", "bad_hash", "changed_attempt", "extra", "no_binding", "space"],
)
def test_portable_readers_reject_partial_corrupt_or_cross_pair(scope, channel, fault):
    binding = public_single_recipe().binding
    result = synthesis_result(binding) | readiness_result(scope, binding=binding)
    runtime = synthesis_runtime(binding) | readiness_runtime(scope, binding=binding)
    data = copy.deepcopy(result if channel == "result" else runtime)
    body_key, hash_key = "single_readiness_scope", "single_readiness_scope_hash"
    if fault == "no_body":
        del data[body_key]
    elif fault == "no_hash":
        del data[hash_key]
    elif fault == "null":
        data[body_key] = None
    elif fault == "bad_hash":
        data[hash_key] = "0" * 64
    elif fault in ("changed_attempt", "extra"):
        body = scope.model_dump() | (
            {"attempt_id": "2" * 32} if fault == "changed_attempt" else {"x": 1}
        )
        data[body_key] = body if channel == "result" else encoded(body)
    elif fault == "no_binding":
        del data["synthesis_finish_binding"]
        del data["synthesis_finish_binding_hash"]
    elif channel == "runtime":
        data[body_key] += " "
    else:
        data[body_key] = canonical_json(scope)  # Result bodies must be objects, not JSON strings.
    reader = readiness_scope_from_result if channel == "result" else readiness_scope_from_runtime
    with pytest.raises(ValueError):
        reader(data)


@pytest.mark.parametrize("kind", ["absent", "unexpected", "attempt", "code"])
def test_explicit_expected_scope_never_falls_back(scope, kind):
    actual, expected = scope, scope
    if kind == "absent":
        actual = None
    elif kind == "unexpected":
        expected = None
    else:
        key, value = ("attempt_id", "2" * 32) if kind == "attempt" else ("code_hash", "f" * 64)
        actual = SingleReadinessScope.model_validate(scope.model_dump() | {key: value})
    with pytest.raises(ValueError, match="readiness_scope_mismatch"):
        require_scope_match(actual, expected)


@pytest.mark.parametrize(
    "field,bad",
    [
        ("max_model_calls", 11),
        ("max_tool_attempts", 13),
        ("max_input_tokens", 20001),
        ("max_output_tokens", 4001),
        ("deadline_seconds", 121.0),
        ("tool_timeout_seconds", 11.0),
    ],
)
def test_public_limits_reject_expansion_without_tightening_shared_type(field, bad):
    expanded = RootLimits.model_validate(RootLimits().model_dump() | {field: bad})
    with pytest.raises(ValueError, match="public_root_ceiling"):
        require_public_root_limits(expanded)
    assert expanded.model_dump()[field] == bad


def test_public_limits_allow_original_or_stricter_and_revalidate_copies():
    for limits in (
        RootLimits(),
        RootLimits(max_model_calls=0, max_tool_attempts=0),
        RootLimits(deadline_seconds=1.0, tool_timeout_seconds=0.5),
    ):
        assert require_public_root_limits(limits) == limits
    with pytest.raises(ValueError):
        require_public_root_limits(RootLimits().model_copy(update={"max_model_calls": True}))


def test_fresh_import_helpers_help_and_doctor_are_read_only(tmp_path):
    code = r"""
import sys
sys.dont_write_bytecode = True
from pathlib import Path
def guard(event, args):
    if event == "open":
        import os
        flags = args[2]
        writing = os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC|os.O_APPEND
        if isinstance(flags, int) and flags & writing:
            raise AssertionError("passive write")
    if event in {"os.mkdir", "os.rename", "os.remove", "subprocess.Popen",
                 "socket.connect", "sqlite3.connect"}:
        raise AssertionError("passive side effect: " + event)
sys.addaudithook(guard)
import research_assistant.single_readiness as module
import json
from research_assistant.config import Settings
from research_assistant.finish_policies import synthesis_result, synthesis_runtime
from research_assistant.contracts import RootLimits
e = json.loads(Path(sys.argv[1]).read_text())
scope = module.SingleReadinessScope.model_validate(e["frozen_synthetic_scope_input"])
recipe = module.public_single_recipe()
assert recipe.identity_hash == e["recipe_hash"]
root = Path("absent/qualifications/synthesis-finish-variants") / recipe.binding.identity_hash
module.scoped_readiness_root(root, scope, binding=recipe.binding)
module.single_settings_hash(Settings(data_dir=Path("absent")))
module.require_public_root_limits(RootLimits())
result = synthesis_result(recipe.binding) | module.readiness_result(scope, binding=recipe.binding)
runtime = (synthesis_runtime(recipe.binding)
           | module.readiness_runtime(scope, binding=recipe.binding))
assert module.readiness_scope_from_result(result) == scope
assert module.readiness_scope_from_runtime(runtime) == scope
from research_assistant.cli import main
assert main(["doctor", "--json"]) == 0
try: main(["--help"])
except SystemExit as exit: assert exit.code == 0
else: raise AssertionError("help did not exit")
assert list(Path.cwd().iterdir()) == []
"""
    result = subprocess.run(
        [
            sys.executable,
            "-B",
            "-c",
            code,
            str(ROOT / "docs/evidence/investigate/required-gaps-readiness-decision.json"),
        ],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=30,
        env=os.environ | {"PYTHONPATH": str(ROOT / "src"), "PYTHONDONTWRITEBYTECODE": "1"},
    )
    assert result.returncode == 0, result.stderr
    assert '"state": "not_checked"' in result.stdout
    assert list(tmp_path.iterdir()) == []
