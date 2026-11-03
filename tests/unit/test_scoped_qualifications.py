"""Scoped qualification software with synthetic assets/HTTP; never actual readiness evidence."""

import json
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest
import pytest_asyncio
from test_agent_readiness import response_for
from test_agent_tokens import agent_files as agent_files
from test_synthesis_capabilities import candidate as candidate
from test_tokenizer import counter_files as counter_files

from research_assistant.adapters.model import ModelError
from research_assistant.agent_capabilities import (
    load_capability_qualification,
    run_capability_probes,
)
from research_assistant.agent_readiness import (
    load_agent_qualification,
    qualification_directory,
    smoke_agent_counter,
)
from research_assistant.agent_tokens import AgentCounter, counter_probe_wires
from research_assistant.code_identity import lock_hash, package_hash
from research_assistant.contracts import canonical_json, text_sha256
from research_assistant.single_readiness import (
    SingleReadinessScope,
    public_single_recipe,
    single_settings_hash,
)

ROOT = Path(__file__).resolve().parents[2]
PLAN = ROOT / "configs/agent-capability-probes.json"
required = pytest.mark.parametrize(
    "candidate", ["findings-on-synthesis-required-gaps-v1"], indirect=True
)


@pytest_asyncio.fixture
async def scoped(candidate, monkeypatch):
    import research_assistant.single_readiness as module

    c = candidate
    # Only this test replaces model/asset/lineage identities; no production fixture flag exists.
    real = public_single_recipe()
    fixture_recipe = SimpleNamespace(**real.model_dump())
    fixture_recipe.binding = c.counter.synthesis_binding
    fixture_recipe.model_tag = c.settings.model_tag
    fixture_recipe.model_digest = c.settings.expected_model_digest
    from research_assistant.agent_capability_experiment import load_experiment

    fixture_recipe.copy_policy_hash = text_sha256(
        canonical_json(load_experiment(c.args["experiment"], c.plan))
    )
    monkeypatch.setattr(module, "public_single_recipe", lambda: fixture_recipe)
    scope = SingleReadinessScope(
        schema_version="single-readiness-scope-v1",
        purpose="public-single-required-gaps-v1",
        attempt_id="1" * 32,
        code_hash=package_hash(),
        lock_hash=lock_hash(),
        settings_hash=single_settings_hash(c.settings),
        recipe_hash=real.identity_hash,
    )
    counter = AgentCounter(
        c.settings.data_dir,
        c.base,
        c.profile,
        finish_policy=c.counter.finish_policy,
        readiness_scope=scope,
    )
    return SimpleNamespace(c=c, scope=scope, counter=counter)


async def counter_phase(s):
    return await smoke_agent_counter(
        s.c.settings,
        s.c.base,
        s.c.profile,
        finish_policy=s.c.counter.finish_policy,
        readiness_scope=s.scope,
        qualify=True,
        transport=httpx.MockTransport(lambda r: httpx.Response(200, json=response_for(r.url.path))),
    )


@required
@pytest.mark.asyncio
async def test_scoped_counter_coexists_and_each_attempt_claims_counter_once(scoped):
    s = scoped
    old = {
        p: p.read_bytes()
        for p in qualification_directory(s.c.settings, s.c.counter).rglob("*")
        if p.is_file()
    }
    assert s.counter.profile_hash == s.c.counter.profile_hash
    assert counter_probe_wires(
        s.counter.model_tag, finish_policy=s.counter.finish_policy
    ) == counter_probe_wires(s.c.counter.model_tag, finish_policy=s.c.counter.finish_policy)
    result = await counter_phase(s)
    assert result["status"] == "passed"
    assert s.counter.readiness_scope == s.scope
    root = qualification_directory(s.c.settings, s.counter)
    assert (
        root
        == qualification_directory(s.c.settings, s.c.counter)
        / "readiness-epochs"
        / s.scope.identity_hash
    )
    receipt = load_agent_qualification(s.c.settings, s.counter)
    assert receipt.passed and "single_readiness_scope" not in receipt.model_dump()
    with pytest.raises(ModelError, match="readiness_attempt_already_claimed"):
        await counter_phase(s)
    assert all(p.read_bytes() == raw for p, raw in old.items())


@required
@pytest.mark.asyncio
async def test_scope_mismatch_stops_before_any_dispatch_or_new_files(scoped):
    s = scoped
    for field in ("code_hash", "lock_hash", "settings_hash"):
        bad = SingleReadinessScope.model_validate(s.scope.model_dump() | {field: "f" * 64})
        before = set(Path.cwd().rglob("*"))
        with pytest.raises(ModelError):
            await smoke_agent_counter(
                s.c.settings,
                s.c.base,
                s.c.profile,
                finish_policy=s.counter.finish_policy,
                readiness_scope=bad,
                qualify=True,
                transport=httpx.MockTransport(lambda r: pytest.fail("denied dispatch")),
            )
        assert set(Path.cwd().rglob("*")) == before


