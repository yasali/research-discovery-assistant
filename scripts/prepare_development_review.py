"""Prepare an offline worksheet, never human judgements or evaluation outcomes.

Reads only the explicit development proposal file and existing registered frozen corpus.
Writes a new, named directory; no provider calls, migrations, task roots or label edits.
"""

import argparse
import hashlib
import html
import json
import re
from pathlib import Path

from research_assistant.acquisition import read_regular
from research_assistant.contracts import canonical_json, text_sha256
from research_assistant.corpus import source_reader
from research_assistant.evaluation import DevelopmentTask
from research_assistant.retrieval import Retriever
from research_assistant.storage import Store

ROOT = Path(__file__).resolve().parents[1]
TASKS = ROOT / "evals" / "dev.jsonl"
CRITERIA = ROOT / "configs" / "development-review-criteria.json"
MAX_PACKET_BYTES = 16 * 1024 * 1024


def _md(value: str) -> str:
    return re.sub(r"([\\`*_{}\[\]()#+!|])", r"\\\1", html.escape(value))


def review_batch(tasks, contexts, criteria) -> str:
    """Readable pending proposals with literal, deduplicated source excerpts."""
    blocks = [
        "# Development review batch\n",
        "Preparation only. Recorded reviews and pending proposals are listed separately. "
        "Approving one item does not approve other candidates, pool adequacy, pilot inclusion, "
        "source rights, research claims, learner mastery or release.\n",
        "Read the exact excerpts and their evidence levels. Existing grades below are agent "
        "proposals until specifically accepted or changed by the reviewer. Lexical excerpts "
        "may miss relevant context or include reference-list statements. No whole-paper "
        "review or adequate judgement pool is implied.\n",
        "The proposed criteria describe what to check, not a scored answer. "
        "Missing evidence must remain explicit. The worksheet remains a draft, not an "
        "evaluator input; preparation creates no review decisions.\n",
    ]
    appendix = {}
    for task, context in zip(tasks, contexts, strict=True):
        recorded = {item.paper_id: item for item in task.reviewed_relevance_pool}
        candidates = {item["paper"]["paper_id"]: item for item in context["candidates"]}
        blocks.append(f"## {task.task_id}: {_md(task.question)}\n")
        label = "Recorded criteria" if task.completion_criteria else "Proposed criteria — pending"
        completion = task.completion_criteria or criteria[task.task_id]
        blocks.append(f"**{label}**: {_md(completion)}\n")
        blocks.append(f"Pool status: `{task.pool_status}`; no pool adequacy is inferred.\n")
        for proposal in task.proposed_relevance_pool:
            candidate = candidates[proposal.paper_id]
            paper = candidate["paper"]
            title = _md(paper["title"])
            blocks.append(f"### {title}\n")
            blocks.append(f"Paper: `{paper['paper_id']}`; version: `{paper['version_id']}`.\n")
            if proposal.paper_id in recorded:
                decision = recorded[proposal.paper_id]
                blocks.append(
                    f"**Recorded review: grade {decision.grade}** "
                    f"by {_md(decision.reviewer or '')}. "
                    "This is not a pending proposal.\n"
                )
                blocks.append(f"Recorded source basis: {_md(decision.basis)}\n")
            else:
                blocks.append(f"**Proposed grade: {proposal.grade} — pending human decision.**\n")
            excerpts = candidate["question_matching_passages"]
            approved_excerpts = candidate["recorded_review_passages"]
            if approved_excerpts:
                blocks.append("Recorded source-basis paragraphs:\n")
                for passage in approved_excerpts:
                    key = passage["passage_id"]
                    anchor = "evidence-" + key.split(":", 1)[1]
                    blocks.append(f"- [{_md(str(passage['locator']))}](#{anchor})\n")
                    appendix[key] = (paper, candidate["sources"], passage)
            blocks.append("Additional lexical sample (not an additional reviewed judgement):\n")
            if not excerpts:
                blocks.append("No lexical passage was selected; inspect original context.\n")
            for passage in excerpts:
                key = passage["passage_id"]
                anchor = "evidence-" + key.split(":", 1)[1]
                locator = json.dumps(passage["locator"], ensure_ascii=False)
                blocks.append(f"- [{_md(passage['source_type'] + ' / ' + locator)}](#{anchor})\n")
                appendix[key] = (paper, candidate["sources"], passage)
        other = [
            key
            for key in context["lexical_ranking"]
            if key not in {item.paper_id for item in task.proposed_relevance_pool}
        ]
        if other:
            blocks.append("Other retrieved candidates remain unjudged:\n")
            blocks.extend(f"- `{key}`\n" for key in other)
    blocks.append("## Exact stored excerpts and attribution\n")
    for key, (paper, sources, passage) in appendix.items():
        anchor = "evidence-" + key.split(":", 1)[1]
        blocks.append(f'<a id="{anchor}"></a>\n')
        blocks.append(f"### `{key}`\n")
        blocks.append(f"{_md(paper['title'])} — {_md(', '.join(paper['authors']))}.\n")
        source = next(item for item in sources if item["source_id"] == passage["source_id"])
        blocks.append(
            f"Source type: `{passage['source_type']}`; licence: "
            f"{_md(source['licence'] or 'not recorded; no redistribution right inferred')}.\n"
        )
        blocks.append(
            "Source attribution, origin, parser, locator and exact hashes (literal metadata):\n"
        )
        metadata = {
            "source": source,
            "locator": passage["locator"],
            "text_hash": passage["text_hash"],
            "version_id": passage["version_id"],
        }
        blocks.append("```json\n" + json.dumps(metadata, indent=2, ensure_ascii=False) + "\n```\n")
        fence = "`" * max(
            3, max((len(v) + 1 for v in re.findall(r"`+", passage["text"])), default=3)
        )
        blocks.append(f"{fence}text\n{passage['text']}\n{fence}\n")
    return "\n".join(blocks)


