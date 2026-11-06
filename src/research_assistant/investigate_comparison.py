"""One frozen public-development comparison. Checking is passive; execution is explicit."""

import asyncio
import copy
import hashlib
import json
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal, cast

from pydantic import AwareDatetime, Field

from research_assistant.acquisition import (
    _json_object,
    _reject_constant,
    _write_atomic,
    read_regular,
)
from research_assistant.adapters.model import ModelError, Qualification, schema_hash
from research_assistant.adapters.sources import SourceError
from research_assistant.agent_variants import BoundDescriptionVariant
from research_assistant.budgets import BudgetError
from research_assistant.code_identity import lock_hash, package_hash
from research_assistant.config import Settings
from research_assistant.contracts import (
    EvaluationBinding,
    NonBlank,
    Record,
    ResearchRequest,
    RootLimits,
    Sha256,
    canonical_json,
    text_sha256,
)
from research_assistant.evaluation import EvaluationError, load_development_tasks, material_claims
from research_assistant.storage import StorageError
from research_assistant.workflow import FixedWorkflow

PARENT_HASH = "49620ee1c171afb1fd6dcae8c3c48c64291acb46d8f841461d9251da8317f389"
TASK_IDS = ("dev-01", "dev-04", "dev-06", "dev-11", "dev-13")
INPUTS = Path("experiments/investigate-comparison-inputs")
SAFE_ERRORS = (StorageError, SourceError, ModelError, BudgetError, EvaluationError)


class ComparisonError(RuntimeError):
    def __init__(self, code: str):
        self.code = code
        super().__init__(code)


def _bytes_hash(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _json(value: object) -> bytes:
    return json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False).encode()


def _object(raw: bytes) -> dict[str, Any]:
    value = json.loads(raw, object_pairs_hook=_json_object, parse_constant=_reject_constant)
    if not isinstance(value, dict):
        raise ValueError("object required")
    return value


def _contained(root: Path, relative: str) -> Path:
    part = Path(relative)
    if part.is_absolute() or ".." in part.parts or not part.parts:
        raise ComparisonError("comparison_input_path")
    path = root / part
    if not path.resolve().is_relative_to(root.resolve()) or any(
        (root / Path(*part.parts[:i])).is_symlink() for i in range(1, len(part.parts) + 1)
    ):
        raise ComparisonError("comparison_input_path")
    return path


@dataclass(frozen=True)
class Definition:
    path: Path
    root: Path
    body: dict[str, Any]


def _parent(path: Path) -> Definition:
    # Authenticate the parent BEFORE following any of its file references.
    raw = read_regular(path, 131_072)
    if _bytes_hash(raw) != PARENT_HASH:
        raise ComparisonError("comparison_parent_changed")
    if path.name != "investigate-development.json" or path.parent.name != "configs":
        raise ComparisonError("comparison_parent_location")
    root = path.resolve().parent.parent
    body = _object(raw)
    return Definition(path.resolve(), root, body)


def load_definition(path: Path) -> Definition:
    definition = _parent(path)
    root, body = definition.root, definition.body
    bindings = dict(body["frozen_file_sha256"])
    for task in body["tasks"]:
        historic = task["historic_fixed"]
        relative = historic["bundle_path"].removeprefix("../")
        bindings[relative] = historic["bundle_sha256"]
    for relative, digest in bindings.items():
        if _bytes_hash(read_regular(_contained(root, relative), 8 * 1024 * 1024)) != digest:
            raise ComparisonError("comparison_frozen_input_changed")
    tasks, _ = load_development_tasks(root / "evals/dev.jsonl")
    selected = {task.task_id: task for task in tasks}
    if any(
        selected[row["task_id"]].question != row["question"]
        or selected[row["task_id"]].completion_criteria != row["completion_criteria"]
        for row in body["tasks"]
    ):
        raise ComparisonError("comparison_task_changed")
    return definition


class FileReference(Record):
    path: str = Field(min_length=1, max_length=512)
    sha256: Sha256


def read_reference(root: Path, reference: FileReference) -> bytes:
    path = _contained(root, (INPUTS / reference.path).as_posix())
    # A leading slash in reference.path would discard INPUTS during Path joining.
    if Path(reference.path).is_absolute() or ".." in Path(reference.path).parts:
        raise ComparisonError("comparison_input_path")
    raw = read_regular(path, 131_072)
    if _bytes_hash(raw) != reference.sha256:
        raise ComparisonError("comparison_input_changed")
    _object(raw)
    return raw


