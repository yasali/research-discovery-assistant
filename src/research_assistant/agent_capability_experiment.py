"""Approved one-instruction experiment; reuse public snapshots without rewriting the baseline."""

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, ClassVar, Literal, Self

from pydantic import Field, TypeAdapter, model_validator

from research_assistant.acquisition import _write_atomic, read_regular, write_raw
from research_assistant.agent_capabilities import (
    SYSTEM,
    CapabilityPlan,
    CapabilityProbe,
    _start_task,
)
from research_assistant.contracts import (
    Record,
    RootLimits,
    Sha256,
    TaskRecord,
    canonical_json,
    text_sha256,
)
from research_assistant.corpus import CorpusOrigin, collection_path, corpus_path, source_reader
from research_assistant.research_tools import ResearchTools
from research_assistant.storage import Store, migrate

ID_COPY_INSTRUCTION = (
    "Copy identifiers exactly as supplied, including every prefix and colon. For example, the ID "
    "`paper:capability-1` must remain `paper:capability-1`, and `passage:capability-1` must remain "
    "`passage:capability-1`. Never shorten an ID to `capability-1`."
)


QUERY_COPY_INSTRUCTION = (
    "Copy any query value explicitly requested by the user verbatim. In the phrase `exact query "
    "evaluation`, the query value is `evaluation`; `exact query` is the label, not the query "
    "value. "
    "Do not substitute another word for a supplied query value."
)


class _Experiment(Record):
    baseline_run_id: str = Field(pattern=r"^[0-9a-f]{32}$")
    baseline_result_hash: Sha256
    baseline_plan_hash: Sha256
    baseline_system_hash: Sha256
    instruction: str
    approved_suffix: ClassVar[str] = ID_COPY_INSTRUCTION
    parent_system: ClassVar[str] = SYSTEM
    baseline_namespace: ClassVar[str] = "agent-capability-probes"
    output_namespace: ClassVar[str] = "agent-capability-id-copy"

    @model_validator(mode="after")
    def approved_instruction(self) -> Self:
        if self.instruction != self.approved_suffix or self.baseline_system_hash != text_sha256(
            self.parent_system
        ):
            raise ValueError("unapproved experiment variable")
        return self

    @property
    def system(self) -> str:
        return self.parent_system + "\n\n" + self.instruction

    @property
    def baseline_directory(self) -> Path:
        return Path("experiments") / self.baseline_namespace / self.baseline_run_id


class IDCopyExperiment(_Experiment):
    schema_version: Literal["native-id-copy-experiment-v1"]


class QueryCopyExperiment(_Experiment):
    schema_version: Literal["native-query-copy-experiment-v1"]
    parent_experiment_hash: Sha256
    approved_suffix: ClassVar[str] = QUERY_COPY_INSTRUCTION
    parent_system: ClassVar[str] = SYSTEM + "\n\n" + ID_COPY_INSTRUCTION
    baseline_namespace: ClassVar[str] = "agent-capability-id-copy"
    output_namespace: ClassVar[str] = "agent-capability-query-copy"


Experiment = IDCopyExperiment | QueryCopyExperiment


def load_experiment(path: Path, plan: CapabilityPlan) -> Experiment:
    experiment = TypeAdapter(Experiment).validate_json(read_regular(path, 65_536))
    if experiment.baseline_plan_hash != text_sha256(canonical_json(plan)):
        raise ValueError("baseline expectations changed")
    return experiment


