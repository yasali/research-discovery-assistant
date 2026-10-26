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
