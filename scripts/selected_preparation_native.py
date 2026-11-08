"""One-shot current-source native prerequisite for selected preparation.

No import, help or check action performs model IO. Only explicit ``execute`` may
invoke the existing frozen producer. This is not a public activation/comparison CLI.
"""

import argparse
import asyncio
import hashlib
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, Literal, Self

from pydantic import Field, model_validator

from research_assistant.acquisition import _write_atomic, read_regular
from research_assistant.code_identity import lock_hash, package_hash
from research_assistant.comparison_admission import (
    load_counters,
    native_readiness,
    preparation_question,
)
from research_assistant.comparison_manifest import (
    ComparisonAdmissionError,
    ComparisonReference,
    NativeQualificationReferences,
    checked_record,
    encoded,
    read_bound,
)
from research_assistant.comparison_producer import ComparisonQualificationProducer
from research_assistant.comparison_qualification import (
    PHASES,
    ComparisonPhaseEvidence,
    ComparisonProbeEvidence,
    ComparisonQualificationScope,
    comparison_probe_wires,
    comparison_qualification_root,
    comparison_qualification_sequence,
    require_current_comparison_scope,
)
from research_assistant.config import Settings
from research_assistant.contracts import (
    CorpusManifest,
    FixedPaperRequest,
    NonBlank,
    Record,
    ResearchFilters,
    ResearchRequest,
    RootLimits,
    Sha256,
    canonical_json,
)
from research_assistant.corpus import corpus_path, source_reader
from research_assistant.retrieval import PROFILE, IndexManifest
from research_assistant.single_readiness import single_settings_hash

PREREQUISITES = "configs/prospective-comparison-prerequisites.json"
PREREQUISITES_HASH = "b5f9d538278acc951f77a0913cda96860c0b3a9f43a421cce1e4512e29dc3bdd"
ARMS = ("single_required_gaps", "single_variant")
ENVELOPE_SECONDS = 2640


def digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def workspace() -> Path:
    return Path(__file__).resolve().parents[1]


class PreparationProtocol(Record):
    schema_version: Literal["selected-preparation-protocol-v1"]
    purpose: Literal["selected_preparation_prerequisites_only"]
    native_reference: ComparisonReference
    code_hash: Sha256
    lock_hash: Sha256
    settings_hash: Sha256
    settings: Settings
    fixed_request: FixedPaperRequest
    agent_request: ResearchRequest
    limits: RootLimits

    @model_validator(mode="after")
    def inventory(self) -> Self:
        if (
            self.native_reference.path != PREREQUISITES
            or self.native_reference.sha256 != PREREQUISITES_HASH
            or self.limits != RootLimits()
            or self.agent_request.mode != "single"
            or self.agent_request.question != self.fixed_request.question
            or self.agent_request.corpus_id != self.fixed_request.corpus_id
            or self.agent_request.filters != ResearchFilters()
            or self.fixed_request.filters != self.agent_request.filters
            or single_settings_hash(self.settings) != self.settings_hash
        ):
            raise ValueError("selected_preparation_protocol_scope")
        return self


def validate_protocol(raw: bytes, expected: str, baseline: dict[str, Any]) -> PreparationProtocol:
    if digest(raw) != expected:
        raise ComparisonAdmissionError("selected_preparation_protocol_changed")
    protocol = checked_record(PreparationProtocol, raw)
    if (
        protocol.settings.model_dump(mode="json") != baseline["settings"]
        or protocol.lock_hash != baseline["lock_hash"]
        or protocol.settings_hash != baseline["settings_hash"]
        or protocol.agent_request.question != preparation_question()
        or protocol.agent_request.corpus_id != baseline["pilot"]["corpus_id"]
    ):
        raise ComparisonAdmissionError("selected_preparation_protocol_inputs")
    return protocol