@required
@pytest.mark.asyncio
async def test_readers_reject_copied_or_missing_scope_and_original_result_drift(scoped):
    import research_assistant.agent_readiness as module

    s = scoped
    result = await counter_phase(s)
    root = qualification_directory(s.c.settings, s.counter)
    original = load_agent_qualification(s.c.settings, s.counter)
    raw = (root / "agent-counter-results" / f"{original.result_hash}.json").read_bytes()
    # Even a newly hashed qualification copy cannot differ from its claimed producer.
    value = json.loads(raw)
    for key, replacement in [
        ("single_readiness_scope", None),
        ("single_readiness_scope_hash", "0" * 64),
        ("record", "elsewhere.json"),
    ]:
        changed = value | {key: replacement}
        body = json.dumps(changed, sort_keys=True).encode()
        h = text_sha256(body.decode())
        (root / "agent-counter-results" / f"{h}.json").write_bytes(body)
        receipt = original.model_copy(update={"result_hash": h})
        encoded = canonical_json(receipt).encode()
        (root / "agent-counter" / f"{text_sha256(encoded.decode())}.json").write_bytes(encoded)
        (root / "agent-counter-active.json").write_bytes(encoded)
        with pytest.raises(ModelError, match="agent_counter_not_qualified"):
            load_agent_qualification(s.c.settings, s.counter)
    # No new field was added to the legacy receipt type.
    assert set(type(original).model_fields) == set(module.CounterQualification.model_fields)
    assert Path(result["record"]).read_bytes() == raw


@required
@pytest.mark.asyncio
async def test_scoped_native_phases_keep_exact_links_and_fixture_gate(scoped, monkeypatch):
    import research_assistant.agent_capability_experiment as experiments

    s = scoped
    await counter_phase(s)
    c = s.c
    args = c.args | {"readiness_scope": s.scope}
    research = await run_capability_probes(c.settings, c.base, c.profile, PLAN, **args)
    root = qualification_directory(c.settings, s.counter)
    assert research["checks_passed"] and not research["native_gate_passed"]
    assert research["single_readiness_scope_hash"] == s.scope.identity_hash
    with pytest.raises(ModelError):
        load_capability_qualification(c.settings, s.counter, PLAN, experiment=args["experiment"])
    loader = experiments.load_baseline
    monkeypatch.setattr(experiments, "load_baseline", lambda p, **kw: loader(p, fixture=True))
    # Explicit temporary actual-format metadata tests readers only, never actual behavior.
    research.update(status="passed", evidence_kind="actual_local_model", native_gate_passed=True)
    Path(research["record"]).write_text(
        json.dumps(research, sort_keys=True, ensure_ascii=False, allow_nan=False)
    )
    counting = load_agent_qualification(c.settings, s.counter)
    c.module._save(c.settings, research, counting.identity, root)
    first = load_capability_qualification(
        c.settings, s.counter, PLAN, experiment=args["experiment"]
    )
    final = await run_capability_probes(
        c.settings, c.base, c.profile, PLAN, synthesis_only=True, **args
    )
    assert len(final["probes"]) == 3 and final["research_result_hash"] == first.result_hash
    assert (
        not final["native_gate_passed"]
        and final["single_readiness_scope_hash"] == s.scope.identity_hash
    )
    final.update(status="passed", evidence_kind="actual_local_model", native_gate_passed=True)
    Path(final["record"]).write_text(
        json.dumps(final, sort_keys=True, ensure_ascii=False, allow_nan=False)
    )
    c.module._save(c.settings, final, counting.identity, root / "synthesis-final")
    second = load_capability_qualification(
        c.settings, s.counter, PLAN, experiment=args["experiment"], synthesis_only=True
    )
    assert second.research_result_hash == first.result_hash
    # The private writer also refuses a scoped result directed at an old/sibling namespace.
    for wrong in (None, qualification_directory(c.settings, c.counter), root):
        with pytest.raises(ModelError, match="invalid_readiness_qualification_directory"):
            c.module._save(c.settings, final, counting.identity, wrong)

    from research_assistant.agent_check import verify_agent_check_scope
    from research_assistant.finish_policies import synthesis_result
    from research_assistant.readiness_epochs import claim_readiness_phase, readiness_experiment_root
    from research_assistant.single_readiness import readiness_result

    record = (
        readiness_experiment_root(s.counter.synthesis_binding, s.scope)
        / "agent-smoke"
        / ("a" * 32)
        / "result.json"
    )
    claim_readiness_phase(c.settings, s.counter.synthesis_binding, s.scope, "agent", str(record))
    envelope = (
        {
            "record": str(record),
            "plan_hash": public_single_recipe().agent_plan_hash,
            "code_hash": s.scope.code_hash,
            "lock_hash": s.scope.lock_hash,
            "counter_receipt_hash": text_sha256(canonical_json(counting)),
            "research_receipt_hash": text_sha256(canonical_json(first)),
            "research_result_hash": first.result_hash,
            "synthesis_receipt_hash": text_sha256(canonical_json(second)),
            "synthesis_result_hash": second.result_hash,
            "status": "failed",
            "actual_agent_check_passed": False,
        }
        | synthesis_result(s.counter.synthesis_binding)
        | readiness_result(s.scope, binding=s.counter.synthesis_binding)
    )
    record.parent.mkdir(parents=True)

    def check(value):
        record.write_text(json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False))
        return verify_agent_check_scope(
            c.settings, s.counter, value, capability_plan=PLAN, policy=args["experiment"]
        )

    assert check(envelope) is None  # Scope linkage is not agent/model acceptance.
    for field in (
        "counter_receipt_hash",
        "research_receipt_hash",
        "research_result_hash",
        "synthesis_receipt_hash",
        "synthesis_result_hash",
        "plan_hash",
    ):
        with pytest.raises(ModelError):
            check(envelope | {field: "0" * 64})
    check(envelope)
    with pytest.raises(ModelError, match="readiness_attempt_already_claimed"):
        await run_capability_probes(
            c.settings, c.base, c.profile, PLAN, synthesis_only=True, **args
        )
    assert all(p.read_bytes() == raw for p, raw in c.preserved.items())


