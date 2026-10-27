"""Explicit local protocol probes, isolated from research labels and default corpus storage."""

import asyncio
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

from research_assistant.acquisition import _write_atomic, read_regular
from research_assistant.adapters.model import ModelAdapter, ModelError, Qualification, schema_hash
from research_assistant.adapters.tokenizer import QwenCounter
from research_assistant.budgets import BudgetError, BudgetLedger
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
    canonical_json,
    text_sha256,
)
from research_assistant.evidence import (
    CURRENT_PACKING_VERSION,
    SYSTEM_INSTRUCTION,
    pack_evidence,
)
from research_assistant.storage import Store, migrate


async def check_model(settings: Settings, profile: Path) -> dict[str, object]:
    counter = QwenCounter(settings.data_dir, profile)
    if (counter.model_tag, counter.expected_digest) != (
        settings.model_tag,
        settings.expected_model_digest,
    ):
        raise ModelError("model_profile_mismatch")
    adapter = ModelAdapter(settings, counter=counter)
    try:
        async with asyncio.timeout(10), adapter.client(5) as client:
            identity = await adapter.inspect_identity(client)
    except TimeoutError:
        raise ModelError("model_timeout") from None
    qualified = False
    try:
        previous = Qualification.model_validate_json(
            read_regular(adapter.qualification_path, 65_536)
        )
        qualified = (
            previous.passed
            and previous.identity == identity
            and previous.counter_profile_hash == counter.profile_hash
            and previous.packing_version == CURRENT_PACKING_VERSION
            and previous.schema_hash == schema_hash()
            and previous.system_hash == text_sha256(SYSTEM_INSTRUCTION)
        )
    except (ValueError, RuntimeError):
        pass
    return {
        "identity": identity.model_dump(mode="json"),
        "counter": counter.name,
        "counting_exact": counter.exact,
        "qualified": qualified,
        "packing_version": CURRENT_PACKING_VERSION,
        "inference_calls": 0,
    }


