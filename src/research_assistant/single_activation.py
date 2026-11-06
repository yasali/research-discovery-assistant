"""Bounded passive activation proofs and explicit data-only publication; never generation."""

import json
from pathlib import Path
from typing import Any, Literal, Self, cast

from pydantic import Field, field_validator, model_validator

from research_assistant.acquisition import _write_atomic, read_regular
from research_assistant.agent_capabilities import (
    SYNTHESIS_PROBE_IDS,
    CapabilityQualification,
    SynthesisCapabilityQualification,
    assess_decision,
    load_capability_plan,
    synthesis_phase_hash,
)
from research_assistant.agent_readiness import CounterQualification
from research_assistant.agent_tokens import AgentCounter, CountEstimate, counter_probe_wires
from research_assistant.budgets import BudgetUsage
from research_assistant.code_identity import (
    default_agent_check_plan,
    default_agent_policy,
    default_capability_plan,
)
from research_assistant.config import Settings
from research_assistant.contracts import Record, Sha256, canonical_json, text_sha256
from research_assistant.readiness_epochs import Phase, verify_readiness_result
from research_assistant.single_readiness import (
    SingleReadinessScope,
    public_single_recipe,
    require_current_scope,
)
from research_assistant.storage import StorageError, Store

Names = Literal[
    "counter_active",
    "counter_receipt",
    "counter_result",
    "counter_producer",
    "research_active",
    "research_receipt",
    "research_result",
    "research_producer",
    "synthesis_active",
    "synthesis_receipt",
    "synthesis_result",
    "synthesis_producer",
    "agent_result",
    "agent_bundle",
    "agent_observation",
    "agent_plan",
    "scope_data",
    "scope_experiment",
    "counter_intent",
    "research_intent",
    "synthesis_intent",
    "agent_intent",
]
_NAMES = {
    "counter_active",
    "counter_receipt",
    "counter_result",
    "counter_producer",
    "research_active",
    "research_receipt",
    "research_result",
    "research_producer",
    "synthesis_active",
    "synthesis_receipt",
    "synthesis_result",
    "synthesis_producer",
    "agent_result",
    "agent_bundle",
    "agent_observation",
    "agent_plan",
    "scope_data",
    "scope_experiment",
    "counter_intent",
    "research_intent",
    "synthesis_intent",
    "agent_intent",
}
_MAXIMUM = {name: 65_536 for name in _NAMES} | {
    "research_result": 2_097_152,
    "research_producer": 2_097_152,
    "synthesis_result": 2_097_152,
    "synthesis_producer": 2_097_152,
    "agent_bundle": 16 * 1024 * 1024,
    "agent_observation": 8 * 1024 * 1024,
    "scope_data": 4096,
    "scope_experiment": 4096,
    "counter_intent": 8192,
    "research_intent": 8192,
    "synthesis_intent": 8192,
    "agent_intent": 8192,
}


class ArtifactReference(Record):
    name: Names
    kind: Literal["data", "experiment"]
    path: str = Field(min_length=1, max_length=4096)
    sha256: Sha256

    @field_validator("path")
    @classmethod
    def relative_regular_path(cls, value: str) -> str:
        p = Path(value)
        if (
            p.is_absolute()
            or "\\" in value
            or any(x in {"", ".", ".."} for x in value.split("/"))
            or p.as_posix() != value
        ):
            raise ValueError("activation_reference_path")
        return value


class SingleActivationProof(Record):
    schema_version: Literal["public-single-activation-v1"]
    recipe_hash: Sha256
    scope: SingleReadinessScope
    scope_hash: Sha256
    references: tuple[ArtifactReference, ...] = Field(min_length=22, max_length=22)

    @model_validator(mode="after")
    def exact_contract(self) -> Self:
        if (
            self.recipe_hash != public_single_recipe().identity_hash
            or self.scope.recipe_hash != self.recipe_hash
            or self.scope_hash != self.scope.identity_hash
            or [r.name for r in self.references] != sorted(_NAMES)
        ):
            raise ValueError("activation_identity")
        return self

    @property
    def identity_hash(self) -> str:
        checked = SingleActivationProof.model_validate_json(canonical_json(self))
        return text_sha256(canonical_json(checked))