@required
@pytest.mark.asyncio
@pytest.mark.parametrize("fault", ["unknown", "overrun", "cancelled"])
async def test_scoped_native_failure_invalidates_only_own_counter_and_cannot_retry(scoped, fault):
    s = scoped
    await counter_phase(s)
    c = s.c
    sibling_scope = SingleReadinessScope.model_validate(
        s.scope.model_dump() | {"attempt_id": "2" * 32}
    )
    sibling = SimpleNamespace(
        c=c,
        scope=sibling_scope,
        counter=AgentCounter(
            c.settings.data_dir,
            c.base,
            c.profile,
            finish_policy=s.counter.finish_policy,
            readiness_scope=sibling_scope,
        ),
    )
    await counter_phase(sibling)
    selected = qualification_directory(c.settings, s.counter)
    old = {
        p: p.read_bytes()
        for p in qualification_directory(c.settings, c.counter).rglob("*")
        if p.is_file() and not p.is_relative_to(selected)
    }
    c.faults[0] = fault
    result = await run_capability_probes(
        c.settings, c.base, c.profile, PLAN, **(c.args | {"readiness_scope": s.scope})
    )
    assert not result["native_gate_passed"] and result["stop_code"] is not None
    with pytest.raises(ModelError, match="agent_counter_not_qualified"):
        load_agent_qualification(c.settings, s.counter)
    with pytest.raises(ModelError, match="agent_counter_not_qualified"):
        await run_capability_probes(
            c.settings, c.base, c.profile, PLAN, **(c.args | {"readiness_scope": s.scope})
        )
    assert load_agent_qualification(c.settings, sibling.counter).passed
    assert result["usage"]["model_calls"] == 1
    if fault in {"unknown", "cancelled"}:
        assert result["usage"]["unresolved"] == 1
    assert all(p.read_bytes() == raw for p, raw in old.items())


@required
@pytest.mark.asyncio
async def test_scoped_agent_preflight_cannot_use_missing_native_gate(scoped):
    from research_assistant.agent_check import run_agent_check

    s = scoped
    await counter_phase(s)
    before = {p: p.read_bytes() for p in Path.cwd().rglob("*") if p.is_file()}
    with pytest.raises(ModelError, match="agent_native_capability_not_qualified"):
        await run_agent_check(
            s.c.settings,
            s.c.base,
            s.c.profile,
            ROOT / "configs/agent-runtime-check.json",
            PLAN,
            s.c.args["experiment"],
            synthesis_style="synthesis-2048-v1",
            finish_policy=s.counter.finish_policy,
            readiness_scope=s.scope,
            transport=httpx.MockTransport(lambda r: pytest.fail("denied agent dispatch")),
        )
    assert before == {p: p.read_bytes() for p in Path.cwd().rglob("*") if p.is_file()}
