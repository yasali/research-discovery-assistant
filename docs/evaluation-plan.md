# Discover development evaluation

The fifteen development tasks in `evals/dev.jsonl` bind the immutable fifty-record/five-text pilot.
The user accepted all fifteen completion criteria and twenty-nine relevance judgements; exact
attribution, input hashes and the frozen partial-pool decision are recorded in the
[batch evidence](evidence/discover/development-batch-review.md). Unjudged papers remain unjudged.
Pool adequacy and whole-pilot relevance/source review remain open; partial-pool ranking scores are
unavailable. The [rubric](../evals/rubric.md) governs independent claim and task review.

The evaluator validates the entire reviewed task file, registered relevance IDs and frozen pool
before creating a root or experiment directory. Unreviewed inputs stop with `labels_unreviewed`;
unfrozen inputs stop before dispatch. It does not promote proposed judgements. Three separately
labelled software smoke scenarios remain in `evals/smoke.jsonl`.

## Recorded development baseline

One fixed-mode repetition attempted all fifteen approved tasks under their original limits.
[All fifteen partial outcomes](evidence/discover/development-evaluation.md), validation errors,
timeouts, usages, manifests and portable bundles are retained; none published a complete report.
Ranking quality and human task-success rate remain unmeasured. No tuning or held-out run occurred.

The five-task claim sample was declared before report inspection, including empty/timeout cases.
The user subsequently [approved displayed claims C1–C5](evidence/discover/claim-review-results.md):
five supported / five audited, covering five of ten published material claims. This is an attributed
purposive sample, not independent whole-paper inspection or an estimate for every task. Five claims
remain unaudited and no task-success reviews were supplied. The original evaluation summary retains
its creation-time zero-audit state; the later scores have a separate immutable lifecycle.

## Review and inspection

Use `claims --run ID` to export report-bound claim IDs, exact cited passages and comparison context.
Supply actual `ClaimAudit` JSONL and optional `TaskReview` JSON through
`score --run ID --audits PATH [--review PATH]`. Do not infer a judgement from approval of engineering,
source hashes, model completeness or a fixture. Empty claim precision remains undefined; a fabricated
core conclusion fails its task even if other claims are supported.

Inspect separate scores with `reviews --run ID` or the saved report's **Saved reviews** panel.
[Verified review inspection](evidence/discover/saved-review-inspection.md) retains each record's
reviewer, purpose and coverage, including overlapping/conflicting reviews. It does not merge a
favorable aggregate, authenticate reviewers or rewrite reports. Scientific acceptance stays open.

## Packet-policy compatibility

The recorded baseline used v2 evidence packets. New runs use the
[v3 abstract-context guard](evidence/discover/abstract-context-guard.md), with separately repeated
public protocol qualification. Historical packets/outputs retain their original validation rules;
the baseline was not rerun or reclassified. Recorded-run comparisons include packet version, so
v2/v3 context policies cannot be described as identical controlled conditions. Protocol probes do
not provide a research-quality result or exact tokenizer/backend parity.

The fifteen held-out tasks/labels remain externally supplied and protected; normal coding-agent
work neither reads nor creates them. Pilot expansion, final architecture selection, the three-mode
135-run study, human learning evidence and release require their separately specified evidence.
T013/T023/T028 remain open for their actual remaining review and acceptance obligations.