def activation_path(settings: Settings) -> Path:
    return settings.data_dir.resolve() / "qualifications/public-single-active.json"


def _roots(settings: Settings, scope: SingleReadinessScope) -> tuple[Path, Path]:
    binding = public_single_recipe().binding.identity_hash
    suffix = Path("synthesis-finish-variants") / binding / "readiness-epochs" / scope.identity_hash
    return Path("qualifications") / suffix, suffix


def _path(settings: Settings, proof: SingleActivationProof, ref: ArtifactReference) -> Path:
    data, experiment = _roots(settings, proof.scope)
    relative = Path(ref.path)
    expected = data if ref.kind == "data" else experiment
    if not relative.is_relative_to(expected):
        raise ValueError("activation_reference_scope")
    base = settings.data_dir.resolve() if ref.kind == "data" else Path("experiments").resolve()
    path = base / relative
    if path.resolve() != path.absolute():
        raise ValueError("activation_reference_symlink")
    return path


def _read_refs(settings: Settings, proof: SingleActivationProof) -> dict[str, bytes]:
    result: dict[str, bytes] = {}
    for ref in proof.references:
        raw = read_regular(_path(settings, proof, ref), _MAXIMUM[ref.name])
        if text_sha256(raw.decode()) != ref.sha256:
            raise ValueError("activation_reference_changed")
        result[ref.name] = raw
    return result


def _json(raw: bytes) -> dict[str, Any]:
    from research_assistant.acquisition import _json_object, _reject_constant

    value = json.loads(raw, object_pairs_hook=_json_object, parse_constant=_reject_constant)
    if not isinstance(value, dict):
        raise ValueError("activation_object_required")
    return value


def _required_paths(
    proof: SingleActivationProof, raw: dict[str, bytes], settings: Settings
) -> dict[str, tuple[str, Path]]:
    data, experiment = _roots(settings, proof.scope)
    paths: dict[str, tuple[str, Path]] = {
        "scope_data": ("data", data / "scope.json"),
        "scope_experiment": ("experiment", experiment / "scope.json"),
    }
    for phase in ("counter", "research", "synthesis", "agent"):
        paths[phase + "_intent"] = (
            "experiment",
            experiment / "phase-intents" / phase / "intent.json",
        )
    for phase in ("counter", "research", "synthesis"):
        directory = data / ("synthesis-final" if phase == "synthesis" else "")
        stem = "agent-counter" if phase == "counter" else "agent-capability"
        receipt = _json(raw[phase + "_active"])
        paths[phase + "_active"] = ("data", directory / (stem + "-active.json"))
        paths[phase + "_receipt"] = (
            "data",
            directory / stem / (text_sha256(raw[phase + "_active"].decode()) + ".json"),
        )
        paths[phase + "_result"] = (
            "data",
            directory / (stem + "-results") / (receipt["result_hash"] + ".json"),
        )
        producing = Path(_json(raw[phase + "_result"])["record"])
        if producing.parts[:1] != ("experiments",):
            raise ValueError("activation_producer_root")
        paths[phase + "_producer"] = ("experiment", producing.relative_to("experiments"))
    producing = Path(_json(raw["agent_result"])["record"])
    if producing.parts[:1] != ("experiments",):
        raise ValueError("activation_agent_root")
    parent = producing.relative_to("experiments").parent
    for name, filename in [
        ("agent_result", "result.json"),
        ("agent_bundle", "bundle.json"),
        ("agent_observation", "observation.json"),
        ("agent_plan", "plan.json"),
    ]:
        paths[name] = ("experiment", parent / filename)
    return paths