def load_baseline(experiment: Experiment, *, fixture: bool = False) -> dict[str, Any]:
    raw = read_regular(experiment.baseline_directory / "result.json", 2_097_152)
    if text_sha256(raw.decode()) != experiment.baseline_result_hash:
        raise ValueError("baseline result changed")
    result: dict[str, Any] = json.loads(raw)
    if (
        result["plan_hash"] != experiment.baseline_plan_hash
        or result.get("system_hash", experiment.baseline_system_hash)
        != experiment.baseline_system_hash
        or any(
            json.loads(row["wire_json"])["messages"][0]
            != {"role": "system", "content": experiment.parent_system}
            for row in result["probes"]
        )
        or result["usage"]["unresolved"] != 0
        or result["evidence_kind"]
        not in ({"fixture", "actual_local_model"} if fixture else {"actual_local_model"})
    ):
        raise ValueError("unverified baseline")
    if isinstance(experiment, QueryCopyExperiment):
        parent = IDCopyExperiment.model_validate_json(
            read_regular(experiment.baseline_directory / "experiment.json", 65_536)
        )
        if (
            text_sha256(canonical_json(parent)) != experiment.parent_experiment_hash
            or result["experiment_hash"] != experiment.parent_experiment_hash
            or parent.baseline_plan_hash != experiment.baseline_plan_hash
        ):
            raise ValueError("parent experiment changed")
        original = load_baseline(parent, fixture=fixture)
        for old, new in zip(original["probes"], result["probes"], strict=True):
            assert_wire_delta(old["wire_json"], new["wire_json"], parent.instruction)
    return result


def assert_wire_delta(baseline: str, candidate: str, instruction: str) -> None:
    parent_system = (
        SYSTEM if instruction == ID_COPY_INSTRUCTION else SYSTEM + "\n\n" + ID_COPY_INSTRUCTION
    )
    old = json.loads(baseline)
    if instruction not in {ID_COPY_INSTRUCTION, QUERY_COPY_INSTRUCTION} or old["messages"][0] != {
        "role": "system",
        "content": parent_system,
    }:
        raise ValueError("unapproved system delta")
    old["messages"][0]["content"] += "\n\n" + instruction
    new = json.loads(candidate)
    if json.dumps(old, sort_keys=True, ensure_ascii=False, allow_nan=False) != json.dumps(
        new, sort_keys=True, ensure_ascii=False, allow_nan=False
    ):
        raise ValueError("experiment changed another variable")


def reuse_fixture(
    directory: Path,
    run_id: str,
    probe: CapabilityProbe,
    profile_hash: str,
    seconds: float,
    baseline_directory: Path,
    baseline_task_id: str,
    *,
    baseline_profile_hash: str | None = None,
) -> tuple[ResearchTools, TaskRecord]:
    now = datetime.now(UTC)
    old = Store(baseline_directory / "state.sqlite3")
    task = old.get_task(baseline_task_id, "local-capability")
    manifest = old.get_manifest(task.request.corpus_id)
    expected_profile = baseline_profile_hash if baseline_profile_hash is not None else profile_hash
    if (
        task.request.question != probe.prompt
        or task.configuration_hash != expected_profile
        or manifest.configuration_hash != expected_profile
        or len(manifest.papers) != 2
        or {paper.paper_id for paper in manifest.papers}
        != {"paper:capability-1", "paper:capability-2"}
        or len(manifest.sources) != 2
        or any(
            source.source_type != "metadata"
            or source.status != "stored"
            or source.byte_count is None
            or source.byte_count > 4096
            or source.parser_version != "public-capability-v1"
            for source in manifest.sources
        )
    ):
        raise ValueError("baseline is not the declared public fixture")
    if task.limits != RootLimits(max_model_calls=1, max_tool_attempts=2, max_output_tokens=128):
        raise ValueError("baseline ceilings differ")
    reader = source_reader(baseline_directory, manifest)
    passages = old.list_passages(manifest.corpus_id, reader)
    origin_raw = read_regular(
        corpus_path(baseline_directory, manifest.corpus_id) / "origin.json", 65_536
    )
    origin = CorpusOrigin.model_validate_json(origin_raw)
    objects = {source.source_id: reader(source) for source in manifest.sources}
    for raw in objects.values():
        write_raw(collection_path(directory, origin.collection_id), raw)
    migrate(directory / "state.sqlite3")
    Store(directory / "state.sqlite3").publish_corpus(
        manifest, passages, lambda source: objects[source.source_id]
    )
    for name in ("origin.json", "manifest.json", "index.json", "index.sqlite3"):
        raw = read_regular(
            corpus_path(baseline_directory, manifest.corpus_id) / name, 20 * 1024 * 1024
        )
        _write_atomic(corpus_path(directory, manifest.corpus_id) / name, raw, immutable=True)
    return _start_task(directory, run_id, probe, profile_hash, seconds, manifest.corpus_id, now)
