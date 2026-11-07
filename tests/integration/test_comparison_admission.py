"""Synthetic actual-format proofs exercise strict readers; no real model or human review.

Only bootstrap recipe/assets/provider IO are replaced. Qualification journals, private
trials, provenance, attribution readers and the final admission implementation run normally.
"""

import hashlib
import json
from datetime import UTC, datetime
from types import SimpleNamespace

import httpx
import pytest
import pytest_asyncio
from integration.test_supported_comparison import agent_files as agent_files
from integration.test_supported_comparison import counter_files as counter_files
from integration.test_supported_comparison import counters as counters
from integration.test_supported_comparison import prepared as prepared
from integration.test_supported_comparison import runtime as runtime
from test_agent_readiness import response_for

from research_assistant import comparison_admission as admission_module
from research_assistant import comparison_producer as producer_module
from research_assistant import comparison_qualification as q
from research_assistant import comparison_runner as runner_module
from research_assistant import comparison_trials as trials
from research_assistant.adapters.model import ModelAdapter
from research_assistant.agent_capabilities import load_capability_plan
from research_assistant.agent_check import AgentCheckPlan
from research_assistant.code_identity import (
    default_agent_check_plan,
    default_capability_plan,
    lock_hash,
    package_hash,
)
from research_assistant.comparison_admission import ComparisonAdmission
from research_assistant.comparison_manifest import (
    ARMS,
    ComparisonArmQualifications,
    ComparisonCacheBackend,
    ComparisonPrediction,
    ComparisonPreparationScope,
    ComparisonReference,
    ComparisonSourceReview,
    NativeQualificationReferences,
    encoded,
)
from research_assistant.comparison_producer import ComparisonQualificationProducer
from research_assistant.contracts import canonical_json, text_sha256
from research_assistant.corpus import source_reader
from research_assistant.retrieval import _checked_index
from research_assistant.single_readiness import public_single_recipe, single_settings_hash
from research_assistant.storage import Store

ACTUAL_VALIDATE = ComparisonAdmission.validate
ACTUAL_READINESS = ComparisonAdmission.readiness
WIRE_FACTORY = q.comparison_probe_wires
REAL_RECIPE = public_single_recipe()


