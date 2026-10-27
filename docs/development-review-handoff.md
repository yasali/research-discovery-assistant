# Development review handoff

The next missing evidence is human source judgement, not another document approval. Engineering
work, document approval and scientific acceptance are recorded separately in
[acceptance](evidence/discover/acceptance.md). T013/T023/T028 remain open.

A local source-linked packet is prepared at
`experiments/review-preparation/discover-20261027/index.html`, with `context.json` and a blank
`worksheet.json` beside it. These generated source excerpts stay outside Git. The packet contains
15 development questions, the 50-paper pilot manifest and five full-text source-review rows.
Question candidates combine the current lexical top ten with existing proposals; this is a review
starting point, not a complete or approved judgement pool. No hybrid run has been performed.

To reproduce from this checkout's existing frozen assets, choose a **new** output directory:

```bash
uv run --locked --no-sync python scripts/prepare_development_review.py \
  --output experiments/review-preparation/my-review
```

The script reads only `evals/dev.jsonl` and its existing registered corpus. It verifies source bytes,
selects up to four matching passages per candidate and escapes source text in the HTML. It creates
no task, migration, label judgement or provider call. Existing output directories are rejected so
reviewer edits cannot be overwritten. It does not inspect any held-out paths. Missing corpus bytes
must be restored through the existing provenance-aware setup; preparation never fetches them.

The [bounded dev-01 card](dev-01-source-review.md) now provides three exact METHODS paragraphs
and its now-accepted PICV grade-2 judgement/completion criteria. This is one reviewed candidate in
a partial, unfrozen pool; other human decisions remain pending.

Start with **dev-01**: “How does the PICV study define and compare training/test partitioning?”
Expand each candidate and inspect its question-matching passages, source access and exact metadata.
The worksheet asks for:

1. Reviewer identity/date, whether the question is appropriate, and concrete completion criteria.
2. A relevance grade for each inspected candidate: 0 irrelevant, 1 partly relevant, 2 directly
   relevant, or explicitly unjudged. Give the original source/passage basis for every decision.
3. Whether the candidate pool is sufficient; add missing candidates from the frozen pilot rather
   than treating unjudged papers as irrelevant.

Repeat for the fifteen development tasks. Separately review pilot inclusion/exclusion relevance and
the five full-text rights/identity/section observations. A few matching paragraphs do not constitute
whole-paper review. BioC's coarse section labels may include misleading headings; inspect the text
and original source. Existing agent proposals are visible in exact context for provenance and do
not count as human labels.

Record actual observations in a copy of `worksheet.json` or send the same task/paper IDs and source
basis in chat. The worksheet is deliberately **not** an evaluator input, and preparation cannot
promote its empty fields. Supplied judgements must be checked and transferred into a separately
reviewed development task file using the schema in [evaluation preparation](evaluation-plan.md).
Keep original proposals and the packet's task-file/corpus/context hashes to identify what was read.
Do not mark a pool adequate merely to enable a run.

After source-grounded labels and completion criteria are frozen, execute the qualified development
workflow. Use `claims --run ID` for report-bound material claims; independently record source support
and task completion, then use the scorer. Preserve all planned/failed/partial/cancelled outcomes and
all audited/unaudited denominators. The 90% target and fabricated-core-conclusion failure rule are
unchanged. No final held-out inspection or corpus expansion is part of this handoff.

Preparation observed on 27 October 2026: 967,046 context bytes, SHA-256
`a222cb6fb28a45c8daa176237d0a6b77b91a825a3ceee72ec56a33ae3966161e`, 15 tasks,
50 papers, five stored full texts, zero provider calls and no human review recorded. JSON/hash,
blank-decision, source-escaping and existing-output protection checks passed. The local-file HTML
preview was denied by the browser URL policy (only HTTP/HTTPS protocols permitted); no alternate
browser or HTTP-serving workaround was attempted. Offline structure/content checks are not a claim
of visual browser verification for this worksheet.

## Current batch after the first decision

The user's specific dev-01/PICV approval is recorded in
[decision evidence](evidence/discover/dev-01-review-decision.md). A new local packet at
`experiments/review-preparation/discover-20261027-review-batch/` retains that recorded review separately
from pending decisions. Open `review-batch.md` for all remaining proposals and their deduplicated,
exact source excerpts. It contains **28 pending proposed relevance judgements and 14 pending task
criteria**. Other retrieved papers remain unjudged; pool adequacy, pilot inclusion/rights and claim
support are separate decisions. The preparation tool creates no additional human judgement.

The native Markdown file is an offline alternative to the browser-blocked local HTML preview;
no alternate browser or HTTP-serving workaround is used. `context.json` and `worksheet.json` are
version 2 preparation documents, with recorded review metadata separate from blank pending fields.
Previous version-1 packets retain their original bytes. The Markdown/context outputs are generated
source excerpts and remain ignored by Git; `configs/development-review-criteria.json` contains only
agent-proposed criteria, not gold answers or accepted human labels. Accepted criteria in the task
record take precedence over these proposals.

## Batch decision recorded

The user subsequently accepted the displayed 28 pending relevance judgements and 14 criteria.
There are now 29 reviewed judgements and 15 accepted criteria in a frozen **partial** pool; see
[decision and freeze](evidence/discover/development-batch-review.md). The preparation packets above
are immutable historical snapshots of what was presented. Their old pending fields are not a claim
that the current task file remains unreviewed. Other retrieved papers, pool adequacy, pilot
inclusion/rights, generated claims and human learning evidence are still outside that approval.