class NativeRun(Record):
    schema_version: Literal["selected-preparation-native-run-v1"]
    envelope: Literal["T093-two-native-chains-5-10-3-128-v1"]
    invocation_id: str = Field(pattern=r"^[0-9a-f]{32}$")
    operator_sha256: Sha256
    protocol: ComparisonReference
    requested_by: NonBlank
    settings: Settings
    scopes: tuple[ComparisonQualificationScope, ComparisonQualificationScope]

    @model_validator(mode="after")
    def inventory(self) -> Self:
        if (
            tuple(s.arm for s in self.scopes) != ARMS
            or len({self.invocation_id, *(s.attempt_id for s in self.scopes)}) != 3
        ):
            raise ValueError("native_operator_attempt_inventory")
        return self


def validate_document(
    raw: bytes, expected: str, protocol: PreparationProtocol, prerequisite: dict[str, Any]
) -> NativeRun:
    if digest(raw) != expected:
        raise ComparisonAdmissionError("native_operator_declaration_changed")
    run = checked_record(NativeRun, raw)
    if run.settings != protocol.settings:
        raise ComparisonAdmissionError("native_operator_settings_changed")
    for scope in run.scopes:
        arm = next(a for a in prerequisite["arms"] if a["arm"] == scope.arm)
        if (
            scope.code_hash != protocol.code_hash
            or scope.lock_hash != protocol.lock_hash
            or scope.settings_hash != protocol.settings_hash
            or scope.binding_hash != arm["binding_hash"]
            or scope.profile_hash != arm["profile_hash"]
            or scope.proposal_hash != prerequisite["proposal"]["sha256"]
        ):
            raise ComparisonAdmissionError("native_operator_scope_changed")
    return run


class FrozenInputs:
    def __init__(self, path: Path, expected: str, run: NativeRun):
        self.path, self.expected, self.run = path, expected, run
        self.deadline: datetime | None = None

    def require(self) -> None:
        if (
            digest(read_regular(self.path, 131072)) != self.expected
            or digest(read_regular(Path(__file__), 65536)) != self.run.operator_sha256
            or digest(read_regular(workspace() / PREREQUISITES, 131072)) != PREREQUISITES_HASH
            or not read_bound(workspace(), self.run.protocol, 131072)
            or any(
                (s.code_hash, s.lock_hash, s.settings_hash)
                != (package_hash(), lock_hash(), single_settings_hash(self.run.settings))
                for s in self.run.scopes
            )
        ):
            raise ComparisonAdmissionError("native_operator_producing_inputs_changed")
        if self.deadline is not None and datetime.now(UTC) >= self.deadline:
            raise ComparisonAdmissionError("native_operator_original_deadline")


def output_directory(run: NativeRun) -> Path:
    return workspace() / "experiments/selected-preparation-native" / run.invocation_id