class ReceiptHashes(Record):
    fixed: Sha256
    baseline_counter: Sha256
    baseline_native: Sha256
    variant_counter: Sha256
    variant_native: Sha256


class ExecutionManifest(Record):
    schema_version: Literal["investigate-comparison-execution-v1"]
    parent_plan_hash: Sha256
    frozen_at: AwareDatetime
    code_hash: Sha256
    lock_hash: Sha256
    settings_hash: Sha256
    variant_profile: FileReference
    prediction: FileReference
    source_review: FileReference
    cache_backend: FileReference
    qualifications: ReceiptHashes


class Attribution(Record):
    parent_plan_hash: Sha256
    recorded_at: AwareDatetime
    attributed_to: NonBlank


class Prediction(Attribution):
    kind: Literal["prediction"]
    tool_use: str = Field(min_length=20, max_length=4000)
    cited_evidence: str = Field(min_length=20, max_length=4000)
    latency: str = Field(min_length=20, max_length=4000)
    retrospective: Literal[False]


class SourceReview(Attribution):
    kind: Literal["source_readiness"]
    corpus_hash: Sha256
    task_ids: tuple[str, ...]
    scope_and_limitations: str = Field(min_length=40, max_length=8000)
    ready_for_development_exercise: Literal[True]


class CacheBackend(Attribution):
    kind: Literal["cache_backend_conditions"]
    corpus_hash: Sha256
    conditions: str = Field(min_length=40, max_length=8000)
    same_resident_model: Literal[True]
    frozen_source_cache: Literal[True]
    concurrent_requests: Literal[1]
    implicit_warmup: Literal[False]


def _attribution(record: Attribution, frozen_at: datetime) -> None:
    if (
        record.parent_plan_hash != PARENT_HASH
        or not datetime(2026, 10, 30, tzinfo=UTC) <= record.recorded_at <= frozen_at
        or frozen_at > datetime.now(UTC)
        or not record.attributed_to.strip()
    ):
        raise ComparisonError("comparison_evidence_invalid")


def validate_prediction(raw: bytes, frozen_at: datetime) -> Prediction:
    record = Prediction.model_validate_json(raw)
    _attribution(record, frozen_at)
    if any(
        len(value.strip()) < 20
        for value in (record.tool_use, record.cited_evidence, record.latency)
    ):
        raise ComparisonError("comparison_prediction_required")
    return record


def schedule(definition: Definition) -> list[dict[str, Any]]:
    slots = {row["slot"]: row for row in definition.body["planned_outcomes"]}
    order = []
    for index, task in enumerate(TASK_IDS):
        arms = ("matched_fixed", "single_baseline")
        for arm in arms if index % 2 == 0 else reversed(arms):
            order.append(slots[f"{arm}:{task}:1"])
    order.extend(slots[f"single_description_variant:{task}:1"] for task in TASK_IDS)
    return copy.deepcopy(order)


def normalized_settings(settings: Settings) -> Settings:
    return settings.model_copy(update={"data_dir": settings.data_dir.resolve()})


def _protocol(definition: Definition) -> None:
    from research_assistant.evidence import SYSTEM_INSTRUCTION
    from research_assistant.investigate import FINAL, SYSTEM

    context = definition.body["frozen_context"]
    if (
        text_sha256(SYSTEM_INSTRUCTION) != context["fixed_system_hash"]
        or text_sha256(SYSTEM) != context["single_system_hash"]
        or text_sha256(FINAL) != context["single_synthesis_instruction_hash"]
        or schema_hash() != context["report_schema_hash"]
        or RootLimits().model_dump(mode="json") != context["root_limits"]
    ):
        raise ComparisonError("comparison_protocol_changed")


@dataclass(frozen=True)
class Prepared:
    definition: Definition
    manifest: ExecutionManifest
    manifest_path: Path
    manifest_hash: str
    settings: Settings
    workflows: dict[str, FixedWorkflow]