@pytest_asyncio.fixture
async def complete(runtime, monkeypatch):
    r = runtime
    store = Store(r.settings.data_dir / "state.sqlite3")
    passage = store.list_passages(r.corpus.corpus_id, source_reader(r.settings.data_dir, r.corpus))[
        0
    ]
    old_plan = AgentCheckPlan.model_validate_json(default_agent_check_plan().read_bytes())
    # This fixture's authored metadata corpus is the sole data/bootstrap substitution.
    plan = old_plan.model_copy(
        update={"corpus_id": r.corpus.corpus_id, "corpus_hash": r.manifest.corpus_hash}
    )
    plan_path = r.settings.data_dir / "fixture-trial-plan.json"
    plan_path.write_text(canonical_json(plan))
    base = r.authority.counters[ARMS[1]]
    recipe = SimpleNamespace(
        binding=base.synthesis_binding,
        corpus_id=r.corpus.corpus_id,
        corpus_hash=r.manifest.corpus_hash,
        model_tag=r.manifest.model_identity.model_tag,
        model_digest=r.manifest.model_identity.digest,
        runtime_version=r.manifest.model_identity.runtime_version,
        template_hash=r.manifest.model_identity.template_hash,
        capability_plan_hash=REAL_RECIPE.capability_plan_hash,
        copy_policy_hash=REAL_RECIPE.copy_policy_hash,
        agent_plan_hash=text_sha256(canonical_json(plan)),
    )
    monkeypatch.setattr(admission_module, "public_single_recipe", lambda: recipe)
    monkeypatch.setattr(trials, "public_single_recipe", lambda: recipe)
    monkeypatch.setattr(q, "public_single_recipe", lambda: recipe)
    monkeypatch.setattr(admission_module, "default_agent_check_plan", lambda: plan_path)
    monkeypatch.setattr(
        admission_module, "default_model_profile", lambda: base._profile_paths[1][0]
    )

    def fake_counters(settings):
        return r.authority.fixed_counter, r.authority.counters

    monkeypatch.setattr(admission_module, "load_counters", fake_counters)
    monkeypatch.setattr(runner_module, "load_counters", fake_counters)
    monkeypatch.setattr(ComparisonAdmission, "validate", ACTUAL_VALIDATE)
    monkeypatch.setattr(ComparisonAdmission, "readiness", ACTUAL_READINESS)

    def wires(counter, phase):
        if phase == "counter":
            return WIRE_FACTORY(counter, phase)
        originals = WIRE_FACTORY(
            SimpleNamespace(
                model_tag=REAL_RECIPE.model_tag,
                tools=counter.tools,
                synthesis_tools=counter.synthesis_tools,
            ),
            phase,
        )
        return {
            key: encoded(json.loads(wire) | {"model": counter.model_tag})
            for key, wire in originals.items()
        }

    monkeypatch.setattr(q, "comparison_probe_wires", wires)
    monkeypatch.setattr(producer_module, "comparison_probe_wires", wires)
    probes = load_capability_plan(default_capability_plan())
    prompts = {p.prompt: p for p in probes.probes}
    chats = []

    def serve(request):
        raw = response_for(request.url.path)
        if request.url.path == "/api/chat":
            body = json.loads(request.content)
            chats.append(body)
            public = body["messages"][1]["content"]
            probe = prompts.get(public)
            finding = {
                "claim": "Synthetic registered metadata only",
                "evidence_ids": [passage.passage_id],
                "level": passage.source_type,
            }
            final = {
                "completeness": "partial",
                "findings": [finding],
                "gaps": ["Controlled fixture scope; no scientific acceptance."],
            }
            if probe:
                calls = [
                    {
                        "function": {
                            "name": c.name,
                            "arguments": (
                                {
                                    "completeness": "insufficient",
                                    "gaps": ["Controlled fixture only"],
                                }
                                if c.name == "ModelComparison"
                                else c.arguments
                            ),
                        }
                    }
                    for c in probe.expected
                ]
                raw["message"] = {"role": "assistant", "content": "", "tool_calls": calls}
            elif (
                "tools" in body
                and public != plan.question
                and not public.startswith('{"corpus_id"')
            ):
                raw["message"] = {"role": "assistant", "content": "OK"}
            elif "tools" in body:
                read = any(
                    m["role"] == "tool" and m.get("tool_name") == "read_passage"
                    for m in body["messages"]
                )
                call = {
                    "function": {
                        "name": "ModelComparison" if read else "read_passage",
                        "arguments": final if read else {"passage_id": passage.passage_id},
                    }
                }
                raw["message"] = {"role": "assistant", "content": "", "tool_calls": [call]}
            else:
                raw["message"] = {"role": "assistant", "content": json.dumps(final)}
        return httpx.Response(200, json=raw)

    transport = httpx.MockTransport(serve)
    original_client = ModelAdapter.client

    def controlled_client(self, timeout):
        old = self.transport
        self.transport = transport
        try:
            return original_client(self, timeout)
        finally:
            self.transport = old

    monkeypatch.setattr(ModelAdapter, "client", controlled_client)
    # None at the producer boundary intentionally exercises actual-format origin checks;
    # all underlying HTTP is still the explicit controlled transport above.
    index_hash = _checked_index(r.settings.data_dir, r.corpus.corpus_id).index_hash
    code, saved_lock, settings_hash = package_hash(), lock_hash(), single_settings_hash(r.settings)
    quals = []
    for index, arm in enumerate(ARMS):
        native = None
        if arm != ARMS[0]:
            old = r.authority.qualification(arm).native
            p = ComparisonQualificationProducer(r.settings, old.scope, r.authority.counters[arm])
            phases = await q.comparison_qualification_sequence(
                r.settings, old.scope, r.authority.counters[arm], p.produce
            )
            native = NativeQualificationReferences(
                scope=old.scope,
                counter=phases[0].identity_hash,
                research=phases[1].identity_hash,
                synthesis=phases[2].identity_hash,
            )
        scope = ComparisonPreparationScope(
            schema_version="comparison-preparation-scope-v1",
            proposal_hash=r.manifest.proposal.sha256,
            attempt_id="def"[index] * 32,
            arm=arm,
            code_hash=code,
            lock_hash=saved_lock,
            settings_hash=settings_hash,
            corpus_hash=r.manifest.corpus_hash,
            index_hash=index_hash,
            profile_hash=r.authority.profile_hash(arm),
            binding_hash=r.authority.binding_hash(arm),
            native_chain_hash=native.identity_hash if native else None,
        )
        authority = runner_module.ComparisonPreparationAdmission(
            r.settings, scope, r.manifest.model_identity, native
        )
        trial = await trials.run_comparison_preparation_trial(
            authority, reference_root=r.settings.data_dir
        )
        observations = list(
            (
                r.settings.data_dir
                / "qualifications"
                / "supported-comparison-trials"
                / scope.identity_hash
                / "observations"
            ).glob("*.json")
        )
        assert trial is not None, {
            "arm": arm,
            "observations": [json.loads(path.read_bytes()) for path in observations],
        }
        path = (
            r.settings.data_dir
            / "qualifications"
            / "supported-comparison-trials"
            / scope.identity_hash
            / "trial.json"
        )
        quals.append(
            ComparisonArmQualifications(
                arm=arm,
                native=native,
                trial=ComparisonReference(
                    path=path.relative_to(r.settings.data_dir).as_posix(),
                    sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                ),
            )
        )

    def write(name, record):
        path = r.settings.data_dir / name
        path.write_text(canonical_json(record))
        return ComparisonReference(path=name, sha256=hashlib.sha256(path.read_bytes()).hexdigest())

    (r.settings.data_dir / "proposal.json").write_bytes(r.authority.plan.raw)
    now = datetime.now(UTC)
    common = dict(
        proposal_hash=r.manifest.proposal.sha256,
        attributed_to="Synthetic fixture reviewer, never actual human review",
        recorded_at=now,
    )
    prediction = write(
        "prediction.json",
        ComparisonPrediction(
            **common,
            kind="prediction",
            tool_use="Controlled prospective fixture tool prediction.",
            cited_evidence="Controlled prospective fixture citation prediction.",
            latency="Controlled prospective fixture latency prediction.",
            retrospective=False,
        ),
    )
    source = write(
        "source.json",
        ComparisonSourceReview(
            **common,
            kind="source_readiness",
            corpus_hash=r.manifest.corpus_hash,
            task_ids=("dev-01", "dev-04", "dev-06", "dev-11", "dev-13"),
            scope_and_limitations=(
                "Controlled synthetic source review only; not actual human or scientific evidence."
            ),
            ready_for_development_exercise=True,
        ),
    )
    cache = write(
        "cache.json",
        ComparisonCacheBackend(
            **common,
            kind="cache_backend_conditions",
            corpus_hash=r.manifest.corpus_hash,
            conditions=(
                "Controlled synthetic backend observation only; no actual model residency claim."
            ),
            same_resident_model=True,
            frozen_source_cache=True,
            concurrent_requests=1,
            implicit_warmup=False,
        ),
    )
    manifest = r.manifest.model_copy(
        update={
            "frozen_at": datetime.now(UTC),
            "index_hash": index_hash,
            "qualifications": tuple(quals),
            "prediction": prediction,
            "source_review": source,
            "cache_backend": cache,
        }
    )
    reference = write("execution.json", manifest)
    admitted = ComparisonAdmission(r.settings, r.settings.data_dir, reference)
    return SimpleNamespace(
        r=r, admission=admitted, manifest=manifest, reference=reference, chats=chats
    )