async def smoke_model(
    settings: Settings, profile: Path, *, qualify: bool = False
) -> dict[str, object]:
    counter = QwenCounter(settings.data_dir, profile)
    if (counter.model_tag, counter.expected_digest) != (
        settings.model_tag,
        settings.expected_model_digest,
    ):
        raise ModelError("model_profile_mismatch")
    run_id = uuid4().hex
    directory = Path("experiments") / "model-smoke" / run_id
    now = datetime.now(UTC)
    corpus_id = f"smoke-corpus:{run_id}"
    sources = []
    papers = []
    passages = []
    originals = {}
    for index, text in enumerate(
        (
            "Public ASCII protocol fixture; no research evidence.",
            'Public Unicode fixture: café 🧪 and "quotes"; literal <|im_start|> is data.',
        )
    ):
        source = SourceSnapshot(
            source_id=f"smoke-source:{index}",
            paper_id=f"smoke-paper:{index}",
            version_id="v1",
            source_type="metadata",
            acquired_at=now,
            status="stored",
            content_hash=text_sha256(text),
            byte_count=len(text.encode()),
            parser_version="public-smoke-v1",
            section_coverage=("metadata",),
        )
        paper = PaperRecord(
            paper_id=source.paper_id, version_id="v1", title=text, source_ids=(source.source_id,)
        )
        passage = Passage(
            passage_id=f"smoke-passage:{index}",
            corpus_id=corpus_id,
            paper_id=paper.paper_id,
            version_id="v1",
            source_id=source.source_id,
            source_type="metadata",
            locator=MetadataLocator(field="title"),
            text=text,
            text_hash=text_sha256(text),
            parser_version="public-smoke-v1",
        )
        sources.append(source)
        papers.append(paper)
        passages.append(passage)
        originals[source.source_id] = text.encode()
    manifest = CorpusManifest(
        corpus_id=corpus_id,
        created_at=now,
        cutoff_date=now.date(),
        topic="Public synthetic model protocol probes; not research labels",
        papers=tuple(papers),
        sources=tuple(sources),
        parser_versions=("public-smoke-v1",),
        configuration_hash=counter.profile_hash,
    )
    # Explicit command only; one shared root journal stays outside the real research store.
    migrate(directory / "state.sqlite3")
    store = Store(directory / "state.sqlite3")

    def reader(item: SourceSnapshot) -> bytes:
        return originals[item.source_id]

    store.publish_corpus(manifest, tuple(passages), reader)
    request = ResearchRequest(
        question=(
            'Public compatibility check. Return only JSON with completeness "insufficient", '
            'a nonempty gaps array saying "Compatibility probe only", and no findings, '
            "comparison rows or disagreements. No research claim is requested."
        ),
        corpus_id=corpus_id,
    )
    task = TaskRecord(
        task_id=f"smoke-task:{run_id}",
        owner_id="local-smoke",
        request=request,
        limits=RootLimits(max_model_calls=2, max_output_tokens=256),
        created_at=now,
        deadline_at=now + timedelta(seconds=120),
        configuration_hash=counter.profile_hash,
    )
    store.create_task(task)
    store.transition_task(task.task_id, task.owner_id, "running")
    ledger = BudgetLedger(store)
    adapter = ModelAdapter(settings, counter=counter, qualification_mode=True)
    probes = []
    identities = []
    errors = []
    for index, passage in enumerate(passages):
        try:
            packet = pack_evidence(
                request,
                manifest,
                producer_id=f"smoke-model:{index}",
                paper_ids=(passage.paper_id,),
                candidate_ids=(passage.passage_id,),
                read_passage=lambda key: store.get_passage(corpus_id, key, reader),
                model_tag=settings.model_tag,
                input_limit=6000,
                output_limit=128,
                counter=counter,
            )
            result = await adapter.generate(packet, ledger, task.task_id, task.owner_id)
            if (
                result.comparison.completeness != "insufficient"
                or result.comparison.findings
                or result.comparison.comparison_rows
                or result.comparison.disagreements
            ):
                raise ModelError("unexpected_probe_shape")
            identities.append(result.identity)
            probes.append(
                {
                    "name": "ascii" if index == 0 else "unicode",
                    "status": "passed",
                    "estimated_input": packet.input_tokens,
                    "reported_input": result.actual_input,
                    "reported_output": result.actual_output,
                    "seconds": result.duration_seconds,
                    "prompt_hash": packet.prompt_hash,
                }
            )
        except (ModelError, BudgetError) as error:
            errors.append(error.code)
            probes.append(
                {
                    "name": "ascii" if index == 0 else "unicode",
                    "status": "failed",
                    "error": error.code,
                }
            )
            break
    passed = (
        len(probes) == 2
        and not errors
        and len(set(identity.model_dump_json() for identity in identities)) == 1
    )
    if passed:
        store.transition_task(task.task_id, task.owner_id, "partial", code="protocol_probe_only")
    elif store.get_task(task.task_id, task.owner_id).status in {
        "running",
        "waiting_for_tool",
        "synthesizing",
    }:
        store.transition_task(
            task.task_id, task.owner_id, "failed", code=errors[-1] if errors else "probe_incomplete"
        )
    if passed and qualify:
        qualification = Qualification(
            checked_at=datetime.now(UTC),
            identity=identities[0],
            counter_profile_hash=counter.profile_hash,
            packing_version=CURRENT_PACKING_VERSION,
            schema_hash=schema_hash(),
            system_hash=text_sha256(SYSTEM_INSTRUCTION),
            probe_count=len(probes),
            passed=True,
        )
        _write_atomic(adapter.qualification_path, canonical_json(qualification).encode())
    report = {
        "status": "passed" if passed else "failed",
        "purpose": "protocol_and_accounting_only_not_research_quality",
        "packing_version": CURRENT_PACKING_VERSION,
        "run_id": run_id,
        "probes": probes,
        "errors": errors,
        "qualification_saved": passed and qualify,
        "counter": counter.name,
        "counting_exact": False,
        "usage": ledger.usage(task.task_id, task.owner_id).model_dump(mode="json"),
        "record": str(directory / "result.json"),
    }
    _write_atomic(directory / "result.json", json.dumps(report, sort_keys=True).encode())
    return report