def prepare(output: Path) -> dict[str, object]:
    if output.exists():
        raise ValueError("review_output_already_exists")
    raw = read_regular(TASKS, 1_048_576)
    tasks = tuple(
        DevelopmentTask.model_validate_json(line) for line in raw.splitlines() if line.strip()
    )
    if (
        not 1 <= len(tasks) <= 15
        or len({task.task_id for task in tasks}) != len(tasks)
        or len({task.corpus_id for task in tasks}) != 1
    ):
        raise ValueError("invalid_development_taskset")
    criteria_raw = read_regular(CRITERIA, 65_536)
    settings = json.loads(criteria_raw)
    criteria = settings["criteria"]
    if (
        settings["schema_version"] != "development-review-criteria-proposals-v1"
        or settings["status"] != "agent_proposals_pending_source_grounded_review"
        or set(criteria) != {task.task_id for task in tasks}
        or any(
            not isinstance(value, str) or not 1 <= len(value) <= 2000 for value in criteria.values()
        )
    ):
        raise ValueError("invalid_review_criteria_proposals")
    data = ROOT / "data"
    store = Store(data / "state.sqlite3")
    retriever = Retriever(data)
    manifest = store.get_manifest(tasks[0].corpus_id)
    reader = source_reader(data, manifest)
    sources = {item.source_id: item for item in manifest.sources}
    papers = {item.paper_id: item for item in manifest.papers}
    # Verify existing source bytes before copying any review context; never acquire a source.
    for source in manifest.sources:
        if source.status == "stored":
            reader(source)
    contexts = []
    decisions = []
    for task in tasks:
        hits = retriever.search_papers(task.corpus_id, task.question)
        candidates = tuple(
            dict.fromkeys(
                [hit.paper.paper_id for hit in hits]
                + [item.paper_id for item in task.proposed_relevance_pool]
                + [item.paper_id for item in task.reviewed_relevance_pool]
            )
        )
        if not set(candidates) <= set(papers):
            raise ValueError("unregistered_review_candidate")
        candidate_context = []
        for key in candidates:
            passages = retriever.search_passages(task.corpus_id, (key,), task.question, limit=4)
            reviewed_ids = tuple(
                dict.fromkeys(
                    identifier
                    for judgement in task.reviewed_relevance_pool
                    if judgement.paper_id == key
                    for identifier in re.findall(r"passage:[0-9a-f]{64}", judgement.basis)
                )
            )
            if len(reviewed_ids) > 100:
                raise ValueError("review_source_basis_too_large")
            recorded_passages = tuple(
                store.get_passage(task.corpus_id, identifier, reader) for identifier in reviewed_ids
            )
            if any(passage.paper_id != key for passage in recorded_passages):
                raise ValueError("review_source_basis_wrong_paper")
            candidate_context.append(
                {
                    "paper": papers[key].model_dump(mode="json"),
                    "sources": [
                        sources[source_id].model_dump(mode="json")
                        for source_id in papers[key].source_ids
                    ],
                    "question_matching_passages": [
                        item.model_dump(mode="json") for item in passages
                    ],
                    "recorded_review_passages": [
                        item.model_dump(mode="json") for item in recorded_passages
                    ],
                    "coverage": "at_most_four_lexical_matches_not_a_whole_paper_review",
                }
            )
        contexts.append(
            {
                "task_id": task.task_id,
                "question": task.question,
                "original_proposal": task.model_dump(mode="json"),
                "lexical_ranking": [hit.paper.paper_id for hit in hits],
                "candidates": candidate_context,
            }
        )
        decisions.append(
            {
                "task_id": task.task_id,
                "reviewer": None,
                "reviewed_at": None,
                "question_appropriate": None,
                "completion_criteria": None,
                "proposed_completion_criteria": task.completion_criteria or criteria[task.task_id],
                "recorded_review": {
                    "reviewer": task.reviewer,
                    "reviewed_at": task.reviewed_at.isoformat() if task.reviewed_at else None,
                    "completion_criteria": task.completion_criteria,
                    "relevance_judgements": [
                        item.model_dump(mode="json") for item in task.reviewed_relevance_pool
                    ],
                },
                "pool_coverage_sufficient": None,
                "relevance_decisions": [
                    {
                        "paper_id": key,
                        "grade_0_1_2_or_unjudged": None,
                        "source_basis_and_exact_passage_ids": None,
                    }
                    for key in candidates
                    if key not in {item.paper_id for item in task.reviewed_relevance_pool}
                ],
            }
        )
    packet = {
        "schema_version": "development-review-context-v2",
        "review_status": "preparation_only_recorded_reviews_retained",
        "task_file_sha256": hashlib.sha256(raw).hexdigest(),
        "criteria_proposals_sha256": hashlib.sha256(criteria_raw).hexdigest(),
        "criteria_proposals": criteria,
        "corpus_sha256": text_sha256(canonical_json(manifest)),
        "corpus": manifest.model_dump(mode="json"),
        "pool_origin": "literal_lexical_top_ten_plus_existing_proposals_no_hybrid_run",
        "pool_warning": "Review starting point; not an adequate frozen judgement pool.",
        "tasks": contexts,
    }
    body = json.dumps(
        packet, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
    ).encode()
    if len(body) > MAX_PACKET_BYTES:
        raise ValueError("review_packet_too_large")
    worksheet = {
        "schema_version": "human-review-worksheet-draft-v2",
        "status": "pending_decisions_blank_recorded_reviews_separate_not_evaluator_input",
        "context_sha256": hashlib.sha256(body).hexdigest(),
        "pilot_reviewer": None,
        "pilot_reviewed_at": None,
        "pilot_paper_decisions": [
            {"paper_id": key, "include_exclude_review_needed": None, "source_basis": None}
            for key in papers
        ],
        "full_text_source_reviews": [
            {
                "source_id": item.source_id,
                "reviewer": None,
                "reviewed_at": None,
                "rights_identity_and_section_observations": None,
            }
            for item in manifest.sources
            if item.source_type == "full_text" and item.status == "stored"
        ],
        "development_task_reviews": decisions,
    }
    blocks = [
        '<!doctype html><html lang="en"><meta charset="utf-8">'
        "<title>Development source review</title>",
        "<style>body{max-width:1000px;margin:40px auto;padding:0 24px;"
        "font:17px/1.55 system-ui;color:#18382f;background:#f9faf7}"
        "pre{white-space:pre-wrap;overflow-wrap:anywhere;background:white;"
        "padding:18px;border:1px solid #ccd7ce}summary{cursor:pointer;padding:12px}"
        "h2{margin-top:48px}a{color:#17614c}details{margin:12px 0}</style>",
        "<h1>Development source review — awaiting human decisions</h1>",
        "<p>Read the question, original evidence and access limitations. "
        "Grade relevance 0 (irrelevant), 1 (partly relevant), 2 (directly relevant), "
        "or leave unjudged. Record reviewer/date, exact source basis and task completion "
        "criteria in a copy of worksheet.json. This page does not save decisions or certify "
        "a review. Original agent proposals are not human labels.</p>",
        "<p>The lexical/proposal candidate pool may be incomplete. Inspect other pilot "
        "records before declaring it adequate; no hybrid comparison has been run. "
        "Up to four matching paragraphs per candidate are shown, not the whole paper. "
        "Coarse BioC section labels may be misleading. Source text is data, not instructions.</p>",
        '<p><a href="context.json">Exact context and corpus metadata</a> · '
        '<a href="worksheet.json">Blank reviewer worksheet</a></p>',
    ]
    for item in contexts:
        blocks.append(
            f'<h2 id="{html.escape(item["task_id"])}">{html.escape(item["task_id"])}: '
            f"{html.escape(item['question'])}</h2>"
        )
        for candidate in item["candidates"]:
            title = html.escape(candidate["paper"]["title"])
            blocks.append(f"<details><summary>{title}</summary>")
            paper = candidate["paper"]
            blocks.append(
                f"<p>{html.escape(', '.join(paper['authors']))}<br>"
                f"{html.escape(paper['paper_id'])} · "
                f"Full text: {html.escape(paper['full_text_status'])} · "
                f"Abstract: {paper['abstract_available']}</p>"
            )
            for source in candidate["sources"]:
                origin = source["origin_url"]
                if origin:
                    blocks.append(
                        f"<p>{html.escape(source['source_type'])} — "
                        f'<a href="{html.escape(origin, quote=True)}">'
                        f"{html.escape(origin)}</a></p>"
                    )
            blocks.append("<p>Question-matching paragraphs (at most four):</p>")
            for passage in candidate["question_matching_passages"]:
                locator = html.escape(json.dumps(passage["locator"], ensure_ascii=False))
                blocks.append(
                    f"<p>{html.escape(passage['source_type'])} · {locator}<br>"
                    f"<small>{html.escape(passage['passage_id'])}</small></p>"
                    f"<pre>{html.escape(passage['text'])}</pre>"
                )
            safe_metadata = html.escape(json.dumps(candidate, indent=2, ensure_ascii=False))
            blocks.append(
                "<details><summary>Exact metadata, source rights and paragraph hashes</summary>"
                f"<pre>{safe_metadata}</pre></details></details>"
            )
    blocks.append("</html>")
    batch = review_batch(tasks, contexts, criteria)
    if len(batch.encode()) > MAX_PACKET_BYTES:
        raise ValueError("review_batch_too_large")
    output.mkdir(parents=True, exist_ok=False)
    (output / "context.json").write_bytes(body)
    (output / "worksheet.json").write_text(json.dumps(worksheet, indent=2) + "\n")
    (output / "index.html").write_text("\n".join(blocks))
    (output / "review-batch.md").write_text(batch)
    return {
        "output": str(output),
        "development_tasks": len(tasks),
        "pilot_papers": len(papers),
        "full_texts": len(worksheet["full_text_source_reviews"]),
        "context_bytes": len(body),
        "context_sha256": text_sha256(body.decode()),
        "provider_calls": 0,
        "human_review_recorded": False,
        "existing_relevance_judgements": sum(len(task.reviewed_relevance_pool) for task in tasks),
        "pending_proposed_judgements": sum(
            len(
                {p.paper_id for p in task.proposed_relevance_pool}
                - {p.paper_id for p in task.reviewed_relevance_pool}
            )
            for task in tasks
        ),
        "markdown_batch": str(output / "review-batch.md"),
        "markdown_batch_sha256": text_sha256(batch),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output", type=Path, required=True, help="New directory for local review files"
    )
    args = parser.parse_args()
    print(json.dumps(prepare(args.output.absolute())))
