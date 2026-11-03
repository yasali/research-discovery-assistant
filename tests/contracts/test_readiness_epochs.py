"""One-time lifecycle and producing-byte integrity over declared synthetic local records."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from research_assistant.adapters.model import ModelError
from research_assistant.agent_tokens import AgentCounter
from research_assistant.code_identity import lock_hash, package_hash
from research_assistant.config import Settings
from research_assistant.finish_policies import synthesis_result
from research_assistant.readiness_epochs import (
    claim_readiness_phase,
    readiness_experiment_root,
    require_readiness_plans,
    verify_readiness_result,
)
from research_assistant.single_readiness import (
    SingleReadinessScope,
    public_single_recipe,
    readiness_result,
    single_settings_hash,
)


@pytest.fixture
def epoch(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    settings = Settings(data_dir=tmp_path / "data")
    recipe = public_single_recipe()
    scope = SingleReadinessScope(
        schema_version="single-readiness-scope-v1",
        purpose=recipe.version,
        attempt_id="1" * 32,
        code_hash=package_hash(),
        lock_hash=lock_hash(),
        settings_hash=single_settings_hash(settings),
        recipe_hash=recipe.identity_hash,
    )
    root = readiness_experiment_root(recipe.binding, scope)
    return settings, recipe, scope, root


def record_for(root, phase, run="2" * 32):
    names = {
        "counter": "agent-counter-smoke",
        "research": "agent-capability-query-copy",
        "synthesis": "agent-capability-synthesis",
        "agent": "agent-smoke",
    }
    return root / names[phase] / run / "result.json"


def claim(epoch, phase):
    settings, recipe, scope, root = epoch
    record = record_for(root, phase)
    claim_readiness_phase(settings, recipe.binding, scope, phase, str(record))
    return record


@pytest.mark.parametrize("phase", ["counter", "research", "synthesis", "agent"])
def test_each_phase_is_exclusive_and_old_parent_remains_intact(epoch, phase):
    settings, recipe, scope, root = epoch
    old = (
        settings.data_dir
        / "qualifications/synthesis-finish-variants"
        / recipe.binding.identity_hash
    )
    old.mkdir(parents=True)
    pointer = old / "agent-counter-active.json"
    pointer.write_bytes(b"historical sentinel")
    claim(epoch, "counter")
    if phase != "counter":
        claim(epoch, phase)
    snapshot = {p: p.read_bytes() for p in Path.cwd().rglob("*") if p.is_file()}
    with pytest.raises(ModelError, match="readiness_attempt_already_claimed"):
        claim(epoch, phase)
    assert snapshot == {p: p.read_bytes() for p in Path.cwd().rglob("*") if p.is_file()}
    assert pointer.read_bytes() == b"historical sentinel"


@pytest.mark.parametrize("partial", ["experiment", "qualification"])
def test_partial_attempt_cannot_be_reset_or_retried(epoch, partial):
    settings, recipe, scope, root = epoch
    qual = (
        settings.data_dir
        / "qualifications/synthesis-finish-variants"
        / recipe.binding.identity_hash
        / "readiness-epochs"
        / scope.identity_hash
    )
    selected = root if partial == "experiment" else qual
    selected.mkdir(parents=True)
    sentinel = selected / "interrupted"
    sentinel.write_bytes(b"consumed attempt")
    for _ in range(2):
        with pytest.raises(ModelError, match="readiness_attempt_already_claimed"):
            claim(epoch, "counter")
    assert sentinel.read_bytes() == b"consumed attempt"
    other = SingleReadinessScope.model_validate(scope.model_dump() | {"attempt_id": "3" * 32})
    path = record_for(readiness_experiment_root(recipe.binding, other), "counter")
    claim_readiness_phase(settings, recipe.binding, other, "counter", str(path))
    assert sentinel.read_bytes() == b"consumed attempt"


@pytest.mark.parametrize("phase", ["research", "synthesis", "agent"])
def test_later_phase_requires_existing_declared_attempt_before_any_write(epoch, phase):
    with pytest.raises(ModelError, match="invalid_readiness_attempt"):
        claim(epoch, phase)
    assert list(Path.cwd().iterdir()) == []


@pytest.mark.parametrize(
    "fault",
    [
        "scope_hash",
        "scope_body",
        "attempt",
        "code",
        "lock",
        "producer",
        "intent",
        "scope_file",
        "path",
        "symlink",
        "intent_symlink",
    ],
)
def test_reader_requires_exact_scope_intent_and_producing_record(epoch, fault):
    settings, recipe, scope, root = epoch
    record = claim(epoch, "counter")
    result = (
        {
            "record": str(record),
            "code_hash": scope.code_hash,
            "lock_hash": scope.lock_hash,
            "status": "synthetic_only_not_actual_readiness",
        }
        | synthesis_result(recipe.binding)
        | readiness_result(scope, binding=recipe.binding)
    )
    raw = json.dumps(result, sort_keys=True).encode()
    record.parent.mkdir(parents=True)
    record.write_bytes(raw)
    verify_readiness_result(settings, recipe.binding, scope, "counter", result, raw)
    if fault == "scope_hash":
        result["single_readiness_scope_hash"] = "0" * 64
    elif fault == "scope_body":
        result.pop("single_readiness_scope")
    elif fault == "attempt":
        other = SingleReadinessScope.model_validate(scope.model_dump() | {"attempt_id": "3" * 32})
        result.update(readiness_result(other, binding=recipe.binding))
    elif fault in {"code", "lock"}:
        result[fault + "_hash"] = "0" * 64
    elif fault == "producer":
        record.write_bytes(raw + b" ")
    elif fault == "intent":
        (root / "phase-intents/counter/intent.json").write_bytes(b"{}")
    elif fault == "scope_file":
        (root / "scope.json").write_bytes(b"{}")
    elif fault == "path":
        result["record"] = str(root / "../escape/result.json")
    elif fault == "intent_symlink":
        original = root / "phase-intents"
        original.rename(root / "preserved-intents")
        original.symlink_to("preserved-intents", target_is_directory=True)
    else:
        destination = record.with_name("preserved.json")
        record.rename(destination)
        record.symlink_to(destination.name)
    with pytest.raises((ValueError, OSError)):
        verify_readiness_result(settings, recipe.binding, scope, "counter", result, raw)


@pytest.mark.parametrize("field", ["plan_hash", "policy_hash", "agent_plan_hash"])
def test_fixed_recipe_plan_hashes_cannot_be_substituted(epoch, field):
    settings, recipe, scope, root = epoch
    values = {
        "plan_hash": recipe.capability_plan_hash,
        "policy_hash": recipe.copy_policy_hash,
        "agent_plan_hash": recipe.agent_plan_hash,
    }
    require_readiness_plans(scope, **values)
    with pytest.raises(ModelError, match="invalid_readiness_recipe_plan"):
        require_readiness_plans(scope, **(values | {field: "0" * 64}))
    require_readiness_plans(None, **(values | {field: "0" * 64}))  # Exact legacy interpretation.


def test_absent_scope_never_reads_or_creates_intents(epoch, monkeypatch):
    import research_assistant.readiness_epochs as module

    settings, recipe, scope, root = epoch

    def denied(*a, **k):
        pytest.fail("legacy path attempted new epoch IO")

    monkeypatch.setattr(module, "read_regular", denied)
    claim_readiness_phase(settings, None, None, "counter", "legacy")
    verify_readiness_result(settings, None, None, "counter", {}, b"{}")
    assert list(Path.cwd().iterdir()) == []


@pytest.mark.parametrize("where", ["experiment", "qualification", "claim"])
def test_symlinked_namespace_or_claim_parent_never_writes_through(epoch, where):
    settings, recipe, scope, root = epoch
    outside = Path.cwd() / "outside"
    outside.mkdir()
    if where == "claim":
        claim(epoch, "counter")
        original = root / "phase-intents"
        original.rename(root / "prior-intents")
        original.symlink_to(outside, target_is_directory=True)
        phase = "research"
    else:
        parent = (
            root.parent
            if where == "experiment"
            else settings.data_dir
            / "qualifications/synthesis-finish-variants"
            / recipe.binding.identity_hash
            / "readiness-epochs"
        )
        parent.parent.mkdir(parents=True, exist_ok=True)
        parent.symlink_to(outside, target_is_directory=True)
        phase = "counter"
    with pytest.raises(ModelError, match="invalid_readiness_attempt"):
        claim(epoch, phase)
    assert list(outside.iterdir()) == []


@pytest.mark.parametrize(
    "policy",
    [
        None,
        "findings-on-synthesis-v1",
        "findings-on-synthesis-limits-v1",
        "findings-on-synthesis-gaps-v1",
    ],
)
def test_scoped_counter_denies_other_policies_before_asset_or_profile_reads(
    epoch, policy, monkeypatch
):
    settings, recipe, scope, root = epoch

    def denied(*a, **k):
        pytest.fail("unsupported scope read model/profile assets")

    monkeypatch.setattr("research_assistant.agent_tokens.read_regular", denied)
    with pytest.raises(ModelError, match="agent_counter_unavailable_or_changed"):
        AgentCounter(
            settings.data_dir,
            Path("absent"),
            Path("absent"),
            finish_policy=policy,
            readiness_scope=scope,
        )
    assert list(Path.cwd().iterdir()) == []


def test_fresh_consumer_imports_help_and_doctor_do_not_provision(tmp_path):
    root = Path(__file__).resolve().parents[2]
    code = r"""
import sys
sys.dont_write_bytecode=True
from pathlib import Path
def guard(event,args):
 if event=="open":
  import os
  writing=os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC|os.O_APPEND
  if isinstance(args[2],int) and args[2]&writing: raise AssertionError("write")
 if event in {"os.mkdir","os.rename","os.remove","socket.connect",
              "sqlite3.connect","subprocess.Popen"}:
  raise AssertionError(event)
sys.addaudithook(guard)
from research_assistant import agent_tokens, agent_readiness, agent_capabilities, agent_check
from research_assistant import readiness_epochs
from research_assistant.cli import main
assert main(["doctor","--json"])==0
try:main(["--help"])
except SystemExit as e:assert e.code==0
assert list(Path.cwd().iterdir())==[]
"""
    result = subprocess.run(
        [sys.executable, "-B", "-c", code],
        cwd=tmp_path,
        env=os.environ | {"PYTHONPATH": str(root / "src"), "PYTHONDONTWRITEBYTECODE": "1"},
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.returncode == 0, result.stderr
    assert '"state": "not_checked"' in result.stdout
    assert list(tmp_path.iterdir()) == []