def preflight(path: Path, expected: str) -> tuple[FrozenInputs, dict[str, Any]]:
    if Path.cwd().resolve() != workspace():
        raise ComparisonAdmissionError("native_operator_workspace")
    raw = read_regular(path, 131072)
    prerequisite_raw = read_regular(workspace() / PREREQUISITES, 131072)
    if digest(prerequisite_raw) != PREREQUISITES_HASH:
        raise ComparisonAdmissionError("native_operator_prerequisites_changed")
    prerequisite = json.loads(prerequisite_raw)
    candidate = checked_record(NativeRun, raw)
    protocol = validate_protocol(
        read_bound(workspace(), candidate.protocol, 131072), candidate.protocol.sha256, prerequisite
    )
    run = validate_document(raw, expected, protocol, prerequisite)
    frozen = FrozenInputs(path, expected, run)
    frozen.require()
    if output_directory(run).exists() or any(
        comparison_qualification_root(run.settings, scope).exists() for scope in run.scopes
    ):
        raise ComparisonAdmissionError("native_operator_consumed_no_resume")
    _, counters = load_counters(run.settings)
    for scope in run.scopes:
        require_current_comparison_scope(scope, run.settings, counters[scope.arm])
        arm = next(row for row in prerequisite["arms"] if row["arm"] == scope.arm)
        verify_wires(counters[scope.arm], arm)
    for asset in prerequisite["local_assets"]:
        if digest(read_regular(Path(asset["path"]), 20 * 1024 * 1024)) != asset["sha256"]:
            raise ComparisonAdmissionError("native_operator_asset_changed")
    pilot = prerequisite["pilot"]
    folder = corpus_path(run.settings.data_dir, pilot["corpus_id"])
    for name, expected_hash in pilot["frozen_files"].items():
        if digest(read_regular(folder / name, 32 * 1024 * 1024)) != expected_hash:
            raise ComparisonAdmissionError("native_operator_pilot_changed")
    manifest = CorpusManifest.model_validate_json(read_regular(folder / "manifest.json", 1048576))
    index = IndexManifest.model_validate_json(read_regular(folder / "index.json", 65536))
    if (
        digest(canonical_json(manifest).encode()) != pilot["corpus_hash"]
        or index.corpus_id != pilot["corpus_id"]
        or index.corpus_hash != pilot["corpus_hash"]
        or index.profile != PROFILE
        or index.index_hash != pilot["index_hash"]
        or digest(read_regular(folder / "index.sqlite3", 64 * 1024 * 1024)) != index.index_hash
    ):
        raise ComparisonAdmissionError("selected_preparation_source_index_changed")
    registered = {paper.paper_id for paper in manifest.papers}
    if not set(protocol.fixed_request.paper_ids) <= registered:
        raise ComparisonAdmissionError("selected_preparation_paper_not_registered")
    reader = source_reader(run.settings.data_dir, manifest)
    for source in manifest.sources:
        if source.status == "stored":
            reader(source)
    frozen.require()
    return frozen, counters


def verify_wires(counter: Any, arm: dict[str, Any]) -> None:
    for phase in arm["native_qualification"]["phases"]:
        actual = comparison_probe_wires(counter, phase["phase"])
        inventory = {row["probe_id"]: row for row in phase["wires"]}
        if actual.keys() != inventory.keys():
            raise ComparisonAdmissionError("selected_native_wire_inventory_changed")
        for probe_id, wire in actual.items():
            row = inventory[probe_id]
            raw = wire.encode()
            if (
                digest(raw) != row["sha256"]
                or len(raw) != row["bytes"]
                or json.loads(raw)["options"] != row["options"]
                or read_regular(Path(row["wire_path"]), 131072) != raw
            ):
                raise ComparisonAdmissionError("selected_native_wire_changed")


class FrozenProducer(ComparisonQualificationProducer):
    def __init__(self, *args: Any, frozen: FrozenInputs, **kwargs: Any):
        super().__init__(*args, **kwargs)
        self.frozen = frozen

    async def _model(
        self, intent: Any, book: Any, task: Any, probe_id: str, wire: str
    ) -> ComparisonProbeEvidence:
        result = await super()._model(intent, book, task, probe_id, wire)
        # The producer has already bounded/sanitized the public response and reconciled
        # its charge. Preserve it even when a later decision/tool criterion rejects it.
        save(
            output_directory(self.frozen.run)
            / "observations"
            / self.scope.arm
            / intent.phase
            / (probe_id + ".json"),
            {
                "scope_hash": self.scope.identity_hash,
                "phase_intent_hash": digest(canonical_json(intent).encode()),
                "evidence_kind": self.evidence_kind,
                "probe": result.model_dump(mode="json"),
            },
        )
        return result

    def _current(self) -> None:
        self.frozen.require()
        super()._current()


def save(path: Path, body: Any) -> None:
    _write_atomic(path, encoded(body).encode(), immutable=True)