def _qualifications(
    settings: Settings, proof: SingleActivationProof, raw: dict[str, bytes]
) -> None:
    recipe = public_single_recipe()
    counting = CounterQualification.model_validate_json(raw["counter_active"])
    research = CapabilityQualification.model_validate_json(raw["research_active"])
    synthesis = SynthesisCapabilityQualification.model_validate_json(raw["synthesis_active"])
    identity = counting.identity
    if identity is None or (
        identity.model_tag,
        identity.digest,
        identity.runtime_version,
        identity.template_hash,
    ) != (recipe.model_tag, recipe.model_digest, recipe.runtime_version, recipe.template_hash):
        raise ValueError("activation_model")
    if identity.template_source != "gguf_chat_template" or identity.tokenizer_model != "gpt2":
        raise ValueError("activation_model_template")
    receipts: tuple[
        tuple[
            Phase, CounterQualification | CapabilityQualification | SynthesisCapabilityQualification
        ],
        ...,
    ] = (("counter", counting), ("research", research), ("synthesis", synthesis))
    for phase, receipt in receipts:
        result = _json(raw[phase + "_result"])
        BudgetUsage.model_validate_json(json.dumps(result["usage"]))
        if (
            raw[phase + "_active"] != raw[phase + "_receipt"]
            or raw[phase + "_result"] != raw[phase + "_producer"]
            or text_sha256(raw[phase + "_result"].decode()) != receipt.result_hash
            or not receipt.passed
            or receipt.identity != identity
            or receipt.code_hash != proof.scope.code_hash
            or receipt.lock_hash != proof.scope.lock_hash
            or receipt.counter_profile_hash != recipe.binding.profile_hash
            or receipt.tool_schema_hash != recipe.binding.research_registry_hash
            or any(
                result.get(k) != getattr(receipt, k)
                for k in ("code_hash", "lock_hash", "counter_profile_hash", "tool_schema_hash")
            )
            or result.get("status") != "passed"
            or result.get("usage", {}).get("unresolved") != 0
        ):
            raise ValueError("activation_qualification")
        verify_readiness_result(
            settings, recipe.binding, proof.scope, phase, result, raw[phase + "_result"]
        )
    counter = _json(raw["counter_result"])
    wires = counter_probe_wires(recipe.model_tag, finish_policy=recipe.binding.policy)
    if (
        counting.schema_version != "agent-counter-qualification-v2"
        or counter.get("probe_plan_hash") != counting.probe_plan_hash
        or counting.counting_exact
        or counting.probe_count != 5
        or len(counter["probes"]) != 5
        or counting.probe_plan_hash != text_sha256(json.dumps(wires, sort_keys=True))
        or counter["usage"]["model_calls"] != 5
        or counter["usage"]["tool_attempts"] != 0
    ):
        raise ValueError("activation_counter")
    for (name, wire), row in zip(wires.items(), counter["probes"], strict=True):
        estimate = CountEstimate.model_validate_json(json.dumps(row["estimate"]))
        if (
            type(row["actual_input"]) is not int
            or type(row["actual_output"]) is not int
            or row["identity"] != identity.model_dump(mode="json")
            or row["name"] != name
            or row["status"] != "passed"
            or estimate.request_hash != text_sha256(wire)
            or estimate.counter_profile_hash != recipe.binding.profile_hash
            or not 0 < row["actual_input"] <= estimate.estimated_input
            or not 0 <= row["actual_output"] <= 128
        ):
            raise ValueError("activation_counter_probe")
    plan = load_capability_plan(default_capability_plan())
    from research_assistant.agent_capability_experiment import load_experiment

    policy = load_experiment(default_agent_policy(), plan)
    if (
        text_sha256(canonical_json(plan)) != recipe.capability_plan_hash
        or text_sha256(canonical_json(policy)) != recipe.copy_policy_hash
    ):
        raise ValueError("activation_fixed_plans")
    for phase, receipt in (("research", research), ("synthesis", synthesis)):
        from research_assistant.investigate import FINAL

        system = policy.system + (FINAL if phase == "synthesis" else "")
        result = _json(raw[phase + "_result"])
        probes = [
            p for p in plan.probes if phase == "research" or p.probe_id in SYNTHESIS_PROBE_IDS
        ]
        if (
            receipt.system_hash != text_sha256(system)
            or result.get("system_hash") != receipt.system_hash
            or result.get("experiment_hash") != receipt.experiment_hash
            or result.get("plan_hash") != receipt.plan_hash
            or receipt.plan_hash != recipe.capability_plan_hash
            or receipt.experiment_hash != recipe.copy_policy_hash
            or result.get("evidence_kind") != "actual_local_model"
            or result.get("native_gate_passed") is not True
            or result.get("checks_passed") is not True
            or result.get("phase") != phase
            or result.get("counter_receipt_hash") != text_sha256(raw["counter_active"].decode())
            or result["usage"]["model_calls"] != len(probes)
            or len(result["probes"]) != len(probes)
            or any(
                result["usage"][k] != sum(row["usage"][k] for row in result["probes"])
                for k in result["usage"]
            )
        ):
            raise ValueError("activation_native")
        for probe, row in zip(probes, result["probes"], strict=True):
            BudgetUsage.model_validate_json(json.dumps(row["usage"]))
            CountEstimate.model_validate_json(json.dumps(row["estimate"]))
            if (
                type(row["actual_input"]) is not int
                or type(row["actual_output"]) is not int
                or row["probe_id"] != probe.probe_id
                or row["estimate"]["request_hash"] != text_sha256(row["wire_json"])
                or row["estimate"]["counter_profile_hash"] != recipe.binding.profile_hash
                or not 0 < row["actual_input"] <= row["estimate"]["estimated_input"]
                or not 0 <= row["actual_output"] <= 128
                or row["usage"]["tool_attempts"] > 2
                or row.get("wire_delta_verified") is not True
                or json.loads(row["wire_json"])["messages"][0]
                != {"role": "system", "content": system}
                or row["status"] != "passed"
                or row["usage"]["unresolved"] != 0
                or row["usage"]["model_calls"] != 1
                or row["identity"] != identity.model_dump(mode="json")
                or not assess_decision(
                    probe,
                    row["public_response"],
                    finish_view=recipe.binding.synthesis_view if phase == "synthesis" else "full",
                )["passed"]
            ):
                raise ValueError("activation_native_probe")
    final = _json(raw["synthesis_result"])
    research_result = _json(raw["research_result"])
    from research_assistant.investigate import FINAL

    if (
        final.get("schema_version") != "native-synthesis-capability-result-v1"
        or final.get("purpose") != "supplemental_forced_synthesis_native_decisions"
        or final.get("phase_plan_hash") != synthesis.phase_plan_hash
        or synthesis.phase_plan_hash
        != synthesis_phase_hash(plan, recipe.binding, policy.system + FINAL)
        or final.get("probe_ids") != list(SYNTHESIS_PROBE_IDS)
        or research_result.get("schema_version") != "native-capability-result-v1"
        or research_result.get("purpose") != plan.purpose
        or any(
            k in research_result for k in ("phase_plan_hash", "probe_ids", "research_result_hash")
        )
        or synthesis.research_result_hash != research.result_hash
        or _json(raw["synthesis_result"]).get("research_result_hash") != research.result_hash
    ):
        raise ValueError("activation_native_link")