def _workflows(
    settings: Settings, definition: Definition, manifest: ExecutionManifest
) -> dict[str, FixedWorkflow]:
    from research_assistant.agent_tokens import AgentCounter
    from research_assistant.execution import ResearchWorkflow
    from research_assistant.investigate import InvestigationRunner

    root = definition.root
    binding = BoundDescriptionVariant.load(definition.path, PARENT_HASH)
    base = root / "configs/model-profile.json"
    profile_path = _contained(root, (INPUTS / manifest.variant_profile.path).as_posix())
    runners: dict[str, FixedWorkflow] = {}
    for arm, variant in (("single_baseline", None), ("single_description_variant", binding)):
        counter = AgentCounter(
            settings.data_dir,
            base,
            profile_path if variant else root / "configs/agent-profile.json",
            description_variant=variant,
        )
        runner = InvestigationRunner(
            settings,
            counter=counter,
            capability_plan=root / "configs/agent-capability-probes.json",
            policy=root / "configs/agent-query-copy-experiment.json",
        )
        runners[arm] = ResearchWorkflow(settings, investigation=runner)
    runners["matched_fixed"] = FixedWorkflow(settings, profile=base, comparison_output_limit=512)
    return runners


def _qualifications(prepared: Prepared) -> None:
    from research_assistant.adapters.tokenizer import QwenCounter
    from research_assistant.agent_readiness import qualification_directory
    from research_assistant.agent_tokens import AgentCounter
    from research_assistant.evidence import CURRENT_PACKING_VERSION, SYSTEM_INSTRUCTION
    from research_assistant.execution import ResearchWorkflow

    settings, manifest = prepared.settings, prepared.manifest
    fixed_path = settings.data_dir / "models/research-qualification.json"
    raw = read_regular(fixed_path, 65_536)
    fixed = Qualification.model_validate_json(raw)
    counter = QwenCounter(
        settings.data_dir, prepared.definition.root / "configs/model-profile.json"
    )
    if (
        _bytes_hash(raw) != manifest.qualifications.fixed
        or not fixed.passed
        or fixed.checked_at > manifest.frozen_at
        or fixed.counter_profile_hash != counter.profile_hash
        or fixed.packing_version != CURRENT_PACKING_VERSION
        or fixed.schema_hash != schema_hash()
        or fixed.system_hash != text_sha256(SYSTEM_INSTRUCTION)
    ):
        raise ComparisonError("comparison_fixed_not_qualified")
    for arm, prefix in (("single_baseline", "baseline"), ("single_description_variant", "variant")):
        workflow = prepared.workflows[arm]
        if not isinstance(workflow, ResearchWorkflow):
            raise ComparisonError("comparison_workflow_identity")
        runner = workflow._single()
        counting = runner.qualify()  # Read-only, including immutable result/probe verification.
        directory = qualification_directory(settings, cast(AgentCounter, runner.counter))
        for kind, filename in (
            ("counter", "agent-counter-active.json"),
            ("native", "agent-capability-active.json"),
        ):
            body = read_regular(directory / filename, 65_536)
            receipt = _object(body)
            if (
                _bytes_hash(body) != getattr(manifest.qualifications, f"{prefix}_{kind}")
                or datetime.fromisoformat(receipt["checked_at"]) > manifest.frozen_at
            ):
                raise ComparisonError("comparison_qualification_changed")
        if counting.identity != fixed.identity:
            raise ComparisonError("comparison_model_identity")
    expected = prepared.definition.body["frozen_context"]["expected_model"]
    if (
        fixed.identity.model_tag != settings.model_tag
        or fixed.identity.digest != settings.expected_model_digest
        or fixed.identity.model_tag != expected["tag"]
        or fixed.identity.digest != expected["digest"]
        or fixed.identity.runtime_version != expected["runtime"]
        or fixed.identity.template_hash != expected["template_hash"]
    ):
        raise ComparisonError("comparison_model_identity")


def _sources(prepared: Prepared) -> None:
    from research_assistant.corpus import source_reader
    from research_assistant.retrieval import _checked_index
    from research_assistant.storage import Store

    context = prepared.definition.body["frozen_context"]
    store = Store(prepared.settings.data_dir / "state.sqlite3")
    corpus = store.get_manifest(context["corpus_id"])
    if text_sha256(canonical_json(corpus)) != context["corpus_hash"]:
        raise ComparisonError("comparison_corpus_changed")
    reader = source_reader(prepared.settings.data_dir, corpus)
    # Verify registered original bytes as well as passages and the retrieval index.
    for source in corpus.sources:
        if source.status == "stored":
            raw = reader(source)
            if _bytes_hash(raw) != source.content_hash or len(raw) != source.byte_count:
                raise ComparisonError("comparison_source_changed")
    store.list_passages(corpus.corpus_id, reader)
    _checked_index(prepared.settings.data_dir, corpus.corpus_id)