async def execute(path: Path, expected: str) -> dict[str, Any]:
    frozen, counters = preflight(path, expected)
    run = frozen.run
    directory = output_directory(run)
    if directory.resolve() != directory.absolute():
        raise ComparisonAdmissionError("native_operator_output_path")
    try:
        directory.mkdir(parents=True, exist_ok=False)
    except FileExistsError:
        raise ComparisonAdmissionError("native_operator_consumed_no_resume") from None
    started = datetime.now(UTC)
    frozen.deadline = started + timedelta(seconds=ENVELOPE_SECONDS)
    save(
        directory / "claim.json",
        {
            "declaration_sha256": expected,
            "declaration": json.loads(canonical_json(run)),
            "started_at": started.isoformat(),
            "original_deadline_at": frozen.deadline.isoformat(),
            "maximum_model_calls": 36,
            "maximum_roots": 28,
            "maximum_requested_output_tokens": 4608,
            "trial_comparison_activation_authorized": False,
        },
    )
    outcomes: list[dict[str, Any]] = [
        {"arm": scope.arm, "phase": phase, "status": "unstarted"}
        for scope in run.scopes
        for phase in PHASES
    ]
    current: dict[str, Any] | None = None
    failure: str | None = None
    try:
        for scope in run.scopes:
            producer = FrozenProducer(run.settings, scope, counters[scope.arm], frozen=frozen)

            async def produce(
                phase: Any,
                previous: str | None,
                *,
                scope: ComparisonQualificationScope = scope,
                producer: FrozenProducer = producer,
            ) -> ComparisonPhaseEvidence:
                nonlocal current
                current = next(r for r in outcomes if r["arm"] == scope.arm and r["phase"] == phase)
                current["status"] = "started"
                result = await producer.produce(phase, previous)
                if result.evidence_kind != "actual_local_model":
                    raise ComparisonAdmissionError("native_operator_actual_evidence_required")
                current.update(
                    status="recorded",
                    evidence_hash=result.identity_hash,
                    journals=[row.model_dump(mode="json") for row in result.journals],
                )
                save(directory / (scope.arm + "-" + phase + ".json"), current)
                return result

            phases = await comparison_qualification_sequence(
                run.settings, scope, counters[scope.arm], produce
            )
            references = NativeQualificationReferences(
                scope=scope,
                counter=phases[0].identity_hash,
                research=phases[1].identity_hash,
                synthesis=phases[2].identity_hash,
            )
            frozen.require()
            native_readiness(
                run.settings, references, counters[scope.arm], frozen_at=datetime.now(UTC)
            )
            save(directory / (scope.arm + "-references.json"), references.model_dump(mode="json"))
    except BaseException as error:
        if not isinstance(error, (Exception, asyncio.CancelledError)):
            raise
        failure = (
            "cancelled"
            if isinstance(error, asyncio.CancelledError)
            else getattr(error, "code", "native_operator_stopped")
        )
        if current is not None:
            current.update(status="failed", error=failure)
            scope = next(s for s in run.scopes if s.arm == current["arm"])
            failed = (
                comparison_qualification_root(run.settings, scope)
                / current["phase"]
                / "failure.json"
            )
            if failed.is_file():
                current["producer_failure"] = json.loads(read_regular(failed, 1048576))
    result = {
        "schema_version": "selected-preparation-native-result-v1",
        "invocation_id": run.invocation_id,
        "declaration_sha256": expected,
        "status": "stopped" if failure else "native_protocol_qualified",
        "error": failure,
        "phases": outcomes,
        "completed_at": datetime.now(UTC).isoformat(),
        "public_activation_trials_comparison_executed": False,
    }
    save(directory / "result.json", result)
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("check", "execute"))
    parser.add_argument("declaration", type=Path)
    parser.add_argument("sha256")
    args = parser.parse_args(argv)
    try:
        if args.action == "check":
            frozen, _ = preflight(args.declaration, args.sha256)
            result = {
                "status": "declaration_valid_not_executed",
                "invocation_id": frozen.run.invocation_id,
            }
        else:
            result = asyncio.run(execute(args.declaration, args.sha256))
    except (ValueError, OSError, RuntimeError) as error:
        print(
            encoded(
                {"status": "blocked", "error": getattr(error, "code", "native_operator_invalid")}
            )
        )
        return 2
    print(encoded(result))
    return 1 if result.get("error") else 0


if __name__ == "__main__":
    raise SystemExit(main())