def _agent(settings: Settings, proof: SingleActivationProof, raw: dict[str, bytes]) -> None:
    from research_assistant.agent_check import agent_check_criteria, load_agent_check
    from research_assistant.agent_evidence import InvestigationResult
    from research_assistant.runtime_readiness import SCOPED_WORKFLOW, verify_runtime_readiness
    from research_assistant.tracing import PortableRunBundle, RunProvenance, verify_bundle

    recipe = public_single_recipe()
    result = _json(raw["agent_result"])
    verify_readiness_result(
        settings, recipe.binding, proof.scope, "agent", result, raw["agent_result"]
    )
    bundle = PortableRunBundle.model_validate_json(raw["agent_bundle"])
    report = verify_bundle(bundle)
    observation = InvestigationResult.model_validate_json(raw["agent_observation"])
    provenance = RunProvenance.model_validate_json(
        next(o.text for o in bundle.objects if o.digest == bundle.task.manifest_hash)
    )
    plan = load_agent_check(default_agent_check_plan())
    if (
        result.get("schema_version") != "single-agent-check-result-v1"
        or result.get("purpose") != plan.purpose
        or result.get("counter_profile_hash") != recipe.binding.profile_hash
        or result.get("tool_schema_hash") != recipe.binding.research_registry_hash
        or result.get("synthesis_style") != recipe.style
        or result.get("synthesis_output_limit") != recipe.final_output
        or provenance.counter_profile_hash != recipe.binding.profile_hash
        or provenance.code_hash != proof.scope.code_hash
        or provenance.lock_hash != proof.scope.lock_hash
        or provenance.expected_model_tag != recipe.model_tag
        or provenance.expected_model_digest != recipe.model_digest
        or result.get("policy_hash") != recipe.copy_policy_hash
        or result.get("error") is not None
        or result.get("report_status") != report.status
        or text_sha256(raw["agent_plan"].decode()) != recipe.agent_plan_hash
        or text_sha256(canonical_json(plan)) != recipe.agent_plan_hash
        or result.get("evidence_kind") != "actual_local_model"
        or observation.evidence_kind != "actual_local_model"
        or result.get("status") != "passed"
        or result.get("checks_passed") is not True
        or result.get("actual_agent_check_passed") is not True
        or result.get("criteria") != agent_check_criteria(observation, report)
        or not all(type(value) is bool and value for value in result["criteria"].values())
        or (bundle.task.owner_id, result.get("owner_id"))
        != ("local-agent-check", "local-agent-check")
        or result.get("task_id") != bundle.task.task_id
        or bundle.task.workflow_version != SCOPED_WORKFLOW
        or (bundle.task.request.corpus_id, result.get("corpus_id"))
        != (recipe.corpus_id, recipe.corpus_id)
        or text_sha256(canonical_json(bundle.corpus)) != recipe.corpus_hash
        or bundle.task.request.question != plan.question
        or bundle.task.limits != recipe.root_ceiling
        or result.get("limits") != recipe.root_ceiling.model_dump(mode="json")
        or result.get("plan_hash") != recipe.agent_plan_hash
        or result.get("corpus_hash") != recipe.corpus_hash
        or result.get("bundle_hash") != text_sha256(raw["agent_bundle"].decode())
        or result.get("observation_hash") != text_sha256(raw["agent_observation"].decode())
        or provenance.agent_trace_hash != text_sha256(canonical_json(observation))
        or result.get("report_hash") != bundle.task.report_hash
        or result.get("manifest_hash") != bundle.task.manifest_hash
        or result.get("usage") != bundle.journal_usage.model_dump(mode="json")
        or observation.usage != bundle.journal_usage
        or bundle.journal_usage.unresolved != 0
    ):
        raise ValueError("activation_agent")
    declared = verify_runtime_readiness(
        provenance.host_runtime,
        bundle.task,
        code_hash=provenance.code_hash,
        lock_hash=provenance.lock_hash,
        profile_hash=provenance.counter_profile_hash,
        expected_model_tag=provenance.expected_model_tag,
        expected_model_digest=provenance.expected_model_digest,
    )
    if declared is None or declared.scope != proof.scope:
        raise ValueError("activation_agent_scope")
    expected = {
        "counter_receipt_hash": text_sha256(raw["counter_active"].decode()),
        "research_receipt_hash": text_sha256(raw["research_active"].decode()),
        "research_result_hash": _json(raw["research_active"])["result_hash"],
        "synthesis_receipt_hash": text_sha256(raw["synthesis_active"].decode()),
        "synthesis_result_hash": _json(raw["synthesis_active"])["result_hash"],
    }
    if any(result.get(k) != v for k, v in expected.items()):
        raise ValueError("activation_agent_qualification_link")


