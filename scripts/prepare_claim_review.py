"""Export one completed development evaluation and blank preselected human audits.

Read-only against the journal/source/model stores. Writes only a new output directory.
No task execution, scoring, inference, acquisition or review decisions.
"""

import argparse
import hashlib
import json
import re
from pathlib import Path

from research_assistant.acquisition import read_regular
from research_assistant.config import Settings
from research_assistant.contracts import canonical_json, text_sha256
from research_assistant.evaluation import DevelopmentTask, EvaluationOutcome, material_claims
from research_assistant.export import markdown_report
from research_assistant.tracing import verify_bundle
from research_assistant.workflow import FixedWorkflow

ROOT = Path(__file__).resolve().parents[1]
SELECTED = ("dev-01", "dev-04", "dev-06", "dev-11", "dev-13")
TERMINAL = {"completed", "partial", "failed", "cancelled"}


def _json(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n")


def _literal(value):
    if not isinstance(value, str):
        value = json.dumps(value, indent=2, ensure_ascii=False)
    fence = "`" * max(3, max((len(s) + 1 for s in re.findall(r"`+", value)), default=3))
    return f"{fence}text\n{value}\n{fence}\n"


def review_card(exports, frozen_tasks):
    blocks = [
        "# Five-task claim and outcome review\n",
        "No support, fabrication or task-success judgement is prefilled. "
        "C1, C2, … are display labels mapped to exact report-bound claim IDs. "
        "Inspect the literal claim, conditions and cited text before judging. "
        "Source integrity is not scientific support.\n",
        "The five tasks were declared before report inspection; failed and empty cases "
        "remain included. For every task, judge completion against its accepted criteria, "
        "evidence honesty, visibility of gaps and missing-evidence behavior. "
        "Inspect gap statements too, including reports with zero material claims.\n",
    ]
    labels = {}
    number = 0
    for item in exports:
        if item["task"] not in SELECTED:
            continue
        blocks.append(f"## {item['task']}\n")
        blocks.append(
            _literal(
                {
                    "question": frozen_tasks[item["task"]].question,
                    "accepted_criteria": frozen_tasks[item["task"]].completion_criteria,
                    "status": item["outcome"]["status"],
                    "error": item["outcome"]["error"],
                }
            )
        )
        if "report" not in item:
            blocks.append(
                "No report was published. The outcome is retained; no replacement task.\n"
            )
            continue
        report = item["report"]
        blocks.append("Gaps/limitations to inspect as part of task review:\n")
        blocks.append(_literal(report["gaps"]))
        citations = {row["passage_id"]: row for row in report["citations"]}
        papers = {row["paper_id"]: row for row in item["bundle"]["corpus"]["papers"]}
        sources = {row["source_id"]: row for row in item["bundle"]["corpus"]["sources"]}
        if not item["claims"]:
            blocks.append("No material claim to audit; empty claim precision is undefined.\n")
        for claim in item["claims"]:
            number += 1
            label = f"C{number}"
            labels[label] = {
                "development_task_id": item["task"],
                "claim_id": claim["claim_id"],
                "report_hash": claim["report_hash"],
            }
            blocks.append(f"### {label}\n")
            blocks.append(_literal(claim))
            for identifier in claim["item"]["evidence_ids"]:
                citation = citations[identifier]
                paper = papers[citation["paper_id"]]
                source = sources[citation["source_id"]]
                blocks.append("Exact cited source text and attribution:\n")
                blocks.append(
                    _literal(
                        {
                            "title": paper["title"],
                            "authors": paper["authors"],
                            "doi": paper["doi"],
                            "licence": source["licence"],
                            "permission_evidence": source["permission_evidence"],
                            "citation": citation,
                        }
                    )
                )
        blocks.append(
            f"Full report and retained evidence: [{item['task']}/report.md]"
            f"({item['task']}/report.md).\n"
        )
    return "\n".join(blocks), labels


def prepare(evaluation_dir: Path, output: Path):
    if output.exists():
        raise ValueError("review_output_already_exists")
    metadata_raw = read_regular(evaluation_dir / "evaluation.json", 1_048_576)
    metadata = json.loads(metadata_raw)
    if metadata.get("split") != "dev" or metadata.get("mode") != "fixed":
        raise ValueError("development_fixed_evaluation_required")
    rows = tuple(
        EvaluationOutcome.model_validate_json(line)
        for line in read_regular(evaluation_dir / "outcomes.jsonl", 4_194_304).splitlines()
        if line.strip()
    )
    if len(rows) != 15 or len({row.development_task_id for row in rows}) != 15:
        raise ValueError("one_repetition_of_fifteen_tasks_required")
    if any(row.repetition != 1 or row.status not in TERMINAL for row in rows):
        raise ValueError("evaluation_not_finished")
    if not set(SELECTED) <= {row.development_task_id for row in rows}:
        raise ValueError("declared_audit_tasks_missing")
    snapshot_raw = read_regular(evaluation_dir / "tasks.jsonl", 2_097_152)
    if hashlib.sha256(snapshot_raw).hexdigest() != metadata["taskset_hash"]:
        raise ValueError("evaluation_taskset_integrity")
    runner = FixedWorkflow(Settings(data_dir=ROOT / "data"))
    exports = []
    claim_drafts = []
    frozen_tasks = {
        task.task_id: task
        for task in (
            DevelopmentTask.model_validate_json(line)
            for line in snapshot_raw.splitlines()
            if line.strip()
        )
    }
    if set(frozen_tasks) != {row.development_task_id for row in rows}:
        raise ValueError("evaluation_taskset_membership")
    task_drafts = {
        key: {
            "development_task_id": key,
            "task_review": None,
            "unavailable_reason": "no_published_report",
        }
        for key in SELECTED
    }
    for row in rows:
        if row.run_task_id is None:
            exports.append(
                {
                    "task": row.development_task_id,
                    "outcome": row.model_dump(mode="json"),
                    "report_unavailable": "no_root_recorded",
                }
            )
            continue
        task = runner.store.get_task(row.run_task_id, "local-user")
        context = task.execution_context
        if (
            context is None
            or context.evaluation is None
            or (
                context.evaluation.evaluation_id != metadata["evaluation_id"]
                or context.evaluation.development_task_id != row.development_task_id
                or context.evaluation.taskset_hash != metadata["taskset_hash"]
                or context.evaluation.source_task_file_hash != metadata["source_task_file_hash"]
            )
        ):
            raise ValueError("evaluation_root_binding_mismatch")
        item = {
            "task": row.development_task_id,
            "outcome": row.model_dump(mode="json"),
            "diagnostic": runner.diagnostic_trace(row.run_task_id, "local-user").model_dump(
                mode="json"
            ),
        }
        if task.report_hash is None:
            item["report_unavailable"] = "no_published_report"
            exports.append(item)
            continue
        report = runner.read_report(row.run_task_id, "local-user")
        if task.report_hash != row.report_hash or task.manifest_hash != row.manifest_hash:
            raise ValueError("evaluation_artifact_binding_mismatch")
        provenance = runner.read_provenance(row.run_task_id, "local-user")
        bundle = runner.export_bundle(row.run_task_id, "local-user")
        assert verify_bundle(bundle) == report
        claims = material_claims(report)
        report_hash = text_sha256(canonical_json(report))
        item.update(
            report=report.model_dump(mode="json"),
            provenance=provenance.model_dump(mode="json"),
            bundle=bundle.model_dump(mode="json"),
            markdown=markdown_report(
                report, task, runner.ledger.usage(task.task_id, "local-user"), provenance
            ),
            claims=[claim.model_dump(mode="json") for claim in claims],
        )
        if row.development_task_id in SELECTED:
            for claim in claims:
                claim_drafts.append(
                    {
                        "task_id": task.task_id,
                        "report_hash": report_hash,
                        "claim_id": claim.claim_id,
                        "judgement": None,
                        "is_core": None,
                        "fabricated_core": None,
                        "reviewer": None,
                        "reviewed_at": None,
                        "purpose": "human_source_review",
                        "source_basis": None,
                        "evidence_ids": list(claim.item.evidence_ids),
                    }
                )
            task_drafts[row.development_task_id] = {
                "development_task_id": row.development_task_id,
                "unavailable_reason": None,
                "task_review": {
                    "task_id": task.task_id,
                    "report_hash": report_hash,
                    "completed": None,
                    "missing_evidence_behavior": None,
                    "evidence_honesty": None,
                    "gaps_visible": None,
                    "reviewer": None,
                    "reviewed_at": None,
                    "purpose": "human_source_review",
                    "basis": None,
                },
            }
        exports.append(item)
    # Resolve and verify every export before creating the output directory.
    output.mkdir(parents=True, exist_ok=False)
    inventory = []
    for item in exports:
        directory = output / item["task"]
        directory.mkdir()
        _json(directory / "task-criteria.json", frozen_tasks[item["task"]].model_dump(mode="json"))
        for key in ("outcome", "diagnostic", "report", "provenance", "bundle", "claims"):
            if key in item:
                _json(directory / (key + ".json"), item[key])
        if "markdown" in item:
            (directory / "report.md").write_text(item["markdown"])
        inventory.append(
            {
                "development_task_id": item["task"],
                "run_task_id": item["outcome"]["run_task_id"],
                "status": item["outcome"]["status"],
                "error": item["outcome"]["error"],
                "selected_for_audit": item["task"] in SELECTED,
                "report_available": "report" in item,
                "material_claims": len(item.get("claims", [])),
            }
        )
    (output / "claim-audits.draft.jsonl").write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in claim_drafts)
    )
    _json(output / "task-reviews.draft.json", [task_drafts[key] for key in SELECTED])
    (output / "tasks.jsonl").write_bytes(snapshot_raw)
    _json(output / "inventory.json", inventory)
    card, labels = review_card(exports, frozen_tasks)
    (output / "review-card.md").write_text(card)
    _json(output / "claim-labels.json", labels)
    manifest = {
        "schema_version": "development-claim-review-preparation-v1",
        "evaluation_id": metadata["evaluation_id"],
        "evaluation_metadata_sha256": hashlib.sha256(metadata_raw).hexdigest(),
        "taskset_hash": metadata["taskset_hash"],
        "selected_tasks": SELECTED,
        "selection_basis": (
            "Declared before report inspection; five category-selected tasks; "
            "failed and empty outcomes retained."
        ),
        "planned_tasks": len(rows),
        "reports_available": sum("report" in item for item in exports),
        "material_claims_all_tasks": sum(len(item.get("claims", [])) for item in exports),
        "selected_material_claims": len(claim_drafts),
        "audited_claims": 0,
        "supported_claim_precision": None,
        "review_status": "blank_unreviewed_drafts",
        "provider_calls": 0,
        "files": {
            str(path.relative_to(output)): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted(output.rglob("*"))
            if path.is_file()
        },
    }
    (output / "README.md").write_text(
        "# Claim-review preparation\n\n"
        "All 15 outcomes and available report/trace/bundle/claim exports are retained. "
        "The preselected audit tasks are dev-01, dev-04, dev-06, dev-11 and dev-13. "
        "Failed, partial and empty outcomes were not replaced.\n\n"
        "Claim and task drafts are intentionally incomplete and cannot be submitted to the scorer "
        "until the reviewer supplies actual judgements, reviewer/date and source basis. "
        "No claim or gap is certified by preparation. Inspect each report's gaps as part of task "
        "completion/evidence-honesty review, including when no material claim exists. "
        "Empty audited-claim precision is undefined.\n\n"
        "Use each selected task's report.md, claims.json and exact cited evidence. "
        "The combined review-card.md and claim-labels.json provide readable C1/C2 labels "
        "with the exact claim IDs and source context. "
        "Claim IDs are report-bound; preserve evidence IDs and qualifiers/units/denominators. "
        "Judge supported/unsupported/contradicted/insufficient_evidence, "
        "core status and fabrication. Compare against the frozen task-criteria.json, "
        "and record task completion, evidence honesty, gaps and missing-evidence behavior "
        "separately.\n\n"
        "Human scores are separate immutable records; historical reports stay unreviewed. "
        "No ranking score is inferred from a partial relevance pool.\n"
    )
    manifest["files"]["README.md"] = hashlib.sha256((output / "README.md").read_bytes()).hexdigest()
    _json(output / "review-preparation.json", manifest)
    return {
        key: manifest[key]
        for key in (
            "evaluation_id",
            "planned_tasks",
            "reports_available",
            "material_claims_all_tasks",
            "selected_material_claims",
            "audited_claims",
            "review_status",
            "provider_calls",
        )
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evaluation-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(prepare(args.evaluation_dir.absolute(), args.output.absolute())))