def prepare_comparison(settings: Settings, plan: Path, manifest_path: Path) -> Prepared:
    from research_assistant.execution import require_single_acceptance

    definition = load_definition(plan)
    settings = normalized_settings(settings)
    inputs = definition.root / INPUTS
    try:
        relative = manifest_path.absolute().relative_to(inputs)
    except ValueError:
        raise ComparisonError("comparison_input_path") from None
    raw = read_regular(_contained(definition.root, (INPUTS / relative).as_posix()), 131_072)
    _object(raw)  # Reject duplicate fields and nonfinite JSON before typed validation.
    manifest = ExecutionManifest.model_validate_json(raw)
    if (
        manifest.parent_plan_hash != PARENT_HASH
        or manifest.frozen_at > datetime.now(UTC)
        or manifest.code_hash != package_hash()
        or manifest.lock_hash != lock_hash()
        or manifest.lock_hash != definition.body["frozen_context"]["lock_hash"]
        or manifest.settings_hash != text_sha256(canonical_json(settings))
    ):
        raise ComparisonError("comparison_execution_identity")
    prediction = read_reference(definition.root, manifest.prediction)
    validate_prediction(prediction, manifest.frozen_at)
    source = SourceReview.model_validate_json(
        read_reference(definition.root, manifest.source_review)
    )
    cache = CacheBackend.model_validate_json(
        read_reference(definition.root, manifest.cache_backend)
    )
    for evidence in (source, cache):
        _attribution(evidence, manifest.frozen_at)
        if evidence.corpus_hash != definition.body["frozen_context"]["corpus_hash"]:
            raise ComparisonError("comparison_evidence_scope")
    if (
        source.task_ids != TASK_IDS
        or len(source.scope_and_limitations.strip()) < 40
        or len(cache.conditions.strip()) < 40
    ):
        raise ComparisonError("comparison_evidence_scope")
    profile = read_reference(definition.root, manifest.variant_profile)
    if _object(profile) != definition.body["one_variable"]["expected_derived_variant_profile"]:
        raise ComparisonError("comparison_variant_profile")
    _protocol(definition)
    require_single_acceptance()  # No record/flag/CLI option can override the actual-agent gate.
    workflows = _workflows(settings, definition, manifest)
    prepared = Prepared(
        definition, manifest, manifest_path.absolute(), _bytes_hash(raw), settings, workflows
    )
    if workflows["matched_fixed"].model_output_limit != 512:
        raise ComparisonError("comparison_output_cap")
    for workflow in workflows.values():
        workflow._assert_code()
    _sources(prepared)
    _qualifications(prepared)
    return prepared


def check_comparison(
    settings: Settings, plan: Path, manifest: Path | None = None
) -> dict[str, Any]:
    try:
        _parent(plan)
        if manifest is None:
            raise ComparisonError("comparison_manifest_required")
        prepared = prepare_comparison(settings, plan, manifest)
        return {
            "status": "ready",
            "parent_plan_hash": PARENT_HASH,
            "manifest_hash": prepared.manifest_hash,
            "review_basis": "attributed_inputs_consistency_only",
            "provider_requests": 0,
        }
    except (ComparisonError, *SAFE_ERRORS) as error:
        code = error.code
    except (ValueError, OSError, KeyError, TypeError):
        code = "comparison_input_invalid"
    return {
        "status": "blocked",
        "reason": code,
        "parent_plan_hash": PARENT_HASH,
        "current_code_hash": package_hash(),
        "current_lock_hash": lock_hash(),
        "provider_requests": 0,
    }


def _persist(directory: Path, outcomes: list[dict[str, Any]], *, state: str) -> dict[str, Any]:
    result = {
        "schema_version": "investigate-comparison-results-v1",
        "parent_plan_hash": PARENT_HASH,
        "status": state,
        "outcomes": outcomes,
        "review": {
            "supported_claims": None,
            "audited_claims": 0,
            "total_material_claims": None
            if any(row["total_material_claims"] is None for row in outcomes)
            else sum(row["total_material_claims"] for row in outcomes),
            "support_precision": None,
            "successful_tasks": None,
            "reviewed_tasks": 0,
            "planned_tasks": 15,
            "recall_at_10": None,
            "ndcg_at_10": None,
        },
        "latency_causal_comparison": "uninterpretable_without_independent_cache_observations",
        "review_basis": "attributed_inputs_consistency_only",
    }
    _write_atomic(directory / "results.json", _json(result))
    return result


