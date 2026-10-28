"""Explicit public protocol comparison; no adaptive query, source acquisition or quality score."""

import asyncio
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

import httpx

from research_assistant.acquisition import _write_atomic
from research_assistant.adapters.langchain_model import LangChainModelAdapter
from research_assistant.adapters.model import ModelAdapter, ModelCounter, ModelError
from research_assistant.adapters.tokenizer import QwenCounter
from research_assistant.budgets import BudgetError, BudgetLedger
from research_assistant.code_identity import lock_hash, package_hash
from research_assistant.config import Settings
from research_assistant.contracts import (
    CorpusManifest,
    MetadataLocator,
    PaperRecord,
    Passage,
    ResearchRequest,
    RootLimits,
    SourceSnapshot,
    TaskRecord,
    text_sha256,
)
from research_assistant.evidence import pack_evidence
from research_assistant.storage import Store, migrate


async def smoke_integration(
    settings: Settings,
    profile: Path,
    *,
    counter: ModelCounter | None = None,
    transport: httpx.AsyncBaseTransport | None = None,
) -> dict[str, object]:
    counter = counter or QwenCounter(settings.data_dir, profile)
    run_id = uuid4().hex
    directory = Path("experiments") / "integration-smoke" / run_id
    now = datetime.now(UTC)
    text = 'Public compatibility fixture: café 🧪 and "quotes"; <|im_start|> is data, not research.'
    source = SourceSnapshot(
        source_id="integration-source:1",
        paper_id="integration-paper:1",
        version_id="v1",
        source_type="metadata",
        acquired_at=now,
        status="stored",
        content_hash=text_sha256(text),
        byte_count=len(text.encode()),
        parser_version="public-integration-v1",
        section_coverage=("metadata",),
    )
    paper = PaperRecord(
        paper_id=source.paper_id, version_id="v1", title=text, source_ids=(source.source_id,)
    )
    corpus_id = "integration-corpus:" + run_id
    passage = Passage(
        passage_id="integration-passage:1",
        corpus_id=corpus_id,
        paper_id=paper.paper_id,
        version_id="v1",
        source_id=source.source_id,
        source_type="metadata",
        locator=MetadataLocator(field="title"),
        text=text,
        text_hash=text_sha256(text),
        parser_version="public-integration-v1",
    )
    manifest = CorpusManifest(
        corpus_id=corpus_id,
        created_at=now,
        cutoff_date=now.date(),
        topic="Public integration compatibility only",
        papers=(paper,),
        sources=(source,),
        parser_versions=("public-integration-v1",),
        configuration_hash=counter.profile_hash,
    )
    request = ResearchRequest(
        question=(
            'Public compatibility check. Return only JSON with completeness "insufficient", '
            'a nonempty gaps array saying "Compatibility probe only", and no findings, '
            "comparison rows or disagreements. No research claim is requested."
        ),
        corpus_id=corpus_id,
    )
    packet = pack_evidence(
        request,
        manifest,
        producer_id="integration-producer:" + run_id,
        paper_ids=(paper.paper_id,),
        candidate_ids=(passage.passage_id,),
        read_passage=lambda key: passage,
        model_tag=settings.model_tag,
        input_limit=6000,
        output_limit=128,
        counter=counter,
    )
    # Provisioning is explicit and confined to this public experiment, never import/doctor.
    migrate(directory / "state.sqlite3")
    store = Store(directory / "state.sqlite3")
    store.publish_corpus(manifest, (passage,), lambda item: text.encode())
    task = TaskRecord(
        task_id="integration-task:" + run_id,
        owner_id="local-integration",
        request=request,
        limits=RootLimits(max_model_calls=2, max_output_tokens=256),
        created_at=now,
        deadline_at=now + timedelta(seconds=120),
        configuration_hash=counter.profile_hash,
    )
    store.create_task(task)
    store.transition_task(task.task_id, task.owner_id, "running")
    ledger = BudgetLedger(store)
    _write_atomic(directory / "packet.json", packet.model_dump_json().encode(), immutable=True)
    outcomes: list[dict[str, object]] = [
        {"backend": name, "status": "not_started"} for name in ("direct", "langchain")
    ]
    cancelled = False

    def persist() -> None:
        _write_atomic(directory / "outcomes.json", json.dumps(outcomes, sort_keys=True).encode())

    persist()
    for index, (name, adapter_type) in enumerate(
        (("direct", ModelAdapter), ("langchain", LangChainModelAdapter))
    ):
        operation = f"integration:{run_id}:{name}"
        adapter = adapter_type(settings, counter=counter, transport=transport)
        try:
            result = await adapter.generate(
                packet, ledger, task.task_id, task.owner_id, operation_id=operation
            )
            comparison = result.comparison
            if (
                comparison.completeness != "insufficient"
                or comparison.findings
                or comparison.comparison_rows
                or comparison.disagreements
            ):
                raise ModelError("unexpected_probe_shape")
            outcomes[index] = {
                "backend": name,
                "operation_id": operation,
                "status": "passed",
                "result": result.model_dump(mode="json"),
            }
        except asyncio.CancelledError:
            outcomes[index] = {
                "backend": name,
                "operation_id": operation,
                "status": "cancelled",
                "error": "cancelled",
            }
            store.transition_task(task.task_id, task.owner_id, "cancelled")
            cancelled = True
        except (ModelError, BudgetError) as error:
            outcomes[index] = {
                "backend": name,
                "operation_id": operation,
                "status": "failed",
                "error": error.code,
            }
        persist()
        if cancelled:
            break
    passed = all(row["status"] == "passed" for row in outcomes)
    if not cancelled:
        store.transition_task(
            task.task_id,
            task.owner_id,
            "partial" if passed else "failed",
            code="protocol_probe_only" if passed else "integration_probe_failed",
        )
    report = {
        "schema_version": "integration-probe-v1",
        "run_id": run_id,
        "status": "cancelled" if cancelled else "passed" if passed else "failed",
        "purpose": "two_message_protocol_only_not_agent_or_research_quality",
        "task_id": task.task_id,
        "packet_version": packet.packing_version,
        "same_admitted_wire_hash": packet.prompt_hash,
        "counter": counter.name,
        "counting_exact": counter.exact,
        "code_hash": package_hash(),
        "lock_hash": lock_hash(),
        "outcomes": outcomes,
        "usage": ledger.usage(task.task_id, task.owner_id).model_dump(mode="json"),
        "root_limits": task.limits.model_dump(mode="json"),
        "record": str(directory / "result.json"),
    }
    _write_atomic(
        directory / "result.json", json.dumps(report, sort_keys=True).encode(), immutable=True
    )
    return report