@pytest.mark.asyncio
async def test_complete_actual_format_fixture_passes_all_independent_readers(complete):
    c = complete
    c.admission.validate()
    c.admission.validate()
    assert len(c.manifest.qualifications) == 3
    assert len(c.chats) == 41
    # These synthetic actual-format proofs stay private and never activate public Single.
    assert not (c.r.settings.data_dir / "qualifications" / "public-single-active.json").exists()
    for qualification in c.manifest.qualifications:
        assert qualification.trial.sha256

    # Warm verification may be reused only while each original proof remains exact.
    from research_assistant.comparison_manifest import (
        ComparisonTrialEvidence,
        checked_record,
        read_bound,
    )
    from research_assistant.comparison_qualification import comparison_qualification_root
    from research_assistant.tracing import PortableRunBundle

    original_calls = len(c.chats)
    native = c.manifest.qualifications[1].native
    targets = [
        c.r.settings.data_dir / c.manifest.prediction.path,
        comparison_qualification_root(c.r.settings, native.scope) / "counter" / "evidence.json",
    ]
    trial = checked_record(
        ComparisonTrialEvidence, read_bound(c.admission.root, c.manifest.qualifications[0].trial)
    )
    targets.append(c.admission.root / trial.bundle.path)
    for path in targets:
        before = path.read_bytes()
        path.write_bytes(before + b" ")
        try:
            with pytest.raises(ValueError):
                c.admission.validate()
        finally:
            path.write_bytes(before)
        c.admission.validate()
    bundle = checked_record(PortableRunBundle, read_bound(c.admission.root, trial.bundle))
    store = Store(c.r.settings.data_dir / "state.sqlite3")
    with store.transaction(write=True) as connection:
        original = store._task(connection, bundle.task.task_id, "local-comparison-check")
        store._save_task(
            connection,
            original.model_copy(
                update={"status": "failed", "last_error_code": "controlled_journal_change"}
            ),
        )
    try:
        with pytest.raises(ValueError):
            c.admission.validate()
    finally:
        with store.transaction(write=True) as connection:
            store._save_task(connection, original)
    c.admission.validate()
    assert len(c.chats) == original_calls

    # The checkout trial operator applies the same original-journal/criteria rules
    # without constructing a comparison freeze or supplying human attribution.
    import importlib.util
    import sys
    from pathlib import Path

    path = Path(__file__).resolve().parents[2] / "scripts/prospective_preparation_trials.py"
    spec = importlib.util.spec_from_file_location("trial_operator_integration_fixture", path)
    operator = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = operator
    spec.loader.exec_module(operator)
    operator.workspace = lambda: c.admission.root
    for qualification in c.manifest.qualifications:
        trial = checked_record(
            ComparisonTrialEvidence, read_bound(c.admission.root, qualification.trial)
        )
        authority = runner_module.ComparisonPreparationAdmission(
            c.r.settings, trial.scope, c.manifest.model_identity, qualification.native
        )
        assessment = operator.verify_trial(authority, trial)
        assert assessment["usage"]["unresolved"] == 0
        if qualification.arm != ARMS[0]:
            criteria = operator.agent_check_criteria
            operator.agent_check_criteria = lambda *args, criteria=criteria: (
                criteria(*args) | {"native_finish": False}
            )
            try:
                with pytest.raises(ValueError, match="comparison_agent_trial_criteria"):
                    operator.verify_trial(authority, trial)
            finally:
                operator.agent_check_criteria = criteria
    assert len(c.chats) == original_calls
