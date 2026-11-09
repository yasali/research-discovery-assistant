"""Saved-report presentation only; no retrieval, inference or Markdown interpretation."""

import html
import json
import re

from research_assistant.budgets import BudgetUsage
from research_assistant.contracts import EvidenceItem, ResearchReport, TaskRecord
from research_assistant.tracing import RunProvenance


def _text(value: object) -> str:
    # Prevent source/model prose from introducing HTML, links, headings or table structure.
    return re.sub(r"([\\`*_{}\[\]()#+.!|>~-])", r"\\\1", html.escape(str(value), quote=True))


def _cell(value: str | None) -> str:
    return _text(value).replace("\r", "").replace("\n", " / ") if value else "Not supplied"


def markdown_report(
    report: ResearchReport,
    task: TaskRecord,
    usage: BudgetUsage,
    provenance: RunProvenance | None = None,
    *,
    mode_label: str | None = None,
    selection_note: str | None = None,
) -> str:
    if report.task_id != task.task_id or report.corpus_id != task.request.corpus_id:
        raise ValueError("report_task_mismatch")
    labels = {item.passage_id: f"E{index}" for index, item in enumerate(report.citations, 1)}

    def claim(item: EvidenceItem | None) -> str:
        if item is None:
            return "Not supplied"
        refs = ", ".join(labels[key] for key in item.evidence_ids)
        value = f"{_text(item.claim)} ({item.level}; {refs})"
        if item.qualifiers:
            value += "; qualifiers: " + "; ".join(_text(text) for text in item.qualifiers)
        if item.uncertainty:
            value += "; uncertainty: " + _text(item.uncertainty)
        return value.replace("\n", " / ")

    lines = [
        "# Research Discovery report",
        "",
        _text(task.request.question),
        "",
        f"Status: **{report.status}** · completeness: **{report.completeness}**",
        f"Corpus date: {report.corpus_date.isoformat()} · "
        f"mode: {_text(mode_label or task.request.mode)}",
        "",
        "Semantic review: **unreviewed**. Citation and source integrity checks do not establish "
        "scientific support. Missing dimensions remain unknown; results are not ranked across "
        "different populations, splits, metrics or denominators.",
        "",
        "## Retrieved papers",
        "",
        selection_note
        or "At most five candidates supply comparison context. Source access does not mean every "
        "paper or passage was supplied to the model.",
        "",
    ]
    for selected in report.papers:
        paper = selected.paper
        lines += [
            f"{selected.rank}. {_text(paper.title)}",
            f"   Authors: {_text(', '.join(paper.authors) or 'Unavailable')}",
            f"   Paper: {_text(paper.paper_id)} · version: {_text(paper.version_id)}",
            f"   Abstract available: {paper.abstract_available}; "
            f"full text: {paper.full_text_status}",
            f"   Selection: {_text(selected.reason)}",
            "",
        ]
    if not report.papers:
        lines += ["No verified paper selection is available.", ""]
    lines += ["## Comparison", ""]
    for row in report.comparison_rows:
        lines += [
            f"### {_text(row.paper_id)} · {_text(row.version_id)}",
            "",
            "| Dimension | Supplied evidence |",
            "| --- | --- |",
        ]
        for label, item in (
            ("Method", row.method),
            ("Dataset / population", row.dataset_population),
            ("Evaluation split", row.evaluation_split),
            ("Metric", row.metric),
            ("Reported result", row.reported_result),
            ("Uncertainty", row.uncertainty),
        ):
            lines.append(f"| {label} | {claim(item)} |")
        lines += [
            f"| Units | {_cell(row.units)} |",
            f"| Denominator | {_cell(row.denominator)} |",
            "",
            "Limitations:",
            "",
        ]
        lines += [f"- {claim(item)}" for item in row.limitations] or ["- Not supplied"]
        lines.append("")
    if not report.comparison_rows:
        lines += ["No comparison rows were established from the supplied evidence.", ""]
    for heading, items in (("Findings", report.findings), ("Disagreements", report.disagreements)):
        lines += [f"## {heading}", ""]
        lines += [f"- {claim(item)}" for item in items] or ["None established."]
        lines.append("")
    lines += ["## Gaps and limitations", ""]
    lines += [f"- {_text(gap)}" for gap in report.gaps] or ["No additional gaps recorded."]
    lines += ["", "## Exact evidence", ""]
    for citation in report.citations:
        lines += [
            f"### {labels[citation.passage_id]} · {citation.source_type}",
            "",
            *[f"> {_text(line)}" for line in citation.excerpt.splitlines()],
            "",
            f"Paper/version: {_text(citation.paper_id)} / {_text(citation.version_id)}",
            f"Source: {_text(citation.source_id)} · "
            f"URL: {_text(citation.source_url or 'Unavailable')}",
            f"Passage: {_text(citation.passage_id)} · producer: {_text(citation.producer_id)}",
            f"Locator: {_text(citation.locator.model_dump_json())}",
            f"Text SHA-256: {citation.text_hash}",
            "",
        ]
    lines += [
        "## Run provenance",
        "",
        f"Task: {_text(task.task_id)} · trace: {_text(report.trace_id)}",
        f"Corpus: {_text(report.corpus_id)}",
        f"Run manifest SHA-256: {report.run_manifest_hash}",
        f"Configuration SHA-256: {task.configuration_hash}",
        f"Created: {task.created_at.isoformat()} · "
        f"original deadline: {task.deadline_at.isoformat()}",
        f"Usage ({usage.accounting}): {usage.tool_attempts}/{task.limits.max_tool_attempts} tool "
        f"attempts, {usage.model_calls}/{task.limits.max_model_calls} model calls, "
        f"{usage.input_tokens}/{task.limits.max_input_tokens} input tokens, "
        f"{usage.output_tokens}/{task.limits.max_output_tokens} output tokens; "
        f"{usage.unresolved} unresolved reservations.",
        f"Error code: {_text(report.error_code or 'None')}",
        "",
    ]
    if provenance is not None:
        if provenance.task_id != task.task_id:
            raise ValueError("report_task_mismatch")
        lines += [
            f"Code SHA-256: {provenance.code_hash} · revision: {_text(provenance.code_revision)} "
            f"· package/lock dirty: {provenance.code_dirty}",
            f"Lock SHA-256: {provenance.lock_hash}",
            f"Model: {_text(provenance.expected_model_tag)} · "
            f"digest: {provenance.expected_model_digest}",
            f"Observed identity: {_text(json.dumps(provenance.model_identity, sort_keys=True))}",
            f"Counter: {_text(provenance.counter_method)} · exact: {provenance.counter_exact} "
            f"· profile SHA-256: {provenance.counter_profile_hash}",
            f"Prompt SHA-256: {provenance.prompt_hash} · response SHA-256: "
            f"{provenance.model_response_hash}",
            f"Parsers: {_text(', '.join(provenance.parser_versions))}",
            f"Request/report/model schema SHA-256: {provenance.request_schema_hash} / "
            f"{provenance.report_schema_hash} / {provenance.model_schema_hash}",
            "",
        ]
    return "\n".join(lines)