async def run_comparison(settings: Settings, plan: Path, manifest: Path) -> dict[str, Any]:
    prepared = prepare_comparison(settings, plan, manifest)
    manifest_bytes = read_regular(prepared.manifest_path, 131_072)
    if _bytes_hash(manifest_bytes) != prepared.manifest_hash:
        raise ComparisonError("comparison_input_changed")
    directory = prepared.definition.root / "experiments/investigate-comparison" / PARENT_HASH
    # mkdir is an exclusive one-shot claim. Even a crash before results.json forbids resend.
    _contained(prepared.definition.root, directory.relative_to(prepared.definition.root).as_posix())
    directory.parent.mkdir(parents=True, exist_ok=True)
    try:
        directory.mkdir()
    except FileExistsError:
        raise ComparisonError("comparison_execution_already_claimed") from None
    outcomes = schedule(prepared.definition)
    _write_atomic(
        directory / "execution.json", canonical_json(prepared.manifest).encode(), immutable=True
    )
    _write_atomic(directory / "execution-source.json", manifest_bytes, immutable=True)
    _persist(directory, outcomes, state="running")
    stopped = False
    for row in outcomes:
        root = None
        runner = prepared.workflows[row["arm"]]
        started = time.monotonic()
        try:
            if _bytes_hash(read_regular(prepared.manifest_path, 131_072)) != prepared.manifest_hash:
                raise ComparisonError("comparison_input_changed")
            # Recheck all frozen bindings and qualification/source gates before EVERY new root.
            prepare_comparison(prepared.settings, plan, manifest)
            row["status"] = "starting"
            row["root_link"] = "uncertain_until_create_returns"
            _persist(directory, outcomes, state="running")
            task = next(
                t
                for t in prepared.definition.body["tasks"]
                if t["task_id"] == row["development_task_id"]
            )
            root = runner.create_task(
                ResearchRequest(
                    question=task["question"],
                    corpus_id=prepared.definition.body["frozen_context"]["corpus_id"],
                    mode="fixed" if row["arm"] == "matched_fixed" else "single",
                ),
                "local-user",
                limits=RootLimits.model_validate_json(
                    _json(prepared.definition.body["frozen_context"]["root_limits"])
                ),
                evaluation=EvaluationBinding(
                    evaluation_id="comparison:" + PARENT_HASH,
                    development_task_id=task["task_id"],
                    repetition=1,
                    taskset_hash=prepared.definition.body["task_selection"][
                        "selected_taskset_hash"
                    ],
                    source_task_file_hash=prepared.definition.body["task_selection"][
                        "source_task_file_hash"
                    ],
                    review_basis="human_source_review",
                ),
            )
            row.update(root_id=root.task_id, root_link="recorded", status="queued")
            _persist(directory, outcomes, state="running")
            report = await runner.execute(root.task_id, "local-user")
            row["total_material_claims"] = len(material_claims(report))
        except asyncio.CancelledError:
            if root is not None:
                runner.cancel(root.task_id, "local-user")
            row.update(status="cancelled", error="cancelled")
            stopped = True
        except (ComparisonError, *SAFE_ERRORS) as error:
            row.update(status="failed", error=error.code)
            stopped = True  # A failed admission/dispatch never schedules the next question.
        except Exception:
            row.update(status="failed", error="comparison_execution_interrupted")
            stopped = True  # Safe code only; raw provider/SDK exceptions are never exported.
        finally:
            row["latency_seconds"] = time.monotonic() - started
            if root is not None:
                try:
                    saved = runner.store.get_task(root.task_id, "local-user")
                    diagnostic = runner.diagnostic_trace(root.task_id, "local-user")
                    row.update(
                        status=saved.status,
                        report_hash=saved.report_hash,
                        manifest_hash=saved.manifest_hash,
                        usage=diagnostic.usage.model_dump(mode="json"),
                        reservations=[r.model_dump(mode="json") for r in diagnostic.reservations],
                    )
                    row["error"] = row.get("error") or saved.last_error_code
                    if (
                        saved.status not in {"completed", "partial"}
                        or diagnostic.usage.unresolved
                        or any(r.overrun for r in diagnostic.reservations)
                    ):
                        stopped = True
                except Exception:
                    row.update(usage=None, accounting_error="comparison_usage_unavailable")
                    stopped = True
            _persist(directory, outcomes, state="stopped" if stopped else "running")
        if stopped:
            break
    return _persist(directory, outcomes, state="stopped" if stopped else "completed")