def _validate(settings: Settings, proof: SingleActivationProof) -> dict[str, bytes]:
    require_current_scope(proof.scope, settings)
    raw = _read_refs(settings, proof)
    expected = _required_paths(proof, raw, settings)
    if any((ref.kind, Path(ref.path)) != expected[ref.name] for ref in proof.references):
        raise ValueError("activation_reference_location")
    for name in ("scope_data", "scope_experiment"):
        if raw[name] != canonical_json(proof.scope).encode():
            raise ValueError("activation_scope_declaration")
    _qualifications(settings, proof, raw)
    _agent(settings, proof, raw)
    return raw


def load_single_activation(settings: Settings) -> SingleActivationProof:
    try:
        path = activation_path(settings)
        if path.resolve() != path.absolute():
            raise ValueError("activation_pointer_path")
        raw = read_regular(path, 32768)
        proof = SingleActivationProof.model_validate_json(raw)
        if raw.decode() != canonical_json(proof):
            raise ValueError("activation_encoding")
        immutable = path.parent / "public-single" / (proof.identity_hash + ".json")
        if immutable.resolve() != immutable.absolute() or read_regular(immutable, 32768) != raw:
            raise ValueError("activation_immutable")
        _validate(settings, proof)
        return proof
    except Exception:
        raise StorageError("single_mode_not_ready") from None


