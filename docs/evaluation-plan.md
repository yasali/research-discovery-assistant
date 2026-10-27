# Discover evaluation preparation

Fifteen development task proposals are in `evals/dev.jsonl`; three software smoke scenarios are in
`evals/smoke.jsonl`. They bind the current immutable fifty-record/five-text pilot. Categories cover
partitioning, simulations, metrics, leakage, reporting protocols/studies, uncertainty, source access,
missing context and coarse parser labels. No model tuning, quality evaluation or held-out run has
occurred. [Rubric](../evals/rubric.md) defines the proposed scoring and audit protocol.

Each proposed relevance grade records its agent origin. Human reviewer fields are deliberately
null, and unjudged results must not become irrelevant by default. T013 remains incomplete until
qualified human relevance/task review is recorded. User document approval is not a substitute for
source-grounded label review. Offline evidence/transport implementation may proceed; unreviewed
labels must not be reported as a model-quality pass or used for tuning/final acceptance.

Before quality evaluation: review and freeze the development pool, declare sampled claims and
completion criteria, verify model identity/schema and tokenizer accounting, and record a run bundle.
The fifteen held-out tasks and labels are externally supplied and protected; this work neither reads
nor creates them. Three-mode comparisons and the final controlled experiment belong to later gates.

T021 tooling is now implemented. `configs/evaluation-dev.json` refers to the existing proposals and
correctly stops with `labels_unreviewed`. The evaluator validates the whole file and frozen pool
before starting a root or creating an experiment directory; it never promotes proposed labels.
After actual review, the reviewer records task `reviewer`, `reviewed_at`, `completion_criteria`,
`review_purpose: human_source_review`, `label_status: human_reviewed`, individual decisions in
`reviewed_relevance_pool` with source basis/reviewer/date, and pool status/freeze date. A partial
reviewed pool remains explicit and does not yield complete-pool ranking scores.

Use `claims --run ID` to obtain report-bound claim IDs/context. Independently supplied `ClaimAudit`
JSONL and optional `TaskReview` JSON are scored with `score --run ID --audits PATH --review PATH`.
Scores record exact report/audit hashes and explicit audited/unaudited counts without modifying the
historical report. No audit rows or semantic grades have been authored for the real development runs.
See [tooling verification](evidence/discover/evaluation-tooling.md) for schemas, limits and commands.