def require_same_activation(settings: Settings, proof: SingleActivationProof) -> None:
    """Dispatch fence: selected proof and active qualifiers must remain exact."""
    try:
        require_current_scope(proof.scope, settings)
        pointer = activation_path(settings)
        immutable = pointer.parent / "public-single" / (proof.identity_hash + ".json")
        body = canonical_json(proof).encode()
        if (
            pointer.resolve() != pointer.absolute()
            or immutable.resolve() != immutable.absolute()
            or read_regular(pointer, 32768) != body
            or read_regular(immutable, 32768) != body
        ):
            raise ValueError()
        for ref in proof.references:
            if ref.name in {"counter_active", "research_active", "synthesis_active"}:
                if (
                    text_sha256(read_regular(_path(settings, proof, ref), 65536).decode())
                    != ref.sha256
                ):
                    raise ValueError()
    except Exception:
        raise StorageError("single_mode_not_ready") from None


def publish_single_activation(
    settings: Settings, scope: SingleReadinessScope, agent_result: Path, agent_result_hash: str
) -> SingleActivationProof:
    """Explicit operator action after a separately declared actual sequence; no model dispatch."""
    from research_assistant.agent_check import verify_agent_check_scope
    from research_assistant.public_single import (
        PUBLIC_OWNER,
        build_supported_runner,
        validate_public_single,
    )
    from research_assistant.single_artifacts import export_bundle
    from research_assistant.tracing import PortableRunBundle

    try:
        require_current_scope(scope, settings)
        runner = build_supported_runner(settings, scope)
        public_counter = cast(AgentCounter, runner.counter)
        runner.qualify()
        raw_agent = read_regular(agent_result, 65536)
        if text_sha256(raw_agent.decode()) != agent_result_hash:
            raise ValueError("activation_agent_hash")
        result = _json(raw_agent)
        verify_agent_check_scope(
            settings,
            public_counter,
            result,
            capability_plan=default_capability_plan(),
            policy=default_agent_policy(),
        )
        from research_assistant.agent_readiness import qualification_directory

        q = qualification_directory(settings, public_counter)
        refs: list[ArtifactReference] = []

        def add(name: Names, path: Path, kind: Literal["data", "experiment"]) -> None:
            base = settings.data_dir.resolve() if kind == "data" else Path("experiments").resolve()
            path = path.absolute()
            if path.resolve() != path or not path.is_relative_to(base):
                raise ValueError("activation_publish_path")
            body = read_regular(path, _MAXIMUM[name])
            refs.append(
                ArtifactReference(
                    name=name,
                    kind=kind,
                    path=path.relative_to(base).as_posix(),
                    sha256=text_sha256(body.decode()),
                )
            )

        for phase in ("counter", "research", "synthesis"):
            directory = q / ("synthesis-final" if phase == "synthesis" else "")
            stem = "agent-counter" if phase == "counter" else "agent-capability"
            active = directory / (stem + "-active.json")
            receipt = _json(read_regular(active, 65536))
            producing = directory / (stem + "-results") / (receipt["result_hash"] + ".json")
            add(cast(Names, phase + "_active"), active, "data")
            add(
                cast(Names, phase + "_receipt"),
                directory / stem / (text_sha256(read_regular(active, 65536).decode()) + ".json"),
                "data",
            )
            add(cast(Names, phase + "_result"), producing, "data")
            add(
                cast(Names, phase + "_producer"),
                Path(_json(read_regular(producing, 2_097_152))["record"]),
                "experiment",
            )
        parent = agent_result.parent
        for name, filename in [
            ("agent_result", "result.json"),
            ("agent_bundle", "bundle.json"),
            ("agent_observation", "observation.json"),
            ("agent_plan", "plan.json"),
        ]:
            add(cast(Names, name), parent / filename, "experiment")
        from research_assistant.readiness_epochs import readiness_experiment_root

        binding = public_counter.synthesis_binding
        if binding is None:
            raise ValueError("activation_binding_required")
        experiment = readiness_experiment_root(binding, scope)
        add("scope_data", q / "scope.json", "data")
        add("scope_experiment", experiment / "scope.json", "experiment")
        for phase in ("counter", "research", "synthesis", "agent"):
            add(
                cast(Names, phase + "_intent"),
                experiment / "phase-intents" / phase / "intent.json",
                "experiment",
            )
        proof = SingleActivationProof(
            schema_version="public-single-activation-v1",
            recipe_hash=scope.recipe_hash,
            scope=scope,
            scope_hash=scope.identity_hash,
            references=tuple(sorted(refs, key=lambda r: r.name)),
        )
        raw = _validate(settings, proof)
        saved = PortableRunBundle.model_validate_json(raw["agent_bundle"])
        validate_public_single(
            settings,
            Store(settings.data_dir / "state.sqlite3"),
            saved.task.request,
            PUBLIC_OWNER,
            saved.task.limits,
        )
        live = export_bundle(settings.data_dir, result["task_id"], "local-agent-check")
        if live.model_dump(mode="json", exclude={"captured_at"}) != saved.model_dump(
            mode="json", exclude={"captured_at"}
        ):
            raise ValueError("activation_live_journal_or_sources")
        require_current_scope(scope, settings)
        if _read_refs(settings, proof) != raw:
            raise ValueError("activation_changed_during_verification")
        # Recheck original owned probe journals after all other potentially slow verification.
        runner.qualify()
        # All verification precedes either proof write; publication never changes source/code.
        body = canonical_json(proof).encode()
        pointer = activation_path(settings)
        immutable = pointer.parent / "public-single" / (proof.identity_hash + ".json")
        if pointer.resolve() != pointer.absolute() or immutable.resolve() != immutable.absolute():
            raise ValueError("activation_publish_destination")
        _write_atomic(immutable, body, immutable=True)
        _write_atomic(pointer, body)
        return proof
    except Exception:
        raise StorageError("single_mode_not_ready") from None
